import dataclasses
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st
from quantizers.fixed_point.fixed_point_ops_np import get_fixed_quantizer_np

from ratekeeper.models import quantized as q
from ratekeeper.models.evaluation import load_inputs
from ratekeeper.models.features import N_FEATURES

FIXTURES = Path(__file__).resolve().parents[2] / "tests" / "fixtures"
FAST = q.QuantTrainConfig(max_epochs=3, batch_size=64)


@pytest.fixture(scope="module")
def features() -> np.ndarray:
    return load_inputs(FIXTURES / "data_Run_2016_283876.h5").features


@pytest.fixture(scope="module")
def trained(features: np.ndarray) -> tuple[Any, dict[str, Any], np.ndarray]:
    x = q.quantize_inputs(features)
    result = q.train_quantized(x, FAST)
    return result.model, q.export_spec(result.model), x


# ------------------------------------------------------------------ input format


def test_input_format_holds_the_stored_grids_exactly(features: np.ndarray) -> None:
    x = q.quantize_inputs(features)
    pt = slice(2, 24, 3)
    # pT is stored on a 0.5 GeV grid and NPV as an integer; both survive unchanged.
    assert np.array_equal(x[:, pt], features[:, pt])
    assert np.array_equal(x[:, -1], features[:, -1])
    # eta and phi move by at most half an LSB of 1/32.
    assert np.max(np.abs(x - features)) <= 2.0**-6 + 1e-6


def test_masked_jets_keep_their_marker() -> None:
    masked = np.array([[-1.0, -1.0, 0.0] * 8 + [10.0]], dtype=np.float32)
    assert np.array_equal(q.quantize_inputs(masked), masked)


def test_inputs_saturate_instead_of_wrapping() -> None:
    huge = np.array([[9.0, 20.0, 5000.0] * 8 + [500.0]], dtype=np.float32)
    x = q.quantize_inputs(huge)[0]
    assert x[2] == 1024 - 0.5  # largest pT the format holds
    assert x[-1] == 127
    assert x[0] == 8 - 2.0**-5
    assert x[1] == 16 - 2.0**-5


def test_inputs_to_int_rejects_values_off_the_grid() -> None:
    with pytest.raises(ValueError, match="input grid"):
        q.inputs_to_int(np.full((1, N_FEATURES), 0.01, dtype=np.float32))


# ------------------------------------------------------------------ requantization


@given(
    st.lists(st.integers(-(2**40), 2**40), min_size=1, max_size=20),
    st.integers(0, 12),
    st.integers(0, 1),
    st.integers(-4, 14),
    st.integers(-3, 10),
)
def test_requantize_matches_the_quantizers_package(
    values: list[int], acc_bits: int, k: int, i: int, f: int
) -> None:
    # The quantizers package is what HGQ2 and da4ml use; it is an independent oracle here.
    f = min(f, acc_bits)
    acc = np.array(values, dtype=np.int64)
    ours = q._requantize(acc.reshape(-1, 1), acc_bits, {"k": [k], "i": [i], "f": [f]}).ravel()
    reference = get_fixed_quantizer_np("TRN", "SAT")(
        acc.astype(np.float64) / 2.0**acc_bits, np.float64(k), np.float64(i), np.float64(f)
    )
    assert np.array_equal(ours.astype(np.float64) / 2.0**f, reference)


# ------------------------------------------------------------------ model and reference


def test_architecture_and_learned_formats(trained: tuple[Any, dict[str, Any], np.ndarray]) -> None:
    model, spec, _ = trained
    assert model.input_shape == (None, N_FEATURES)
    assert model.output_shape == (None, N_FEATURES)
    enc, dec = spec["layers"]
    assert np.shape(enc["kernel"]) == (N_FEATURES, FAST.latent_dim)
    assert np.shape(dec["kernel"]) == (FAST.latent_dim, N_FEATURES)
    assert len(spec["output_format"]["f"]) == N_FEATURES
    assert [layer["activation"] for layer in spec["layers"]] == ["relu", "linear"]
    assert spec["output_format"]["k"] == [1] * N_FEATURES  # a linear output can be negative


def test_the_reference_also_covers_a_relu_output(features: np.ndarray) -> None:
    # The recipe the stability study compares against (analysis/ad_stability.py).
    x = q.quantize_inputs(features)
    config = dataclasses.replace(FAST, max_epochs=1, output_activation="relu")
    model = q.train_quantized(x, config).model
    y_int, _, y_bits = q.integer_forward(q.export_spec(model), q.inputs_to_int(x))
    y_keras = np.asarray(q.keras_reconstruction(model, x), dtype=np.float64) * 2.0**y_bits
    assert np.array_equal(y_keras, y_int)
    assert y_int.min() >= 0


def test_integer_reference_equals_hgq2_on_the_fixture(
    trained: tuple[Any, dict[str, Any], np.ndarray],
) -> None:
    model, spec, x = trained
    y_int, score, y_bits = q.integer_forward(spec, q.inputs_to_int(x))
    y_keras = np.asarray(q.keras_reconstruction(model, x), dtype=np.float64) * 2.0**y_bits
    assert np.array_equal(y_keras, y_int)
    # The score is the exact squared error, truncated to the score format.
    exact = np.sum((x.astype(np.float64) - y_int / 2.0**y_bits) ** 2, axis=1)
    assert np.array_equal(score, np.minimum(np.floor(exact), 2**24 - 1))


def test_reference_survives_a_json_round_trip(
    trained: tuple[Any, dict[str, Any], np.ndarray],
) -> None:
    import json  # noqa: PLC0415

    _, spec, x = trained
    reread = json.loads(json.dumps(spec))
    x_int = q.inputs_to_int(x[:200])
    assert np.array_equal(q.integer_forward(spec, x_int)[1], q.integer_forward(reread, x_int)[1])


def test_score_saturates() -> None:
    # A decoder whose bias drives every output to the top of a 10-bit format,
    # against an event with every jet masked: each squared difference is
    # about 2**20, and 25 of them exceed the 24-bit score.
    spec: dict[str, Any] = {
        "layers": [
            {"scale_bits": 0, "kernel": [[0]] * N_FEATURES, "bias": [0]},
            {
                "activation": "linear",
                "scale_bits": 0,
                "kernel": [[0] * N_FEATURES],
                "bias": [5000] * N_FEATURES,
                "input_format": {"k": [0], "i": [8], "f": [0]},
            },
        ],
        "output_format": {"k": [0] * 25, "i": [10] * 25, "f": [0] * 25},
    }
    masked = q.quantize_inputs(np.array([[-1.0, -1.0, 0.0] * 8 + [0.0]], dtype=np.float32))
    _, score, _ = q.integer_forward(spec, q.inputs_to_int(masked))
    assert score[0] == 2**24 - 1


def test_score_to_mse_matches_the_float_model_units() -> None:
    assert q.score_to_mse(np.array([25])) == pytest.approx([1.0])


# ------------------------------------------------------------------ committed RTL artifacts

REPO = Path(__file__).resolve().parents[2]


def test_committed_vectors_match_the_committed_spec() -> None:
    # The generated Verilog, its spec and its vectors are committed together;
    # this catches one being regenerated without the others.
    import json  # noqa: PLC0415
    import struct  # noqa: PLC0415

    spec = json.loads((REPO / "rtl/generated/qae_score/spec.json").read_text())
    raw = (REPO / "tests/golden/rtl/qae_vectors.bin").read_bytes()
    assert raw[:8] == b"RKVEC001"
    features, _, events = struct.unpack_from("<IIQ", raw, 8)
    rows = np.frombuffer(
        raw, dtype=np.dtype([("x", "<i2", (features,)), ("score", "<u4")]), offset=24
    )
    assert features == N_FEATURES
    assert rows.size == events > 10_000
    _, score, _ = q.integer_forward(spec, rows["x"].astype(np.int64))
    assert np.array_equal(score, rows["score"])


def test_one_hard_jet_is_anomalous() -> None:
    # docs/RESULTS.md, open question 11, on the committed model. 2355 score
    # units (94 in MSE) is the 0.25% threshold on Run 283408 (make study-window).
    import json  # noqa: PLC0415

    spec = json.loads((REPO / "rtl/generated/qae_score/spec.json").read_text())

    def event(jets: list[tuple[float, float, float]]) -> list[float]:
        x = [-1.0, -1.0, 0.0] * 8 + [20.0]
        for k, (eta, phi, pt) in enumerate(jets):
            x[3 * k : 3 * k + 3] = [eta + 5, phi + np.pi, pt]
        return x

    soft = event([(0, 0, 100)])
    one = event([(0, 0, 500)])
    four = event([(0, 0, 300), (1, 2, 300), (-1, 4, 300), (2, 1, 300)])
    x = q.quantize_inputs(np.array([soft, one, four], dtype=np.float32))
    _, score, _ = q.integer_forward(spec, q.inputs_to_int(x))
    assert score[0] < 2355 < score[1]
    assert score[2] > 50_000

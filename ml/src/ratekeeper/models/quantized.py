"""The quantized anomaly-detection autoencoder (F5) and its integer reference.

The float model (ratekeeper.models.autoencoder) reads jet pT in GeV and
shifted eta and phi as float32. Trigger hardware reads fixed-point words, so
this module fixes the input format, trains the same d = 2 architecture with
quantization-aware training in HGQ2, and exports what the hardware needs:
every weight as an exact dyadic number and every activation format as
(k, i, f), meaning sign bit, integer bits excluding sign, and fractional bits.

Input format, chosen from what the Level-1 jets in the files already are
(measured with ``make inspect`` data; see docs/RESULTS.md):

- pT is stored on a 0.5 GeV grid up to 1023.5 GeV, so 11 unsigned bits with
  one fractional bit hold it exactly;
- eta and phi take 80 and 72 tower positions, at least 0.087 apart, so a
  1/32 grid keeps every tower distinct; eta + 5 and phi + pi keep the float
  model's encoding, including -1 for a masked jet;
- NPV is at most 63 in both runs, so 7 unsigned bits hold it.

Every quantizer inside the network saturates instead of wrapping: an event
whose values overflow a learned format must still look anomalous, and a
wrapped value would make it look ordinary.

The output layer is linear, where the paper's float model has a ReLU. With a
ReLU, an output that is negative for every event gets no gradient and never
learns again; which outputs die depends on the random seed, and so did the
trigger (docs/RESULTS.md, F5; ``make ad-stability``).

The anomaly score is the exact sum of squared differences between the
quantized inputs and the reconstruction, truncated to an unsigned integer
and saturated (SCORE_FORMAT). One score unit is 1/25 of the float model's
mean squared error. Saturation only affects events far beyond any threshold.

integer_forward() recomputes everything in int64 from the exported spec
alone, sharing no code with HGQ2 or da4ml. F5 requires it to equal the
HGQ2 model on every event of the evaluation set, and F6 requires the RTL to
equal it.
"""

import os

os.environ.setdefault("KERAS_BACKEND", "jax")

from dataclasses import asdict, dataclass
from typing import Any, Final

import keras
import numpy as np
import numpy.typing as npt

from ratekeeper.models.features import N_FEATURES, N_JETS

SCORE_BATCH_SIZE: Final = 4096

# (k, i, f) of each input, in feature order: (eta + 5, phi + pi, pT) per jet, then NPV.
_JET_K: Final = (1, 1, 0)
_JET_I: Final = (3, 4, 10)
_JET_F: Final = (5, 5, 1)
INPUT_K: Final = np.array([*_JET_K * N_JETS, 0], dtype=np.int64)
INPUT_I: Final = np.array([*_JET_I * N_JETS, 7], dtype=np.int64)
INPUT_F: Final = np.array([*_JET_F * N_JETS, 0], dtype=np.int64)
INPUT_SCALE_BITS: Final = int(INPUT_F.max())
"""Every input is an integer at this common scale: value * 2**INPUT_SCALE_BITS."""

SCORE_FORMAT: Final = (0, 24, 0)
"""(k, i, f) of the anomaly score: an unsigned 24-bit integer, truncated and saturated."""

# HGQ2 starts every learned datalane format here; training then shrinks or
# grows the integer and fractional bits. 10 integer bits cover the largest
# input (pT up to 1023.5 GeV), so no format starts out saturated.
_DATALANE_I0: Final = 10
_DATALANE_F0: Final = 4


def _sat_bounds(
    k: npt.NDArray[np.int64], i: npt.NDArray[np.int64], f: npt.NDArray[np.int64]
) -> tuple[npt.NDArray[np.int64], npt.NDArray[np.int64]]:
    """Integer bounds of a (k, i, f) format, counted in units of 2**-f."""
    i = np.maximum(i, -f)  # as in the quantizers package: a format never has negative width
    return -k * (1 << (i + f)), (1 << (i + f)) - 1


def quantize_inputs(features: npt.NDArray[np.floating]) -> npt.NDArray[np.float32]:
    """Round the float inputs to the input format (round half up), saturating.

    The result is exactly representable in float32 and in the input format.
    """
    scaled = np.floor(np.asarray(features, dtype=np.float64) * 2.0**INPUT_F + 0.5)
    lo, hi = _sat_bounds(INPUT_K, INPUT_I, INPUT_F)
    return np.asarray(np.clip(scaled, lo, hi) / 2.0**INPUT_F, dtype=np.float32)


def inputs_to_int(quantized: npt.NDArray[np.floating]) -> npt.NDArray[np.int64]:
    """Quantized inputs as integers at the common scale 2**INPUT_SCALE_BITS."""
    scaled = np.asarray(quantized, dtype=np.float64) * 2.0**INPUT_SCALE_BITS
    as_int = np.rint(scaled).astype(np.int64)
    if not np.array_equal(as_int, scaled):
        msg = "inputs are not on the input grid; call quantize_inputs first"
        raise ValueError(msg)
    return as_int


@dataclass(frozen=True, slots=True)
class QuantTrainConfig:
    """Everything that determines the trained quantized model, given the inputs."""

    latent_dim: int = 2
    beta: float = 1e-6
    """Weight of HGQ2's resource estimate (EBOPs) in the loss."""
    validation_fraction: float = 0.2
    batch_size: int = 256
    max_epochs: int = 60
    patience_epochs: int = 6
    learning_rate: float = 0.001
    seed: int = 20260128
    output_activation: str = "linear"
    """"linear", or "relu" as in the paper's float model."""

    def to_json(self) -> dict[str, Any]:
        """Return the configuration as a JSON object, for provenance."""
        return {
            **asdict(self),
            "optimizer": "adam",
            "loss": "mse+beta*ebops",
            "activation": "relu",
            "datalane_quantizer": {"round_mode": "TRN", "overflow_mode": "SAT"},
            "input_format": {
                "k": INPUT_K.tolist(),
                "i": INPUT_I.tolist(),
                "f": INPUT_F.tolist(),
            },
        }


def build_quantized_autoencoder(config: QuantTrainConfig) -> keras.Model:
    """QDense(latent, ReLU) then QDense(25) then an output quantizer.

    The encoder's input quantizer is fixed and wide enough to pass every
    quantized input unchanged; the formats after it are learned.
    """
    from hgq.config import QuantizerConfig  # noqa: PLC0415
    from hgq.layers import QDense, Quantizer  # noqa: PLC0415

    def learned(k0: int) -> QuantizerConfig:
        return QuantizerConfig(
            "kif",
            "datalane",
            k0=k0,
            i0=_DATALANE_I0,
            f0=_DATALANE_F0,
            round_mode="TRN",
            overflow_mode="SAT",
        )

    passthrough = QuantizerConfig(
        "kif",
        "datalane",
        k0=1,
        i0=int(INPUT_I.max()),
        f0=INPUT_SCALE_BITS,
        round_mode="TRN",
        overflow_mode="SAT",
        trainable=False,
    )
    inputs = keras.Input(shape=(N_FEATURES,), name="features")
    latent = QDense(
        config.latent_dim, activation="relu", iq_conf=passthrough, beta0=config.beta, name="encoder"
    )(inputs)
    # The latent units are non-negative after ReLU, so their format needs no sign bit.
    decoded = QDense(
        N_FEATURES,
        activation=config.output_activation,
        iq_conf=learned(0),
        beta0=config.beta,
        name="decoder",
    )(latent)
    # A linear output can be negative, so its format needs a sign bit.
    signed = int(config.output_activation == "linear")
    outputs = Quantizer(learned(signed), name="reconstruction")(decoded)
    return keras.Model(inputs, outputs, name=f"qae_d{config.latent_dim}")


@dataclass(frozen=True, slots=True)
class QuantTrainResult:
    """A trained quantized model and how training went."""

    model: keras.Model
    epochs_run: int
    best_epoch: int
    validation_loss: list[float]
    validation_rows: npt.NDArray[np.int64]


def train_quantized(inputs: npt.NDArray[np.float32], config: QuantTrainConfig) -> QuantTrainResult:
    """Quantization-aware training on quantized background inputs."""
    keras.utils.set_random_seed(config.seed)
    return fit(build_quantized_autoencoder(config), inputs, config)


def fit(
    model: keras.Model, inputs: npt.NDArray[np.float32], config: QuantTrainConfig
) -> QuantTrainResult:
    """Train any 25-to-25 model with this configuration's optimizer, split and stopping rule."""
    from ratekeeper.models.autoencoder import split_rows  # noqa: PLC0415

    train_rows, val_rows = split_rows(inputs.shape[0], config.validation_fraction, config.seed)
    model.compile(optimizer=keras.optimizers.Adam(config.learning_rate), loss="mse")
    stop = keras.callbacks.EarlyStopping(
        monitor="val_loss", patience=config.patience_epochs, restore_best_weights=True
    )
    history = model.fit(
        inputs[train_rows],
        inputs[train_rows],
        validation_data=(inputs[val_rows], inputs[val_rows]),
        batch_size=config.batch_size,
        epochs=config.max_epochs,
        callbacks=[stop],
        shuffle=True,
        verbose=0,
    )
    val_loss = [float(x) for x in history.history["val_loss"]]
    return QuantTrainResult(
        model=model,
        epochs_run=len(val_loss),
        best_epoch=int(np.argmin(val_loss)) + 1,
        validation_loss=val_loss,
        validation_rows=val_rows,
    )


# ------------------------------------------------------------------ export


def _dyadic_bits(values: npt.NDArray[np.floating], max_bits: int = 32) -> int:
    """Smallest s such that every value * 2**s is an integer."""
    v = np.asarray(values, dtype=np.float64)
    for s in range(max_bits + 1):
        scaled = v * 2.0**s
        if np.array_equal(scaled, np.rint(scaled)):
            return s
    msg = f"weights are not dyadic with at most {max_bits} fractional bits"
    raise ValueError(msg)


def _quantizer_kif(layer_quantizer: Any, shape: tuple[int, ...]) -> dict[str, list[int]]:
    # HGQ2 stores formats with a leading batch axis of size 1, or as scalars
    # when a format is shared.
    k, i, f = (
        np.broadcast_to(np.rint(np.asarray(v, dtype=np.float64)).reshape(-1), shape).astype(
            np.int64
        )
        for v in layer_quantizer.quantizer.kif
    )
    return {"k": k.tolist(), "i": i.tolist(), "f": f.tolist()}


def export_spec(model: keras.Model) -> dict[str, Any]:
    """Everything the integer reference and the hardware need, as JSON.

    Weights are the quantized values HGQ2 uses in its forward pass, written
    as integers with a per-tensor scale: value = int / 2**scale_bits.
    """
    spec: dict[str, Any] = {
        "kind": "quantized_autoencoder",
        "input_format": {"k": INPUT_K.tolist(), "i": INPUT_I.tolist(), "f": INPUT_F.tolist()},
        "score_format": dict(zip(("k", "i", "f"), SCORE_FORMAT, strict=True)),
        "layers": [],
    }
    for name in ("encoder", "decoder"):
        layer = model.get_layer(name)
        kernel = np.asarray(layer.qkernel, dtype=np.float64)
        bias = np.asarray(layer.qbias, dtype=np.float64)
        s = max(_dyadic_bits(kernel), _dyadic_bits(bias))
        entry: dict[str, Any] = {
            "name": name,
            "activation": layer.activation.__name__,
            "scale_bits": s,
            "kernel": np.rint(kernel * 2.0**s).astype(np.int64).tolist(),
            "bias": np.rint(bias * 2.0**s).astype(np.int64).tolist(),
        }
        if name == "decoder":
            entry["input_format"] = _quantizer_kif(layer.iq, (kernel.shape[0],))
        spec["layers"].append(entry)
    spec["output_format"] = _quantizer_kif(model.get_layer("reconstruction"), (N_FEATURES,))
    return spec


# ------------------------------------------------------------------ integer reference


def _requantize(
    acc: npt.NDArray[np.int64], acc_bits: int, fmt: dict[str, list[int]]
) -> npt.NDArray[np.int64]:
    """Truncate (round toward minus infinity) and saturate to a (k, i, f) format.

    acc holds values * 2**acc_bits; the result holds values * 2**f per column.
    """
    k = np.asarray(fmt["k"], dtype=np.int64)
    i = np.asarray(fmt["i"], dtype=np.int64)
    f = np.asarray(fmt["f"], dtype=np.int64)
    shift = acc_bits - f
    if np.any(shift < 0):
        msg = "a format has more fractional bits than its input; not expected for TRN"
        raise ValueError(msg)
    truncated = acc >> shift  # arithmetic shift is floor for negative values too
    lo, hi = _sat_bounds(k, i, f)
    return np.asarray(np.clip(truncated, lo, hi), dtype=np.int64)


def _to_common_scale(
    values: npt.NDArray[np.int64], f: npt.NDArray[np.int64]
) -> tuple[npt.NDArray[np.int64], int]:
    common = int(f.max())
    return values << (common - f), common


def integer_forward(
    spec: dict[str, Any], x_int: npt.NDArray[np.int64]
) -> tuple[npt.NDArray[np.int64], npt.NDArray[np.int64], int]:
    """Run the network in exact integer arithmetic.

    Args:
        spec: the output of export_spec, or the same JSON read back.
        x_int: quantized inputs at scale 2**INPUT_SCALE_BITS, from inputs_to_int.

    Returns:
        (reconstruction, score, reconstruction_bits): the reconstruction as
        integers at scale 2**reconstruction_bits, and the score as integers
        in SCORE_FORMAT.

    """
    enc, dec = spec["layers"]
    x = np.asarray(x_int, dtype=np.int64)

    # Encoder: Dense + ReLU. The encoder input quantizer passes inputs unchanged.
    w = np.asarray(enc["kernel"], dtype=np.int64)
    b = np.asarray(enc["bias"], dtype=np.int64)
    acc_bits = INPUT_SCALE_BITS + int(enc["scale_bits"])
    h = np.maximum(x @ w + (b << INPUT_SCALE_BITS), 0)

    # Decoder input quantizer, then Dense, with a ReLU only if the model has one.
    h_q = _requantize(h, acc_bits, dec["input_format"])
    h_q, h_bits = _to_common_scale(h_q, np.asarray(dec["input_format"]["f"], dtype=np.int64))
    w = np.asarray(dec["kernel"], dtype=np.int64)
    b = np.asarray(dec["bias"], dtype=np.int64)
    acc_bits = h_bits + int(dec["scale_bits"])
    y = h_q @ w + (b << h_bits)
    if dec["activation"] == "relu":
        y = np.maximum(y, 0)

    # Output quantizer.
    y_q = _requantize(y, acc_bits, spec["output_format"])
    y_q, y_bits = _to_common_scale(y_q, np.asarray(spec["output_format"]["f"], dtype=np.int64))

    # Score: exact sum of squared differences at a common scale, then SCORE_FORMAT.
    d_bits = max(INPUT_SCALE_BITS, y_bits)
    d = (x << (d_bits - INPUT_SCALE_BITS)) - (y_q << (d_bits - y_bits))
    exact = np.sum(d * d, axis=1)
    k, i, f = SCORE_FORMAT
    score = _requantize(exact.reshape(-1, 1), 2 * d_bits, {"k": [k], "i": [i], "f": [f]}).ravel()
    return y_q, score, y_bits


def score_to_mse(score: npt.NDArray[np.integer]) -> npt.NDArray[np.float64]:
    """Score units to the float model's mean squared error units."""
    f = SCORE_FORMAT[2]
    return np.asarray(score, dtype=np.float64) / 2.0**f / N_FEATURES


def keras_reconstruction(
    model: keras.Model, quantized: npt.NDArray[np.float32]
) -> npt.NDArray[np.float32]:
    """Run the HGQ2 model; its fixed-point outputs are carried exactly in float32."""
    out = model.predict(quantized, batch_size=SCORE_BATCH_SIZE, verbose=0)
    return np.asarray(out, dtype=np.float32)

from pathlib import Path

import numpy as np
import pytest

from ratekeeper.models.autoencoder import (
    TrainConfig,
    anomaly_score,
    build_autoencoder,
    latent_activity,
    split_rows,
    train,
    weights_sha256,
)
from ratekeeper.models.evaluation import load_inputs, rank_correlation, top_overlap
from ratekeeper.models.features import N_FEATURES

FIXTURES = Path(__file__).resolve().parents[2] / "tests" / "fixtures"
FAST = TrainConfig(max_epochs=3, batch_size=64)


@pytest.fixture(scope="module")
def inputs() -> np.ndarray:
    return load_inputs(FIXTURES / "data_Run_2016_283876.h5").features


def test_architecture_is_25_2_25_relu() -> None:
    model = build_autoencoder(latent_dim=2)
    assert model.input_shape == (None, N_FEATURES)
    assert model.output_shape == (None, N_FEATURES)
    assert model.get_layer("encoder").activation.__name__ == "relu"
    assert model.get_layer("decoder").activation.__name__ == "relu"
    assert model.count_params() == (25 * 2 + 2) + (2 * 25 + 25)


def test_score_is_mean_squared_error_per_event() -> None:
    model = build_autoencoder(latent_dim=2)
    model.set_weights([w * 0 for w in model.get_weights()])  # reconstructs zeros
    x = np.arange(2 * N_FEATURES, dtype=np.float32).reshape(2, N_FEATURES)
    assert anomaly_score(model, x) == pytest.approx(np.mean(x**2, axis=1))


def test_split_is_disjoint_complete_and_seeded() -> None:
    train_rows, val_rows = split_rows(1000, 0.2, seed=3)
    assert val_rows.size == 200
    assert np.intersect1d(train_rows, val_rows).size == 0
    assert np.union1d(train_rows, val_rows).tolist() == list(range(1000))
    assert np.array_equal(val_rows, split_rows(1000, 0.2, seed=3)[1])


def test_training_is_deterministic_for_a_seed(inputs: np.ndarray) -> None:
    a = train(inputs, FAST)
    b = train(inputs, FAST)
    assert weights_sha256(a.model) == weights_sha256(b.model)
    assert a.validation_loss == b.validation_loss
    c = train(inputs, TrainConfig(max_epochs=3, batch_size=64, seed=FAST.seed + 1))
    assert weights_sha256(c.model) != weights_sha256(a.model)


def test_training_reports_history_and_latent_activity(inputs: np.ndarray) -> None:
    result = train(inputs, FAST)
    assert 1 <= result.best_epoch <= result.epochs_run <= FAST.max_epochs
    assert len(result.train_loss) == len(result.validation_loss) == result.epochs_run
    activity = latent_activity(result.model, inputs[:500])
    assert activity.shape == (2,)
    assert np.all(activity >= 0)


def test_rank_metrics() -> None:
    a = np.arange(1000.0)
    assert rank_correlation(a, a * 3 + 1) == pytest.approx(1.0)
    assert rank_correlation(a, -a) == pytest.approx(-1.0)
    assert top_overlap(a, a, fraction=0.01) == 1.0
    assert top_overlap(a, -a, fraction=0.01) == 0.0


def test_compare_scores_reports_agreement_and_ht_correlation() -> None:
    from ratekeeper.models.evaluation import compare_scores  # noqa: PLC0415

    rng = np.random.default_rng(0)
    bkg = rng.exponential(1.0, 20_000).astype(np.float32)
    ours = {"background": bkg, "s": bkg[:1000] * 10}
    paper = {"background": bkg * 2, "s": bkg[:1000] * 20}
    out = compare_scores(ours, paper, ("s",), background_ht_gev=bkg)
    assert out["rank_correlation"] == pytest.approx(1.0)
    assert out["top_quarter_percent_overlap"] == 1.0
    assert out["signal_efficiency_at_quarter_percent"]["s"]["ours"] == pytest.approx(
        out["signal_efficiency_at_quarter_percent"]["s"]["paper"]
    )
    assert out["rank_correlation_with_ht"]["ours"] == pytest.approx(1.0)

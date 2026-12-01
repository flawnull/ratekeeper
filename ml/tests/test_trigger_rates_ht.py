import math

import numpy as np
import pytest

from ratekeeper.trigger.ht import scalar_ht_gev
from ratekeeper.trigger.rates import (
    TARGET_ACCEPTANCE,
    TARGET_RATE_KHZ,
    batch_bounds,
    pass_fraction,
    rate_khz,
    threshold_for_acceptance,
)


def test_target_is_quarter_percent_of_40_mhz() -> None:
    assert TARGET_ACCEPTANCE == pytest.approx(0.0025)
    assert rate_khz(TARGET_ACCEPTANCE) == pytest.approx(TARGET_RATE_KHZ)


def test_pass_fraction_is_inclusive() -> None:
    values = np.array([10.0, 20.0, 20.0, 30.0])
    assert pass_fraction(values, 20.0) == 0.75
    assert pass_fraction(values, 20.5) == 0.25


def test_pass_fraction_of_empty_batch_is_nan() -> None:
    assert math.isnan(pass_fraction(np.array([]), 1.0))


def test_threshold_for_acceptance_is_the_quantile() -> None:
    values = np.arange(10_000, dtype=np.float64)
    t = threshold_for_acceptance(values, 0.01)
    assert t == pytest.approx(np.percentile(values, 99.0))
    assert pass_fraction(values, t) == pytest.approx(0.01, abs=1e-4)


@pytest.mark.parametrize("acceptance", [0.0, 1.0, -0.1])
def test_threshold_for_acceptance_rejects_bad_fraction(acceptance: float) -> None:
    with pytest.raises(ValueError, match="acceptance"):
        threshold_for_acceptance(np.arange(10.0), acceptance)


def test_batch_bounds_drop_partial_batch_by_default() -> None:
    assert batch_bounds(10, 4) == [(0, 4), (4, 8)]
    assert batch_bounds(10, 4, keep_partial=True) == [(0, 4), (4, 8), (8, 10)]
    assert batch_bounds(12, 4, first_event=4) == [(4, 8), (8, 12)]


def test_batch_bounds_rejects_empty_batches() -> None:
    with pytest.raises(ValueError, match="batch_size"):
        batch_bounds(10, 0)


def test_ht_uses_only_jets_above_20_gev_within_eta_2_5() -> None:
    # Three events, two jet slots each; boundaries are exclusive.
    pt = np.array([[20.0, 20.5, 100.0], [50.0, 30.0, 0.0]], dtype=np.float32)
    eta = np.array([[0.0, 0.0, 2.5], [-2.49, 3.0, 0.0]], dtype=np.float32)
    assert scalar_ht_gev(pt, eta).tolist() == [50.0, 20.5, 0.0]


def test_ht_rejects_mismatched_shapes() -> None:
    with pytest.raises(ValueError, match="shape"):
        scalar_ht_gev(np.zeros((8, 3)), np.zeros((8, 4)))

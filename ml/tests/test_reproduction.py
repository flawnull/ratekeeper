import numpy as np
import pytest

from ratekeeper.control.pd import AD_PD, HT_PD, PDConfig
from ratekeeper.control.replay import BatchRecord, Stream
from ratekeeper.reproduction import (
    BATCH_SIZE_EVENTS,
    CALIBRATION_EVENTS,
    SKIPPED_BATCHES,
    MenuComparison,
    compare_menus,
    menu_summary,
    rate_summary,
    time_fraction,
    tracking_lag,
)
from ratekeeper.trigger.rates import threshold_for_acceptance


def record(index: int, first: int, n: int, rate_khz: float) -> BatchRecord:
    return BatchRecord(index, first, n, 1.0, rate_khz, 20.0, None, None, {"s": 0.5}, {"s": n // 2})


def test_rate_summary_counts_band_and_rms() -> None:
    records = [record(i, i * 10, 10, r) for i, r in enumerate([100.0, 90.0, 120.0, 80.0])]
    s = rate_summary(records)
    assert s["fraction_of_batches_in_band"] == 0.5
    assert s["mean_khz"] == 97.5
    assert s["rms_deviation_from_target_khz"] == pytest.approx(np.sqrt((0 + 100 + 400 + 400) / 4))


def test_time_fraction_uses_batch_midpoints() -> None:
    records = [record(0, 100, 10, 1.0), record(1, 110, 10, 1.0)]
    assert time_fraction(records).tolist() == [0.25, 0.75]


def test_compare_menus_calibrates_and_starts_both_menus_together() -> None:
    n = CALIBRATION_EVENTS[1] + 3 * BATCH_SIZE_EVENTS
    rng = np.random.default_rng(0)
    # Background that slowly softens, like falling pileup.
    bkg = rng.exponential(50.0, n) * np.linspace(1.2, 0.8, n)
    stream = Stream(bkg, {"s": bkg * 2}, np.ones(n, dtype=np.int32))
    menus = compare_menus(stream, HT_PD)
    lo, hi = CALIBRATION_EVENTS
    assert menus.fixed_threshold == threshold_for_acceptance(bkg[lo:hi])
    assert menus.fixed[0].first_event == SKIPPED_BATCHES * BATCH_SIZE_EVENTS
    assert menus.pd[0].threshold == menus.fixed_threshold
    assert all(r.threshold == menus.fixed_threshold for r in menus.fixed)
    summary = menu_summary(menus, unit="gev")
    assert summary["batches_evaluated"] == len(menus.fixed)
    assert set(summary["signal"]) == {"s"}
    assert "fixed_threshold_gev" in summary


def test_ad_gain_is_in_score_units_and_unbounded_above() -> None:
    assert AD_PD.kd_per_percent == 0.0
    assert AD_PD.threshold_max == float("inf")


def test_tracking_lag_matches_drift_over_gain() -> None:
    cfg = PDConfig(20.0, 0.0, 0.25, 0.0, 1e9)
    # Thresholds falling 2 units per batch, rate 8 kHz below the 100 kHz target.
    pd = [BatchRecord(i, i, 1, 100.0 - 2 * i, 92.0, 20.0, None, None, {}, {}) for i in range(11)]
    lag = tracking_lag(MenuComparison(100.0, pd, pd, 0, cfg))
    assert lag["threshold_drift_per_batch"] == 2.0
    # e = 2 / 20 = 0.1 percentage points = 40 kHz at 400 kHz per point.
    assert lag["predicted_rate_shortfall_khz"] == 40.0
    assert lag["measured_rate_shortfall_khz"] == 8.0

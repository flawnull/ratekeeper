"""Shared set-up for reproducing the paper's real-data figures (arXiv:2601.08910, section 8).

Both trigger paths replay the same stream: Run 283408 in 20,000-event
batches, a fixed menu calibrated on one window of events, and a PD
controller that starts from the same threshold. Only the trigger variable
(HT or anomaly score) and the controller gains differ.
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final

import h5py
import numpy as np
import numpy.typing as npt

from ratekeeper.control.pd import PDConfig, PDState
from ratekeeper.control.replay import (
    BatchRecord,
    FixedPolicy,
    PDPolicy,
    Stream,
    cumulative_efficiency,
    relative_efficiency,
    replay,
)
from ratekeeper.trigger.rates import (
    TARGET_RATE_KHZ,
    TOLERANCE_BAND_KHZ,
    batch_bounds,
    threshold_for_acceptance,
)
from ratekeeper.trigger.stream import EventSample

EVALUATION_RUN_FILE: Final = "data_Run_2016_283408_longest.h5"
"""The evaluation run (paper section 8.1: the longest run, 16 h 28 min)."""

TRAINING_RUN_FILE: Final = "data_Run_2016_283876.h5"
"""The autoencoder's training run (paper section 3.1: the second-longest run)."""

TRIGGER_FOOD_DATA: Final = "Trigger_food_Data.h5"
"""The authors' prepared stream, used to check ours and for their precomputed scores."""

SIGNAL_FILES: Final = {"tt": "TT_1.h5", "haa4b": "HToAATo4B.h5"}

BATCH_SIZE_EVENTS: Final = 20_000
"""One controller update per 20,000 events, about 12 minutes of this run (section 8.1)."""

SKIPPED_BATCHES: Final = 10
"""The authors' loop ignores the first 10 batches (singletrigger.py); the paper does not say so."""

CALIBRATION_EVENTS: Final = (200_000, 240_000)
"""Fixed-menu threshold: 99.75th percentile of these events (authors' singletrigger.py).

The paper says only "the first few batches" (section 4).
"""

MATCH_SEED: Final = 20260128
"""Seed for NPV matching of signal to data events, fixed before any result was seen."""


@dataclass(frozen=True, slots=True)
class MenuComparison:
    """A fixed menu and a PD-controlled menu replayed over the same stream."""

    fixed_threshold: float
    fixed: list[BatchRecord]
    pd: list[BatchRecord]
    pd_n_clamped: int


def compare_menus(
    stream: Stream, pd_config: PDConfig, batch_size: int = BATCH_SIZE_EVENTS
) -> MenuComparison:
    """Calibrate the fixed threshold, then replay both menus from it."""
    lo, hi = CALIBRATION_EVENTS
    fixed_threshold = threshold_for_acceptance(stream.background[lo:hi])
    batches = batch_bounds(
        stream.background.size, batch_size, first_event=SKIPPED_BATCHES * batch_size
    )
    pd_policy = PDPolicy(pd_config, PDState(threshold=fixed_threshold))
    return MenuComparison(
        fixed_threshold=fixed_threshold,
        fixed=replay(stream, batches, FixedPolicy(fixed_threshold)),
        pd=replay(stream, batches, pd_policy),
        pd_n_clamped=pd_policy.n_clamped,
    )


def rate_summary(records: list[BatchRecord]) -> dict[str, float]:
    """Rate statistics over the batches, against the target and tolerance band."""
    rates = np.array([r.background_rate_khz for r in records])
    lo, hi = TOLERANCE_BAND_KHZ
    return {
        "first_khz": float(rates[0]),
        "last_khz": float(rates[-1]),
        "min_khz": float(rates.min()),
        "max_khz": float(rates.max()),
        "mean_khz": float(rates.mean()),
        "rms_deviation_from_target_khz": float(np.sqrt(np.mean((rates - TARGET_RATE_KHZ) ** 2))),
        "fraction_of_batches_in_band": float(np.mean((rates >= lo) & (rates <= hi))),
    }


def signal_summary(comparison: MenuComparison, signal: str) -> dict[str, float]:
    """Efficiency at the start, at the end, and integrated, for both menus."""
    cum_fixed = cumulative_efficiency(comparison.fixed, signal)
    cum_pd = cumulative_efficiency(comparison.pd, signal)
    return {
        "efficiency_t0": comparison.fixed[0].signal_efficiency[signal],
        "relative_efficiency_last_fixed": float(relative_efficiency(comparison.fixed, signal)[-1]),
        "relative_efficiency_last_pd": float(relative_efficiency(comparison.pd, signal)[-1]),
        "cumulative_efficiency_final_fixed": float(cum_fixed[-1]),
        "cumulative_efficiency_final_pd": float(cum_pd[-1]),
        "cumulative_gain_final": float(cum_pd[-1] / cum_fixed[-1] - 1.0),
        "cumulative_gain_max": float(np.max(cum_pd / cum_fixed - 1.0)),
    }


def menu_summary(comparison: MenuComparison, unit: str) -> dict[str, Any]:
    """Numbers for docs/RESULTS.md; ``unit`` suffixes the threshold keys."""
    first, last = comparison.fixed[0], comparison.fixed[-1]
    signals = sorted(first.signal_efficiency)
    return {
        "batch_size_events": first.n_events,
        "batches_evaluated": len(comparison.fixed),
        "lumisections_evaluated": [first.lumisection_first, last.lumisection_last],
        f"fixed_threshold_{unit}": comparison.fixed_threshold,
        f"pd_threshold_range_{unit}": [
            min(r.threshold for r in comparison.pd),
            max(r.threshold for r in comparison.pd),
        ],
        "pd_safeguard_activations": comparison.pd_n_clamped,
        "rate_fixed": rate_summary(comparison.fixed),
        "rate_pd": rate_summary(comparison.pd),
        "signal": {name: signal_summary(comparison, name) for name in signals},
    }


def time_fraction(records: list[BatchRecord]) -> npt.NDArray[np.float64]:
    """Batch midpoints as a fraction of the replayed stream."""
    start = records[0].first_event
    total = records[-1].first_event + records[-1].n_events - start
    return np.array([(r.first_event + r.n_events / 2 - start) / total for r in records])


def matches_trigger_food(bkg: EventSample, data_dir: Path) -> bool:
    """Check that our background stream is exactly the one the authors used."""
    with h5py.File(data_dir / TRIGGER_FOOD_DATA, "r") as f:
        ht = f["bkg_ht"][()]
        npv = f["bkg_Npv"][()]
    return bool(np.array_equal(ht, bkg.ht_gev) and np.array_equal(npv, bkg.npv.astype(np.float32)))

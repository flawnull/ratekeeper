"""Pass fractions, rates and batches, as defined in arXiv:2601.08910.

The paper quotes rates as if every bunch crossing were a collision at a
nominal 40 MHz (section 4: "we target an acceptance rate of maximally 100 kHz
from the background events, assuming 40 MHz collisions"). A background pass
fraction f therefore reads as a rate of f * 40 MHz, and the 100 kHz target is
an acceptance of 0.25%, i.e. the 99.75th percentile (section 2).
"""

from typing import Final

import numpy as np
import numpy.typing as npt

NOMINAL_COLLISION_RATE_KHZ: Final = 40_000.0
"""Nominal 40 MHz collision rate the paper converts pass fractions with (section 4).

Not ratekeeper.lhc.BUNCH_CLOCK_HZ (40.0789 MHz): the paper rounds to 40 MHz,
and reproducing its figures needs its convention.
"""

TARGET_RATE_KHZ: Final = 100.0
"""Background rate the menu must hold (paper sections 4, 5 and 8.1)."""

TARGET_ACCEPTANCE: Final = TARGET_RATE_KHZ / NOMINAL_COLLISION_RATE_KHZ
"""0.0025: the 99.75th percentile (paper section 2)."""

TOLERANCE_BAND_KHZ: Final = (90.0, 110.0)
"""Dashed 'tolerance band' drawn in the paper's rate figures (Figs. 10, 13, 25)."""


def pass_fraction(values: npt.NDArray[np.floating], threshold: float) -> float:
    """Fraction of events with ``value >= threshold``.

    The inequality is inclusive, as in the authors' code (triggers.py,
    Sing_Trigger). HT takes values in 0.5 GeV steps, so the choice matters.
    """
    if values.size == 0:
        return float("nan")
    return float(np.count_nonzero(values >= threshold)) / values.size


def rate_khz(fraction: float) -> float:
    """Convert a background pass fraction into the paper's rate in kHz."""
    return fraction * NOMINAL_COLLISION_RATE_KHZ


def threshold_for_acceptance(
    values: npt.NDArray[np.floating], acceptance: float = TARGET_ACCEPTANCE
) -> float:
    """Threshold that passes ``acceptance`` of ``values``.

    The (1 - acceptance) quantile with linear interpolation (numpy's default),
    which is how the authors set the fixed menu (singletrigger.py).
    """
    if not 0.0 < acceptance < 1.0:
        msg = f"acceptance must be in (0, 1), got {acceptance}"
        raise ValueError(msg)
    return float(np.percentile(values, 100.0 * (1.0 - acceptance)))


def batch_bounds(
    n_events: int, batch_size: int, first_event: int = 0, keep_partial: bool = False
) -> list[tuple[int, int]]:
    """Half-open ``[start, stop)`` ranges of consecutive batches.

    A shorter final batch is dropped unless ``keep_partial``: its rate has a
    larger statistical spread than every other point. The authors' loop keeps
    it; docs/RESULTS.md records the difference.
    """
    if batch_size <= 0:
        msg = f"batch_size must be positive, got {batch_size}"
        raise ValueError(msg)
    bounds = [
        (start, min(start + batch_size, n_events))
        for start in range(first_event, n_events, batch_size)
    ]
    if bounds and not keep_partial and bounds[-1][1] - bounds[-1][0] < batch_size:
        bounds.pop()
    return bounds

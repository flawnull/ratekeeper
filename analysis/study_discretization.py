"""W4 study 3: how coarse the trigger's threshold can be.

The trigger compares a 24-bit integer score with a 24-bit threshold. A
threshold that moves in steps moves the rate in steps. This study measures,
on Run 283408 scored by the hardware scorer:

1. the rate as a function of the threshold near 100 kHz when the comparator
   keeps only the score's upper 24 - b bits (b dropped bits: the threshold
   moves in steps of 2^b score units);
2. the size of a one-step rate jump at the operating point, against the
   statistical noise the controller sees per update;
3. what the supervisor's controller (control.Update: integer threshold,
   step round(Kp x error)) does on that staircase with no counting noise at
   all: where it settles and whether it chatters between two steps;
4. one mitigation, time dithering: the supervisor keeps a fractional
   threshold and the trigger applies the two neighbouring steps for the
   matching share of lumisections in the window.

The plant in 3 and 4 is the whole run's rate curve, held fixed, so the only
error left is the discretization's.

Run through the Makefile: ``make study-discretization``. Writes
docs/figures/study_discretization.json and study_discretization.png.
"""

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any, Final

import matplotlib.pyplot as plt
import mplhep
import numpy as np
import numpy.typing as npt
import study_common as sc

from ratekeeper.plotting import label, save

DROPPED_BITS: Final = tuple(range(12))
"""At 12 dropped bits one step (164 MSE) is larger than the operating threshold."""
SHOWN_BITS: Final = (0, 6, 8, 10)
TRACE_UPDATES: Final = 40
UPDATES: Final = 300
SETTLED: Final = 100
"""The last SETTLED updates count as the settled behaviour."""
BATCH_EVENTS: Final = 20_000
"""The paper's batch; also the supervisor's 31-LS window on this run."""


class RateCurve:
    """Rate of `score >= threshold` over a fixed set of scores."""

    def __init__(self, scores: npt.NDArray[np.integer]) -> None:
        """Sort once; every query is a binary search."""
        self.sorted = np.sort(np.asarray(scores, dtype=np.int64))

    def percent(self, threshold: int) -> float:
        """Return the accepted percentage at an integer threshold in score units."""
        n = len(self.sorted)
        return 100.0 * (n - int(np.searchsorted(self.sorted, threshold, side="left"))) / n

    def rate_hz(self, threshold: int) -> float:
        """Return the accepted rate in Hz."""
        return self.percent(threshold) / 100 * sc.BUNCH_CLOCK_HZ


def operating_step(curve: RateCurve, grid: int) -> dict[str, float]:
    """Find the two grid thresholds whose rates bracket 100 kHz, and the jump between them."""
    target = sc.TARGET_PERCENT / 100 * sc.BUNCH_CLOCK_HZ
    # Largest k with rate(k * grid) >= target, by bisection on the monotone curve.
    lo_k, hi_k = 0, (1 << 24) // grid
    while hi_k - lo_k > 1:
        mid = (lo_k + hi_k) // 2
        if curve.rate_hz(mid * grid) >= target:
            lo_k = mid
        else:
            hi_k = mid
    k = lo_k
    below, above = curve.rate_hz((k + 1) * grid), curve.rate_hz(k * grid)
    return {
        "threshold_units": k * grid,
        "rate_at_threshold_hz": above,
        "rate_one_step_up_hz": below,
        "jump_hz": above - below,
    }


START_OFFSETS: Final = tuple(range(-1500, 1501, 250))
"""Starting thresholds around the operating point, in score units (about +-60 MSE)."""
PHASES: Final = 8
"""Positions of the comparator's steps relative to the target, per grid step."""
SWING_HZ: Final = 5e3
"""A settled peak-to-peak above this counts as an oscillation."""
GAIN_FACTORS: Final = (1.0, 3.0)
"""The supervisor's Kp, and three times it, to show where chatter begins."""
SLOPE_SPAN_UNITS: Final = 100


def loop_gain(curve: RateCurve, threshold: int, kp_units_per_percent: float) -> float:
    """Return Kp x |dA/dT| at a threshold: the controller's gain around the loop per update.

    For an integrating controller on a smooth plant, below 1 the threshold
    approaches its target from one side; between 1 and 2 it overshoots and
    rings down; above 2 it diverges.
    """
    slope = (
        curve.percent(threshold - SLOPE_SPAN_UNITS) - curve.percent(threshold + SLOPE_SPAN_UNITS)
    ) / (2 * SLOPE_SPAN_UNITS)
    return kp_units_per_percent * slope


def simulate(
    curve: RateCurve,
    grid: int,
    *,
    dither: bool,
    gain: float = 1.0,
    at: tuple[int, int],
) -> dict[str, Any]:
    """Run the controller on the fixed curve from one start; return the settled window rates.

    `at` is (start in score units, phase). The comparator's steps sit at
    k x grid + phase score units: the phase stands for where the steps fall
    relative to the target, which a different calibration or pileup would
    move.
    """
    start_units, phase = at
    start = (start_units - phase) / grid
    rates: list[float] = []

    def percent(k: int) -> float:
        return curve.percent(k * grid + phase)

    if dither:
        # The supervisor keeps a fractional threshold u (in grid units) and the
        # window's rate is the mix of floor(u) and floor(u) + 1.
        u = start
        for _ in range(UPDATES):
            lo = math.floor(u)
            frac = u - lo
            pct = (1 - frac) * percent(lo) + frac * percent(lo + 1)
            rates.append(pct / 100 * sc.BUNCH_CLOCK_HZ)
            error = pct - sc.TARGET_PERCENT
            limit = max(1, sc.MAX_STEP_UNITS // grid)
            change = gain * sc.KP_UNITS_PER_PERCENT / grid * error
            u = max(1.0, u + max(-limit, min(limit, change)))
    else:
        t = round(start)
        for _ in range(UPDATES):
            pct = percent(t)
            rates.append(pct / 100 * sc.BUNCH_CLOCK_HZ)
            t = sc.pd_step(t, pct, grid, gain * sc.KP_UNITS_PER_PERCENT)
    settled = np.array(rates[-SETTLED:])
    return {
        "mean_rate_hz": float(settled.mean()),
        "mean_error_hz": float(settled.mean() - sc.TARGET_PERCENT / 100 * sc.BUNCH_CLOCK_HZ),
        "peak_to_peak_hz": float(settled.max() - settled.min()),
        "distinct_rates": len(np.unique(np.round(settled, 3))),
        "trace_hz": rates,
    }


def sweep(
    curve: RateCurve, grid: int, op_threshold: int, *, dither: bool, gain: float = 1.0
) -> dict[str, Any]:
    """Simulate from the closed loop's start, then over starts and grid phases.

    Where an integer controller stalls depends on where the comparator's
    steps fall relative to the target and, less, on where it starts, so one
    trajectory says little; the extremes over starts and phases bound it.
    """
    one = simulate(curve, grid, dither=dither, gain=gain, at=(sc.INITIAL_THRESHOLD, 0))
    phases = sorted({grid * i // PHASES for i in range(PHASES)})
    runs = [
        simulate(
            curve,
            grid,
            dither=dither,
            gain=gain,
            at=(op_threshold + offset, phase),
        )
        for offset in START_OFFSETS
        for phase in phases
    ]
    errors = [r["mean_error_hz"] for r in runs]
    swings = [r["peak_to_peak_hz"] for r in runs]
    return {
        **one,
        "starts_times_phases": len(runs),
        "min_mean_error_hz": min(errors),
        "max_mean_error_hz": max(errors),
        "max_abs_mean_error_hz": max(abs(e) for e in errors),
        "min_peak_to_peak_hz": min(swings),
        "max_peak_to_peak_hz": max(swings),
        "share_swinging_over_5_khz": sum(w > SWING_HZ for w in swings) / len(swings),
    }


def main(argv: list[str] | None = None) -> int:
    """Command-line entry point."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args(argv)

    run = sc.load_run(args.data_dir, sc.load_spec())
    curve = RateCurve(run.score)
    target_hz = sc.TARGET_PERCENT / 100 * sc.BUNCH_CLOCK_HZ
    # Counting noise on one update at 100 kHz: the open-data batch, and the
    # same window with every bunch crossing counted (31 lumisections).
    accepts_batch = BATCH_EVENTS * sc.TARGET_PERCENT / 100
    accepts_full = 31 * sc.BX_PER_LS * sc.TARGET_PERCENT / 100
    noise = {
        "open_data_batch_hz": target_hz / math.sqrt(accepts_batch),
        "full_rate_31_ls_hz": target_hz / math.sqrt(accepts_full),
    }

    op_threshold = int(operating_step(curve, 1)["threshold_units"])
    rows: list[dict[str, Any]] = []
    for b in DROPPED_BITS:
        grid = 1 << b
        row: dict[str, Any] = {
            "dropped_bits": b,
            "comparator_bits": 24 - b,
            "step_score_units": grid,
            "step_mse": grid / 25,
            **operating_step(curve, grid),
            "deadband_hz": grid / (2 * sc.KP_UNITS_PER_PERCENT) / 100 * sc.BUNCH_CLOCK_HZ,
            "integer_controller": sweep(curve, grid, op_threshold, dither=False),
            "integer_controller_3x_gain": sweep(curve, grid, op_threshold, dither=False, gain=3.0),
            "dithered_controller": sweep(curve, grid, op_threshold, dither=True),
        }
        rows.append(row)
        ic, tc, dc = (
            row["integer_controller"],
            row["integer_controller_3x_gain"],
            row["dithered_controller"],
        )
        print(
            f"b={b:2d} jump {row['jump_hz'] / 1e3:7.2f}  deadband {row['deadband_hz'] / 1e3:6.2f}"
            f"  integer |err| <= {ic['max_abs_mean_error_hz'] / 1e3:6.2f}"
            f"  3x swing up to {tc['max_peak_to_peak_hz'] / 1e3:6.1f}"
            f" ({100 * tc['share_swinging_over_5_khz']:3.0f}%)"
            f"  dither |err| <= {dc['max_abs_mean_error_hz'] / 1e3:6.3f} kHz",
            flush=True,
        )

    summary = {
        "run": "Run 283408, every selected event, scored by the committed scorer spec",
        "events": len(run.score),
        "controller": {
            "kp_score_units_per_percent": sc.KP_UNITS_PER_PERCENT,
            "max_step_score_units": sc.MAX_STEP_UNITS,
            "initial_threshold": sc.INITIAL_THRESHOLD,
            "updates": UPDATES,
            "settled_updates": SETTLED,
        },
        "counting_noise_per_update": noise,
        "loop_gain_at_operating_point": {
            f"{g:g}x_kp": loop_gain(curve, op_threshold, g * sc.KP_UNITS_PER_PERCENT)
            for g in GAIN_FACTORS
        },
        "rows": [
            {
                k: (
                    {kk: vv for kk, vv in v.items() if kk != "trace_hz"}
                    if isinstance(v, dict)
                    else v
                )
                for k, v in r.items()
            }
            for r in rows
        ],
    }
    args.out_dir.mkdir(parents=True, exist_ok=True)
    (args.out_dir / "study_discretization.json").write_text(json.dumps(summary, indent=2) + "\n")

    mplhep.style.use("CMS")
    fig, (top, bottom) = plt.subplots(2, 1, figsize=(12, 15))
    op = rows[0]["threshold_units"]
    for b in SHOWN_BITS:
        grid = 1 << b
        t = np.arange(op - 2048, op + 2048 + 1, grid)
        top.step(
            t / 25,
            [curve.rate_hz(int(x)) / 1e3 for x in t],
            where="post",
            label=f"{24 - b}-bit comparator (step {grid / 25:g} MSE)",
        )
    top.axhline(target_hz / 1e3, color="black", ls="--", lw=1)
    top.set_xlabel("Threshold [MSE units]")
    top.set_ylabel("Rate [kHz]")
    top.set_xlim((op - 2048) / 25, (op + 2048) / 25)
    top.set_ylim(0, 300)
    top.legend(fontsize=14)
    label(top, "stepped threshold")

    shown_bits = 8
    shown = next(r for r in rows if r["dropped_bits"] == shown_bits)
    n = np.arange(TRACE_UPDATES)
    for key, text in (
        ("integer_controller", "integer threshold, Kp"),
        ("integer_controller_3x_gain", "integer threshold, 3 x Kp"),
        ("dithered_controller", "dithered threshold, Kp"),
    ):
        trace = np.array(shown[key]["trace_hz"][:TRACE_UPDATES]) / 1e3
        bottom.plot(n, trace, marker=".", label=text)
    bottom.axhspan(sc.BAND_HZ[0] / 1e3, sc.BAND_HZ[1] / 1e3, color="grey", alpha=0.2)
    bottom.set_xlabel("Controller update")
    bottom.set_ylabel("Window rate, no counting noise [kHz]")
    bottom.legend(fontsize=14, loc="upper right")
    label(bottom, f"{24 - shown_bits}-bit comparator")
    print(f"wrote {save(fig, args.out_dir / 'study_discretization.png')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

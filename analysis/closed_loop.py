"""The closed loop on Run 283408: fixed menu against the supervisor's controller.

Reads the reports `make closed-loop` writes (build/e2e/full/*.json): every
recorded lumisection of Run 283408 replayed through the Verilated trigger,
with a noisy tower adding a 500 GeV jet to 2% of the events of
lumisections 1200 to 1300, once with the supervisor's controller and once
with its gains at zero (the fixed menu). The rates come from the
trigger's own per-lumisection counters as the conditions database recorded
them; nothing here recomputes a decision.

Writes docs/figures/closed_loop_run283408.png and closed_loop.json.
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Final

import matplotlib.pyplot as plt
import mplhep
import numpy as np
import numpy.typing as npt

from ratekeeper.plotting import label, save

WINDOW_LS: Final = 31
"""Lumisections per point: the supervisor's control window, about 20,000 events."""

BUNCH_CLOCK_HZ: Final = 40_078_900.0
"""Rates are accept fraction x the bunch clock, the paper's convention (docs/RESULTS.md)."""

BUDGET_HZ: Final = 100e3
BAND_HZ: Final = (90e3, 110e3)
SCORE_UNITS_PER_MSE: Final = 25
RESET_THRESHOLD: Final = 2**24 - 1
"""The trigger's threshold before it is configured (rtl/src/trigger_top.sv)."""
SPIKE_LS: Final = (1200, 1300)
"""Must match --spike in e2e/full/*.yaml."""


def windows(lumis: list[dict[str, Any]]) -> dict[str, npt.NDArray[np.float64]]:
    """Consecutive windows of recorded lumisections: centre LS, rate, threshold."""
    ls = np.array([x["LS"] for x in lumis], dtype=np.float64)
    ev = np.array([x["Events"] for x in lumis], dtype=np.float64)
    acc = np.array([x["Accepts"] for x in lumis], dtype=np.float64)
    thr = np.array([x["AppliedThreshold"] for x in lumis], dtype=np.float64)
    n = len(lumis) // WINDOW_LS * WINDOW_LS
    shape = (-1, WINDOW_LS)
    # Lumisections before the trigger was configured carry its reset
    # threshold; they count for the rate but not for the threshold's average.
    configured = np.where(thr[:n] == RESET_THRESHOLD, np.nan, thr[:n]).reshape(shape)
    return {
        "ls": ls[:n].reshape(shape).mean(axis=1),
        "first_ls": ls[:n].reshape(shape)[:, 0],
        "last_ls": ls[:n].reshape(shape)[:, -1],
        "rate_hz": acc[:n].reshape(shape).sum(axis=1)
        / ev[:n].reshape(shape).sum(axis=1)
        * BUNCH_CLOCK_HZ,
        "threshold_mse": np.nanmean(configured, axis=1) / SCORE_UNITS_PER_MSE,
    }


def summary(report: dict[str, Any]) -> dict[str, Any]:
    """Numbers for docs/RESULTS.md and the README."""
    w = windows(report["lumis"])
    rate = w["rate_hz"]
    ev = sum(x["Events"] for x in report["lumis"])
    acc = sum(x["Accepts"] for x in report["lumis"])
    # Every window that holds a burst lumisection, so its edges count too.
    in_spike = (w["last_ls"] >= SPIKE_LS[0]) & (w["first_ls"] <= SPIKE_LS[1])
    outside = ~in_spike
    before = w["last_ls"] < SPIKE_LS[0]
    after = w["first_ls"] > SPIKE_LS[1]
    back = np.nonzero(after & (rate >= BAND_HZ[0]))[0]
    thr = w["threshold_mse"]
    return {
        "run": report["run"],
        "lumisections_recorded": len(report["lumis"]),
        "events": ev,
        "accepts": acc,
        "mean_rate_hz": acc / ev * BUNCH_CLOCK_HZ,
        "mean_window_rate_hz_outside_burst": float(rate[outside].mean()),
        "windows": int(rate.size),
        "windows_in_90_110_khz_outside_burst": float(
            np.mean((rate[outside] >= BAND_HZ[0]) & (rate[outside] <= BAND_HZ[1]))
        ),
        "rms_deviation_from_budget_hz_outside_burst": float(
            np.sqrt(np.mean((rate[outside] - BUDGET_HZ) ** 2))
        ),
        "first_window_rate_hz": float(rate[0]),
        "last_window_rate_hz": float(rate[-1]),
        "max_window_rate_in_burst_hz": float(rate[in_spike].max()) if in_spike.any() else None,
        # The threshold before and during the burst, and the rate after it.
        "threshold_before_burst_mse": float(thr[before][-1]) if before.any() else None,
        "max_threshold_in_burst_mse": float(np.nanmax(thr[in_spike])) if in_spike.any() else None,
        "lumisections_from_burst_end_to_first_window_above_90_khz": (
            float(w["first_ls"][back[0]] - SPIKE_LS[1]) if back.size else None
        ),
        "min_window_rate_after_burst_hz": float(rate[after][:3].min()) if after.any() else None,
        # Go writes empty lists as null.
        "iovs": len(report["iovs"] or []),
        "alarms": [a["Kind"] for a in report["alarms"] or []],
        "failures": report["failures"] or [],
        "emulator_ipbus": report["emulator_ipbus"],
    }


def figure(runs: dict[str, dict[str, Any]], out_dir: Path) -> Path:
    """Rate and threshold per control window, fixed menu and controller."""
    mplhep.style.use("CMS")
    fig, (ax, bx) = plt.subplots(
        2, 1, figsize=(11, 9), sharex=True, gridspec_kw={"height_ratios": [2, 1]}
    )
    styles = {
        "fixed": {"color": "grey", "ls": "--", "marker": "o", "label": "Fixed menu"},
        "controller": {
            "color": "black",
            "ls": "-",
            "marker": "s",
            "label": "Supervisor (PD controller)",
        },
    }
    for name in ("fixed", "controller"):
        w = windows(runs[name]["lumis"])
        ax.plot(w["ls"], w["rate_hz"] / 1e3, ms=4, **styles[name])
        bx.plot(w["ls"], w["threshold_mse"], ms=4, **styles[name])
    for a in (ax, bx):
        a.axvspan(*SPIKE_LS, color="#d62728", alpha=0.12, lw=0)
    ax.axhspan(BAND_HZ[0] / 1e3, BAND_HZ[1] / 1e3, color="green", alpha=0.15, label="90 to 110 kHz")
    ax.text(
        SPIKE_LS[0] - 20,
        ax.get_ylim()[1] * 0.6,
        "noisy\ntower",
        color="#d62728",
        fontsize=14,
        ha="right",
    )
    ax.set_ylabel("L1 accept rate [kHz]")
    ax.legend(fontsize=14, loc="upper right")
    label(ax, "closed loop")
    bx.set_ylabel("Threshold [MSE]")
    bx.set_xlabel("Lumisection")
    fig.align_ylabels()
    return save(fig, out_dir / "closed_loop_run283408.png")


def main(argv: list[str] | None = None) -> int:
    """Command-line entry point."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--reports", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args(argv)
    runs = {}
    for name in ("controller", "fixed"):
        path = args.reports / f"{name}.json"
        if not path.is_file():
            print(f"{path} is missing; run make closed-loop", file=sys.stderr)
            return 1
        runs[name] = json.loads(path.read_text())
    result = {
        "window_ls": WINDOW_LS,
        "spike_ls": list(SPIKE_LS),
        "fixed": summary(runs["fixed"]),
        "controller": summary(runs["controller"]),
    }
    (args.out_dir / "closed_loop.json").write_text(json.dumps(result, indent=2) + "\n")
    print(f"wrote {figure(runs, args.out_dir)}")
    failed = [n for n in runs if runs[n]["failures"]]  # null when none
    if failed:
        print(f"scenario checks failed: {failed}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

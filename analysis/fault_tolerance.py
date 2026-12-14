"""Study 6: rate budget compliance across the end-to-end fault scenarios.

Reads the reports `make e2e` writes (build/e2e/*.json). Each scenario replays
the same synthetic stream (build/replay/ci.rkrp: the committed fixture
resampled into 400 lumisections with a falling pileup ramp) through the
Verilated trigger, with one fault injected. The rates come from the
trigger's own per-lumisection counters as the conditions database recorded
them.

Per scenario, in windows of 31 recorded lumisections (the supervisor's
control window): the share of windows within the 110 kHz budget, the
highest window, lumisections the database has no record of, the time in the
safe state, IOVs and alarms. Scenario 2 runs with the controller's gains at
zero; it is the baseline the others are compared with.

Writes docs/figures/fault_tolerance.json and fault_tolerance.png.
"""

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Final

import matplotlib.pyplot as plt
import mplhep
import numpy as np
from closed_loop import BAND_HZ, BUDGET_HZ, windows

from ratekeeper.plotting import label, save

REPLAY_LS: Final = 400
"""Lumisections in build/replay/ci.rkrp (analysis/make_replay.py)."""


def scenario_summary(report: dict[str, Any]) -> dict[str, Any]:
    """Budget compliance and bookkeeping for one scenario's report."""
    lumis = report["lumis"] or []
    iovs = report["iovs"] or []
    alarms = report["alarms"] or []
    w = windows(lumis)
    rate = w["rate_hz"]
    recorded = {x["LS"] for x in lumis}
    last = max(recorded) if recorded else 0
    reasons = Counter(i["Reason"] for i in iovs)
    return {
        "scenario": report["scenario"],
        "lumisections_recorded": len(recorded),
        "lumisections_missing": sorted(set(range(1, last + 1)) - recorded),
        "windows": len(rate),
        "windows_within_budget": int(np.sum(rate <= BAND_HZ[1])),
        "windows_in_band": int(np.sum((rate >= BAND_HZ[0]) & (rate <= BAND_HZ[1]))),
        "first_window_rate_hz": float(rate[0]) if len(rate) else None,
        # The first window is the start-up transient, the same in every
        # scenario; the fault shows in the others.
        "max_window_rate_after_first_hz": float(np.max(rate[1:])) if len(rate) > 1 else None,
        "mean_rate_hz": float(np.mean(rate)) if len(rate) else None,
        "iovs": len(iovs),
        "iov_reasons": dict(sorted(reasons.items())),
        "alarms": dict(sorted(Counter(a["Kind"] for a in alarms).items())),
        "overrides_rejected": sum(1 for o in report["overrides"] or [] if not o["Accepted"]),
        "state_near_end": (report["status_near_end"] or {}).get("state"),
        "checks_failed": report["failures"] or [],
    }


def main(argv: list[str] | None = None) -> int:
    """Command-line entry point."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--reports", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args(argv)

    paths = sorted(args.reports.glob("[0-9]*_*.json"))
    if not paths:
        print(f"no reports in {args.reports}: run `make e2e` first", file=sys.stderr)
        return 1
    rows = [scenario_summary(json.loads(p.read_text())) for p in paths]
    summary = {
        "source": "make e2e reports, build/e2e/*.json",
        "replay": "build/replay/ci.rkrp",
        "replay_lumisections": REPLAY_LS,
        "budget_hz": BAND_HZ[1],
        "target_hz": BUDGET_HZ,
        "window_ls": 31,
        "scenarios": rows,
    }
    args.out_dir.mkdir(parents=True, exist_ok=True)
    (args.out_dir / "fault_tolerance.json").write_text(json.dumps(summary, indent=2) + "\n")

    mplhep.style.use("CMS")
    fig, ax = plt.subplots(figsize=(12, 7))
    names = [r["scenario"].split("_", 1)[0] for r in rows]
    within = [100 * r["windows_within_budget"] / max(r["windows"], 1) for r in rows]
    peak = [(r["max_window_rate_after_first_hz"] or 0) / 1e3 for r in rows]
    x = np.arange(len(rows))
    ax.bar(x - 0.2, within, width=0.4, color="#1f77b4", label="windows within 110 kHz [%]")
    ax.bar(x + 0.2, peak, width=0.4, color="#ff7f0e", label="highest window after the first [kHz]")
    ax.axhline(BAND_HZ[1] / 1e3, color="black", ls="--", lw=1, label="110 kHz budget")
    ax.set_xticks(x, [f"scenario {n}" for n in names], fontsize=14)
    ax.set_ylim(0, max(260.0, max(peak) * 1.1))
    ax.legend(fontsize=14, loc="upper right")
    label(ax, "fault scenarios", run="fixture replay")
    print(f"wrote {save(fig, args.out_dir / 'fault_tolerance.png')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

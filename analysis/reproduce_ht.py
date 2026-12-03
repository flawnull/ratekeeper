"""Reproduce the HT path on real data: fixed menu vs PD controller.

arXiv:2601.08910, section 8.1, Figs. 25a, 26a and 27a: background rate,
relative instantaneous signal efficiency and relative cumulative signal
efficiency over Run 283408, with signal from NPV-matched simulation.

Run through the Makefile: ``make reproduce-ht`` (needs ``make data``).
Writes three figures and a JSON file of numbers to docs/figures/.
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt

from ratekeeper.control.pd import HT_PD
from ratekeeper.control.replay import Stream
from ratekeeper.plotting import menu_figures
from ratekeeper.reproduction import (
    EVALUATION_RUN_FILE,
    MATCH_SEED,
    SIGNAL_FILES,
    TRIGGER_FOOD_DATA,
    compare_menus,
    matches_trigger_food,
    menu_summary,
)
from ratekeeper.trigger.stream import EventSample, load_sample, match_by_npv


def build_stream(data_dir: Path) -> tuple[EventSample, Stream]:
    """Run 283408 with HT, and NPV-matched signal HT for every event."""
    bkg = load_sample(data_dir / EVALUATION_RUN_FILE)
    rng = np.random.default_rng(MATCH_SEED)
    signals: dict[str, npt.NDArray[np.float32]] = {}
    for name, file in SIGNAL_FILES.items():
        sig = load_sample(data_dir / file)
        signals[name] = sig.ht_gev[match_by_npv(bkg.npv, sig.npv, rng)]
    return bkg, Stream(bkg.ht_gev, signals, bkg.npv, bkg.lumisection)


def main(argv: list[str] | None = None) -> int:
    """Command-line entry point."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args(argv)
    bkg, stream = build_stream(args.data_dir)
    stream_matches = (
        matches_trigger_food(bkg, args.data_dir)
        if (args.data_dir / TRIGGER_FOOD_DATA).is_file()
        else None
    )
    if stream_matches is False:
        print("background stream differs from Trigger_food_Data.h5", file=sys.stderr)
        return 1
    comparison = compare_menus(stream, HT_PD)
    summary: dict[str, Any] = {
        "run_file": EVALUATION_RUN_FILE,
        "events_in_stream": len(bkg),
        "stream_matches_trigger_food_data": stream_matches,
        **menu_summary(comparison, unit="gev"),
    }
    args.out_dir.mkdir(parents=True, exist_ok=True)
    (args.out_dir / "ht_reproduction.json").write_text(json.dumps(summary, indent=2) + "\n")
    for p in menu_figures(comparison, "HT trigger", "ht", args.out_dir):
        print(f"wrote {p}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

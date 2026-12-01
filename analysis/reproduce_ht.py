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
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final

import h5py
import matplotlib as mpl

mpl.use("Agg")
import matplotlib.pyplot as plt
import mplhep
import numpy as np
import numpy.typing as npt

from ratekeeper.control.pd import HT_PD, PDState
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
from ratekeeper.trigger.stream import load_sample, match_by_npv

RUN_FILE: Final = "data_Run_2016_283408_longest.h5"
"""The evaluation run (paper section 8.1: the longest run, 16 h 28 min)."""

SIGNAL_FILES: Final = {"tt": "TT_1.h5", "haa4b": "HToAATo4B.h5"}
SIGNAL_LABELS: Final = {"tt": r"$t\bar{t}$", "haa4b": r"$h \rightarrow aa \rightarrow 4b$"}
SIGNAL_COLOURS: Final = {"tt": "#1f77b4", "haa4b": "#d62728"}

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

TRIGGER_FOOD_DATA: Final = "Trigger_food_Data.h5"


@dataclass(frozen=True, slots=True)
class Study:
    """Inputs and outputs of one reproduction."""

    background_ht_gev: npt.NDArray[np.float32]
    npv: npt.NDArray[np.int32]
    lumisection: npt.NDArray[np.int32] | None
    signals_ht_gev: dict[str, npt.NDArray[np.float32]]
    fixed_threshold_gev: float
    fixed: list[BatchRecord]
    pd: list[BatchRecord]
    pd_n_clamped: int


def run_study(data_dir: Path, batch_size: int = BATCH_SIZE_EVENTS) -> Study:
    """Build the stream, match signal, and replay both menus."""
    bkg = load_sample(data_dir / RUN_FILE)
    rng = np.random.default_rng(MATCH_SEED)
    signals: dict[str, npt.NDArray[np.float32]] = {}
    for name, file in SIGNAL_FILES.items():
        sig = load_sample(data_dir / file)
        signals[name] = sig.ht_gev[match_by_npv(bkg.npv, sig.npv, rng)]

    lo, hi = CALIBRATION_EVENTS
    fixed_threshold = threshold_for_acceptance(bkg.ht_gev[lo:hi])
    batches = batch_bounds(len(bkg), batch_size, first_event=SKIPPED_BATCHES * batch_size)

    stream = Stream(bkg.ht_gev, signals, bkg.npv, bkg.lumisection)

    def go(policy: FixedPolicy | PDPolicy) -> list[BatchRecord]:
        return replay(stream, batches, policy)

    pd_policy = PDPolicy(HT_PD, PDState(threshold=fixed_threshold))
    return Study(
        background_ht_gev=bkg.ht_gev,
        npv=bkg.npv,
        lumisection=bkg.lumisection,
        signals_ht_gev=signals,
        fixed_threshold_gev=fixed_threshold,
        fixed=go(FixedPolicy(fixed_threshold)),
        pd=go(pd_policy),
        pd_n_clamped=pd_policy.n_clamped,
    )


def matches_trigger_food(study: Study, data_dir: Path) -> bool:
    """Check that our background stream is exactly the one the authors used."""
    with h5py.File(data_dir / TRIGGER_FOOD_DATA, "r") as f:
        ht = f["bkg_ht"][()]
        npv = f["bkg_Npv"][()]
    return bool(
        np.array_equal(ht, study.background_ht_gev)
        and np.array_equal(npv, study.npv.astype(np.float32))
    )


def _rate_summary(records: list[BatchRecord]) -> dict[str, float]:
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


def summarise(study: Study, stream_matches: bool | None) -> dict[str, Any]:
    """Numbers for docs/RESULTS.md, all derived from the replay records."""
    out: dict[str, Any] = {
        "run_file": RUN_FILE,
        "events_in_stream": int(study.background_ht_gev.size),
        "stream_matches_trigger_food_data": stream_matches,
        "batch_size_events": study.fixed[0].n_events,
        "batches_evaluated": len(study.fixed),
        "lumisections_evaluated": [
            study.fixed[0].lumisection_first,
            study.fixed[-1].lumisection_last,
        ],
        "fixed_threshold_gev": study.fixed_threshold_gev,
        "pd_threshold_range_gev": [
            min(r.threshold for r in study.pd),
            max(r.threshold for r in study.pd),
        ],
        "pd_safeguard_activations": study.pd_n_clamped,
        "rate_fixed": _rate_summary(study.fixed),
        "rate_pd": _rate_summary(study.pd),
        "signal": {},
    }
    for name in SIGNAL_FILES:
        cum_fixed = cumulative_efficiency(study.fixed, name)
        cum_pd = cumulative_efficiency(study.pd, name)
        out["signal"][name] = {
            "efficiency_t0": study.fixed[0].signal_efficiency[name],
            "relative_efficiency_last_fixed": float(relative_efficiency(study.fixed, name)[-1]),
            "relative_efficiency_last_pd": float(relative_efficiency(study.pd, name)[-1]),
            "cumulative_efficiency_final_fixed": float(cum_fixed[-1]),
            "cumulative_efficiency_final_pd": float(cum_pd[-1]),
            "cumulative_gain_final": float(cum_pd[-1] / cum_fixed[-1] - 1.0),
            "cumulative_gain_max": float(np.max(cum_pd / cum_fixed - 1.0)),
        }
    return out


def _time_fraction(records: list[BatchRecord]) -> npt.NDArray[np.float64]:
    start = records[0].first_event
    total = records[-1].first_event + records[-1].n_events - start
    return np.array([(r.first_event + r.n_events / 2 - start) / total for r in records])


def _label(ax: Any, title: str) -> None:
    # Plain text, not the bold CMS label: this is not a CMS result.
    ax.text(0.0, 1.01, "CMS 2016 Open Data", transform=ax.transAxes, ha="left", va="bottom")
    ax.text(1.0, 1.01, f"Run 283408, {title}", transform=ax.transAxes, ha="right", va="bottom")


def plot(study: Study, out_dir: Path) -> list[Path]:
    """Draw the three figures."""
    mplhep.style.use("CMS")
    out_dir.mkdir(parents=True, exist_ok=True)
    t_fixed, t_pd = _time_fraction(study.fixed), _time_fraction(study.pd)
    paths = []

    fig, ax = plt.subplots(figsize=(10, 7))
    ax.plot(
        t_fixed,
        [r.background_rate_khz for r in study.fixed],
        "o--",
        ms=4,
        color="grey",
        label="Fixed menu",
    )
    ax.plot(
        t_pd,
        [r.background_rate_khz for r in study.pd],
        "s-",
        ms=4,
        color="black",
        label="PD controller",
    )
    ax.axhspan(*TOLERANCE_BAND_KHZ, color="tab:green", alpha=0.15, label="90 to 110 kHz")
    ax.set_xlabel("Time (fraction of run)")
    ax.set_ylabel("Background rate [kHz]")
    ax.set_ylim(0, 200)
    ax.legend(loc="upper right")
    _label(ax, "HT trigger")
    paths.append(out_dir / "ht_rate_run283408.png")

    fig2, ax2 = plt.subplots(figsize=(10, 7))
    fig3, ax3 = plt.subplots(figsize=(10, 7))
    for name, label in SIGNAL_LABELS.items():
        eps0 = 100 * study.fixed[0].signal_efficiency[name]
        colour = SIGNAL_COLOURS[name]
        for records, t, style, menu in (
            (study.fixed, t_fixed, "--", "Fixed"),
            (study.pd, t_pd, "-", "PD"),
        ):
            text = rf"{menu}, {label} ($\epsilon(t_0)$ = {eps0:.2f}%)"
            eps_0 = records[0].signal_efficiency[name]
            ax2.plot(t, relative_efficiency(records, name), style, color=colour, label=text)
            ax3.plot(
                t, cumulative_efficiency(records, name) / eps_0, style, color=colour, label=text
            )
    for ax_, ylabel, title, file in (
        (
            ax2,
            r"Relative efficiency $\epsilon(t)/\epsilon(t_0)$",
            "HT trigger",
            "ht_relative_efficiency_run283408.png",
        ),
        (
            ax3,
            "Relative cumulative efficiency",
            "HT trigger",
            "ht_cumulative_efficiency_run283408.png",
        ),
    ):
        ax_.axhline(1.0, color="grey", lw=1)
        ax_.set_xlabel("Time (fraction of run)")
        ax_.set_ylabel(ylabel)
        ax_.legend(fontsize=14, loc="upper left")
        _label(ax_, title)
        paths.append(out_dir / file)

    for f, p in zip((fig, fig2, fig3), paths, strict=True):
        f.savefig(p, dpi=120, bbox_inches="tight", metadata={"Software": None})
        plt.close(f)
    return paths


def main(argv: list[str] | None = None) -> int:
    """Command-line entry point."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args(argv)
    study = run_study(args.data_dir)
    stream_matches = (
        matches_trigger_food(study, args.data_dir)
        if (args.data_dir / TRIGGER_FOOD_DATA).is_file()
        else None
    )
    if stream_matches is False:
        print("background stream differs from Trigger_food_Data.h5", file=sys.stderr)
        return 1
    summary = summarise(study, stream_matches)
    (args.out_dir / "ht_reproduction.json").parent.mkdir(parents=True, exist_ok=True)
    (args.out_dir / "ht_reproduction.json").write_text(json.dumps(summary, indent=2) + "\n")
    for p in plot(study, args.out_dir):
        print(f"wrote {p}")
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())

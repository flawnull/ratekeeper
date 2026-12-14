"""Measure how much the retrained autoencoder depends on its random seed.

Trains the paper's d = 2 recipe (ratekeeper.models.autoencoder.TrainConfig)
on Run 283876 under several seeds and, for each, records the best
validation loss, dead latent units, the 0.25% score cut, agreement with the
published scores on Run 283408, and signal efficiency at 0.25% background
acceptance. The default seed is the one ``make reproduce-ad`` uses; it was
fixed before any result was seen and is not chosen from this scan.

Run through the Makefile: ``make ad-seed-scan`` (about 15 minutes on 4 cores;
not part of ``make reproduce``). Writes docs/figures/ad_seed_scan.json and a
figure.
"""

import argparse
import dataclasses
import json
import sys
from pathlib import Path
from typing import Any, Final

import h5py
import matplotlib.pyplot as plt
import mplhep
import numpy as np

from ratekeeper.models.autoencoder import TrainConfig, anomaly_score, latent_activity, train
from ratekeeper.models.evaluation import load_inputs, rank_correlation, top_overlap
from ratekeeper.plotting import SIGNAL_COLOURS, SIGNAL_LABELS, label, save
from ratekeeper.reproduction import (
    EVALUATION_RUN_FILE,
    MATCH_SEED,
    SIGNAL_FILES,
    TRAINING_RUN_FILE,
    TRIGGER_FOOD_DATA,
)
from ratekeeper.trigger.rates import pass_fraction, threshold_for_acceptance
from ratekeeper.trigger.stream import match_by_npv

EXTRA_SEEDS: Final = (1, 2, 3, 4, 5, 6, 7, 8)


def figure(runs: list[dict[str, Any]], paper_eff: dict[str, float], out_dir: Path) -> None:
    """Plot efficiency against validation loss, one point per seed."""
    mplhep.style.use("CMS")
    fig, ax = plt.subplots(figsize=(10, 7))
    loss = [r["best_validation_loss"] for r in runs]
    for name, text in SIGNAL_LABELS.items():
        effs = [100 * r["signal_efficiency_at_quarter_percent"][name] for r in runs]
        ax.scatter(
            loss, effs, color=SIGNAL_COLOURS[name], label=f"{text}, retrained (one point per seed)"
        )
        ax.axhline(
            100 * paper_eff[name],
            color=SIGNAL_COLOURS[name],
            ls="--",
            lw=1,
            label=f"{text}, paper model",
        )
        d = next(i for i, r in enumerate(runs) if r["default"])
        ax.scatter([loss[d]], [effs[d]], s=200, facecolors="none", edgecolors="black")
    ax.set_xlabel("Best validation loss (MSE) on Run 283876")
    ax.set_ylabel("Signal efficiency at 0.25% background [%]")
    ax.set_ylim(0, 100)
    ax.scatter([], [], s=200, facecolors="none", edgecolors="black", label="default seed")
    ax.legend(fontsize=13, loc="center right")
    label(ax, "seed scan")
    print(f"wrote {save(fig, out_dir / 'ad_seed_scan.png')}")


def main(argv: list[str] | None = None) -> int:
    """Command-line entry point."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument(
        "--figure-only", action="store_true", help="redraw the figure from ad_seed_scan.json"
    )
    args = parser.parse_args(argv)
    if args.figure_only:
        recorded = json.loads((args.out_dir / "ad_seed_scan.json").read_text())
        paper = recorded["paper_model"]["signal_efficiency_at_quarter_percent"]
        figure(recorded["runs"], paper, args.out_dir)
        return 0

    training = load_inputs(args.data_dir / TRAINING_RUN_FILE)
    evaluation = load_inputs(args.data_dir / EVALUATION_RUN_FILE)
    signals = {name: load_inputs(args.data_dir / file) for name, file in SIGNAL_FILES.items()}
    rng = np.random.default_rng(MATCH_SEED)
    matched_rows = {n: match_by_npv(evaluation.npv, s.npv, rng) for n, s in signals.items()}
    with h5py.File(args.data_dir / TRIGGER_FOOD_DATA, "r") as f:
        paper_bkg = f["bkg_score02"][()]
        paper_sig = {"tt": f["tt_score02"][()], "haa4b": f["aa_score02"][()]}
    paper_cut = threshold_for_acceptance(paper_bkg)
    paper_eff = {n: pass_fraction(paper_sig[n], paper_cut) for n in SIGNAL_FILES}

    default = TrainConfig()
    runs: list[dict[str, Any]] = []
    for seed in (default.seed, *EXTRA_SEEDS):
        result = train(training.features, dataclasses.replace(default, seed=seed))
        val = training.features[result.validation_rows]
        bkg = anomaly_score(result.model, evaluation.features)
        cut = threshold_for_acceptance(bkg)
        eff = {
            n: pass_fraction(anomaly_score(result.model, s.features)[matched_rows[n]], cut)
            for n, s in signals.items()
        }
        run = {
            "seed": seed,
            "default": seed == default.seed,
            "epochs_run": result.epochs_run,
            "best_validation_loss": min(result.validation_loss),
            "dead_latent_units": int(np.sum(latent_activity(result.model, val) == 0)),
            "ad_cut_validation": threshold_for_acceptance(anomaly_score(result.model, val)),
            "rank_correlation_with_paper": rank_correlation(bkg, paper_bkg),
            "top_quarter_percent_overlap_with_paper": top_overlap(bkg, paper_bkg),
            "signal_efficiency_at_quarter_percent": eff,
        }
        print(json.dumps(run), flush=True)
        runs.append(run)

    summary = {
        "training_run": TRAINING_RUN_FILE,
        "evaluation_run": EVALUATION_RUN_FILE,
        "config": default.to_json(),
        "paper_model": {
            "ad_cut_run283408": paper_cut,
            "signal_efficiency_at_quarter_percent": paper_eff,
        },
        "runs": runs,
    }
    args.out_dir.mkdir(parents=True, exist_ok=True)
    (args.out_dir / "ad_seed_scan.json").write_text(json.dumps(summary, indent=2) + "\n")

    figure(runs, paper_eff, args.out_dir)
    return 0


if __name__ == "__main__":
    sys.exit(main())

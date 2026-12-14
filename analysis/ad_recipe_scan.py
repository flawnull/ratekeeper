"""Test which training recipe reproduces the published autoencoder's trigger performance.

The retrained d = 2 model reaches 57.8% tt̄ efficiency at 0.25% background on
Run 283408; the published scores reach 89.0% (docs/RESULTS.md, F3b). The
authors' code has trained the model in two ways over its history
(github.com/Shaghayegh-E/Adaptive-particlephysics-triggers, read, not copied):

- experiment_testae.py at commits 3f79ecf to cbe0b21 (December 2025, when the
  published scores were added) kept every 100th background event
  (``bkg[::stride]``, stride 100) and trained with Adamax;
- experiment_testae_v2.py at cbe0b21 used the same stride with Adam at a
  learning rate of 0.002;
- from e15c6a2 (January 2026) the stride is commented out, which is the recipe
  ratekeeper reproduces.

Both scripts also train on simulated MinBias (MinBias_1.h5) by default and
save that model as ``autoencoder_model_mc_2``; the Run 283408 scores are meant
to come from ``autoencoder_model_realdata_2`` (build_trigger_food.py), but
which file was used cannot be checked from the repository.

This script trains each recipe under several seeds and records,
per training, the background score distribution, how closely the score
follows HT, agreement with the published scores and signal efficiency at
0.25% background. The full-data Adamax recipe is ``make ad-seed-scan``'s and
is read from its output, not retrained.

Run through the Makefile: ``make ad-recipe-scan`` (about 25 minutes on 4
cores). Writes docs/figures/ad_recipe_scan.json and a figure.
"""

import argparse
import dataclasses
import json
import statistics
import sys
from pathlib import Path
from typing import Any, Final

import h5py
import matplotlib.pyplot as plt
import mplhep
import numpy as np

from ratekeeper.models.autoencoder import TrainConfig, anomaly_score, latent_activity, train
from ratekeeper.models.evaluation import load_inputs, rank_correlation, top_overlap
from ratekeeper.plotting import label, save
from ratekeeper.reproduction import (
    EVALUATION_RUN_FILE,
    MATCH_SEED,
    SIGNAL_FILES,
    TRAINING_RUN_FILE,
    TRIGGER_FOOD_DATA,
)
from ratekeeper.trigger.rates import pass_fraction, threshold_for_acceptance
from ratekeeper.trigger.stream import match_by_npv

SEEDS: Final = (20260128, 1, 2, 3, 4)

AUTHORS_STRIDE: Final = 100
"""``bkg[::stride]`` with the default stride of 100 in the authors'
experiment_testae.py and experiment_testae_v2.py up to commit cbe0b21."""

MC_TRAINING_FILE: Final = "MinBias_1.h5"
"""``--MCBkg`` default in the authors' experiment_testae.py."""

AUTHORS_V2_LEARNING_RATE: Final = 0.002
"""``train_one_dim(..., lr=2e-3)`` in the authors' experiment_testae_v2.py."""


@dataclasses.dataclass(frozen=True)
class Recipe:
    """One way of training the model."""

    name: str
    text: str
    training_file: str
    stride: int
    config: TrainConfig


RECIPES: Final = (
    Recipe(
        "stride100_adamax",
        "every 100th event, Adamax 0.001",
        TRAINING_RUN_FILE,
        AUTHORS_STRIDE,
        TrainConfig(),
    ),
    Recipe(
        "stride100_adam",
        "every 100th event, Adam 0.002",
        TRAINING_RUN_FILE,
        AUTHORS_STRIDE,
        TrainConfig(optimizer="adam", learning_rate=AUTHORS_V2_LEARNING_RATE),
    ),
    Recipe(
        "full_adam",
        "all events, Adam 0.002",
        TRAINING_RUN_FILE,
        1,
        TrainConfig(optimizer="adam", learning_rate=AUTHORS_V2_LEARNING_RATE),
    ),
    Recipe(
        "mc_stride100_adamax",
        "MinBias simulation, every 100th event, Adamax 0.001",
        MC_TRAINING_FILE,
        AUTHORS_STRIDE,
        TrainConfig(),
    ),
)
FULL_ADAMAX: Final = "full_adamax"


def summarize(seed_scan: dict[str, Any], runs: list[dict[str, Any]]) -> dict[str, Any]:
    """Return the smallest, median and largest efficiency per recipe, the seed scan's included."""
    groups: dict[str, list[dict[str, Any]]] = {FULL_ADAMAX: seed_scan["runs"]}
    for r in runs:
        groups.setdefault(r["recipe"], []).append(r)
    out: dict[str, Any] = {}
    for name, members in groups.items():
        out[name] = {"trainings": len(members)}
        for signal in ("tt", "haa4b"):
            eff = [m["signal_efficiency_at_quarter_percent"][signal] for m in members]
            out[name][signal] = {
                "min": min(eff),
                "median": statistics.median(eff),
                "max": max(eff),
            }
    return out


def figure(
    seed_scan: dict[str, Any], runs: list[dict[str, Any]], paper: dict[str, Any], out_dir: Path
) -> None:
    """Plot tt efficiency per training, one column per recipe."""
    groups: dict[str, list[float]] = {
        FULL_ADAMAX: [
            100 * r["signal_efficiency_at_quarter_percent"]["tt"] for r in seed_scan["runs"]
        ]
    }
    texts = {FULL_ADAMAX: "all events, Adamax 0.001\n(ratekeeper)"}
    for recipe in RECIPES:
        groups[recipe.name] = [
            100 * r["signal_efficiency_at_quarter_percent"]["tt"]
            for r in runs
            if r["recipe"] == recipe.name
        ]
        texts[recipe.name] = recipe.text.replace(", ", ",\n")

    mplhep.style.use("CMS")
    fig, ax = plt.subplots(figsize=(11, 7))
    for i, effs in enumerate(groups.values()):
        ax.scatter(np.full(len(effs), i), effs, color="#1f77b4", alpha=0.7, s=60)
    ax.axhline(
        100 * paper["signal_efficiency_at_quarter_percent"]["tt"],
        color="black",
        ls="--",
        lw=1,
        label="published scores",
    )
    ax.set_xticks(range(len(groups)), [texts[n] for n in groups], fontsize=13)
    ax.set_ylabel(r"$t\bar{t}$ efficiency at 0.25% background [%]")
    ax.set_ylim(0, 100)
    ax.legend(fontsize=14, loc="lower right")
    label(ax, "recipe scan")
    print(f"wrote {save(fig, out_dir / 'ad_recipe_scan.png')}")


def main(argv: list[str] | None = None) -> int:
    """Command-line entry point."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument(
        "--summary-only",
        action="store_true",
        help="recompute the summary and figure from the runs in ad_recipe_scan.json",
    )
    args = parser.parse_args(argv)

    seed_scan_path = args.out_dir / "ad_seed_scan.json"
    if not seed_scan_path.exists():
        print(f"{seed_scan_path} is missing: run `make ad-seed-scan` first", file=sys.stderr)
        return 1
    seed_scan = json.loads(seed_scan_path.read_text())
    out_path = args.out_dir / "ad_recipe_scan.json"
    if args.summary_only:
        summary = json.loads(out_path.read_text())
        summary["summary"] = summarize(seed_scan, summary["runs"])
        out_path.write_text(json.dumps(summary, indent=2) + "\n")
        figure(seed_scan, summary["runs"], summary["paper_model"], args.out_dir)
        return 0

    training = {
        f: load_inputs(args.data_dir / f).features for f in {r.training_file for r in RECIPES}
    }
    evaluation = load_inputs(args.data_dir / EVALUATION_RUN_FILE)
    signals = {name: load_inputs(args.data_dir / file) for name, file in SIGNAL_FILES.items()}
    rng = np.random.default_rng(MATCH_SEED)
    matched_rows = {n: match_by_npv(evaluation.npv, s.npv, rng) for n, s in signals.items()}
    with h5py.File(args.data_dir / TRIGGER_FOOD_DATA, "r") as f:
        paper_bkg = f["bkg_score02"][()]
        paper_sig = {"tt": f["tt_score02"][()], "haa4b": f["aa_score02"][()]}
    paper_cut = threshold_for_acceptance(paper_bkg)
    paper: dict[str, Any] = {
        "background_score_median": float(np.median(paper_bkg)),
        "ad_cut_run283408": paper_cut,
        "rank_correlation_with_ht": rank_correlation(paper_bkg, evaluation.ht_gev),
        "signal_efficiency_at_quarter_percent": {
            n: pass_fraction(paper_sig[n], paper_cut) for n in SIGNAL_FILES
        },
    }

    runs: list[dict[str, Any]] = []
    for recipe in RECIPES:
        inputs = training[recipe.training_file][:: recipe.stride]
        for seed in SEEDS:
            result = train(inputs, dataclasses.replace(recipe.config, seed=seed))
            val = inputs[result.validation_rows]
            bkg = anomaly_score(result.model, evaluation.features)
            cut = threshold_for_acceptance(bkg)
            run = {
                "recipe": recipe.name,
                "seed": seed,
                "training_file": recipe.training_file,
                "training_events": int(inputs.shape[0]),
                "epochs_run": result.epochs_run,
                "best_validation_loss": min(result.validation_loss),
                "dead_latent_units": int(np.sum(latent_activity(result.model, val) == 0)),
                "background_score_median": float(np.median(bkg)),
                "ad_cut_run283408": cut,
                "rank_correlation_with_ht": rank_correlation(bkg, evaluation.ht_gev),
                "rank_correlation_with_paper": rank_correlation(bkg, paper_bkg),
                "top_quarter_percent_overlap_with_paper": top_overlap(bkg, paper_bkg),
                "signal_efficiency_at_quarter_percent": {
                    n: pass_fraction(anomaly_score(result.model, s.features)[matched_rows[n]], cut)
                    for n, s in signals.items()
                },
            }
            print(json.dumps(run), flush=True)
            runs.append(run)

    summary = {
        "training_run": TRAINING_RUN_FILE,
        "evaluation_run": EVALUATION_RUN_FILE,
        "seeds": list(SEEDS),
        "recipes": {
            r.name: {
                "text": r.text,
                "training_file": r.training_file,
                "stride": r.stride,
                "config": r.config.to_json(),
            }
            for r in RECIPES
        },
        "full_adamax_from": "ad_seed_scan.json",
        "paper_model": paper,
        "summary": summarize(seed_scan, runs),
        "runs": runs,
    }
    args.out_dir.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(summary, indent=2) + "\n")

    figure(seed_scan, runs, paper, args.out_dir)

    return 0


if __name__ == "__main__":
    sys.exit(main())

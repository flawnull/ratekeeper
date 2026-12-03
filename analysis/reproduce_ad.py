"""Reproduce the AD path on real data, and compare a retrained autoencoder.

Part 1, the paper's figures: arXiv:2601.08910, section 8.1, Figs. 25b, 26b
and 27b, replayed with the anomaly scores the authors published
(``*_score02`` in Trigger_food_Data.h5, from their d = 2 model).

Part 2, our model: the same architecture and training recipe, retrained
with our code on Run 283876 (section 3.1), scored on Run 283408 and on
NPV-matched signal, and compared with the published scores event by event.

Run through the Makefile: ``make reproduce-ad`` (needs ``make data``). The
trained model is cached in build/models/ under its provenance hash, so a
rerun with unchanged inputs and settings reuses it.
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
import numpy.typing as npt

from ratekeeper.control.pd import AD_PD, AD_PD_COMMITTED_GAIN
from ratekeeper.control.replay import Stream
from ratekeeper.data.manifest import read_manifest
from ratekeeper.models.autoencoder import (
    TrainConfig,
    anomaly_score,
    load_model,
    train,
    weights_sha256,
)
from ratekeeper.models.evaluation import Inputs, compare_scores, load_inputs
from ratekeeper.plotting import SIGNAL_COLOURS, SIGNAL_LABELS, label, menu_figures, save
from ratekeeper.provenance import content_hash
from ratekeeper.reproduction import (
    EVALUATION_RUN_FILE,
    MATCH_SEED,
    SIGNAL_FILES,
    TRAINING_RUN_FILE,
    TRIGGER_FOOD_DATA,
    compare_menus,
    matches_trigger_food,
    menu_summary,
)
from ratekeeper.trigger.rates import pass_fraction, threshold_for_acceptance
from ratekeeper.trigger.stream import (
    EventSample,
    load_sample,
    match_by_npv,
)

PAPER_SCORE_COLUMNS: Final = {
    "background": "bkg_score02",
    "tt": "tt_score02",
    "haa4b": "aa_score02",
}

PAPER_FIG8_CUTS: Final = {"ht_gev": 227.5, "ad_score": 266.5}
"""400x-rejection cuts on Run 283876 test data quoted in the paper's Fig. 8."""

PAPER_FIG7A_HT_EFFICIENCY: Final = {"tt": 0.8549, "haa4b": 0.1112}
"""Signal efficiency of the HT cut on data, from the paper's Fig. 7a."""

FEATURES_VERSION: Final = 1
"""Bump when ratekeeper.models.features changes the inputs; it is part of the model hash."""


def train_or_load(
    training: Inputs, data_dir: Path, model_dir: Path, config: TrainConfig
) -> tuple[Any, dict[str, Any]]:
    """Train on Run 283876, or reuse a cached model with the same provenance hash."""
    manifest = read_manifest(data_dir / "MANIFEST.json")
    entry = manifest.entry(TRAINING_RUN_FILE) if manifest else None
    if entry is None:
        msg = f"{TRAINING_RUN_FILE} is not in data/MANIFEST.json; run `make data`"
        raise FileNotFoundError(msg)
    description = {
        "kind": "ad_model_training",
        "dataset": entry.provenance_hash,
        "features_version": FEATURES_VERSION,
        "config": config.to_json(),
    }
    key = content_hash(description)
    stem = model_dir / f"ae_d{config.latent_dim}_{key.removeprefix('sha256:')[:16]}"
    record_path = stem.with_suffix(".json")
    if record_path.is_file() and stem.with_suffix(".keras").is_file():
        record: dict[str, Any] = json.loads(record_path.read_text())
        return load_model(stem.with_suffix(".keras")), record
    result = train(training.features, config)
    val = result.validation_rows
    val_scores = anomaly_score(result.model, training.features[val])
    record = {
        "training_description": description,
        "training_hash": key,
        "epochs_run": result.epochs_run,
        "best_epoch": result.best_epoch,
        "best_validation_loss": min(result.validation_loss),
        "validation_loss": result.validation_loss,
        "weights_sha256": weights_sha256(result.model),
        "validation_events": int(val.size),
        "ad_cut_validation": threshold_for_acceptance(val_scores),
        "ht_cut_validation_gev": threshold_for_acceptance(training.ht_gev[val]),
    }
    model_dir.mkdir(parents=True, exist_ok=True)
    result.model.save(stem.with_suffix(".keras"))
    record_path.write_text(json.dumps(record, indent=2) + "\n")
    return result.model, record


def score_figure(
    ours: dict[str, npt.NDArray[np.float32]],
    paper: dict[str, npt.NDArray[np.float32]],
    out_dir: Path,
) -> Path:
    """Score distributions of both models, each scaled to its own 0.25% background cut."""
    mplhep.style.use("CMS")
    fig, ax = plt.subplots(figsize=(10, 7))
    bins = np.logspace(-3, 3, 121)
    colours = {"background": "black", **SIGNAL_COLOURS}
    labels = {"background": "Run 283408 background", **SIGNAL_LABELS}
    for model, scores, style in (("paper", paper, "-"), ("ours", ours, "--")):
        cut = threshold_for_acceptance(scores["background"])
        for name in ("background", *SIGNAL_FILES):
            ax.hist(
                np.clip(scores[name] / cut, bins[0], bins[-1]),
                bins=bins.tolist(),
                density=True,
                histtype="step",
                ls=style,
                color=colours[name],
                label=f"{labels[name]}, {'paper model' if model == 'paper' else 'retrained'}",
            )
    ax.axvline(1.0, color="grey", lw=1)
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel("Anomaly score / score at 0.25% background acceptance")
    ax.set_ylabel("Density")
    ax.legend(fontsize=13, loc="upper right")
    label(ax, "d = 2")
    return save(fig, out_dir / "ad_score_comparison_run283408.png")


def main(argv: list[str] | None = None) -> int:
    """Command-line entry point."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--model-dir", type=Path, required=True)
    args = parser.parse_args(argv)

    bkg: EventSample = load_sample(args.data_dir / EVALUATION_RUN_FILE)
    if not matches_trigger_food(bkg, args.data_dir):
        print("background stream differs from Trigger_food_Data.h5", file=sys.stderr)
        return 1
    with h5py.File(args.data_dir / TRIGGER_FOOD_DATA, "r") as f:
        paper = {k: f[col][()] for k, col in PAPER_SCORE_COLUMNS.items()}

    # Part 1: the paper's scores, row-aligned with our stream.
    paper_stream = Stream(
        paper["background"], {n: paper[n] for n in SIGNAL_FILES}, bkg.npv, bkg.lumisection
    )
    paper_menus = compare_menus(paper_stream, AD_PD)
    committed = dataclasses.replace(AD_PD, kp_per_percent=AD_PD_COMMITTED_GAIN)
    paper_menus_committed_gain = compare_menus(paper_stream, committed)

    # Part 2: our model, trained on Run 283876, scoring the same events.
    model, record = train_or_load(
        load_inputs(args.data_dir / TRAINING_RUN_FILE), args.data_dir, args.model_dir, TrainConfig()
    )
    evaluation = load_inputs(args.data_dir / EVALUATION_RUN_FILE)
    if not np.array_equal(evaluation.npv, bkg.npv):
        print("AD inputs and HT stream select different events", file=sys.stderr)
        return 1
    ours: dict[str, npt.NDArray[np.float32]] = {
        "background": anomaly_score(model, evaluation.features)
    }
    rng = np.random.default_rng(MATCH_SEED)
    fig7a: dict[str, float] = {}
    for name, file in SIGNAL_FILES.items():
        sig = load_inputs(args.data_dir / file)
        ours[name] = anomaly_score(model, sig.features)[match_by_npv(bkg.npv, sig.npv, rng)]
        fig7a[name] = pass_fraction(sig.ht_gev, PAPER_FIG8_CUTS["ht_gev"])
    our_stream = Stream(
        ours["background"], {n: ours[n] for n in SIGNAL_FILES}, bkg.npv, bkg.lumisection
    )
    our_menus = compare_menus(our_stream, AD_PD)

    summary: dict[str, Any] = {
        "run_file": EVALUATION_RUN_FILE,
        "events_in_stream": len(bkg),
        "ad_pd_gains": {
            "kp_per_percent": AD_PD.kp_per_percent,
            "kd_per_percent": AD_PD.kd_per_percent,
        },
        "paper_scores": menu_summary(paper_menus, unit="score"),
        "paper_scores_committed_gain": {
            "kp_per_percent": AD_PD_COMMITTED_GAIN,
            **menu_summary(paper_menus_committed_gain, unit="score"),
        },
        "retrained": {
            "training": {k: v for k, v in record.items() if k != "validation_loss"},
            "menus": menu_summary(our_menus, unit="score"),
        },
        "score_comparison": compare_scores(
            ours, paper, tuple(SIGNAL_FILES), background_ht_gev=bkg.ht_gev
        ),
        "paper_cross_checks": {
            "fig8_ht_cut_gev": {
                "paper": PAPER_FIG8_CUTS["ht_gev"],
                "ours": record["ht_cut_validation_gev"],
            },
            "fig8_ad_cut": {
                "paper": PAPER_FIG8_CUTS["ad_score"],
                "ours": record["ad_cut_validation"],
            },
            "fig7a_ht_efficiency_at_227_5_gev": {
                name: {"paper": PAPER_FIG7A_HT_EFFICIENCY[name], "ours": fig7a[name]}
                for name in SIGNAL_FILES
            },
        },
    }
    args.out_dir.mkdir(parents=True, exist_ok=True)
    (args.out_dir / "ad_reproduction.json").write_text(json.dumps(summary, indent=2) + "\n")
    paths = [
        *menu_figures(paper_menus, "AD trigger", "ad", args.out_dir),
        *menu_figures(our_menus, "AD trigger, retrained", "ad_retrained", args.out_dir),
        score_figure(ours, paper, args.out_dir),
    ]
    for p in paths:
        print(f"wrote {p}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

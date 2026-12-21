"""Why the random seed decided the trigger, and what the trigger is worth.

Retraining the paper's d = 2 model gives a different trigger for every seed
(``make ad-seed-scan``). This script trains the deployed quantized recipe
(ratekeeper.models.quantized) and its float twin under five seeds, once with
the paper's ReLU on the output layer and once with a linear output. Nothing
else differs: same data, optimizer, split and stopping rule.

The first question needs no signal sample: do two trainings accept the same
background events? The second is the one a trigger has to answer: does it
keep more signal than a plain cut on HT, the sum of jet pT, at the same
rate? Both use every fourth event of Run 283408 at 0.25% acceptance.

An output is dead if its layer gives zero or less for every event, so that
the ReLU passes neither a value nor a gradient.

Run through the Makefile: ``make ad-stability``. Writes
docs/figures/ad_stability.json and ad_stability.png.
"""

import os

os.environ.setdefault("KERAS_BACKEND", "jax")
# One core per training; the trainings themselves run in parallel.
os.environ.setdefault(
    "XLA_FLAGS", "--xla_cpu_multi_thread_eigen=false intra_op_parallelism_threads=1"
)
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

import argparse
import itertools
import json
import multiprocessing
import sys
from pathlib import Path
from typing import Any, Final

import matplotlib.pyplot as plt
import mplhep
import numpy as np
import numpy.typing as npt
from matplotlib.figure import Figure

from ratekeeper.models import quantized as q
from ratekeeper.models.evaluation import load_inputs
from ratekeeper.models.features import N_FEATURES
from ratekeeper.plotting import label, save
from ratekeeper.reproduction import (
    EVALUATION_RUN_FILE,
    MATCH_SEED,
    SIGNAL_FILES,
    TRAINING_RUN_FILE,
)
from ratekeeper.trigger.rates import TARGET_ACCEPTANCE
from ratekeeper.trigger.stream import match_by_npv

SEEDS: Final = (1, 2, 3, 4, 5)
STRIDE: Final = 4
VARIANTS: Final = {
    "float_relu": ("float, ReLU output", False, "relu"),
    "quantized_relu": ("quantized, ReLU output", True, "relu"),
    "float_linear": ("float, linear output", False, "linear"),
    "quantized_linear": ("quantized, linear output (deployed)", True, "linear"),
}


def float_twin(config: q.QuantTrainConfig) -> Any:
    """Build the same two layers without any quantizer."""
    import keras  # noqa: PLC0415

    inputs = keras.Input((N_FEATURES,))
    latent = keras.layers.Dense(config.latent_dim, activation="relu", name="encoder")(inputs)
    outputs = keras.layers.Dense(N_FEATURES, activation=config.output_activation)(latent)
    return keras.Model(inputs, outputs)


def train_and_score(job: tuple[str, int, str]) -> tuple[str, int, dict[str, Any]]:
    """Train one variant under one seed; return its loss, dead outputs and scores."""
    import keras  # noqa: PLC0415

    name, seed, data_dir = job
    _, quantized, output = VARIANTS[name]
    config = q.QuantTrainConfig(seed=seed, output_activation=output)
    x = q.quantize_inputs(load_inputs(Path(data_dir) / TRAINING_RUN_FILE).features)
    if quantized:
        result = q.train_quantized(x, config)
    else:
        keras.utils.set_random_seed(seed)
        result = q.fit(float_twin(config), x, config)

    def score(features: npt.NDArray[np.floating]) -> npt.NDArray[np.float64]:
        v = q.quantize_inputs(features)
        d = v - q.keras_reconstruction(result.model, v)
        return np.asarray(np.sum(d * d, axis=1), dtype=np.float64)

    samples = {"background": load_inputs(Path(data_dir) / EVALUATION_RUN_FILE).features[::STRIDE]}
    samples |= {n: load_inputs(Path(data_dir) / f).features for n, f in SIGNAL_FILES.items()}
    dead = np.all(q.keras_reconstruction(result.model, x) <= 0, axis=0)
    return (
        name,
        seed,
        {
            "loss": min(result.validation_loss),
            "epochs": result.epochs_run,
            "dead_outputs": int(dead.sum()) if output == "relu" else 0,
            "scores": {n: score(v) for n, v in samples.items()},
        },
    )


def cut_for(values: npt.NDArray[np.floating], acceptance: float) -> float:
    """Threshold accepting this fraction of the background."""
    return float(np.quantile(values, 1 - acceptance))


def draw(variants: dict[str, Any], ht_tt: float) -> Figure:
    """Seed agreement above, ttbar efficiency against the HT cut below."""
    mplhep.style.use("CMS")
    fig, (top, bottom) = plt.subplots(2, 1, figsize=(13, 13), sharex=True)
    x = np.arange(len(VARIANTS))
    top.bar(x, [100 * v["seed_agreement"]["mean"] for v in variants.values()], color="#1f77b4")
    top.set_ylabel("Same events accepted\nby two trainings [%]")
    top.set_ylim(0, 100)
    label(top, "five seeds each")
    for i, v in enumerate(variants.values()):
        tt = [100 * run["efficiency"]["tt"] for run in v["runs"]]
        bottom.scatter(np.full(len(tt), i), tt, s=70, alpha=0.7, color="#1f77b4", zorder=3)
    bottom.axhline(100 * ht_tt, color="black", ls="--", label="HT cut, same rate")
    bottom.set_ylabel(r"$t\bar{t}$ events kept [%]")
    bottom.set_ylim(0, 100)
    bottom.set_xticks(
        x,
        [v["text"].replace(", ", ",\n").replace(" (", "\n(") for v in variants.values()],
        fontsize=17,
    )
    bottom.legend(fontsize=16, loc="lower left")
    label(bottom, "five seeds each")
    return fig


def main(argv: list[str] | None = None) -> int:
    """Command-line entry point."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--jobs", type=int, default=min(4, os.cpu_count() or 1))
    args = parser.parse_args(argv)

    background = load_inputs(args.data_dir / EVALUATION_RUN_FILE)
    npv, ht = background.npv[::STRIDE], background.ht_gev[::STRIDE]
    rng = np.random.default_rng(MATCH_SEED)
    rows, signal_ht = {}, {}
    for n, f in SIGNAL_FILES.items():
        s = load_inputs(args.data_dir / f)
        rows[n] = match_by_npv(npv, s.npv, rng)
        signal_ht[n] = s.ht_gev[rows[n]]
    ht_cut = cut_for(ht, TARGET_ACCEPTANCE)
    ht_alone = {n: float(np.mean(h >= ht_cut)) for n, h in signal_ht.items()}

    jobs = [(name, seed, str(args.data_dir)) for name in VARIANTS for seed in SEEDS]
    trained: dict[str, dict[int, dict[str, Any]]] = {name: {} for name in VARIANTS}
    with multiprocessing.get_context("spawn").Pool(args.jobs) as pool:
        for name, seed, result in pool.imap_unordered(train_and_score, jobs):
            trained[name][seed] = result

    variants: dict[str, Any] = {}
    for name, (text, *_) in VARIANTS.items():
        accepted, runs = [], []
        for seed in SEEDS:
            r = trained[name][seed]
            b = r["scores"]["background"]
            cut, half = cut_for(b, TARGET_ACCEPTANCE), cut_for(b, TARGET_ACCEPTANCE / 2)
            ht_half = cut_for(ht, TARGET_ACCEPTANCE / 2)
            accepted.append(b >= cut)
            eff, extra, shared = {}, {}, {}
            for n, h in signal_ht.items():
                s = r["scores"][n][rows[n]]
                eff[n] = float(np.mean(s >= cut))
                extra[n] = float(np.mean((s >= cut) & (h < ht_cut)))
                shared[n] = float(np.mean((s >= half) | (h >= ht_half)))
            runs.append(
                {
                    "seed": seed,
                    "loss": r["loss"],
                    "epochs": r["epochs"],
                    "dead_outputs": r["dead_outputs"],
                    "efficiency": eff,
                    "accepted_but_missed_by_ht": extra,
                    "efficiency_half_budget_each_with_ht": shared,
                }
            )
        overlap = [float((a & b).sum() / a.sum()) for a, b in itertools.combinations(accepted, 2)]
        variants[name] = {
            "text": text,
            "seed_agreement": {"mean": float(np.mean(overlap)), "min": min(overlap)},
            "runs": runs,
        }
        tt = [100 * run["efficiency"]["tt"] for run in runs]
        dead = [run["dead_outputs"] for run in runs]
        losses = [round(run["loss"], 1) for run in runs]
        print(
            f"{text:36s} seeds agree on {100 * float(np.mean(overlap)):3.0f}% (worst "
            f"{100 * min(overlap):3.0f}%)  tt {min(tt):.1f} to {max(tt):.1f}%  dead outputs "
            f"{dead}  loss {losses}"
        )
    print("HT alone:", {n: round(100 * v, 1) for n, v in ht_alone.items()})

    summary = {
        "acceptance": TARGET_ACCEPTANCE,
        "background_events": len(npv),
        "seeds": list(SEEDS),
        "ht_alone": ht_alone,
        "variants": variants,
    }
    args.out_dir.mkdir(parents=True, exist_ok=True)
    (args.out_dir / "ad_stability.json").write_text(json.dumps(summary, indent=2) + "\n")

    print(f"wrote {save(draw(variants, ht_alone['tt']), args.out_dir / 'ad_stability.png')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

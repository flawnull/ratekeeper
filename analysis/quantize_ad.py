"""Quantize the anomaly-detection autoencoder and prove its integer reference (F5).

Trains the d = 2 autoencoder with quantization-aware training (HGQ2) on Run
283876, exports every weight and activation format, and checks that three
independent computations agree bit for bit on every event of the
evaluation set (Run 283408, both signal samples, and the Run 283876
validation rows):

- the HGQ2 Keras model's reconstruction;
- ratekeeper's own int64 reference, which reads only the exported spec;
- da4ml's traced circuit (the netlist F6 turns into Verilog), for the score.

It then measures what quantization costs in physics: signal efficiency at
0.25% background against the float models, and the fixed-menu and PD
controller replay of docs/RESULTS.md with the quantized scores.

Run through the Makefile: ``make quantize-ad`` (needs ``make data`` and the
float numbers from ``make reproduce-ad``). The trained model is cached in
build/models/ under its provenance hash.
"""

import os

# Keras picks its backend at import; the project runs on JAX (ratekeeper.models).
os.environ.setdefault("KERAS_BACKEND", "jax")

import argparse
import json
import sys
from collections.abc import Mapping
from importlib.metadata import version
from pathlib import Path
from typing import Any, Final

import h5py
import keras
import matplotlib.pyplot as plt
import mplhep
import numpy as np
import numpy.typing as npt

from ratekeeper.control.pd import AD_PD
from ratekeeper.control.replay import Stream
from ratekeeper.data.manifest import read_manifest
from ratekeeper.models import quantized as q
from ratekeeper.models.autoencoder import split_rows
from ratekeeper.models.evaluation import Inputs, compare_scores, load_inputs
from ratekeeper.models.features import N_FEATURES
from ratekeeper.plotting import SIGNAL_COLOURS, SIGNAL_LABELS, label, menu_figures, save
from ratekeeper.provenance import content_hash
from ratekeeper.reproduction import (
    EVALUATION_RUN_FILE,
    MATCH_SEED,
    SIGNAL_FILES,
    TRAINING_RUN_FILE,
    TRIGGER_FOOD_DATA,
    compare_menus,
    menu_summary,
)
from ratekeeper.trigger.rates import threshold_for_acceptance
from ratekeeper.trigger.stream import load_sample, match_by_npv

PAPER_SCORE_COLUMNS: Final = {
    "background": "bkg_score02",
    "tt": "tt_score02",
    "haa4b": "aa_score02",
}
FEATURES_VERSION: Final = 1
"""As in reproduce_ad.py: bump when the inputs change."""


def train_or_load(
    training: npt.NDArray[np.float32], data_dir: Path, model_dir: Path, config: q.QuantTrainConfig
) -> tuple[keras.Model, dict[str, Any], dict[str, Any], Path]:
    """Train on quantized Run 283876 inputs, or reuse the cached model with the same hash."""
    import hgq  # noqa: F401, PLC0415 (registers HGQ2 layers for loading)

    manifest = read_manifest(data_dir / "MANIFEST.json")
    entry = manifest.entry(TRAINING_RUN_FILE) if manifest else None
    if entry is None:
        msg = f"{TRAINING_RUN_FILE} is not in data/MANIFEST.json; run `make data`"
        raise FileNotFoundError(msg)
    description = {
        "kind": "quantized_ad_model_training",
        "dataset": entry.provenance_hash,
        "features_version": FEATURES_VERSION,
        "config": config.to_json(),
        "hgq2_version": version("hgq2"),
        "keras_version": version("keras"),
    }
    key = content_hash(description)
    stem = model_dir / f"qae_d{config.latent_dim}_{key.removeprefix('sha256:')[:16]}"
    paths = {s: stem.with_suffix(s) for s in (".keras", ".json", ".spec.json")}
    if all(p.is_file() for p in paths.values()):
        model = keras.models.load_model(paths[".keras"])
        record = json.loads(paths[".json"].read_text())
        spec = json.loads(paths[".spec.json"].read_text())
        return model, record, spec, paths[".spec.json"]
    result = q.train_quantized(training, config)
    spec = q.export_spec(result.model)
    record = {
        "training_description": description,
        "training_hash": key,
        "epochs_run": result.epochs_run,
        "best_epoch": result.best_epoch,
        "best_validation_loss": min(result.validation_loss),
        "validation_loss": result.validation_loss,
        "validation_rows_sha256": content_hash(result.validation_rows.tolist()),
        "spec_hash": content_hash(spec),
    }
    model_dir.mkdir(parents=True, exist_ok=True)
    result.model.save(paths[".keras"])
    paths[".json"].write_text(json.dumps(record, indent=2) + "\n")
    paths[".spec.json"].write_text(json.dumps(spec) + "\n")
    return result.model, record, spec, paths[".spec.json"]


def trace_score(model: keras.Model) -> Any:
    """da4ml's netlist from quantized inputs to the score."""
    from da4ml.converter import trace_model  # noqa: PLC0415
    from da4ml.trace import FixedVariableArrayInput, comb_trace  # noqa: PLC0415

    # The input encoder already saturates, so the circuit's inputs need no overflow logic.
    x = FixedVariableArrayInput(N_FEATURES).quantize(
        q.INPUT_K, q.INPUT_I, q.INPUT_F, overflow_mode="WRAP", round_mode="TRN"
    )
    _, y = trace_model(model, inputs=x)
    d = x - y
    score = np.sum(d * d, keepdims=True).quantize(
        *q.SCORE_FORMAT, overflow_mode="SAT", round_mode="TRN"
    )
    return comb_trace(x, score)


def bit_exact(
    model: keras.Model, spec: dict[str, Any], circuit: Any, quantized: npt.NDArray[np.float32]
) -> tuple[dict[str, int], npt.NDArray[np.int64]]:
    """Mismatch counts between the three computations on one sample, and the integer score."""
    y_int, score, y_bits = q.integer_forward(spec, q.inputs_to_int(quantized))
    y_keras = np.asarray(q.keras_reconstruction(model, quantized), dtype=np.float64) * 2.0**y_bits
    keras_rows = np.any(y_keras != y_int, axis=1)
    circuit_score = np.asarray(circuit.predict(quantized), dtype=np.float64).ravel()
    return {
        "events": int(quantized.shape[0]),
        "hgq2_vs_integer_reconstruction_mismatched_events": int(keras_rows.sum()),
        "da4ml_vs_integer_score_mismatched_events": int(np.sum(circuit_score != score)),
    }, score


def score_figure(scores: Mapping[str, Mapping[str, npt.NDArray[Any]]], out_dir: Path) -> Path:
    """Score distributions, each scaled to its own model's 0.25% background cut."""
    mplhep.style.use("CMS")
    fig, ax = plt.subplots(figsize=(10, 7))
    bins = np.logspace(-3, 2, 101)
    colours = {"background": "black", **SIGNAL_COLOURS}
    labels = {"background": "Run 283408 background", **SIGNAL_LABELS}
    styles = {"published": "-", "quantized": "--"}
    for model, per_sample in scores.items():
        cut = threshold_for_acceptance(per_sample["background"])
        for name in ("background", *SIGNAL_FILES):
            ax.hist(
                np.clip(per_sample[name] / cut, bins[0], bins[-1]),
                bins=bins.tolist(),
                density=True,
                histtype="step",
                ls=styles[model],
                color=colours[name],
                label=f"{labels[name]}, {model}",
            )
    ax.axvline(1.0, color="grey", lw=1)
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel("Anomaly score / score at 0.25% background acceptance")
    ax.set_ylabel("Density")
    ax.legend(fontsize=13, loc="upper right")
    label(ax, "d = 2, quantized")
    return save(fig, out_dir / "ad_quantized_scores_run283408.png")


def main(argv: list[str] | None = None) -> int:
    """Command-line entry point."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--model-dir", type=Path, required=True)
    args = parser.parse_args(argv)

    float_summary_path = args.out_dir / "ad_reproduction.json"
    if not float_summary_path.is_file():
        print(f"{float_summary_path} is missing; run `make reproduce-ad` first", file=sys.stderr)
        return 1
    float_summary = json.loads(float_summary_path.read_text())

    training: Inputs = load_inputs(args.data_dir / TRAINING_RUN_FILE)
    train_q = q.quantize_inputs(training.features)
    config = q.QuantTrainConfig()
    model, record, spec, spec_path = train_or_load(train_q, args.data_dir, args.model_dir, config)
    circuit = trace_score(model)

    bkg = load_sample(args.data_dir / EVALUATION_RUN_FILE)
    evaluation = load_inputs(args.data_dir / EVALUATION_RUN_FILE)
    if not np.array_equal(evaluation.npv, bkg.npv):
        print("AD inputs and HT stream select different events", file=sys.stderr)
        return 1

    checks: dict[str, dict[str, int]] = {}
    scores: dict[str, npt.NDArray[np.float64]] = {}
    checks["run_283408"], bkg_score = bit_exact(
        model, spec, circuit, q.quantize_inputs(evaluation.features)
    )
    scores["background"] = q.score_to_mse(bkg_score)
    _, val = split_rows(train_q.shape[0], config.validation_fraction, config.seed)
    checks["run_283876_validation"], _ = bit_exact(model, spec, circuit, train_q[val])
    rng = np.random.default_rng(MATCH_SEED)
    for name, file in SIGNAL_FILES.items():
        sig = load_inputs(args.data_dir / file)
        checks[name], sig_score = bit_exact(model, spec, circuit, q.quantize_inputs(sig.features))
        scores[name] = q.score_to_mse(sig_score)[match_by_npv(bkg.npv, sig.npv, rng)]
    total = {key: sum(c[key] for c in checks.values()) for key in next(iter(checks.values()))}

    with h5py.File(args.data_dir / TRIGGER_FOOD_DATA, "r") as f:
        published = {k: f[col][()] for k, col in PAPER_SCORE_COLUMNS.items()}
    comparison = compare_scores(
        {k: v.astype(np.float32) for k, v in scores.items()},
        published,
        tuple(SIGNAL_FILES),
        background_ht_gev=bkg.ht_gev,
    )
    float_retrained = float_summary["score_comparison"]["signal_efficiency_at_quarter_percent"]

    stream = Stream(
        scores["background"], {n: scores[n] for n in SIGNAL_FILES}, bkg.npv, bkg.lumisection
    )
    menus = compare_menus(stream, AD_PD)

    summary: dict[str, Any] = {
        "run_file": EVALUATION_RUN_FILE,
        "spec_file": spec_path.name,
        "input_format": spec["input_format"],
        "score_format": spec["score_format"],
        "training": {k: v for k, v in record.items() if k != "validation_loss"},
        "bit_exact": {"per_sample": checks, "total": total},
        "netlist_estimate": {
            "tool": f"da4ml {version('da4ml')}",
            "cost": float(circuit.cost),
            "latency": float(np.max(circuit.latency)),
            "note": "da4ml's own estimates, not synthesis results",
        },
        "learned_bits": {
            "decoder_input_format": spec["layers"][1]["input_format"],
            "output_format": spec["output_format"],
            "kernel_scale_bits": {lay["name"]: lay["scale_bits"] for lay in spec["layers"]},
        },
        "signal_efficiency_at_quarter_percent": {
            name: {
                "quantized": comparison["signal_efficiency_at_quarter_percent"][name]["ours"],
                "float_retrained": float_retrained[name]["ours"],
                "published": comparison["signal_efficiency_at_quarter_percent"][name]["paper"],
            }
            for name in SIGNAL_FILES
        },
        "comparison_with_published": comparison,
        "menus": menu_summary(menus, unit="mse"),
    }
    (args.out_dir / "ad_quantized.json").write_text(json.dumps(summary, indent=2) + "\n")
    paths = [
        *menu_figures(menus, "AD trigger, quantized", "ad_quantized", args.out_dir),
        score_figure(
            {"published": published, "quantized": scores},
            args.out_dir,
        ),
    ]
    for p in paths:
        print(f"wrote {p}")
    print(json.dumps(summary["bit_exact"]["total"]))
    if (
        total["hgq2_vs_integer_reconstruction_mismatched_events"]
        or total["da4ml_vs_integer_score_mismatched_events"]
    ):
        print("F5 gate FAILED: the computations disagree", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

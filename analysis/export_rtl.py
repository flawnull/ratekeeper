"""Write the quantized autoencoder as Verilog, and test vectors for it (F6).

The netlist is the one quantize_ad.py checks against the integer reference;
da4ml writes it as a pipelined Verilog module, qae_score, behind a wrapper
whose input is 25 lanes of 16 bits, each a quantized input times
2**INPUT_SCALE_BITS (the integer reference's own representation), and whose
output is the 24-bit score.

Outputs:

- rtl/generated/qae_score/: the Verilog, the spec the integer reference
  reads, and PROVENANCE.json (committed, so CI can lint and simulate it);
- tests/golden/rtl/qae_vectors.bin: inputs and integer-reference scores for
  every event of the committed fixture plus edge cases (committed, CI);
- build/rtl/qae_vectors_full.bin: the same for the whole evaluation set of
  ``make quantize-ad`` (not committed; ``make rtl-bitexact`` reads it).

Vector file format, little-endian: the 8 bytes "RKVEC001", u32 features,
u32 reserved (0), u64 events; then per event, int16 inputs[features] and
u32 score.

Run through the Makefile: ``make rtl-export`` (after ``make quantize-ad``).
"""

import os

os.environ.setdefault("KERAS_BACKEND", "jax")

import argparse
import json
import shutil
import struct
import sys
import tempfile
from importlib.metadata import version
from pathlib import Path
from typing import Any, Final

import numpy as np
import numpy.typing as npt
import quantize_ad

from ratekeeper.models import quantized as q
from ratekeeper.models.autoencoder import split_rows
from ratekeeper.models.evaluation import load_inputs
from ratekeeper.models.features import N_FEATURES
from ratekeeper.provenance import content_hash
from ratekeeper.reproduction import EVALUATION_RUN_FILE, SIGNAL_FILES, TRAINING_RUN_FILE

MODULE: Final = "qae_score"

CLOCK_PERIOD_NS: Final = 2.78
"""360 MHz, a clock of the CMS Phase-2 Level-1 trigger boards (CMS-TDR-021)."""

LATENCY_CUTOFF: Final = 5
"""da4ml's per-stage delay budget, in its own adder-delay units. 5 gives a
7-stage pipeline; only synthesis can say whether it meets CLOCK_PERIOD_NS."""

VECTOR_MAGIC: Final = b"RKVEC001"


REPO: Final = Path(__file__).resolve().parents[1]

STATIC_README = """# da4ml support modules

These Verilog modules are copied unchanged from da4ml {version}
(https://github.com/calad0i/da4ml), which the generated scorer instantiates.
They are da4ml's source and stay under its licence, the GNU Lesser General
Public License version 3 (LICENSE in this directory), which is a set of
additional permissions on the GNU General Public License version 3 (COPYING in
this directory). They are not under ratekeeper's Apache-2.0.

They are committed, not fetched at build time, so that CI and a fresh clone can
lint, simulate and synthesize the scorer without the dataset or the Python
toolchain (docs/adr/0011). To use a modified da4ml, install it and run
`make rtl-export`, which rewrites this directory.
"""


def write_vectors(path: Path, x_int: npt.NDArray[np.int64], score: npt.NDArray[np.int64]) -> None:
    """Write inputs and expected scores in the format the Verilator testbenches read."""
    if x_int.min() < -(2**15) or x_int.max() >= 2**15:
        msg = "an input does not fit 16 bits"
        raise ValueError(msg)
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = np.empty(x_int.shape[0], dtype=np.dtype([("x", "<i2", (N_FEATURES,)), ("score", "<u4")]))
    rows["x"] = x_int
    rows["score"] = score
    with path.open("wb") as f:
        f.write(VECTOR_MAGIC + struct.pack("<IIQ", N_FEATURES, 0, x_int.shape[0]))
        f.write(rows.tobytes())


def edge_events() -> npt.NDArray[np.float32]:
    """Events that real data rarely reach: empty, saturated, and mixed."""
    masked = [-1.0, -1.0, 0.0] * 8
    huge = [100.0, 100.0, 1e6] * 8
    return q.quantize_inputs(
        np.array(
            [
                [*masked, 0.0],
                [*masked, 1000.0],
                [*huge, 1000.0],
                [*huge[:3], *masked[3:], 0.0],
                [*masked[:21], 2.0, 3.0, 1023.5, 63.0],
            ],
            dtype=np.float32,
        )
    )


def sample_vectors(
    spec: dict[str, Any], features: list[npt.NDArray[np.float32]], with_edges: bool
) -> tuple[npt.NDArray[np.int64], npt.NDArray[np.int64]]:
    """Quantize, append edge events if asked, and score with the integer reference."""
    parts = [q.quantize_inputs(f) for f in features]
    if with_edges:
        parts.append(edge_events())
    x_int = q.inputs_to_int(np.concatenate(parts))
    _, score, _ = q.integer_forward(spec, x_int)
    return x_int, score


def write_verilog(circuit: Any, out: Path, provenance: dict[str, Any]) -> dict[str, Any]:
    """Generate with da4ml in a scratch directory and keep only the HDL."""
    from da4ml.codegen import VerilogModel  # noqa: PLC0415

    with tempfile.TemporaryDirectory() as tmp:
        model = VerilogModel(
            circuit,
            MODULE,
            tmp,
            latency_cutoff=LATENCY_CUTOFF,
            clock_period=CLOCK_PERIOD_NS,
        )
        model.write()
        meta = json.loads((Path(tmp) / "metadata.json").read_text())
        if out.exists():
            shutil.rmtree(out)
        (out / "static").mkdir(parents=True)
        for v in sorted((Path(tmp) / "src").glob("*.v")):
            shutil.copy(v, out / v.name)
        for v in sorted((Path(tmp) / "src" / "static").glob("*.v")):
            shutil.copy(v, out / "static" / v.name)
    files = sorted(p.relative_to(out).as_posix() for p in out.rglob("*.v"))
    # The static modules are da4ml's own source, LGPL-3.0: keep its licence
    # with them (NOTICE). The rest of this directory is da4ml's output.
    import da4ml  # noqa: PLC0415

    shutil.copy(Path(da4ml.__file__).parent / "LICENSE", out / "static" / "LICENSE")
    # The LGPL-3.0 adds permissions to the GPL-3.0, and conveying the library
    # means conveying both texts (LGPL-3.0, sections 4b and 5b).
    shutil.copy(REPO / "LICENSES" / "GPL-3.0.txt", out / "static" / "COPYING")
    (out / "static" / "README.md").write_text(STATIC_README.format(version=version("da4ml")))
    record = {
        **provenance,
        "module": f"{MODULE}_wrapper",
        "generator": f"da4ml {version('da4ml')}",
        "pipeline_stages": int(meta["latency"]),
        "latency_cycles": int(meta["latency"]) + 1,
        "register_bits": int(meta["reg_bits"]),
        "da4ml_cost_estimate": float(meta["cost"]),
        "clock_period_ns_target": CLOCK_PERIOD_NS,
        "latency_cutoff": LATENCY_CUTOFF,
        "input_lanes": N_FEATURES,
        "input_lane_bits": 16,
        "input_scale_bits": q.INPUT_SCALE_BITS,
        "score_bits": q.SCORE_FORMAT[1],
        "files": files,
    }
    (out / "PROVENANCE.json").write_text(json.dumps(record, indent=2) + "\n")
    note = f"Generated by analysis/export_rtl.py for spec {provenance['spec_hash']}. Do not edit."
    lat, lanes, lane_bits, score_bits = (
        record["latency_cycles"],
        N_FEATURES,
        16,
        q.SCORE_FORMAT[1],
    )
    (out / f"{MODULE}_params.svh").write_text(
        f"// {note}\n"
        f"localparam int QAE_LATENCY = {lat};\n"
        f"localparam int QAE_LANES = {lanes};\n"
        f"localparam int QAE_LANE_BITS = {lane_bits};\n"
        f"localparam int QAE_SCORE_BITS = {score_bits};\n"
    )
    (out / f"{MODULE}_params.hpp").write_text(
        f"// {note}\n#pragma once\n\nnamespace qae {{\n"
        f"inline constexpr int latency = {lat};\n"
        f"inline constexpr int lanes = {lanes};\n"
        f"inline constexpr int lane_bits = {lane_bits};\n"
        f"inline constexpr int score_bits = {score_bits};\n"
        "}  // namespace qae\n"
    )
    return record


def main(argv: list[str] | None = None) -> int:
    """Command-line entry point."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--fixture-dir", type=Path, required=True)
    parser.add_argument("--model-dir", type=Path, required=True)
    parser.add_argument("--rtl-dir", type=Path, required=True)
    parser.add_argument("--golden-dir", type=Path, required=True)
    parser.add_argument("--build-dir", type=Path, required=True)
    args = parser.parse_args(argv)

    training = q.quantize_inputs(load_inputs(args.data_dir / TRAINING_RUN_FILE).features)
    config = q.QuantTrainConfig()
    model, record, spec, _ = quantize_ad.train_or_load(
        training, args.data_dir, args.model_dir, config
    )
    circuit = quantize_ad.trace_score(model)

    out = args.rtl_dir / "generated" / MODULE
    provenance = {
        "kind": "rtl_build",
        "spec_hash": content_hash(spec),
        "training_hash": record["training_hash"],
    }
    rtl = write_verilog(circuit, out, provenance)
    (out / "spec.json").write_text(json.dumps(spec) + "\n")

    files = [EVALUATION_RUN_FILE, TRAINING_RUN_FILE, *SIGNAL_FILES.values()]
    fixture = [load_inputs(args.fixture_dir / f).features for f in files]
    x_fix, s_fix = sample_vectors(spec, fixture, with_edges=True)
    write_vectors(args.golden_dir / "qae_vectors.bin", x_fix, s_fix)

    _, val = split_rows(training.shape[0], config.validation_fraction, config.seed)
    full = [load_inputs(args.data_dir / EVALUATION_RUN_FILE).features, training[val]]
    full += [load_inputs(args.data_dir / f).features for f in SIGNAL_FILES.values()]
    x_full, s_full = sample_vectors(spec, full, with_edges=True)
    write_vectors(args.build_dir / "qae_vectors_full.bin", x_full, s_full)

    print(f"wrote {out} ({len(rtl['files'])} Verilog files, {rtl['latency_cycles']} cycles)")
    print(f"wrote {x_fix.shape[0]} fixture vectors and {x_full.shape[0]} full vectors")
    return 0


if __name__ == "__main__":
    sys.exit(main())

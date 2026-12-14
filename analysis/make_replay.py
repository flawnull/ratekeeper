"""Write the replay files the emulator (l1emu) plays back.

A replay file is a recorded run cut into its real lumisections: for each,
the lumisection number and the quantized inputs of its events, in the
order they were recorded (Run 283408 after the paper's event selection,
the same stream as docs/RESULTS.md). Inputs are in the scorer's format:
each value times 2**INPUT_SCALE_BITS as int16.

Outputs:

- build/replay/run283408.rkrp: the whole run (``make replay``);
- tests/golden/replay/fixture.rkrp: the committed fixture's events of the
  same run (CC BY 4.0, like the fixture), for CI.

Format, little-endian: "RKREPLY1", u32 lanes, u32 run number,
u64 lumisections; then per lumisection u32 number, u32 events, and
events * lanes int16 inputs.
"""

import argparse
import struct
import sys
from pathlib import Path
from typing import Final

import numpy as np
import numpy.typing as npt

from ratekeeper.models import quantized as q
from ratekeeper.models.evaluation import load_inputs
from ratekeeper.models.features import N_FEATURES
from ratekeeper.reproduction import EVALUATION_RUN_FILE
from ratekeeper.trigger.stream import load_sample

RUN_NUMBER: Final = 283408
MAGIC: Final = b"RKREPLY1"


def write_replay(
    path: Path, x_int: npt.NDArray[np.int64], lumisection: npt.NDArray[np.integer]
) -> int:
    """Write events grouped by lumisection; returns the number of lumisections."""
    if np.any(np.diff(lumisection) < 0):
        msg = "events are not in lumisection order"
        raise ValueError(msg)
    numbers, starts, counts = np.unique(lumisection, return_index=True, return_counts=True)
    lanes = x_int.astype("<i2")
    if not np.array_equal(lanes, x_int):
        msg = "an input does not fit 16 bits"
        raise ValueError(msg)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("wb") as f:
        f.write(MAGIC + struct.pack("<IIQ", N_FEATURES, RUN_NUMBER, numbers.size))
        for number, start, count in zip(numbers, starts, counts, strict=True):
            f.write(struct.pack("<II", int(number), int(count)))
            f.write(lanes[start : start + count].tobytes())
    return int(numbers.size)


def replay_inputs(run_file: Path) -> tuple[npt.NDArray[np.int64], npt.NDArray[np.integer]]:
    """Quantized inputs and lumisection numbers of the selected events, row-aligned."""
    sample = load_sample(run_file)
    inputs = load_inputs(run_file)
    if not np.array_equal(inputs.npv, sample.npv):
        msg = "AD inputs and the HT stream select different events"
        raise ValueError(msg)
    if sample.lumisection is None:
        msg = f"{run_file.name} has no lumisection numbers; a replay needs them"
        raise ValueError(msg)
    return q.inputs_to_int(q.quantize_inputs(inputs.features)), sample.lumisection


SYNTHETIC_LUMISECTIONS: Final = 400
SYNTHETIC_EVENTS_PER_LS: Final = 640
"""About the median of Run 283408 after the paper's selection (docs/data.md)."""
SYNTHETIC_SEED: Final = 20261210


def synthetic_replay(
    x_int: npt.NDArray[np.int64], npv: npt.NDArray[np.integer]
) -> tuple[npt.NDArray[np.int64], npt.NDArray[np.int64]]:
    """Resample the fixture's events into a run with a pileup ramp, for CI.

    Lumisection k draws its events with weight exp((1 - 2 u_k) npv / 20),
    u_k = k / (n - 1): early lumisections favour high-NPV events and late ones
    low-NPV events, as pileup falls through a fill. The fixture has too few
    events per lumisection to drive the controller; this keeps the real
    events and makes the rate drift. Seeded and deterministic.
    """
    rng = np.random.default_rng(SYNTHETIC_SEED)
    n = SYNTHETIC_LUMISECTIONS
    rows: list[npt.NDArray[np.int64]] = []
    for k in range(n):
        u = k / (n - 1)
        w = np.exp((1 - 2 * u) * npv.astype(np.float64) / 20.0)
        rows.append(rng.choice(npv.size, size=SYNTHETIC_EVENTS_PER_LS, p=w / w.sum()))
    picked = np.concatenate(rows)
    lumisection = np.repeat(np.arange(1, n + 1), SYNTHETIC_EVENTS_PER_LS)
    return x_int[picked], lumisection


def main(argv: list[str] | None = None) -> int:
    """Command-line entry point."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--data-dir", type=Path)
    parser.add_argument("--fixture-dir", type=Path, required=True)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--fixture-out", type=Path, required=True)
    parser.add_argument("--synthetic-out", type=Path)
    args = parser.parse_args(argv)

    x_fix, ls_fix = replay_inputs(args.fixture_dir / EVALUATION_RUN_FILE)
    n = write_replay(args.fixture_out, x_fix, ls_fix)
    print(f"wrote {args.fixture_out} ({n} lumisections)")
    if args.synthetic_out is not None:
        npv = x_fix[:, -1] >> q.INPUT_SCALE_BITS
        n = write_replay(args.synthetic_out, *synthetic_replay(x_fix, npv))
        print(f"wrote {args.synthetic_out} ({n} lumisections, synthetic pileup ramp)")
    if args.data_dir is not None and args.out is not None:
        n = write_replay(args.out, *replay_inputs(args.data_dir / EVALUATION_RUN_FILE))
        print(f"wrote {args.out} ({n} lumisections)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

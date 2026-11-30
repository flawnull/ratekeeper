"""Describe every HDF5 file in a directory: keys, shapes, dtypes, event counts, statistics.

Run through the Makefile: ``make inspect`` (full data, rewrites the schema
section of docs/data.md) or ``make inspect-fixture`` (committed fixture,
printed to stdout).
"""

import argparse
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final

import h5py
import hdf5plugin  # noqa: F401 (registers the Blosc filter the Zenodo files use)
import numpy as np
import numpy.typing as npt

from ratekeeper.lhc import ORBITS_PER_LS_LOG2

BEGIN_MARKER: Final = "<!-- BEGIN GENERATED SCHEMA: make inspect -->"
END_MARKER: Final = "<!-- END GENERATED SCHEMA -->"

# Datasets that carry per-event time in the CMS real-data files.
TIMING_KEYS: Final = ("run", "lumiBlock", "orbit", "bx")


@dataclass(frozen=True, slots=True)
class DatasetStats:
    """One dataset (column) of a file."""

    name: str
    shape: tuple[int, ...]
    dtype: str
    compression: str
    minimum: float
    maximum: float
    mean: float
    std: float
    zero_fraction: float
    n_nonfinite: int


@dataclass(frozen=True, slots=True)
class TimingSummary:
    """Per-event time information, for files that have run and lumisection numbers."""

    runs: tuple[int, ...]
    ls_first: int
    ls_last: int
    n_ls: int
    missing_ls: tuple[int, ...]
    events_per_ls_min: int
    events_per_ls_median: float
    events_per_ls_max: int
    sorted_by_orbit: bool
    ls_matches_orbit_fraction: float
    bx_min: int
    bx_max: int


@dataclass(frozen=True, slots=True)
class FileSummary:
    """Everything inspect reports about one file."""

    name: str
    size_bytes: int
    n_events: tuple[int, ...]
    """Distinct dataset lengths; one value when every column has the same length."""
    datasets: tuple[DatasetStats, ...]
    timing: TimingSummary | None


def _compression(ds: h5py.Dataset) -> str:
    plist = ds.id.get_create_plist()
    names = [plist.get_filter(i)[3].decode() for i in range(plist.get_nfilters())]
    return "+".join(names) or "none"


def _stats(name: str, ds: h5py.Dataset) -> DatasetStats:
    raw: npt.NDArray[Any] = ds[()]
    values = raw.astype(np.float64)
    finite = np.isfinite(values)
    good = values[finite]
    empty = good.size == 0
    return DatasetStats(
        name=name,
        shape=tuple(int(n) for n in ds.shape),
        dtype=str(ds.dtype),
        compression=_compression(ds),
        # min/max from the raw array, so uint64 event numbers stay exact
        minimum=float("nan") if empty else float(np.min(raw[finite])),
        maximum=float("nan") if empty else float(np.max(raw[finite])),
        mean=float("nan") if empty else float(np.mean(good)),
        std=float("nan") if empty else float(np.std(good)),
        zero_fraction=float(np.mean(values == 0)) if values.size else float("nan"),
        n_nonfinite=int(values.size - good.size),
    )


def timing_summary(
    run: npt.NDArray[np.integer],
    ls: npt.NDArray[np.integer],
    orbit: npt.NDArray[np.integer],
    bx: npt.NDArray[np.integer],
) -> TimingSummary:
    """Summarise run, lumisection, orbit and bunch-crossing columns."""
    present = np.unique(ls)
    full = np.arange(int(present.min()), int(present.max()) + 1)
    counts = np.bincount(ls)[present]
    # Vectorised ratekeeper.lhc.lumisection_of_orbit; the tests check they agree.
    predicted = (orbit.astype(np.int64) >> ORBITS_PER_LS_LOG2) + 1
    return TimingSummary(
        runs=tuple(int(r) for r in np.unique(run)),
        ls_first=int(present.min()),
        ls_last=int(present.max()),
        n_ls=int(present.size),
        missing_ls=tuple(int(x) for x in np.setdiff1d(full, present)),
        events_per_ls_min=int(counts.min()),
        events_per_ls_median=float(np.median(counts)),
        events_per_ls_max=int(counts.max()),
        sorted_by_orbit=bool(np.all(np.diff(orbit.astype(np.int64)) >= 0)),
        ls_matches_orbit_fraction=float(np.mean(predicted == ls)),
        bx_min=int(bx.min()),
        bx_max=int(bx.max()),
    )


def inspect_file(path: Path) -> FileSummary:
    """Read every dataset of one file, one column at a time."""
    datasets: list[DatasetStats] = []
    with h5py.File(path, "r") as f:
        names: list[str] = []
        f.visititems(lambda n, o: names.append(n) if isinstance(o, h5py.Dataset) else None)
        datasets.extend(_stats(name, f[name]) for name in sorted(names))
        timing = None
        if all(k in f for k in TIMING_KEYS):
            timing = timing_summary(*(f[k][()] for k in TIMING_KEYS))
    return FileSummary(
        name=path.name,
        size_bytes=path.stat().st_size,
        n_events=tuple(sorted({d.shape[0] for d in datasets})),
        datasets=tuple(datasets),
        timing=timing,
    )


def _g(x: float) -> str:
    return f"{x:.6g}"


def _ranges(values: tuple[int, ...]) -> str:
    if not values:
        return "none"
    parts: list[str] = []
    start = prev = values[0]
    for v in (*values[1:], None):
        if v is not None and v == prev + 1:
            prev = v
            continue
        parts.append(str(start) if start == prev else f"{start}-{prev}")
        if v is not None:
            start = prev = v
    return ", ".join(parts)


def render_file(s: FileSummary) -> str:
    """Markdown for one file."""
    events = ", ".join(f"{n:,}" for n in s.n_events)
    lines = [
        f"### `{s.name}`",
        "",
        f"{s.size_bytes / 1e6:.1f} MB, {len(s.datasets)} datasets, events: {events}.",
        "",
    ]
    if s.timing is not None:
        t = s.timing
        lines += [
            f"Per-event time: run {', '.join(map(str, t.runs))}, lumisections "
            f"{t.ls_first} to {t.ls_last} ({t.n_ls} present; missing: {_ranges(t.missing_ls)}). "
            f"Events per lumisection: min {t.events_per_ls_min}, median "
            f"{_g(t.events_per_ls_median)}, max {t.events_per_ls_max}. "
            f"Sorted by orbit: {'yes' if t.sorted_by_orbit else 'no'}. "
            f"`lumiBlock == lumisection_of_orbit(orbit)` for "
            f"{100 * t.ls_matches_orbit_fraction:.4g}% of events. "
            f"Bunch crossing range {t.bx_min} to {t.bx_max}.",
            "",
        ]
    lines += [
        "| Dataset | Shape | dtype | Filter | Min | Max | Mean | Std | Zero frac. | Non-finite |",
        "|---|---|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for d in s.datasets:
        shape = " x ".join(f"{n:,}" for n in d.shape)
        lines.append(
            f"| `{d.name}` | {shape} | {d.dtype} | {d.compression} | {_g(d.minimum)} "
            f"| {_g(d.maximum)} | {_g(d.mean)} | {_g(d.std)} | {d.zero_fraction:.3f} "
            f"| {d.n_nonfinite} |"
        )
    lines.append("")
    return "\n".join(lines)


def render(summaries: list[FileSummary]) -> str:
    """Markdown for every file, in name order."""
    return "\n".join(render_file(s) for s in sorted(summaries, key=lambda s: s.name))


def replace_generated_section(doc: str, generated: str) -> str:
    """Swap the text between the markers, leaving the hand-written parts alone."""
    start = doc.find(BEGIN_MARKER)
    end = doc.find(END_MARKER)
    if start < 0 or end < start:
        msg = f"document needs '{BEGIN_MARKER}' followed by '{END_MARKER}'"
        raise ValueError(msg)
    head = doc[: start + len(BEGIN_MARKER)]
    return f"{head}\n\n{generated.rstrip()}\n\n{doc[end:]}"


def main(argv: list[str] | None = None) -> int:
    """Command-line entry point."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--doc", type=Path, help="rewrite this file's generated section")
    args = parser.parse_args(argv)
    paths = sorted(args.data_dir.glob("*.h5"))
    if not paths:
        print(f"no .h5 files in {args.data_dir}", file=sys.stderr)
        return 1
    generated = render([inspect_file(p) for p in paths])
    if args.doc is None:
        print(generated)
    else:
        args.doc.write_text(replace_generated_section(args.doc.read_text(), generated))
    return 0


if __name__ == "__main__":
    sys.exit(main())

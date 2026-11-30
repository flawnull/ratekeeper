"""Build and verify tests/fixtures/: a small, seeded subsample of every dataset file.

CI never sees the full 1.5 GB dataset; every test that needs real data uses
this fixture. Run through the Makefile: ``make fixture`` rebuilds it from
data/, and the test suite verifies it against tests/fixtures/FIXTURE.json.

Each output file keeps every dataset of its source, with the same names and
dtypes. Datasets of equal length in one file are row-aligned in the source,
so they share one set of selected rows, kept in source order (the real-data
runs stay time-ordered).

Content hashes cover array values, not HDF5 bytes, so they do not depend on
the HDF5 library version that wrote the file.
"""

import argparse
import hashlib
import json
import sys
import zlib
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final

import h5py
import hdf5plugin  # noqa: F401 (registers the Blosc filter used by the source files)
import numpy as np
import numpy.typing as npt

from ratekeeper.data.manifest import read_manifest
from ratekeeper.provenance import content_hash

FIXTURE_SEED: Final = 17399948
"""Seed for row selection: the Zenodo record id, chosen before looking at any result."""

SCHEMA_VERSION: Final = 1
INDEX_NAME: Final = "FIXTURE.json"
MAX_TOTAL_BYTES: Final = 5_000_000
"""F2 gate: the committed fixture stays under 5 MB (docs/DESIGN.md, section 3)."""

DEFAULT_ROWS: Final = 2000
ROWS_PER_GROUP: Final = {
    # The real-data runs drive the rate and controller tests, so they get more rows.
    "data_Run_2016_283408_longest.h5": 6000,
    "data_Run_2016_283876.h5": 6000,
    "Trigger_food_Data.h5": 4000,
}

LICENCE_NOTE: Final = (
    "Derived from CMS 2016 Open Data as released in doi:10.5281/zenodo.17399948 "
    "(CC BY 4.0): a seeded random subset of rows of each dataset, otherwise unchanged. "
    "This file remains under CC BY 4.0. Not a CMS result."
)


class FixtureError(RuntimeError):
    """The fixture cannot be built or does not match its index."""


def select_rows(n_total: int, n_keep: int, file_name: str) -> npt.NDArray[np.int64]:
    """Pick ``n_keep`` distinct rows out of ``n_total``, sorted, reproducibly.

    The generator is seeded from FIXTURE_SEED, the file name and the column
    length, so each row-aligned group draws an independent, stable subset.
    """
    if n_keep >= n_total:
        return np.arange(n_total, dtype=np.int64)
    rng = np.random.default_rng([FIXTURE_SEED, zlib.crc32(file_name.encode()), n_total])
    return np.sort(rng.choice(n_total, size=n_keep, replace=False)).astype(np.int64)


def array_sha256(a: npt.NDArray[Any]) -> str:
    """SHA-256 of an array's values, little-endian, C order."""
    little = a.astype(a.dtype.newbyteorder("<"), copy=False)
    return hashlib.sha256(np.ascontiguousarray(little).tobytes()).hexdigest()


def _dataset_names(f: h5py.File) -> list[str]:
    names: list[str] = []
    f.visititems(lambda n, o: names.append(n) if isinstance(o, h5py.Dataset) else None)
    return sorted(names)


@dataclass(frozen=True, slots=True)
class FixtureFile:
    """Index entry for one fixture file."""

    file: str
    source_provenance_hash: str
    n_rows_source: dict[str, int]
    n_rows: dict[str, int]
    datasets: list[dict[str, Any]]

    def description(self) -> dict[str, Any]:
        """Return what the content hash covers."""
        return {
            "kind": "fixture_file",
            "file": self.file,
            "source": self.source_provenance_hash,
            "seed": FIXTURE_SEED,
            "datasets": self.datasets,
        }

    def to_json(self) -> dict[str, Any]:
        """Index entry, including its content hash."""
        return {
            "file": self.file,
            "source_provenance_hash": self.source_provenance_hash,
            "n_rows_source": self.n_rows_source,
            "n_rows": self.n_rows,
            "datasets": self.datasets,
            "content_hash": content_hash(self.description()),
        }


def describe_datasets(path: Path) -> list[dict[str, Any]]:
    """Name, dtype, shape and value hash of every dataset in a file."""
    with h5py.File(path, "r") as f:
        out: list[dict[str, Any]] = []
        for name in _dataset_names(f):
            a = f[name][()]
            out.append(
                {
                    "name": name,
                    "dtype": a.dtype.newbyteorder("<").str,
                    "shape": list(a.shape),
                    "sha256": array_sha256(a),
                }
            )
        return out


def subsample_file(src: Path, dst: Path, source_provenance_hash: str) -> FixtureFile:
    """Write the fixture version of one source file."""
    n_keep = ROWS_PER_GROUP.get(src.name, DEFAULT_ROWS)
    n_source: dict[str, int] = {}
    n_rows: dict[str, int] = {}
    with h5py.File(src, "r") as fin, h5py.File(dst, "w") as fout:
        names = _dataset_names(fin)
        rows_by_length: dict[int, npt.NDArray[np.int64]] = {}
        for name in names:
            ds = fin[name]
            length = int(ds.shape[0])
            if length not in rows_by_length:
                rows_by_length[length] = select_rows(length, n_keep, src.name)
            rows = rows_by_length[length]
            data = ds[()][rows]
            fout.create_dataset(
                name,
                data=data,
                compression="gzip",
                compression_opts=9,
                shuffle=True,
                track_times=False,
            )
            n_source[name] = length
            n_rows[name] = int(rows.size)
        fout.attrs["ratekeeper_fixture"] = json.dumps(
            {
                "source_file": src.name,
                "source_provenance_hash": source_provenance_hash,
                "seed": FIXTURE_SEED,
                "licence": LICENCE_NOTE,
            },
            sort_keys=True,
        )
    return FixtureFile(
        file=dst.name,
        source_provenance_hash=source_provenance_hash,
        n_rows_source=n_source,
        n_rows=n_rows,
        datasets=describe_datasets(dst),
    )


def build_index(files: list[FixtureFile], source_doi: str) -> dict[str, Any]:
    """Assemble the FIXTURE.json document."""
    entries = [f.to_json() for f in sorted(files, key=lambda f: f.file)]
    return {
        "schema_version": SCHEMA_VERSION,
        "seed": FIXTURE_SEED,
        "source_doi": source_doi,
        "licence": LICENCE_NOTE,
        "files": entries,
        "content_hash": content_hash(
            {"kind": "fixture", "files": [e["content_hash"] for e in entries]}
        ),
    }


def build_fixture(data_dir: Path, out_dir: Path) -> dict[str, Any]:
    """Rebuild every fixture file from the verified full dataset."""
    manifest = read_manifest(data_dir / "MANIFEST.json")
    if manifest is None:
        msg = f"no MANIFEST.json in {data_dir}; run `make data` first"
        raise FixtureError(msg)
    out_dir.mkdir(parents=True, exist_ok=True)
    files = [
        subsample_file(data_dir / e.file, out_dir / e.file, e.provenance_hash)
        for e in manifest.files
    ]
    index = build_index(files, manifest.doi)
    total = sum((out_dir / f.file).stat().st_size for f in files)
    if total >= MAX_TOTAL_BYTES:
        msg = f"fixture is {total} bytes, over the {MAX_TOTAL_BYTES}-byte limit"
        raise FixtureError(msg)
    (out_dir / INDEX_NAME).write_text(json.dumps(index, indent=2, sort_keys=True) + "\n")
    return index


def verify_fixture(out_dir: Path) -> list[str]:
    """Recompute every hash from the committed files; return the problems found."""
    index: dict[str, Any] = json.loads((out_dir / INDEX_NAME).read_text())
    problems: list[str] = []
    files: list[FixtureFile] = []
    for entry in index["files"]:
        path = out_dir / entry["file"]
        if not path.is_file():
            problems.append(f"{entry['file']}: missing")
            continue
        f = FixtureFile(
            file=entry["file"],
            source_provenance_hash=entry["source_provenance_hash"],
            n_rows_source=entry["n_rows_source"],
            n_rows=entry["n_rows"],
            datasets=describe_datasets(path),
        )
        if f.datasets != entry["datasets"]:
            problems.append(f"{entry['file']}: dataset contents differ from {INDEX_NAME}")
        files.append(f)
    if build_index(files, index["source_doi"]) != index:
        problems.append(f"{INDEX_NAME}: content hashes do not match the files")
    return problems


def main(argv: list[str] | None = None) -> int:
    """Command-line entry point."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    build = sub.add_parser("build", help="rebuild the fixture from data/")
    build.add_argument("--data-dir", type=Path, required=True)
    build.add_argument("--out", type=Path, required=True)
    verify = sub.add_parser("verify", help="check the fixture against its index")
    verify.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    if args.command == "build":
        index = build_fixture(args.data_dir, args.out)
        print(f"fixture content hash: {index['content_hash']}")
        return 0
    problems = verify_fixture(args.out)
    for p in problems:
        print(p, file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())

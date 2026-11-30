import json
from pathlib import Path

import h5py
import numpy as np

from ratekeeper.data.fixture import (
    INDEX_NAME,
    LICENCE_NOTE,
    MAX_TOTAL_BYTES,
    select_rows,
    verify_fixture,
)

FIXTURES = Path(__file__).resolve().parents[2] / "tests" / "fixtures"
GOLDEN_DATASETS = Path(__file__).resolve().parents[2] / "tests/golden/provenance/dataset_files.json"


def test_committed_fixture_matches_its_index() -> None:
    assert verify_fixture(FIXTURES) == []


def test_fixture_is_under_the_size_limit() -> None:
    total = sum(p.stat().st_size for p in FIXTURES.glob("*.h5"))
    assert 0 < total < MAX_TOTAL_BYTES


def test_fixture_covers_every_dataset_file() -> None:
    index = json.loads((FIXTURES / INDEX_NAME).read_text())
    golden = json.loads(GOLDEN_DATASETS.read_text())["cases"]
    expected = {c["description"]["file"]: c["content_hash"] for c in golden}
    assert {f["file"]: f["source_provenance_hash"] for f in index["files"]} == expected


def test_every_fixture_file_carries_its_licence() -> None:
    for path in FIXTURES.glob("*.h5"):
        with h5py.File(path) as f:
            meta = json.loads(f.attrs["ratekeeper_fixture"])
        assert meta["licence"] == LICENCE_NOTE
        assert meta["source_file"] == path.name


def test_select_rows_is_reproducible_sorted_and_distinct() -> None:
    a = select_rows(100_000, 500, "x.h5")
    assert np.array_equal(a, select_rows(100_000, 500, "x.h5"))
    assert np.all(np.diff(a) > 0)
    assert a.min() >= 0
    assert a.max() < 100_000


def test_select_rows_differs_by_file_and_length() -> None:
    a = select_rows(100_000, 500, "x.h5")
    assert not np.array_equal(a, select_rows(100_000, 500, "y.h5"))
    assert not np.array_equal(a, select_rows(100_001, 500, "x.h5"))


def test_select_rows_keeps_everything_when_asked_for_more() -> None:
    assert np.array_equal(select_rows(10, 50, "x.h5"), np.arange(10))

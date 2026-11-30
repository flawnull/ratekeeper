from pathlib import Path

import numpy as np
import pytest

from ratekeeper.data.inspect import (
    BEGIN_MARKER,
    END_MARKER,
    inspect_file,
    render,
    replace_generated_section,
    timing_summary,
)
from ratekeeper.lhc import ORBITS_PER_LS, lumisection_of_orbit

FIXTURES = Path(__file__).resolve().parents[2] / "tests" / "fixtures"
RUN_FILES = ("data_Run_2016_283408_longest.h5", "data_Run_2016_283876.h5")


def synthetic_run(ls_numbers: list[int]) -> tuple[np.ndarray, ...]:
    ls = np.array(ls_numbers, dtype=np.int32)
    orbit = ((ls.astype(np.int64) - 1) * ORBITS_PER_LS + 5).astype(np.int32)
    return np.full_like(ls, 283876), ls, orbit, np.ones_like(ls)


def test_timing_summary_counts_and_gaps() -> None:
    t = timing_summary(*synthetic_run([1, 1, 2, 5, 5, 5, 6]))
    assert t.runs == (283876,)
    assert (t.ls_first, t.ls_last, t.n_ls) == (1, 6, 4)
    assert t.missing_ls == (3, 4)
    assert (t.events_per_ls_min, t.events_per_ls_max) == (1, 3)
    assert t.sorted_by_orbit
    assert t.ls_matches_orbit_fraction == 1.0


def test_timing_summary_flags_inconsistent_orbits() -> None:
    run, ls, orbit, bx = synthetic_run([1, 2, 3, 4])
    ls[3] = 9  # lumisection number that disagrees with its orbit
    t = timing_summary(run, ls, orbit, bx)
    assert t.ls_matches_orbit_fraction == 0.75


def test_replace_generated_section_keeps_hand_written_text() -> None:
    doc = f"# Top\nkept\n{BEGIN_MARKER}\nold\n{END_MARKER}\ntail\n"
    out = replace_generated_section(doc, "new table")
    assert out.startswith("# Top\nkept\n")
    assert "new table" in out
    assert "old" not in out
    assert out.endswith(f"{END_MARKER}\ntail\n")


def test_replace_generated_section_needs_markers() -> None:
    with pytest.raises(ValueError, match="BEGIN GENERATED"):
        replace_generated_section("no markers", "x")


@pytest.mark.parametrize("path", sorted(FIXTURES.glob("*.h5")), ids=lambda p: p.name)
def test_inspect_runs_on_every_fixture_file(path: Path) -> None:
    s = inspect_file(path)
    assert s.datasets
    assert all(d.n_nonfinite == 0 for d in s.datasets)
    assert all(d.compression == "shuffle+deflate" for d in s.datasets)
    assert (s.timing is not None) == (path.name in RUN_FILES)


@pytest.mark.parametrize("name", RUN_FILES)
def test_fixture_runs_keep_consistent_event_time(name: str) -> None:
    # Fails if row selection ever broke the alignment between columns.
    t = inspect_file(FIXTURES / name).timing
    assert t is not None
    assert t.sorted_by_orbit
    assert t.ls_matches_orbit_fraction == 1.0
    assert (t.bx_min, t.bx_max) >= (1, 1)
    assert t.bx_max <= 3564


def test_vectorised_lumisection_matches_lhc_module() -> None:
    import h5py  # noqa: PLC0415

    with h5py.File(FIXTURES / RUN_FILES[1]) as f:
        orbit = f["orbit"][()]
        ls = f["lumiBlock"][()]
    assert all(lumisection_of_orbit(int(o)) == int(n) for o, n in zip(orbit, ls, strict=True))


def test_render_is_deterministic_and_sorted() -> None:
    summaries = [inspect_file(p) for p in sorted(FIXTURES.glob("*.h5"), reverse=True)]
    text = render(summaries)
    assert text == render(list(reversed(summaries)))
    headings = [line for line in text.splitlines() if line.startswith("### ")]
    assert headings == sorted(headings)

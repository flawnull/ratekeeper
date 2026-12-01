from pathlib import Path

import h5py
import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st

from ratekeeper.trigger.ht import scalar_ht_gev
from ratekeeper.trigger.stream import load_sample, match_by_npv

FIXTURES = Path(__file__).resolve().parents[2] / "tests" / "fixtures"
RUN = FIXTURES / "data_Run_2016_283408_longest.h5"


def test_load_run_applies_the_papers_selection() -> None:
    with h5py.File(RUN) as f:
        npv = f["PV_npvsGood"][()]
        pt = np.stack([f[f"j{i}Pt"][()] for i in range(8)])
        eta = np.stack([f[f"j{i}Eta"][()] for i in range(8)])
        ls = f["lumiBlock"][()]
    kept = np.flatnonzero(npv > 0)[1:]
    sample = load_sample(RUN)
    assert len(sample) == kept.size
    assert np.all(sample.npv > 0)
    assert np.array_equal(sample.ht_gev, scalar_ht_gev(pt, eta)[kept])
    assert sample.lumisection is not None
    assert np.array_equal(sample.lumisection, ls[kept])


def test_load_without_selection_keeps_every_event() -> None:
    with h5py.File(RUN) as f:
        n = f["PV_npvsGood"].shape[0]
    assert len(load_sample(RUN, drop_zero_npv=False, drop_first_event=False)) == n


def test_simulation_has_no_lumisection() -> None:
    assert load_sample(FIXTURES / "TT_1.h5").lumisection is None


def test_match_prefers_equal_npv_then_next_higher_then_largest() -> None:
    sample = np.array([3, 1, 5, 3, 9])
    rng = np.random.default_rng(0)
    rows = match_by_npv(np.array([3, 3, 3, 4, 10, 0]), sample, rng)
    matched = sample[rows]
    assert matched[:3].tolist() == [3, 3, 3]
    assert matched[3] == 5  # no 4: smallest larger NPV
    assert matched[4] == 9  # nothing larger: the largest
    assert matched[5] == 1  # nothing equal: the smallest larger


def test_match_is_reproducible_for_a_seed() -> None:
    sample = np.arange(1000) % 30
    target = np.arange(500) % 25
    a = match_by_npv(target, sample, np.random.default_rng(7))
    b = match_by_npv(target, sample, np.random.default_rng(7))
    assert np.array_equal(a, b)


def test_match_rejects_empty_sample() -> None:
    with pytest.raises(ValueError, match="empty"):
        match_by_npv(np.array([1]), np.array([], dtype=np.int64), np.random.default_rng(0))


@given(
    st.lists(st.integers(1, 40), min_size=1, max_size=200),
    st.lists(st.integers(1, 40), min_size=1, max_size=50),
    st.integers(0, 2**32 - 1),
)
def test_match_gives_equal_npv_whenever_one_exists(
    sample: list[int], target: list[int], seed: int
) -> None:
    s, t = np.array(sample), np.array(target)
    rows = match_by_npv(t, s, np.random.default_rng(seed))
    assert rows.shape == t.shape
    available = set(sample)
    for want, got in zip(t, s[rows], strict=True):
        if want in available:
            assert got == want
        else:
            assert got == min((v for v in available if v > want), default=max(available))

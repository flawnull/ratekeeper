from pathlib import Path

import numpy as np
import pytest

from ratekeeper.control.pd import HT_PD, PDState
from ratekeeper.control.replay import (
    FixedPolicy,
    PDPolicy,
    Stream,
    cumulative_efficiency,
    relative_efficiency,
    replay,
)
from ratekeeper.trigger.rates import batch_bounds, threshold_for_acceptance
from ratekeeper.trigger.stream import load_sample, match_by_npv

FIXTURES = Path(__file__).resolve().parents[2] / "tests" / "fixtures"


def test_fixed_menu_counts_rates_and_efficiencies() -> None:
    bkg = np.array([1.0, 5.0, 9.0, 2.0, 2.0, 2.0])
    sig = {"s": np.array([9.0, 9.0, 1.0, 9.0, 1.0, 1.0])}
    npv = np.array([30, 30, 30, 10, 10, 10])
    ls = np.array([1, 1, 2, 2, 3, 3])
    records = replay(Stream(bkg, sig, npv, ls), batch_bounds(6, 3), FixedPolicy(5.0))
    assert [r.background_rate_khz for r in records] == pytest.approx([40_000 * 2 / 3, 0.0])
    assert [r.signal_passed["s"] for r in records] == [2, 1]
    assert (records[1].lumisection_first, records[1].lumisection_last) == (2, 3)
    assert records[0].mean_npv == 30.0
    assert relative_efficiency(records, "s").tolist() == pytest.approx([1.0, 0.5])
    assert cumulative_efficiency(records, "s").tolist() == pytest.approx([2 / 3, 0.5])


def test_threshold_for_a_batch_depends_only_on_earlier_batches() -> None:
    rng = np.random.default_rng(1)
    bkg = rng.exponential(50.0, 4000)
    batches = batch_bounds(bkg.size, 500)
    ones = np.ones(4000, int)
    full = replay(Stream(bkg, {}, ones), batches, PDPolicy(HT_PD, PDState(200.0)))
    changed = bkg.copy()
    changed[2500:] = 0.0  # alter batches 5 onwards
    alt = replay(Stream(changed, {}, ones), batches, PDPolicy(HT_PD, PDState(200.0)))
    assert [r.threshold for r in full[:6]] == [r.threshold for r in alt[:6]]


def test_stream_columns_must_be_row_aligned() -> None:
    with pytest.raises(ValueError, match="signal 's'"):
        Stream(np.zeros(4), {"s": np.zeros(3)}, np.ones(4, int))
    with pytest.raises(ValueError, match="lumisection"):
        Stream(np.zeros(4), {}, np.ones(4, int), np.ones(5, int))


def test_end_to_end_on_fixture() -> None:
    bkg = load_sample(FIXTURES / "data_Run_2016_283408_longest.h5")
    sig = load_sample(FIXTURES / "TT_1.h5")
    tt = sig.ht_gev[match_by_npv(bkg.npv, sig.npv, np.random.default_rng(0))]
    # The fixture is a 0.3% subsample, so use small batches and a looser acceptance.
    threshold = threshold_for_acceptance(bkg.ht_gev[:1000], 0.05)
    batches = batch_bounds(len(bkg), 500)
    stream = Stream(bkg.ht_gev, {"tt": tt}, bkg.npv, bkg.lumisection)
    fixed = replay(stream, batches, FixedPolicy(threshold))
    policy = PDPolicy(HT_PD, PDState(threshold))
    pd = replay(stream, batches, policy)
    assert len(fixed) == len(pd) == len(batches)
    assert all(r.threshold == threshold for r in fixed)
    assert len({r.threshold for r in pd}) > 1
    assert policy.n_clamped == 0
    ls_first = [r.lumisection_first for r in pd if r.lumisection_first is not None]
    assert len(ls_first) == len(pd)
    assert ls_first == sorted(ls_first)

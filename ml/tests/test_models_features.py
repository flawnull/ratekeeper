import math
from pathlib import Path

import numpy as np
import pytest

from ratekeeper.models.evaluation import load_inputs
from ratekeeper.models.features import (
    ETA_SHIFT,
    MASKED_COORDINATE,
    N_FEATURES,
    N_JETS,
    PHI_SHIFT,
    ad_inputs,
)
from ratekeeper.trigger.stream import load_sample

FIXTURES = Path(__file__).resolve().parents[2] / "tests" / "fixtures"


def one_event(pts: list[float], etas: list[float], phis: list[float], npv: int) -> np.ndarray:
    pad = N_JETS - len(pts)
    pt = np.array([*pts, *([0.0] * pad)], dtype=np.float32).reshape(N_JETS, 1)
    eta = np.array([*etas, *([0.0] * pad)], dtype=np.float32).reshape(N_JETS, 1)
    phi = np.array([*phis, *([0.0] * pad)], dtype=np.float32).reshape(N_JETS, 1)
    return np.asarray(ad_inputs(pt, eta, phi, np.array([npv], dtype=np.int32))[0])


def test_layout_sorting_shifts_and_masking() -> None:
    # Stored order: 30 GeV central, 100 GeV forward (fails |eta| < 2.5), 50 GeV central.
    x = one_event([30.0, 100.0, 50.0], [0.5, 3.0, -1.0], [1.0, 2.0, 3.0], npv=17)
    assert x.shape == (N_FEATURES,)
    # Slot 0: the 100 GeV jet sorts first but is masked in place.
    assert x[0:3].tolist() == [MASKED_COORDINATE, MASKED_COORDINATE, 0.0]
    # Slot 1: 50 GeV jet, shifted coordinates.
    assert x[3:6] == pytest.approx([-1.0 + ETA_SHIFT, 3.0 + PHI_SHIFT, 50.0])
    # Slot 2: 30 GeV jet.
    assert x[6:9] == pytest.approx([0.5 + ETA_SHIFT, 1.0 + PHI_SHIFT, 30.0])
    # Empty slots are masked, NPV is the last column.
    assert x[9:24].tolist() == [MASKED_COORDINATE, MASKED_COORDINATE, 0.0] * 5
    assert x[24] == 17.0


def test_jets_at_20_gev_are_masked() -> None:
    x = one_event([20.0, 20.5], [0.0, 0.0], [0.0, 0.0], npv=1)
    assert x[2] == 20.5
    assert x[5] == 0.0


def test_tied_pt_keeps_stored_order() -> None:
    x = one_event([40.0, 40.0], [1.0, -1.0], [0.0, 0.0], npv=1)
    assert x[0] == pytest.approx(1.0 + ETA_SHIFT)
    assert x[3] == pytest.approx(-1.0 + ETA_SHIFT)


def test_phi_shift_is_pi() -> None:
    assert PHI_SHIFT == math.pi


def test_rejects_wrong_shapes() -> None:
    with pytest.raises(ValueError, match="expected"):
        ad_inputs(np.zeros((7, 2)), np.zeros((7, 2)), np.zeros((7, 2)), np.zeros(2, int))
    with pytest.raises(ValueError, match="same shape"):
        ad_inputs(np.zeros((8, 2)), np.zeros((8, 3)), np.zeros((8, 2)), np.zeros(2, int))


def test_fixture_inputs_match_the_ht_stream() -> None:
    path = FIXTURES / "data_Run_2016_283876.h5"
    inputs = load_inputs(path)
    sample = load_sample(path)
    assert inputs.features.shape == (len(sample), N_FEATURES)
    assert np.array_equal(inputs.npv, sample.npv)
    assert np.array_equal(inputs.ht_gev, sample.ht_gev)
    # HT equals the sum of the unmasked jet pT columns.
    pt_columns = inputs.features[:, 2:24:3]
    assert np.allclose(pt_columns.sum(axis=1), inputs.ht_gev)
    assert np.all(inputs.features[:, 24] > 0)

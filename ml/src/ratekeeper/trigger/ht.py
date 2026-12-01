"""The scalar sum of L1 jet transverse momenta, HT."""

from typing import Final

import numpy as np
import numpy.typing as npt

HT_JET_PT_MIN_GEV: Final = 20.0
"""Jets enter HT only above 20 GeV (arXiv:2601.08910, section 1, HT trigger definition)."""

HT_JET_ABS_ETA_MAX: Final = 2.5
"""Jets enter HT only within |eta| < 2.5 (same definition)."""


def scalar_ht_gev(
    jet_pt_gev: npt.NDArray[np.floating], jet_eta: npt.NDArray[np.floating]
) -> npt.NDArray[np.float32]:
    """HT per event from per-jet arrays of shape (n_jets, n_events).

    The stored ``ht`` column of the Zenodo files is a different quantity (it
    is not the sum of the stored jets; docs/data.md), so HT is recomputed
    here from the paper's definition. Jet pT values are multiples of 0.5 GeV,
    so the float32 sum is exact.
    """
    if jet_pt_gev.shape != jet_eta.shape:
        msg = f"pt shape {jet_pt_gev.shape} != eta shape {jet_eta.shape}"
        raise ValueError(msg)
    selected = (jet_pt_gev > HT_JET_PT_MIN_GEV) & (np.abs(jet_eta) < HT_JET_ABS_ETA_MAX)
    return np.sum(np.where(selected, jet_pt_gev, 0.0), axis=0, dtype=np.float32)

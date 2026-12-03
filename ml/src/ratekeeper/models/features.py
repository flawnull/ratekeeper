"""The autoencoder's 25 inputs per event (arXiv:2601.08910, section 3.1).

Eight jets times (eta, phi, pT) plus NPV. The paper gives the content but
not the encoding; the encoding below follows the authors' data reader
(SampleProcessing/ae/data.py, process_h5_file_Data):

- jets sorted by pT, highest first;
- a jet that fails the HT selection (pT > 20 GeV, |eta| < 2.5), or is an
  empty slot, is masked to eta = phi = -1 and pT = 0, in the slot its raw pT
  sorted it into;
- eta is shifted by +5 and phi by +pi, so kept jets have positive coordinates;
- no normalisation: pT stays in GeV and NPV is the raw vertex count.

Sorting is stable, so jets with equal pT keep their stored order. The
authors' per-event argsort is not stable, so tied jets can be in a
different order there; docs/RESULTS.md records this.
"""

import math
from typing import Final

import numpy as np
import numpy.typing as npt

from ratekeeper.trigger.ht import HT_JET_ABS_ETA_MAX, HT_JET_PT_MIN_GEV

N_JETS: Final = 8
FEATURES_PER_JET: Final = 3
N_FEATURES: Final = N_JETS * FEATURES_PER_JET + 1

ETA_SHIFT: Final = 5.0
"""Added to eta so kept jets are positive (authors' data reader)."""

PHI_SHIFT: Final = math.pi
"""Added to phi (authors' data reader). The files already store phi in [0, 2 pi)."""

MASKED_COORDINATE: Final = -1.0
"""eta and phi of a masked jet. A ReLU output can never reach it (see docs/RESULTS.md)."""


def ad_inputs(
    jet_pt_gev: npt.NDArray[np.floating],
    jet_eta: npt.NDArray[np.floating],
    jet_phi: npt.NDArray[np.floating],
    npv: npt.NDArray[np.integer],
) -> npt.NDArray[np.float32]:
    """Build the (n_events, 25) input matrix from (N_JETS, n_events) jet arrays.

    Column order: jet 0 (eta, phi, pT), jet 1 (eta, phi, pT), ..., jet 7, NPV.
    """
    if not jet_pt_gev.shape == jet_eta.shape == jet_phi.shape:
        msg = "jet pt, eta and phi must have the same shape"
        raise ValueError(msg)
    if jet_pt_gev.shape != (N_JETS, npv.size):
        msg = f"jet arrays have shape {jet_pt_gev.shape}, expected {(N_JETS, npv.size)}"
        raise ValueError(msg)
    order = np.argsort(-jet_pt_gev, axis=0, kind="stable")
    pt = np.take_along_axis(jet_pt_gev, order, axis=0)
    eta = np.take_along_axis(jet_eta, order, axis=0)
    phi = np.take_along_axis(jet_phi, order, axis=0)
    kept = (pt > HT_JET_PT_MIN_GEV) & (np.abs(eta) < HT_JET_ABS_ETA_MAX)
    per_jet = np.stack(
        [
            np.where(kept, eta + ETA_SHIFT, MASKED_COORDINATE),
            np.where(kept, phi + PHI_SHIFT, MASKED_COORDINATE),
            np.where(kept, pt, 0.0),
        ],
        axis=-1,
    )  # (N_JETS, n_events, 3)
    jets = per_jet.transpose(1, 0, 2).reshape(npv.size, N_JETS * FEATURES_PER_JET)
    return np.concatenate([jets, npv.reshape(-1, 1)], axis=1).astype(np.float32)

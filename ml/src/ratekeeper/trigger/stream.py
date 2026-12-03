"""Event streams for the real-data study: run 283408 plus NPV-matched signal.

The paper evaluates the controller on Run 283408 (section 8.1). Signal
efficiency on data comes from simulated samples, with "each data event
randomly matched to signal events with the same NPV" (section 2). This module
builds both, from the raw Zenodo files, with our own code.

Two selections come from the authors' code, not the paper text, and are
needed to reproduce the paper's event stream exactly (checked against
``Trigger_food_Data.h5``, which they produced): events with NPV = 0 are
dropped, and so is the first remaining event. Both are on by default and
recorded as open questions in docs/RESULTS.md.
"""

from dataclasses import dataclass
from pathlib import Path

import h5py
import hdf5plugin  # noqa: F401 (registers the Blosc filter the Zenodo files use)
import numpy as np
import numpy.typing as npt

from ratekeeper.trigger.ht import scalar_ht_gev

N_JETS = 8


@dataclass(frozen=True, slots=True)
class EventSample:
    """Per-event NPV and HT, in stream order, plus lumisection when the file has it."""

    npv: npt.NDArray[np.int32]
    ht_gev: npt.NDArray[np.float32]
    lumisection: npt.NDArray[np.int32] | None

    def __len__(self) -> int:
        """Return the number of events."""
        return int(self.npv.size)

    def take(self, rows: npt.NDArray[np.int64]) -> "EventSample":
        """Return the given rows, in the given order."""
        ls = None if self.lumisection is None else self.lumisection[rows]
        return EventSample(self.npv[rows], self.ht_gev[rows], ls)


@dataclass(frozen=True, slots=True)
class RawEvents:
    """Jets, NPV and (for real data) lumisection of every event in a file, unselected.

    Jet arrays have shape (N_JETS, n_events).
    """

    jet_pt_gev: npt.NDArray[np.float32]
    jet_eta: npt.NDArray[np.float32]
    jet_phi: npt.NDArray[np.float32]
    npv: npt.NDArray[np.int32]
    lumisection: npt.NDArray[np.int32] | None


def read_events(path: Path) -> RawEvents:
    """Read the per-event columns the trigger studies use.

    NPV is the integer ``PV_npvsGood``: the matching below needs equal values
    in data and simulation, and data has no smeared copy.
    """
    with h5py.File(path, "r") as f:
        return RawEvents(
            jet_pt_gev=np.stack([f[f"j{i}Pt"][()] for i in range(N_JETS)]),
            jet_eta=np.stack([f[f"j{i}Eta"][()] for i in range(N_JETS)]),
            jet_phi=np.stack([f[f"j{i}Phi"][()] for i in range(N_JETS)]),
            npv=f["PV_npvsGood"][()].astype(np.int32),
            lumisection=f["lumiBlock"][()].astype(np.int32) if "lumiBlock" in f else None,
        )


def selected_rows(
    npv: npt.NDArray[np.integer], drop_zero_npv: bool = True, drop_first_event: bool = True
) -> npt.NDArray[np.int64]:
    """Rows kept by the paper's event selection (see the module docstring)."""
    rows = np.arange(npv.size, dtype=np.int64)
    if drop_zero_npv:
        rows = rows[npv[rows] > 0]
    if drop_first_event:
        rows = rows[1:]
    return rows


def load_sample(
    path: Path, drop_zero_npv: bool = True, drop_first_event: bool = True
) -> EventSample:
    """Read a file, compute HT, and apply the event selection."""
    raw = read_events(path)
    sample = EventSample(raw.npv, scalar_ht_gev(raw.jet_pt_gev, raw.jet_eta), raw.lumisection)
    return sample.take(selected_rows(raw.npv, drop_zero_npv, drop_first_event))


def match_by_npv(
    target_npv: npt.NDArray[np.integer],
    sample_npv: npt.NDArray[np.integer],
    rng: np.random.Generator,
) -> npt.NDArray[np.int64]:
    """For each target event, draw a random sample event with the same NPV.

    Returns row indices into the sample, one per target event, drawn with
    replacement. When no sample event has that NPV, the event with the
    smallest larger NPV is used, and the largest NPV if there is none; this
    affects 4 of 1.66 million events in run 283408.
    """
    if sample_npv.size == 0:
        msg = "cannot match against an empty sample"
        raise ValueError(msg)
    order = np.argsort(sample_npv, kind="stable")
    sorted_npv = sample_npv[order]
    lo = np.searchsorted(sorted_npv, target_npv, side="left")
    hi = np.searchsorted(sorted_npv, target_npv, side="right")
    width = hi - lo
    pick = lo + np.floor(rng.random(target_npv.size) * np.maximum(width, 1)).astype(np.int64)
    pick = np.minimum(pick, sorted_npv.size - 1)
    return np.asarray(order[pick], dtype=np.int64)

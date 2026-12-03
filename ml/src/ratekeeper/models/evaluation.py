"""Build model inputs for a file, and compare two models' scores on the same events."""

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt

from ratekeeper.models.features import ad_inputs
from ratekeeper.trigger.ht import scalar_ht_gev
from ratekeeper.trigger.rates import TARGET_ACCEPTANCE, pass_fraction, threshold_for_acceptance
from ratekeeper.trigger.stream import read_events, selected_rows

QUANTILES_PERCENT = (50.0, 90.0, 99.0, 99.75, 99.9)


@dataclass(frozen=True, slots=True)
class Inputs:
    """Features, HT and NPV of the selected events of one file, row-aligned."""

    features: npt.NDArray[np.float32]
    ht_gev: npt.NDArray[np.float32]
    npv: npt.NDArray[np.int32]


def load_inputs(path: Path) -> Inputs:
    """Read a file, apply the paper's event selection, and build AD inputs and HT."""
    raw = read_events(path)
    rows = selected_rows(raw.npv)
    pt, eta, phi = raw.jet_pt_gev[:, rows], raw.jet_eta[:, rows], raw.jet_phi[:, rows]
    npv = raw.npv[rows]
    return Inputs(ad_inputs(pt, eta, phi, npv), scalar_ht_gev(pt, eta), npv)


def ranks(x: npt.NDArray[np.floating]) -> npt.NDArray[np.int64]:
    """Rank of each value, 0 for the smallest; ties broken by position."""
    return np.argsort(np.argsort(x, kind="stable"), kind="stable").astype(np.int64)


def rank_correlation(a: npt.NDArray[np.floating], b: npt.NDArray[np.floating]) -> float:
    """Spearman rank correlation."""
    return float(np.corrcoef(ranks(a), ranks(b))[0, 1])


def top_overlap(
    a: npt.NDArray[np.floating], b: npt.NDArray[np.floating], fraction: float = TARGET_ACCEPTANCE
) -> float:
    """Fraction of the top ``fraction`` of events by ``a`` that are also in the top by ``b``.

    At the trigger's acceptance, this is the share of accepted events the two
    models agree on.
    """
    k = max(1, round(fraction * a.size))
    return float(np.intersect1d(np.argsort(a)[-k:], np.argsort(b)[-k:]).size / k)


def compare_scores(
    ours: dict[str, npt.NDArray[np.float32]],
    paper: dict[str, npt.NDArray[np.float32]],
    signals: tuple[str, ...],
    background_ht_gev: npt.NDArray[np.floating] | None = None,
) -> dict[str, Any]:
    """Event-level and distribution-level agreement on the same background events.

    ``ours`` and ``paper`` map "background" and each signal name to scores.
    Signal efficiency is taken at each model's own 0.25% background cut. With
    ``background_ht_gev``, also reports how closely each score follows HT.
    """
    a, b = ours["background"], paper["background"]
    cut_a, cut_b = threshold_for_acceptance(a), threshold_for_acceptance(b)
    out: dict[str, Any] = {
        "background_events": int(a.size),
        "rank_correlation": rank_correlation(a, b),
        "top_quarter_percent_overlap": top_overlap(a, b),
        "quantiles_ours": {str(q): float(np.percentile(a, q)) for q in QUANTILES_PERCENT},
        "quantiles_paper": {str(q): float(np.percentile(b, q)) for q in QUANTILES_PERCENT},
        "signal_efficiency_at_quarter_percent": {
            name: {
                "ours": pass_fraction(ours[name], cut_a),
                "paper": pass_fraction(paper[name], cut_b),
            }
            for name in signals
        },
    }
    if background_ht_gev is not None:
        out["rank_correlation_with_ht"] = {
            "ours": rank_correlation(a, background_ht_gev),
            "paper": rank_correlation(b, background_ht_gev),
        }
    return out

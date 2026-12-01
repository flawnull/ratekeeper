"""Replay a background stream batch by batch under a fixed or PD-controlled menu.

For each batch the replay applies the current threshold to the background and
to the NPV-matched signal events of the same rows, records rates and
efficiencies, and then lets the policy choose the next threshold. The
threshold used for a batch depends only on earlier batches.
"""

from dataclasses import dataclass, field
from typing import Protocol

import numpy as np
import numpy.typing as npt

from ratekeeper.control.pd import PDConfig, PDState, pd_step
from ratekeeper.trigger.rates import pass_fraction, rate_khz


class ThresholdPolicy(Protocol):
    """Chooses the threshold for the next batch."""

    def threshold(self) -> float:
        """Threshold to apply to the next batch."""
        ...

    def observe(self, background_fraction: float) -> None:
        """Learn from the batch just processed."""
        ...


@dataclass
class FixedPolicy:
    """A constant menu."""

    value: float

    def threshold(self) -> float:
        """Return the constant threshold."""
        return self.value

    def observe(self, background_fraction: float) -> None:
        """Ignore the observation; a fixed menu never changes."""


@dataclass
class PDPolicy:
    """A menu steered by the PD controller."""

    config: PDConfig
    state: PDState
    n_clamped: int = 0

    def threshold(self) -> float:
        """Return the controller's current threshold."""
        return self.state.threshold

    def observe(self, background_fraction: float) -> None:
        """Feed the batch acceptance, in percent, to the controller."""
        step = pd_step(self.config, self.state, 100.0 * background_fraction)
        self.state = step.state
        self.n_clamped += int(step.clamped)


@dataclass(frozen=True, slots=True)
class Stream:
    """Row-aligned columns of one event stream."""

    background: npt.NDArray[np.floating]
    signals: dict[str, npt.NDArray[np.floating]]
    npv: npt.NDArray[np.integer]
    lumisection: npt.NDArray[np.integer] | None = None

    def __post_init__(self) -> None:
        """Check that every column has one entry per background event."""
        columns = {"npv": self.npv, **{f"signal {k!r}": v for k, v in self.signals.items()}}
        if self.lumisection is not None:
            columns["lumisection"] = self.lumisection
        for name, values in columns.items():
            if values.shape != self.background.shape:
                msg = f"{name} has shape {values.shape}, background {self.background.shape}"
                raise ValueError(msg)


@dataclass(frozen=True, slots=True)
class BatchRecord:
    """What a rate monitor would show for one batch."""

    index: int
    first_event: int
    n_events: int
    threshold: float
    background_rate_khz: float
    mean_npv: float
    lumisection_first: int | None
    lumisection_last: int | None
    signal_efficiency: dict[str, float] = field(default_factory=dict)
    signal_passed: dict[str, int] = field(default_factory=dict)


def replay(
    stream: Stream, batches: list[tuple[int, int]], policy: ThresholdPolicy
) -> list[BatchRecord]:
    """Run the policy over the batches of the stream."""
    background, signals, npv, lumisection = (
        stream.background,
        stream.signals,
        stream.npv,
        stream.lumisection,
    )
    records: list[BatchRecord] = []
    for index, (start, stop) in enumerate(batches):
        threshold = policy.threshold()
        bkg_fraction = pass_fraction(background[start:stop], threshold)
        passed = {
            name: int(np.count_nonzero(values[start:stop] >= threshold))
            for name, values in signals.items()
        }
        n = stop - start
        records.append(
            BatchRecord(
                index=index,
                first_event=start,
                n_events=n,
                threshold=threshold,
                background_rate_khz=rate_khz(bkg_fraction),
                mean_npv=float(np.mean(npv[start:stop])),
                lumisection_first=None if lumisection is None else int(lumisection[start]),
                lumisection_last=None if lumisection is None else int(lumisection[stop - 1]),
                signal_efficiency={k: v / n for k, v in passed.items()},
                signal_passed=passed,
            )
        )
        policy.observe(bkg_fraction)
    return records


def relative_efficiency(records: list[BatchRecord], signal: str) -> npt.NDArray[np.float64]:
    """Instantaneous efficiency divided by the first batch's: epsilon(t) / epsilon(t0)."""
    eff = np.array([r.signal_efficiency[signal] for r in records], dtype=np.float64)
    return np.asarray(eff / eff[0], dtype=np.float64)


def cumulative_efficiency(records: list[BatchRecord], signal: str) -> npt.NDArray[np.float64]:
    """Fraction of all signal events so far that passed (paper section 4)."""
    passed = np.cumsum([r.signal_passed[signal] for r in records])
    seen = np.cumsum([r.n_events for r in records])
    return np.asarray(passed / seen, dtype=np.float64)

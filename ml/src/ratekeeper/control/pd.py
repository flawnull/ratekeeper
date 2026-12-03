"""Proportional-derivative threshold controller (arXiv:2601.08910, section 5).

After each batch the controller compares the observed background acceptance
with the target and moves the threshold:

    e_n = a_n - a_target                              (percentage points)
    u_{n+1} = u_n + Kp * e_n + Kd * (e_n - e_{n-1})   (e_{-1} = 0)

A rate above target gives e_n > 0 and raises the threshold. The paper writes
the general PID form and drops the integral term (section 5). It gives no
numeric gains ("obtained from grid searches") and no units for e; the values
and units below were checked against the authors' code (controllers.py,
commit db3f0dc): acceptance in percent, Kp = 100 and Kd = 5 for HT.

ratekeeper adds two safeguards the paper does not have: the threshold is
clamped to [threshold_min, threshold_max], and one step may move it by at most
max_step. The reproduction sets both wide enough never to bind and checks
that they did not.
"""

import math
from dataclasses import dataclass
from typing import Final

TARGET_ACCEPTANCE_PERCENT: Final = 0.25
"""100 kHz out of 40 MHz (paper sections 4 and 8.1)."""


@dataclass(frozen=True, slots=True)
class PDConfig:
    """Gains, target and safeguards. Thresholds are in the trigger variable's unit."""

    kp_per_percent: float
    kd_per_percent: float
    target_percent: float
    threshold_min: float
    threshold_max: float
    max_step: float = math.inf
    """Largest change per step. Exact up to rounding of ``threshold + step``, which can
    exceed it by one ulp of the threshold (3.6e-15 at 16). Firmware thresholds are
    integers in LSB units, where the limit is exact."""

    def __post_init__(self) -> None:
        """Reject configurations that would make the safeguards meaningless."""
        if not self.threshold_min <= self.threshold_max:
            msg = f"threshold_min {self.threshold_min} > threshold_max {self.threshold_max}"
            raise ValueError(msg)
        if not self.max_step > 0:
            msg = f"max_step must be positive, got {self.max_step}"
            raise ValueError(msg)


HT_PD: Final = PDConfig(
    kp_per_percent=100.0,  # GeV per percentage point; authors' PD_controller1
    kd_per_percent=5.0,  # GeV per percentage point; authors' PD_controller1
    target_percent=TARGET_ACCEPTANCE_PERCENT,
    threshold_min=0.0,
    threshold_max=8 * 1023.5,  # eight jets at the 1023.5 GeV L1 pT ceiling (docs/data.md)
)
"""HT path controller as used for the paper's Figs. 13a and 25a."""


@dataclass(frozen=True, slots=True)
class PDState:
    """Threshold for the next batch and the error seen in the last one."""

    threshold: float
    previous_error_percent: float = 0.0


@dataclass(frozen=True, slots=True)
class PDStep:
    """One controller update, with whether a safeguard changed it."""

    state: PDState
    error_percent: float
    unclamped_threshold: float
    clamped: bool


def pd_step(config: PDConfig, state: PDState, observed_percent: float) -> PDStep:
    """Update the threshold from one batch's observed background acceptance."""
    if not math.isfinite(observed_percent):
        msg = f"observed acceptance must be finite, got {observed_percent}"
        raise ValueError(msg)
    error = observed_percent - config.target_percent
    change = config.kp_per_percent * error + config.kd_per_percent * (
        error - state.previous_error_percent
    )
    unclamped = state.threshold + change
    limited = state.threshold + max(-config.max_step, min(config.max_step, change))
    new = max(config.threshold_min, min(config.threshold_max, limited))
    return PDStep(
        state=PDState(threshold=new, previous_error_percent=error),
        error_percent=error,
        unclamped_threshold=unclamped,
        clamped=new != unclamped,
    )


AD_PD: Final = PDConfig(
    kp_per_percent=80.0,  # score units per percentage point; see the docstring below
    kd_per_percent=0.0,  # authors' PD_controller2
    target_percent=TARGET_ACCEPTANCE_PERCENT,
    threshold_min=0.0,  # the score is a mean squared error
    threshold_max=math.inf,
)
"""AD path controller for reproducing the paper's Figs. 25b and 27b.

The authors' committed code sets Kp = 15, with the comment "SH uses 80 for
v2". Replaying their published scores, Kp = 15 leaves the rate at 77.5 kHz
on average, while Kp = 80 gives 94.5 kHz and efficiency curves close to the
published figures, which show the rate near 100 kHz. docs/RESULTS.md has the
comparison. The gain is in units of the anomaly score, so it only transfers
to a model whose scores have the same scale.
"""

AD_PD_COMMITTED_GAIN: Final = 15.0
"""Kp in the authors' committed PD_controller2, kept for the comparison above."""

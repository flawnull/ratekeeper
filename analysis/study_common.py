"""Shared inputs for the threshold studies (W4 studies 3 and 4).

Both studies score Run 283408 with the hardware scorer's own integer
reference, reading the committed spec (rtl/generated/qae_score/spec.json),
so every score is bit for bit what the RTL computes (docs/RESULTS.md, F6).
They also simulate the supervisor's controller exactly as
supervisor/internal/control/pd.go implements it: an integer threshold in
score units, a step of round(Kp x error), and a slew limit.
"""

import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Final

import numpy as np
import numpy.typing as npt

from ratekeeper.models import quantized as q
from ratekeeper.models.evaluation import load_inputs
from ratekeeper.reproduction import EVALUATION_RUN_FILE
from ratekeeper.trigger.stream import load_sample

REPO: Final = Path(__file__).resolve().parents[1]
SPEC: Final = REPO / "rtl" / "generated" / "qae_score" / "spec.json"

BUNCH_CLOCK_HZ: Final = 40_078_900.0
"""Rates are accept fraction x the bunch clock, as in closed_loop.py."""
BX_PER_LS: Final = 934_281_216
"""Bunch crossings per lumisection: 3564 x 2^18 (tests/golden/lhc_constants.json)."""
TARGET_PERCENT: Final = 0.25
BAND_HZ: Final = (90e3, 110e3)

KP_UNITS_PER_PERCENT: Final = 80 * 25
"""control.ADConfig: Kp = 80 MSE units per percentage point, 25 score units per MSE unit."""
MAX_STEP_UNITS: Final = 1000
"""control.ADConfig.MaxStep."""
BAND_PERCENT: Final = (0.225, 0.275)
CERTAINTY: Final = 9.21
"""control.BandLowPercent, BandHighPercent and certainty: when to act before the window is full."""
INITIAL_THRESHOLD: Final = 2743
"""The fixed menu's threshold in score units, as the closed loop starts from
(--initial-threshold in e2e/full/*.yaml)."""

NOISE_ETA_PLUS_5: Final = 160 / 2**q.INPUT_SCALE_BITS
NOISE_PHI_PLUS_PI: Final = 101 / 2**q.INPUT_SCALE_BITS
"""The noisy tower's position in the input format, as l1emu's add_noise_jet uses (eta 0)."""
N_JETS: Final = 8
JET_FIELDS: Final = 3


@dataclass(frozen=True)
class ScoredRun:
    """Run 283408's selected events, scored by the hardware scorer."""

    features: npt.NDArray[np.float32]
    score: npt.NDArray[np.int64]
    lumisection: npt.NDArray[np.int64]


def load_spec() -> dict[str, object]:
    """Read the committed scorer spec."""
    spec: dict[str, object] = json.loads(SPEC.read_text())
    return spec


def score(spec: dict[str, object], features: npt.NDArray[np.floating]) -> npt.NDArray[np.int64]:
    """Integer anomaly scores, exactly as the RTL computes them."""
    return q.integer_forward(spec, q.inputs_to_int(q.quantize_inputs(features)))[1]


def load_run(data_dir: Path, spec: dict[str, object]) -> ScoredRun:
    """Score every selected event of Run 283408 and attach its lumisection."""
    inputs = load_inputs(data_dir / EVALUATION_RUN_FILE)
    sample = load_sample(data_dir / EVALUATION_RUN_FILE)
    if not np.array_equal(inputs.npv, sample.npv):
        msg = "AD inputs and the event stream select different events"
        raise ValueError(msg)
    if sample.lumisection is None:
        msg = "the evaluation run has no lumisection numbers"
        raise ValueError(msg)
    return ScoredRun(
        features=inputs.features,
        score=score(spec, inputs.features),
        lumisection=np.asarray(sample.lumisection, dtype=np.int64),
    )


def add_noise_jet(features: npt.NDArray[np.floating], pt_gev: float) -> npt.NDArray[np.float32]:
    """Every event with one more jet of pt_gev from the noisy tower, in pT order.

    The ninth jet, the softest, falls out, as in l1emu's add_noise_jet.
    """
    x = np.array(features, dtype=np.float32, copy=True)
    n = x.shape[0]
    jets = x[:, : N_JETS * JET_FIELDS].reshape(n, N_JETS, JET_FIELDS)
    noise = np.array([NOISE_ETA_PLUS_5, NOISE_PHI_PLUS_PI, pt_gev], dtype=np.float32)
    all_jets = np.concatenate([jets, np.broadcast_to(noise, (n, 1, JET_FIELDS))], axis=1)
    order = np.argsort(-all_jets[:, :, 2], axis=1, kind="stable")
    all_jets = np.take_along_axis(all_jets, order[:, :, None], axis=1)[:, :N_JETS]
    x[:, : N_JETS * JET_FIELDS] = all_jets.reshape(n, N_JETS * JET_FIELDS)
    return x


def go_round(x: float) -> int:
    """Round half away from zero, as Go's math.Round (Python's round() rounds half to even)."""
    return int(math.copysign(math.floor(abs(x) + 0.5), x))


def out_of_band(events: float, accepts: float) -> bool:
    """Whether the accepts cannot be a fluctuation of a rate inside the band (control.OutOfBand)."""
    low, high = (events * edge / 100 for edge in BAND_PERCENT)
    if low <= accepts <= high:
        return False
    mu = high if accepts > high else low
    log_term = accepts * math.log(accepts / mu) if accepts > 0 else 0.0
    return log_term - accepts + mu > CERTAINTY


def pd_step(
    threshold: int,
    observed_percent: float,
    grid: int = 1,
    kp_units_per_percent: float = KP_UNITS_PER_PERCENT,
) -> int:
    """One controller update, as control.Update with ADConfig, on a grid of `grid` score units.

    With grid > 1 the trigger compares only the score's upper bits, so the
    supervisor works in units of `grid`: the gain and slew limit scale down
    and the step is rounded to whole grid units.
    """
    error = observed_percent - TARGET_PERCENT
    step = go_round(kp_units_per_percent / grid * error)
    limit = max(1, MAX_STEP_UNITS // grid)
    step = max(-limit, min(limit, step))
    return max(1, threshold + step)

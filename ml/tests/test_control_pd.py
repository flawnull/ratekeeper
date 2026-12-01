import math

import pytest
from hypothesis import example, given
from hypothesis import strategies as st

from ratekeeper.control.pd import HT_PD, PDConfig, PDState, pd_step


def config(**kw: float) -> PDConfig:
    base = {
        "kp_per_percent": 100.0,
        "kd_per_percent": 5.0,
        "target_percent": 0.25,
        "threshold_min": 0.0,
        "threshold_max": 1000.0,
    }
    return PDConfig(**{**base, **kw})


def test_one_step_by_hand() -> None:
    # e = 0.30 - 0.25 = 0.05; change = 100 * 0.05 + 5 * (0.05 - 0) = 5.25
    step = pd_step(config(), PDState(threshold=200.0), observed_percent=0.30)
    assert step.error_percent == pytest.approx(0.05)
    assert step.state.threshold == pytest.approx(205.25)
    assert step.state.previous_error_percent == pytest.approx(0.05)
    assert not step.clamped
    # On target next batch: e = 0, derivative term 5 * (0 - 0.05) = -0.25
    again = pd_step(config(), step.state, observed_percent=0.25)
    assert again.state.threshold == pytest.approx(205.0)


def test_rate_above_target_raises_threshold() -> None:
    assert pd_step(HT_PD, PDState(200.0), 0.5).state.threshold > 200.0
    assert pd_step(HT_PD, PDState(200.0), 0.1).state.threshold < 200.0


def test_slew_limit_and_clamp_report_activation() -> None:
    step = pd_step(config(max_step=1.0), PDState(200.0), observed_percent=5.0)
    assert step.state.threshold == 201.0
    assert step.clamped
    low = pd_step(config(), PDState(1.0), observed_percent=0.0)
    assert low.state.threshold == 0.0
    assert low.clamped


@pytest.mark.parametrize(
    "kw", [{"threshold_min": 10.0, "threshold_max": 5.0}, {"max_step": 0.0}, {"max_step": -1.0}]
)
def test_config_rejects_meaningless_safeguards(kw: dict[str, float]) -> None:
    with pytest.raises(ValueError, match=r"threshold_min|max_step"):
        config(**kw)


@pytest.mark.parametrize("bad", [math.nan, math.inf])
def test_step_rejects_non_finite_observation(bad: float) -> None:
    with pytest.raises(ValueError, match="finite"):
        pd_step(config(), PDState(100.0), bad)


finite = st.floats(min_value=-1e6, max_value=1e6, allow_nan=False)


# Found by hypothesis in CI: 16.0 + 0.001 rounds up to 16.001000000000001.
@example(kp=0.0, kd=1.0, lo=0.0, width=17.0, max_step=0.001, start=16.0, observations=[1.0])
@given(
    kp=st.floats(0, 1e4),
    kd=st.floats(0, 1e4),
    lo=st.floats(-1e3, 1e3),
    width=st.floats(0, 1e4),
    max_step=st.floats(1e-3, 1e3),
    start=finite,
    observations=st.lists(st.floats(0, 100), min_size=1, max_size=50),
)
def test_threshold_never_leaves_bounds_or_exceeds_slew_limit(
    kp: float,
    kd: float,
    lo: float,
    width: float,
    max_step: float,
    start: float,
    observations: list[float],
) -> None:
    cfg = PDConfig(kp, kd, 0.25, lo, lo + width, max_step)
    state = PDState(min(max(start, lo), lo + width))
    for observed in observations:
        new = pd_step(cfg, state, observed).state
        assert cfg.threshold_min <= new.threshold <= cfg.threshold_max
        # One ulp of slack for the rounding of threshold + step (see PDConfig.max_step).
        ulp = math.ulp(max(abs(new.threshold), abs(state.threshold)))
        assert abs(new.threshold - state.threshold) <= max_step + ulp
        state = new

"""W4 study 4: control quality against the length of the update window.

The supervisor updates the threshold once per window of closed
lumisections. A shorter window reacts sooner, but each update sees fewer
accepts, so more counting noise. This study replays Run 283408, scored by the
hardware scorer, with the supervisor's controller (control.Update with
ADConfig) at windows of 31 down to 1 lumisection, in two counting regimes:

- open data: the controller counts the run's own recorded events, about 640
  per lumisection (one accept at 100 kHz every 2.5 lumisections);
- full rate: the controller counts every bunch crossing, about 2.3 million
  accepts per lumisection at 100 kHz, so its counting noise is about 0.07%.

The controller also acts before its window is full when the accepts so far
are too many or too few to be a fluctuation (control.OutOfBand); one pair of replays
leaves that rule out, to show what it is worth.

Both replays carry the closed loop's noise burst (a 500 GeV jet in 2% of
the events of lumisections 1200 to 1300, e2e/full/*.yaml), so the slow
pileup drift and a sudden change are measured on the same run. As in the
hardware, a threshold computed from a window applies from the second
lumisection after it closes (docs/registers.md, Timing).

The quality measures use the expected rate of each lumisection at the
threshold in force, from the score distribution of the lumisections around
it (SMOOTH_LS either side), so they show the control error and not
the counting noise of the open-data sample. With full-rate counting the
controller itself sees an estimate pooled from the current lumisection and
the 30 before it only, never from later ones.

Run through the Makefile: ``make study-window``. Writes
docs/figures/study_window.json and study_window.png.
"""

import argparse
import itertools
import json
import math
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final

import matplotlib.pyplot as plt
import mplhep
import numpy as np
import numpy.typing as npt
import study_common as sc

from ratekeeper.plotting import label, save

WINDOWS_LS: Final = (31, 16, 8, 4, 2, 1)
REGIMES: Final = ("open_data", "full_rate")
SMOOTH_LS: Final = 15
"""Lumisections either side pooled for the expected rate: 31 in all, the
supervisor's default window, about 20,000 events."""
BURST_LS: Final = (1200, 1300)
BURST_FRACTION: Final = 0.02
BURST_PT_GEV: Final = 500.0
"""As --spike 1200:1300:0.02:500 in e2e/full/*.yaml."""
APPLY_DELAY_LS: Final = 1
"""A window closing at lumisection L sets the threshold from L + 1 + APPLY_DELAY_LS."""
WARMUP_LS: Final = 100
"""Lumisections after the start excluded from the drift measures (start-up transient)."""
RECOVERY_MARGIN_LS: Final = 200
"""Lumisections after the burst excluded from the drift measures."""
SEED: Final = 20261210
NOISE_PT_GEV: Final = (50.0, 100.0, 200.0, 300.0, 500.0, 1023.5)
"""Noise-jet pT values whose effect on the score is recorded (ADR 0016)."""


@dataclass(frozen=True)
class Plant:
    """Per-lumisection score distributions for the expected rate."""

    numbers: npt.NDArray[np.int64]
    pooled: list[npt.NDArray[np.int64]]
    pooled_noise: dict[int, npt.NDArray[np.int64]]
    past: list[npt.NDArray[np.int64]]
    past_noise: dict[int, npt.NDArray[np.int64]]
    events: list[npt.NDArray[np.int64]]
    events_noise: list[npt.NDArray[np.int64]]

    def burst_fraction(self, i: int) -> float:
        """Share of events with the noise jet in lumisection index i."""
        return BURST_FRACTION if BURST_LS[0] <= self.numbers[i] <= BURST_LS[1] else 0.0

    def expected_percent(self, i: int, threshold: int, *, causal: bool = False) -> float:
        """Return the expected accepted percentage in lumisection index i.

        By default the score distribution is pooled from the lumisections
        either side of i (the quality measure). With causal=True it is pooled
        from i and the ones before it only, which is all a controller could
        have seen.
        """

        def frac(sorted_scores: npt.NDArray[np.int64]) -> float:
            n = len(sorted_scores)
            return (n - int(np.searchsorted(sorted_scores, threshold))) / n

        pooled, noise = (self.past, self.past_noise) if causal else (self.pooled, self.pooled_noise)
        f = self.burst_fraction(i)
        a = frac(pooled[i])
        if f > 0:
            a = (1 - f) * a + f * frac(noise[i])
        return 100 * a


def build_plant(run: sc.ScoredRun, noise_score: npt.NDArray[np.int64]) -> Plant:
    """Group the scores by lumisection and pool neighbours for the expected rate."""
    numbers, starts = np.unique(run.lumisection, return_index=True)
    if not np.all(np.diff(run.lumisection) >= 0):
        msg = "events are not in lumisection order"
        raise ValueError(msg)
    bounds = [*starts.tolist(), len(run.score)]
    events = [run.score[a:b] for a, b in itertools.pairwise(bounds)]
    events_noise = [noise_score[a:b] for a, b in itertools.pairwise(bounds)]
    pooled, pooled_noise, past, past_noise = [], {}, [], {}
    for i in range(len(numbers)):
        lo, hi = max(0, i - SMOOTH_LS), min(len(numbers), i + SMOOTH_LS + 1)
        first = max(0, i - 2 * SMOOTH_LS)
        pooled.append(np.sort(np.concatenate(events[lo:hi])))
        past.append(np.sort(np.concatenate(events[first : i + 1])))
        if BURST_LS[0] <= numbers[i] <= BURST_LS[1]:
            pooled_noise[i] = np.sort(np.concatenate(events_noise[lo:hi]))
            past_noise[i] = np.sort(np.concatenate(events_noise[first : i + 1]))
    return Plant(numbers, pooled, pooled_noise, past, past_noise, events, events_noise)


def replay(
    plant: Plant,
    window: int,
    regime: str,
    rng: np.random.Generator,
    *,
    act_early: bool = True,
) -> dict[str, Any]:
    """Run the controller over the run; return the threshold and expected rate per lumisection.

    The supervisor acts before its window is full when the rate is outside
    the band beyond doubt; act_early=False is the supervisor without
    that rule, which waited for the window whatever happened.
    """
    n_ls = len(plant.numbers)
    threshold = np.empty(n_ls, dtype=np.int64)
    current = sc.INITIAL_THRESHOLD
    pending: list[tuple[int, int]] = []  # (first index it applies to, threshold)
    window_accepts = 0
    window_events = 0
    window_expected = 0.0
    window_len = 0
    updates = 0
    for i in range(n_ls):
        while pending and pending[0][0] <= i:
            new_threshold = pending.pop(0)[1]
            if new_threshold != current:
                # As the supervisor does: a window starts with the threshold
                # it measures, so no update mixes two thresholds.
                window_accepts = window_events = window_len = 0
                window_expected = 0.0
            current = new_threshold
        threshold[i] = current
        if regime == "open_data":
            scores = plant.events[i]
            if plant.burst_fraction(i) > 0:
                hit = rng.random(len(scores)) < BURST_FRACTION
                scores = np.where(hit, plant.events_noise[i], scores)
            window_accepts += int(np.count_nonzero(scores >= current))
            window_events += len(scores)
        else:
            # What the controller counts can only come from lumisections that
            # have happened: the causal pool, not the centred one.
            window_expected += plant.expected_percent(i, current, causal=True)
        window_len += 1
        # Like the supervisor, no update while a change is still waiting.
        if pending:
            continue
        if regime == "open_data":
            observed = 100 * window_accepts / window_events
            early = sc.out_of_band(window_events, window_accepts)
        else:
            a = window_expected / window_len / 100
            crossings = window_len * sc.BX_PER_LS
            sigma = math.sqrt(a * (1 - a) / crossings)
            observed = 100 * max(0.0, a + rng.normal(0.0, sigma))
            early = sc.out_of_band(crossings, observed / 100 * crossings)
        if window_len >= window or (act_early and early):
            new = sc.pd_step(current, observed)
            if new != current:
                pending.append((i + 1 + APPLY_DELAY_LS, new))
            updates += 1
            window_accepts = window_events = window_len = 0
            window_expected = 0.0
    rate = (
        np.array([plant.expected_percent(i, int(threshold[i])) for i in range(n_ls)])
        / 100
        * sc.BUNCH_CLOCK_HZ
    )
    return {"threshold": threshold, "rate_hz": rate, "updates": updates}


def measures(plant: Plant, rate: npt.NDArray[np.float64]) -> dict[str, Any]:
    """Drift and burst measures from the expected rate per lumisection."""
    ls = plant.numbers
    target = sc.TARGET_PERCENT / 100 * sc.BUNCH_CLOCK_HZ
    drift = (ls >= ls[0] + WARMUP_LS) & ~(
        (ls >= BURST_LS[0]) & (ls < BURST_LS[1] + RECOVERY_MARGIN_LS)
    )
    in_burst = (ls >= BURST_LS[0]) & (ls <= BURST_LS[1])
    after = ls > BURST_LS[1]
    burst_rate = rate[in_burst]
    over = np.nonzero(burst_rate > sc.BAND_HZ[1])[0]
    back_in = (
        np.nonzero(burst_rate[over[0] :] <= sc.BAND_HZ[1])[0]
        if len(over)
        else np.array([], dtype=np.int64)
    )
    recovered = np.nonzero(rate[after] >= sc.BAND_HZ[0])[0]
    return {
        "drift_rms_deviation_hz": float(np.sqrt(np.mean((rate[drift] - target) ** 2))),
        "drift_mean_deviation_hz": float(np.mean(rate[drift] - target)),
        "drift_share_in_band": float(
            np.mean((rate[drift] >= sc.BAND_HZ[0]) & (rate[drift] <= sc.BAND_HZ[1]))
        ),
        "burst_peak_hz": float(np.max(burst_rate)),
        "burst_ls_above_band": len(over),
        "burst_ls_to_back_in_budget": int(over[0] + back_in[0]) if len(back_in) else None,
        "after_burst_ls_to_back_in_band": int(recovered[0]) if len(recovered) else None,
    }


def without_early_action(plant: Plant) -> dict[str, Any]:
    """Replay the supervisor's default window as it was before it could act early."""
    out = {}
    for regime in REGIMES:
        rng = np.random.default_rng(SEED)
        r = replay(plant, WINDOWS_LS[0], regime, rng, act_early=False)
        out[regime] = {"updates": r["updates"], **measures(plant, r["rate_hz"])}
        above = out[regime]["burst_ls_above_band"]
        back = out[regime]["after_burst_ls_to_back_in_band"]
        print(f"{regime:9s} without early action: {above} LS above, back after {back}", flush=True)
    return out


def main(argv: list[str] | None = None) -> int:
    """Command-line entry point."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args(argv)

    spec = sc.load_spec()
    run = sc.load_run(args.data_dir, spec)
    noise_score = sc.score(spec, sc.add_noise_jet(run.features, BURST_PT_GEV))
    # How a noise jet of each pT moves events across the run's 0.25% threshold.
    cut = int(np.sort(run.score)[int(len(run.score) * (1 - sc.TARGET_PERCENT / 100))])
    noise_response = {
        "threshold_units": cut,
        "share_above_without_jet": float(np.mean(run.score >= cut)),
        "share_above_with_jet": {
            f"{pt:g}": float(
                np.mean(
                    (
                        noise_score
                        if pt == BURST_PT_GEV
                        else sc.score(spec, sc.add_noise_jet(run.features, pt))
                    )
                    >= cut
                )
            )
            for pt in NOISE_PT_GEV
        },
    }
    print(f"noise-jet response: {noise_response}", flush=True)
    plant = build_plant(run, noise_score)

    results: dict[str, dict[int, dict[str, Any]]] = {r: {} for r in REGIMES}
    traces: dict[str, dict[int, npt.NDArray[np.float64]]] = {r: {} for r in REGIMES}
    for regime in REGIMES:
        for window in WINDOWS_LS:
            out = replay(plant, window, regime, np.random.default_rng(SEED))
            results[regime][window] = {"updates": out["updates"], **measures(plant, out["rate_hz"])}
            traces[regime][window] = out["rate_hz"]
            m = results[regime][window]
            print(
                f"{regime:9s} W={window:2d}: drift rms {m['drift_rms_deviation_hz'] / 1e3:6.1f} "
                f"mean {m['drift_mean_deviation_hz'] / 1e3:+6.1f} kHz, in band "
                f"{100 * m['drift_share_in_band']:5.1f}%; burst peak "
                f"{m['burst_peak_hz'] / 1e3:7.1f} kHz, {m['burst_ls_above_band']} LS above, "
                f"back in band after {m['after_burst_ls_to_back_in_band']} LS",
                flush=True,
            )

    waits = without_early_action(plant)
    summary = {
        "run": "Run 283408, every recorded lumisection, scored by the committed scorer spec",
        "lumisections": len(plant.numbers),
        "events": len(run.score),
        "controller": {
            "kp_score_units_per_percent": sc.KP_UNITS_PER_PERCENT,
            "max_step_score_units": sc.MAX_STEP_UNITS,
            "initial_threshold": sc.INITIAL_THRESHOLD,
            "apply_delay_ls": APPLY_DELAY_LS,
        },
        "burst": {
            "lumisections": list(BURST_LS),
            "fraction": BURST_FRACTION,
            "pt_gev": BURST_PT_GEV,
        },
        "noise_jet_response": noise_response,
        "expected_rate_pooling_ls": 2 * SMOOTH_LS + 1,
        "warmup_ls": WARMUP_LS,
        "recovery_margin_ls": RECOVERY_MARGIN_LS,
        "seed": SEED,
        "window_31_ls_without_early_action": waits,
        "results": {r: {str(w): v for w, v in res.items()} for r, res in results.items()},
    }
    args.out_dir.mkdir(parents=True, exist_ok=True)
    (args.out_dir / "study_window.json").write_text(json.dumps(summary, indent=2) + "\n")

    mplhep.style.use("CMS")
    fig, axes = plt.subplots(3, 1, figsize=(12, 22))
    fig.subplots_adjust(hspace=0.4)
    windows = np.array(WINDOWS_LS)
    for regime, marker in zip(REGIMES, ("o", "s"), strict=True):
        text = "open-data counting" if regime == "open_data" else "full-rate counting"
        rms = [results[regime][w]["drift_rms_deviation_hz"] / 1e3 for w in WINDOWS_LS]
        above = [results[regime][w]["burst_ls_above_band"] for w in WINDOWS_LS]
        axes[0].plot(windows, rms, marker=marker, label=text)
        axes[1].plot(windows, above, marker=marker, label=text)
    for ax, ylabel in zip(
        axes[:2],
        ("RMS from 100 kHz [kHz]", "Lumisections above 110 kHz"),
        strict=True,
    ):
        ax.set_xscale("log", base=2)
        ax.set_xticks(windows, [str(w) for w in WINDOWS_LS])
        ax.set_xlabel("Update window [lumisections]")
        ax.set_ylabel(ylabel)
        ax.set_ylim(bottom=0)
        ax.legend(fontsize=14)
    label(axes[0], "pileup drift")
    label(axes[1], "noise burst")

    ls = plant.numbers
    near = (ls >= BURST_LS[0] - 100) & (ls <= BURST_LS[1] + 200)
    for window in (31, 4, 1):
        axes[2].plot(ls[near], traces["full_rate"][window][near] / 1e3, label=f"window {window} LS")
    axes[2].axvspan(*BURST_LS, color="red", alpha=0.08)
    axes[2].axhspan(sc.BAND_HZ[0] / 1e3, sc.BAND_HZ[1] / 1e3, color="grey", alpha=0.2)
    axes[2].set_xlabel("Lumisection")
    axes[2].set_ylabel("Expected rate [kHz]")
    axes[2].legend(fontsize=14)
    label(axes[2], "full-rate counting")
    print(f"wrote {save(fig, args.out_dir / 'study_window.png')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

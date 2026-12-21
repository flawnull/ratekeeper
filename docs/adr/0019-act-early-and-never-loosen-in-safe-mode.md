# 0019. The controller acts early on a clear excess or deficit, and the safe menu never lowers the threshold

- Status: accepted
- Date: 2026-12-21

## Context

The controller updated once per 31 lumisections, about 12 minutes, whatever
the rate was. In study 4 that kept a noise burst over budget for all of its
101 lumisections. The window is that long because the open data hold only 1.6
accepts per lumisection at 100 kHz, too few to act on sooner for a small
error.

The safe menu used a fixed threshold. The threshold needed for 100 kHz falls
through a fill, so early in a fill the controller's own value can be the
higher one, and falling back would have raised the rate.

## Options

- A shorter window. Cost: with the open data's counts the controller chases
  noise (66.6 kHz RMS at one lumisection).
- Act before the window is full only when the rate is too high. Tried first.
  Cost: the threshold climbs fast in a burst and comes down at the old pace,
  so the trigger stays nearly silent for over 600 lumisections.
- Act early in both directions, when the count is too far from the band to
  be a fluctuation.
- For the safe menu: a fixed value high enough for any fill. Cost: it throws
  away more data than needed later in the fill.

## Decision

The controller updates when its window is full, or as soon as the accepts so
far have a chance of at most 1 in 10,000 of coming from a rate inside 90 to
110 kHz (a Chernoff bound on the Poisson tail, `control.OutOfBand`). The slew
limit still applies. The safe threshold is the configured value or the one in
force, whichever is higher.

## Consequences

In study 4 the burst is over budget for 23 lumisections instead of 101, and
the recovery takes 229 instead of 366; with full-rate counting, 18 and 40.
The run's first window starts within budget. Recovery on the open data stays
slow because eight lumisections pass before a silent trigger is
distinguishable from bad luck. A trigger with noise filters would not need to
raise its threshold for a noisy tower at all (docs/RESULTS.md, open
question 12).

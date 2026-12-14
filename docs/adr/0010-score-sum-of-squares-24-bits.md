# 0010. Anomaly score: exact sum of squared differences, truncated and saturated to 24 bits

- Status: accepted
- Date: 2026-12-10

## Context

The float model's score is the mean squared error over 25 inputs. In
hardware a division by 25 costs logic and adds rounding, and the comparator
only needs an order, not a mean. The threshold register and the comparator
must have a fixed width.

## Options

- Mean squared error in fixed point. Cost: a division and a rounding step.
- Sum of squared differences, exact, at full width. Cost: a wide comparator.
- Sum of squared differences, truncated to whole units and saturated to an
  unsigned 24-bit integer. Cost: scores beyond 2^24 - 1 collapse to one
  value, and the fractional part is lost.

## Decision

The score is the exact sum of squared differences between the quantized
inputs and the reconstruction, truncated and saturated to 24 bits. One
score unit is 1/25 of an MSE unit; the operating threshold near 100 kHz is
about 2,600 units on Run 283408.

## Consequences

Thresholds are integers in score units in the RTL, the supervisor and the
conditions database. Saturated scores are above any useful threshold, so
collapsing them costs nothing at the operating point. W4 study 3 measures
how many of the 24 bits the comparator needs: one step of the full-width
threshold moves the rate by 0.17 kHz at 100 kHz.

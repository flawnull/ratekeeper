# 0018. A linear output layer, so that training does not depend on the seed

- Status: accepted
- Date: 2026-12-21

## Context

The paper's autoencoder has a ReLU on its output layer, and the first
deployed model copied it. Trained five times with different seeds, two such
models share 44% of the events they accept. In each of them 11 to 16 of the
25 outputs are stuck at zero: an output that is negative for every event gets
no gradient and never recovers (`make ad-stability`, docs/RESULTS.md, F5).
A trigger whose choice of events depends on a random number cannot be
retrained, reviewed or compared with another.

## Options

- Keep the ReLU and pick a good seed. Cost: "good" can only be judged on a
  signal sample, which an anomaly trigger is meant to do without.
- Average several models. Cost: several times the logic.
- Weight the inputs so that no quantity dominates the loss. Tried and
  dropped: on its own it left outputs stuck, and combined with a linear
  output it made the quantized model larger and less repeatable.
- A linear output layer. Cost: signed output formats, about 20% more LUTs.

## Decision

The output layer is linear. The encoder keeps its ReLU. The choice rests on
agreement between seeds and on reconstruction loss, both measured on
background only.

## Consequences

Two trainings share 98% of accepted events and reach the same loss. A single
500 GeV jet, which the old model accepted as ordinary, is now anomalous. The
price is signal efficiency: 55 to 58% of tt̄ against 49 to 85% with the ReLU,
where the higher values were luck. Neither beats a cut on HT (88.5%). A
better anomaly score needs different inputs or a different model; this change
makes it possible to tell whether one is better.

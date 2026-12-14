# 0009. Quantized model inputs on the Level-1 hardware grids, saturating quantizers throughout

- Status: accepted
- Date: 2026-12-10

## Context

The Level-1 jets in the open data are already on hardware grids: pT in
0.5 GeV steps up to 1023.5 GeV, η and φ on calorimeter towers at least 0.087
apart, NPV at most 63 (docs/RESULTS.md, F5). A quantized model can either
learn input formats or take the hardware's own.

## Options

- Learned input quantizers. Cost: the input format changes with every
  retraining, and the firmware upstream would have to follow.
- Fixed formats that hold every stored value exactly: pT (0, 10, 1),
  η + 5 (1, 3, 5), φ + π (1, 4, 5), NPV (0, 7, 0), on a common scale of 2^5.
  Cost: a few more bits than a learned format might choose.
- For the network's internal quantizers: wrap on overflow (cheaper) or
  saturate.

## Decision

Inputs use the fixed formats above, rounded half up and saturated.
Every quantizer inside the network saturates instead of wrapping.

## Consequences

Every stored pT and NPV is represented exactly, and towers stay distinct in
η and φ. An event that overflows a learned internal format still produces a
large reconstruction error, so it still looks anomalous; with wrapping it
could alias to a small error and be rejected. Saturation costs a comparator
per quantizer, which the Yosys estimate includes.

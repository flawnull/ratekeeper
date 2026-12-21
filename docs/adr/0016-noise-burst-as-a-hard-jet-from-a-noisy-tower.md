# 0016. A noise burst is modelled as a noisy tower adding a hard jet to real events

- Status: accepted
- Date: 2026-12-10

## Context

E2e scenario 3 and the closed loop need a sudden rate change that the
controller can act on. A fixed synthetic event is not realistic and, for this
model, not anomalous: a single central 500 GeV jet on its own scores below
the trigger's threshold (checked by a test at the time). The first
version added a 100 GeV jet to 20 to 30% of the events of a burst, and the
rate did not rise. An added jet takes a masked slot (η = φ = −1), which
otherwise adds a fixed amount to the score (docs/RESULTS.md, open question
7), so a soft jet barely moves the score. Over Run 283408 the share of events
above the 0.25% threshold (0.25% without a jet) becomes 0.18% with an added
50 GeV jet, 0.25% with 100 GeV, 0.46% with 200 GeV, 2.0% with 300 GeV,
22.5% with 500 GeV and 99.8% with 1023.5 GeV (`make study-window`). The
first scenario 3 passed only because its check, "some window above
150 kHz", was met by the start-up window.

## Options

- Keep 100 GeV and fix the check. Cost: the burst does not raise the rate,
  so the scenario tests nothing.
- A saturating jet (1023.5 GeV): 99.8% of affected events pass. Cost: the
  threshold cannot remove them (open question 12), so the controller only
  climbs.
- A 500 GeV jet in a small share of events: the rate rises and the
  threshold can bring it back.

## Decision

The emulator's `--spike FIRST:LAST:FRAC[:PT]` defaults to 500 GeV. Scenario 3
uses 2% of the events of lumisections 100 to 160, and the closed loop 2% of
lumisections 1200 to 1300. Scenario 3 now checks the burst's own first window
(above 150 kHz) and that the threshold rose during the burst; a unit test
covers that check.

## Consequences

The burst is visible in the trigger's counters and the controller responds
to it. W4 study 4 measures how quickly, against the update window. At the
default 31-lumisection window the recovery after the burst takes about five
windows, longer than scenario 3's 400-lumisection replay leaves; the first
CI run on GitHub failed the final check for that reason. Scenario 3 therefore
updates every 15 lumisections, and its final check allows 40% from the
budget.

## Update, 2026-12-21

The numbers above are for the first deployed model. With the linear output
layer ([0018](0018-linear-output-layer.md)) a single 500 GeV jet is anomalous
on its own, and an added jet matters from about 200 GeV: 0.24% of events pass
with 100 GeV, 2.4% with 200 GeV and all of them from 300 GeV. The 500 GeV jet
stays, as a harder test: the threshold has to rise about fourfold to remove
it. It can, because these events score about 10,000, far from saturation.
Scenario 3's burst now ends at lumisection 130, which leaves time for the
threshold to come back down before the replay ends.

# 0012. The CMS lumisection number travels with the strobe; records are keyed by it

- Status: accepted
- Date: 2026-12-10

## Context

The trigger closes a lumisection on a one-cycle strobe. A first version only
counted boundaries since reset (`LS_SEQ`). That count restarts when the board
resets, and the supervisor's own clock cannot tell which lumisection the
counters it just read belong to. The conditions database must key every
record by the CMS lumisection number, the number offline analysis uses.

## Options

- Key records by the board's boundary counter. Cost: after a board reset the
  same number means a different lumisection, and records collide.
- Number lumisections in the supervisor by counting what it reads. Cost: a
  missed read or a restart shifts every later number.
- Send the CMS number with the strobe and latch it in the trigger
  (`LIVE_LS_NUMBER`, `LS_NUMBER`). Cost: two more registers and a delay line
  for the number.

## Decision

The strobe carries the CMS lumisection number. It travels through the same
delay line as the events, so it reaches the counters in arrival order, and is
latched into `LS_NUMBER` together with that lumisection's counters. The
supervisor keys lumisections, IOVs and alarms by it. `LS_SEQ` stays, to
detect boundaries and resets.

## Consequences

A board reset (e2e scenario 6) or a supervisor restart (scenario 8) leaves a
visible gap in the recorded lumisections instead of renumbered or duplicate
records. A restarted supervisor can match the trigger's state against the
database by lumisection number, which the resume logic uses (0013). If the numbers go
backwards within a run, as when a board restarts its replay from the start,
those lumisections cannot be recorded: the supervisor raises one
`ls_out_of_order` alarm and falls back to the safe menu until the numbers
pass the last recorded one.

# 0013. An IOV is recorded when the trigger reports the new threshold in force

- Status: accepted
- Date: 2026-12-10

## Context

A threshold written to `THRESHOLD_NEXT` takes effect at the next lumisection
boundary. The supervisor reads a closed lumisection, computes a new
threshold and writes it, but a boundary can fall between its read and its
write. It therefore cannot know from its own view which lumisection the new
threshold starts in. An IOV that starts one lumisection off assigns events to
the wrong menu.

## Options

- Record the IOV at write time, starting at "the next lumisection" as the
  supervisor sees it. Cost: off by one whenever a boundary races the write.
- Write and read back in one IPbus packet. Cost: does not help; the race is
  with the boundary, not with the bus.
- Record the IOV when a closed lumisection's `LS_THRESHOLD` first shows the
  new value, with the start set to that lumisection. Until then the change is
  pending. Cost: the IOV is written one lumisection or more after the change,
  and a restart while a change is pending needs care.

## Decision

The supervisor records an IOV only when the trigger reports the new threshold
in force for a closed lumisection. On restart it compares the trigger with
the database. If the trigger runs the recorded menu, it resumes and cancels
any pending change the trigger has not applied. If the trigger was reset, it
records the reset state (reason `trigger_reset`) and reapplies the recorded
menu (reason `recover`). Otherwise it records the threshold the trigger runs
as a new menu (reason `adopt`).

## Consequences

The database and the hardware cannot disagree about where an IOV starts.
Every e2e scenario reconstructs 1,000 random events and finds the recorded
menu equal to what the trigger applied. The supervisor also checks every
closed lumisection against the menu it believes is in force and raises
`menu_mismatch` if they differ.

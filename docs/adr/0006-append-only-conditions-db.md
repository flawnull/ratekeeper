# 0006. Append-only conditions database in PostgreSQL with since-only IOVs

- Status: accepted
- Date: 2026-12-10 (decided in DESIGN.md rev 3, 2026-11-25)

## Context

An adaptive trigger changes its menu during a run. Offline analysis must be
able to say, for any event, which threshold selected it, or the recorded
data cannot be used for physics. CMS keeps such conditions with intervals of
validity (IOVs). If a record can be edited after the fact, that answer can
silently change.

## Options

- Log files. Cost: no constraints, no queries.
- A mutable table with `valid_from` and `valid_to`. Cost: closing an
  interval is an UPDATE, so history is rewritten on every change.
- Since-only IOVs in an append-only table: each IOV states only where it
  starts and holds until the next one. Cost: "which menu applied to (run,
  LS)?" needs a search for the latest IOV at or before LS.

## Decision

Conditions live in PostgreSQL, in append-only tables (runs, menus, iovs,
lumis, alarms, overrides). An IOV is (run, since_ls, menu_key, reason);
menus are keyed by their content hash (0008). The database refuses changes
to history itself (0014). PostgreSQL 16 is used, not 18 as DESIGN.md
planned, because 16 is what GitHub's Ubuntu 24.04 runners and Ubuntu's own
packages provide; nothing here needs a newer version.

## Consequences

Any event's menu can be reconstructed from (run, LS) alone; every e2e
scenario checks this for 1,000 random events. Corrections are new rows
(a new IOV), never edits. Runs are numbered, and a run number cannot be
reused, so the e2e runner offsets its run numbers per invocation.

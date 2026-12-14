# 0014. Append-only and IOV order enforced by PostgreSQL triggers

- Status: accepted
- Date: 2026-12-10

## Context

0006 makes the conditions append-only and requires IOVs to start strictly
after the previous one in a run. If only the supervisor's code enforces this,
a bug, a manual fix or another client can rewrite history.

## Options

- Enforce in application code only. Cost: any other client bypasses it.
- Revoke UPDATE and DELETE from the application role. Cost: the owner role
  can still change rows, and the rule is invisible in the schema file.
- Triggers in the schema: row triggers refuse UPDATE and DELETE on every
  table, statement triggers refuse TRUNCATE (row triggers do not fire on it),
  and an insert trigger on `iovs` refuses an IOV that does not start after
  the run's last one. Cost: a superuser can still drop the triggers.

## Decision

`supervisor/internal/conditions/schema.sql` carries all three kinds of
trigger. The Go store maps an IOV-order violation to `ErrIOVOrder`, and the
same conformance suite runs against the PostgreSQL store and an in-memory
store with the same rules. The store has no update or delete operations at
all.

## Consequences

History cannot be changed through any client short of altering the schema,
and tests check UPDATE, DELETE and TRUNCATE on every table. The IOV order
check reads the table before inserting, which assumes one writer per run;
the supervisor is that writer, and the primary key (run, since_ls) still
rejects an exact duplicate from a second one.

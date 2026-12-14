# 0017. Docker Compose runs the stack; the e2e scenarios run native processes

- Status: accepted
- Date: 2026-12-10

## Context

DESIGN.md planned the end-to-end scenarios on the full stack in Docker
Compose. The scenarios need control that Compose makes awkward: start the
emulator with per-scenario fault flags, kill and restart the supervisor at a
given lumisection (scenario 8), let the emulator crash and come back
(scenario 6), and read the trigger while the supervisor runs. They also run
with compressed time (25 to 30 ms per lumisection), where container start-up
and network jitter are a large fraction of a lumisection.

## Options

- Scenarios on Compose. Cost: process control through the Docker API,
  slower runs, and timing noise from container networking.
- Scenarios on native processes started by a Go runner against a local
  PostgreSQL, and Compose as the way to run the whole stack for a
  demonstration. Cost: two ways to run the same binaries.

## Decision

`make e2e` runs the eight scenarios with native processes (`build/bin/e2e`)
and asserts on the conditions database. `make compose-up` runs PostgreSQL,
the emulator, the supervisor and Prometheus from images pinned by digest,
and `make compose-check` smoke-tests that stack. CI runs both.

## Consequences

The scenarios run in about two minutes and are deterministic enough to run
on every push. The Compose stack shows the system as one would deploy it,
with metrics scraped by Prometheus, but its own test is a smoke test, not
the scenario suite. A Grafana dashboard (D1) is not built.

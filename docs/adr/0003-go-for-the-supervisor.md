# 0003. Go for the supervisor

- Status: accepted
- Date: 2026-12-10 (decided in DESIGN.md rev 3, 2026-11-25)

## Context

The supervisor is a long-running service: it polls a target over UDP,
runs a state machine and a controller, writes to PostgreSQL and serves HTTP.
It must be easy to test with fakes, easy to deploy, and its concurrency
(polling, HTTP handlers, database writes) must be simple to reason about.

## Options

- Python. Cost: a second runtime in deployment, and weaker static checking
  of a stateful service.
- C++, like the emulator. Cost: more code for networking, HTTP and the
  database, and the supervisor would share a language with the thing it
  controls, which makes it tempting to cross the register boundary (0002).
- Go. Cost: a third language in the repository.

## Decision

The supervisor is written in Go, with the standard library for UDP, HTTP and
logging (`log/slog`), and pgx for PostgreSQL.

## Consequences

One static binary; `go test -race` and native fuzzing cover the controller
and the IPbus codec (`FuzzSafeguardsHold`, `FuzzToWords`). The IPbus boundary
keeps the language choice reversible. A third language means a third copy of
every cross-language constant, which is why golden fixtures exist (0007).
DESIGN.md planned sqlc and goose for queries and migrations; the schema is
small enough that one embedded SQL file and hand-written queries are used
instead.

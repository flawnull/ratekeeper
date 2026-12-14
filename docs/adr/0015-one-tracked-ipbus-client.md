# 0015. The supervisor is the target's only tracked IPbus client; observers use packet ID 0

- Status: accepted
- Date: 2026-12-10

## Context

IPbus 2.0 makes UDP reliable with packet IDs: the target executes only the
packet ID it expects next, caches its replies for resend requests, and
executes packets with ID 0 without tracking them. After a timeout the client
asks the target for its status: if the target still expects the same ID the
request was lost and is sent again; if it expects the next ID the reply was
lost and is requested again. Each request is then executed exactly once. The
target keeps one expected ID, so two clients that both use tracked IDs break
each other's sequence. The e2e runner needs to read registers while the
supervisor runs.

## Options

- Give the runner its own tracked client. Cost: it breaks the supervisor's
  sequence; the first version of the runner did, and scenarios failed.
- A ControlHub-style multiplexer in front of the target, as uHAL uses for
  several clients. Cost: another process to build and run.
- Observers send untracked packets (ID 0). Cost: no reliability for their
  reads, which is acceptable for reads that can be repeated.

## Decision

The supervisor is the only tracked client. Any other client, such as the
e2e runner, sets the client's `Untracked` option and uses packet ID 0.
Writes from anyone but the supervisor are not supported.

## Consequences

Scenario 4 (5% of requests and 5% of replies lost) shows resends
(about 188 per run) and no applied threshold that disagrees with the
record. A second writer, such as an operator console that writes directly,
would need ControlHub or a change to this record. Docs/RESULTS.md lists this
as open question 13.

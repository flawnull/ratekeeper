# 0002. Registers over IPbus are the only interface between supervisor and emulator

- Status: accepted
- Date: 2026-12-10 (decided in DESIGN.md rev 3, 2026-11-25)

## Context

On a real Level-1 board, online software controls firmware by reading and
writing registers, in CMS mostly over IPbus (C. Ghabrous Larrea et al.,
JINST 10 (2015) C02019). The supervisor should not depend on how the trigger
is implemented, so that the emulator could be replaced by a board.

## Options

- In-process calls from the supervisor into the emulator. Cost: the
  supervisor would be tied to the emulator's language and process, and
  nothing about the protocol (lost packets, timeouts, ordering) would be
  exercised.
- A custom RPC (gRPC, HTTP). Cost: no hardware speaks it.
- IPbus 2.0 over UDP to a register map. Cost: implementing both sides of the
  protocol, including its reliability mechanism.

## Decision

The supervisor reads and writes a register map over IPbus 2.0 UDP and has
no other channel to the trigger. The map is defined once in
`tests/golden/registers.json` and tested against the RTL, the C++ and Go
constants, the uHAL address table (`address_table/trigger_top.xml`) and
`docs/registers.md`.

## Consequences

Swapping the emulator for hardware changes an address, not code. Faults that
matter in practice (lost requests, lost replies, a dead target) can be
injected and tested end to end (e2e scenarios 4 and 6). The register map is
the contract: adding a feature to the trigger means adding a register and
updating the fixture, which every language's test then checks. Reading a
consistent snapshot needs care, because the counters move between reads; the
trigger latches them at each lumisection boundary (docs/registers.md).

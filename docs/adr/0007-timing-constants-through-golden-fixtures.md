# 0007. Constants shared across languages through golden fixtures

- Status: accepted
- Date: 2026-12-10 (decided in DESIGN.md rev 3, 2026-11-25)

## Context

The same constants appear in Python, C++, Go and SystemVerilog: the bunch
clock, orbits per lumisection, the register map, fixed-point formats, the
content-hash rules. A constant that drifts in one language produces a bug
that no single-language test sees.

## Options

- Generate every language's constants from one source. Cost: a code
  generator per language, and generated files that reviewers skip.
- Hand-written constants per language, each tested against one shared JSON
  fixture in `tests/golden/`. Cost: a test per language per fixture.

## Decision

Each language keeps hand-written, commented constants and tests them
against a shared fixture: `lhc_constants.json` (timing), `provenance/`
(hashing), `registers.json` (the register map), `rtl/` (scorer vectors),
`replay/` (the replay file format). Languages that cannot read JSON (CMake
for C++, SystemVerilog, Markdown) are checked by a test in another language
or by CMake reading the fixture at configure time.

## Consequences

Constants stay readable where they are used, with their source cited in a
comment. A change to a fixture fails every language that was not updated.
The cost is that adding a constant means adding it to several tests, which
is deliberate friction.

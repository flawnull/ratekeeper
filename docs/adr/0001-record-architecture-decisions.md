# 0001. Record architecture decisions

- Status: accepted
- Date: 2026-12-10 (decided in DESIGN.md rev 3, 2026-11-25)

## Context

ratekeeper spans three languages, hardware description and a database, and
many of its choices are trade-offs that are not visible in the code: why a
register is latched, why a hash is canonical JSON, why a test fixture is
committed. A reader who joins later, or a reviewer, needs the reason next to
the choice, and needs to know which alternatives were rejected.

## Options

- No records: the reasons live in commit messages and pull requests. Cost:
  they are scattered and hard to find once the history grows.
- Long design documents only. Cost: DESIGN.md says what to build, not why a
  later choice was made while building it.
- Architecture decision records: one short file per
  decision. Cost: a few minutes per decision.

## Decision

Each significant decision gets a numbered record in `docs/adr/`, copied
from `template.md` (context, options, decision, consequences), written when
the decision is made. A superseded record stays, with its status pointing
to the record that replaces it.

## Consequences

Decisions can be reviewed and argued with in one place. The cost is
discipline: a decision taken in code without a record is a gap that review
has to catch. The index in `README.md` lists every record.

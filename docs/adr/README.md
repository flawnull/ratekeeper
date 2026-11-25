# Architecture decision records

One file per decision, numbered in order: `NNNN-short-title.md`, copied from [template.md](template.md). Write the record when the decision is made. A superseded record stays in place with its status changed and a link to the record that replaces it.

## Decisions already taken in DESIGN.md that need a record

- [ ] 0001 Record architecture decisions
- [ ] 0002 Registers over IPbus are the only interface between supervisor and emulator
- [ ] 0003 Go for the supervisor
- [ ] 0004 C++23 for the emulator (`std::expected` on the control path)
- [ ] 0005 da4ml as the RTL backend, hls4ml as cross-check
- [ ] 0006 Append-only conditions DB in PostgreSQL with since-only IOVs
- [ ] 0007 Timing constants shared across languages through golden fixtures

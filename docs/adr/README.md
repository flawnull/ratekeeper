# Architecture decision records

One file per decision, numbered in order: `NNNN-short-title.md`, copied from [template.md](template.md). Write the record when the decision is made. A superseded record stays in place with its status changed and a link to the record that replaces it.

## Records

| No. | Decision |
|---|---|
| [0001](0001-record-architecture-decisions.md) | Record architecture decisions |
| [0002](0002-registers-over-ipbus-are-the-only-interface.md) | Registers over IPbus are the only interface between supervisor and emulator |
| [0003](0003-go-for-the-supervisor.md) | Go for the supervisor |
| [0004](0004-cpp23-for-the-emulator.md) | C++23 for the emulator, with `std::expected` on the control path |
| [0005](0005-da4ml-as-the-rtl-backend.md) | da4ml as the RTL backend, hls4ml as a cross-check |
| [0006](0006-append-only-conditions-db.md) | Append-only conditions database in PostgreSQL with since-only IOVs |
| [0007](0007-timing-constants-through-golden-fixtures.md) | Constants shared across languages through golden fixtures |
| [0008](0008-content-hash-rfc8785.md) | Content hash: SHA-256 of RFC 8785 canonical JSON |
| [0009](0009-quantized-inputs-on-hardware-grids.md) | Quantized inputs on the Level-1 hardware grids, saturating quantizers |
| [0010](0010-score-sum-of-squares-24-bits.md) | Anomaly score: exact sum of squares, truncated and saturated to 24 bits |
| [0011](0011-commit-generated-rtl-and-vectors.md) | Generated RTL, its spec and test vectors are committed |
| [0012](0012-cms-lumisection-number-travels-with-the-strobe.md) | The CMS lumisection number travels with the strobe |
| [0013](0013-iov-recorded-on-readback.md) | An IOV is recorded when the trigger reports the new threshold in force |
| [0014](0014-append-only-enforced-by-postgres-triggers.md) | Append-only and IOV order enforced by PostgreSQL triggers |
| [0015](0015-one-tracked-ipbus-client.md) | The supervisor is the only tracked IPbus client |
| [0016](0016-noise-burst-as-a-hard-jet-from-a-noisy-tower.md) | A noise burst is a noisy tower adding a hard jet to real events |
| [0017](0017-compose-for-the-stack-native-processes-for-e2e.md) | Compose runs the stack; the e2e scenarios run native processes |
| [0018](0018-linear-output-layer.md) | A linear output layer, so that training does not depend on the seed |
| [0019](0019-act-early-and-never-loosen-in-safe-mode.md) | The controller acts early on a clear excess or deficit; the safe menu never lowers the threshold |

# 0011. Generated RTL, its spec and its test vectors are committed

- Status: accepted
- Date: 2026-12-10

## Context

Generating the scorer needs the 1.5 GB dataset, a trained model and the
Python toolchain (HGQ2, da4ml), about ten minutes. CI and a fresh clone
should still be able to lint, simulate and synthesize the RTL and run the
emulator. da4ml's support modules are its own LGPL-3.0 source, which the
generated Verilog instantiates.

## Options

- Generate in CI. Cost: CI would need the dataset, and every job would
  retrain.
- Commit the generated Verilog, the spec the integer reference reads, a small
  vector file (`tests/golden/rtl/qae_vectors.bin`) and da4ml's support
  modules. Cost: generated files in the repository, and LGPL-3.0 files next
  to Apache-2.0 code.
- Fetch da4ml's support modules at build time. Cost: the build depends on
  the network and on a package index keeping that exact version.

## Decision

`rtl/generated/qae_score/` is committed: the Verilog, `spec.json`,
`PROVENANCE.json` (model hash, generator version) and da4ml's unchanged
support modules in `static/`, with the LGPL-3.0 text (`LICENSE`) and the
GPL-3.0 text it builds on (`COPYING`, also `LICENSES/GPL-3.0.txt`).
`make rtl-export` rewrites the directory. The full 5.1-million-event
vectors are regenerated locally, not committed.

## Consequences

CI checks the RTL against the committed vectors without the dataset, and the
full bit-exact gate runs locally (`make rtl-bitexact`). The LGPL-3.0 files
are conveyed with both licence texts and unmodified, which keeps the
obligations simple; NOTICE lists them. Pre-commit hooks skip
`rtl/generated/` so formatting never alters generated files.

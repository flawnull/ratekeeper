# ratekeeper design

Status: rev 3, 25 Nov 2026. This is the technical design. Each build piece in section 3 has a gate, and nothing above a gate starts until the gate passes.

## 0. The project in one paragraph

ratekeeper is a closed-loop emulation of an adaptive Level-1 anomaly-detection trigger. A quantization-aware autoencoder is compiled to Verilog, simulated bit-exactly with Verilator, and wrapped in a trigger emulator that CERN's IPbus software can talk to. A Go trigger supervisor reads per-lumisection rate counters over IPbus, steers the anomaly threshold to hold a bandwidth budget, falls back to a safe menu when anything goes wrong, and records every configuration in an append-only conditions database so the menu applied to any event can be reconstructed offline. It builds on "Towards a Self-Driving Trigger at the LHC" (arXiv:2601.08910) and its CMS 2016 Open Data samples, and closes three gaps that paper lists: no hardware implementation, a toy compute-cost model, and no integration with trigger control and configuration bookkeeping.

## 1. Physical hardware: none

Everything runs on a laptop, in Docker, and in GitHub Actions.

- The FPGA logic is real Verilog, simulated cycle-accurately by Verilator. Anyone can run it.
- Final synthesis with Vivado, for official LUT/DSP/timing numbers, runs once on a rented x86 Linux VM. It targets parts the free Vivado ML Standard edition supports (XCKU5P, Zynq UltraScale+ ZU7; confirm the device list for the Vivado version used). Virtex UltraScale+ (VU9P/VU13P, the parts CMS Phase-2 boards use) needs a paid licence, so results are reported next to published VU13P capacity, and the report says so.

## 2. Presentation rules

- Vocabulary: lumisection (2^18 LHC orbits, about 23.3 s), bunch crossing (25 ns, 40 MHz), L1 accept budget, prescale, menu, conditions, interval of validity (IOV), run control states, safe menu.
- Limits are stated up front: emulated time, not real 40 MHz; open data is sparse, so the event-time model is explicit; free-tier FPGA part, not VU13P.
- Open-data etiquette: plots say "CMS 2016 Open Data" as the data source and never imply a CMS result. Follow the CERN Open Data terms and cite dataset DOIs.
- Credit: the paper and its authors, the Zenodo record (CC BY 4.0), hls4ml, da4ml, HGQ2, IPbus.

The README's first screen carries one sentence on what the project is, one figure (rate held at budget through a pileup ramp and an injected fault, fixed menu vs controller), one command to run it, and three numbers: bit-exact over N events, latency in ns and LUTs on a named part, and rate deviation from budget. Every number there is produced by a Makefile target and re-checked in CI.

## 3. Build order: foundation, walls, decoration

### Foundation (no gaps allowed)

| ID | Piece | Gate (done means) |
|---|---|---|
| F1 | Repo skeleton, toolchains, pre-commit, CI on every push, licences | Fresh clone + `make check` passes on Linux and macOS; CI green |
| F2 | Data pipeline: Zenodo fetch, checksum verify, schema doc, small committed fixture | `make data` is idempotent; checksums match; `docs/data.md` lists every field; fixture under 5 MB drives all CI tests |
| F3 | Float reproduction of the paper (fixed menu vs PD, HT and AD paths) | `make reproduce` regenerates figures that match the paper qualitatively; `docs/results.md` lists every mismatch and why |
| F4 | Provenance: every artifact (dataset, model, RTL, menu) gets a content hash; one hashing scheme shared by Python, C++ and Go | Same input gives the same hash in all three languages (cross-language golden test) |
| F5 | Quantized model (HGQ2) with an integer reference implementation | Integer reference equals HGQ2 fixed-point output exactly on the full eval set |
| F6 | RTL: da4ml Verilog + hand-written SystemVerilog `trigger_top` (threshold register, comparator, double-buffered lumisection counters); Verilator build | Verilator lint `-Wall` clean; RTL output equals integer reference on every event in the eval set (zero mismatches, count printed) |

### Walls

| ID | Piece | Gate |
|---|---|---|
| W1 | `l1emu`: C++ trigger emulator around the Verilated RTL, event replay, IPbus 2.0 UDP target | Replays a run end to end; IPbus read/write/RMW round-trips; protocol parser fuzzed |
| W2 | `supervisor`: Go run control FSM, controllers, safeguards, IPbus client, conditions DB | Unit + property tests; controller invariants hold (never exceeds clamp or slew limit) |
| W3 | Docker Compose stack + end-to-end scenario suite including fault injection | `make e2e` runs every scenario in CI and asserts on the conditions DB and metrics |
| W4 | Physics studies (section 9) | Each study is one script, one figure, one paragraph in `docs/results.md` |
| W5 | Vivado synthesis on the cloud VM | Utilization + timing reports committed with tool version and part; numbers in README |

### Decoration (only after W1 to W3 pass)

- D1 Grafana dashboard styled like an online rate monitor.
- D2 uHAL conformance test: CERN's IPbus client (uHAL, Python bindings) reads and writes the emulator's registers in CI. Promote to walls if time allows.
- D3 Signal injection demo: mix simulated BSM events (H→AA→4b) into the stream at a known rate and show how many the trigger keeps, live.
- D4 Technical note on Zenodo with DOI, `CITATION.cff`.
- D5 Docs site (MkDocs Material) built in CI.
- D6 Terminal recording of `make demo` in the README.
- D7 Cross-check backend: same model through hls4ml, compare resources with da4ml.
- D8 Two-path menu (HT + AD) with bandwidth sharing, as in the paper's Case 2.

If time slips, cut decoration first, then fault-scenario breadth (keep scenarios 1, 3 and 5), never the foundation gates or the end-to-end slice.

## 4. Architecture

```
                         offline (Python)                                   │  online (emulated)
                                                                            │
 Zenodo HDF5 ──► dataprep ──► train (HGQ2) ──► integer ref ──► da4ml ──► Verilog core
 (CC BY 4.0)    checksums      model.keras      bit-exact       RTL gen     + trigger_top.sv
                 schema         + model hash     reference                  (threshold reg,
                                                                            │  comparator, LS counters)
                                                                            │        │ Verilator
                                                                            │        ▼
 event replay file ─────────────────────────────────────────────────────────┼──► l1emu (C++23)
 (binary, per-event fixed-point inputs, NPV, run, synthetic BX/LS)          │    ├─ replay clock, event-time model
                                                                            │    ├─ Verilated trigger_top
                                                                            │    ├─ IPbus 2.0 UDP target ◄─────┐
                                                                            │    └─ fault injection hooks      │ IPbus/UDP
                                                                            │                                   │ (uHAL can
                                                                            │    supervisor (Go) ──────────────┘  connect too)
                                                                            │    ├─ run control FSM
                                                                            │    ├─ controller + safeguards
                                                                            │    ├─ safe-menu fallback, alarms
                                                                            │    ├─ operator API (bounded overrides)
                                                                            │    ├─ /metrics ──► Prometheus ──► Grafana
                                                                            │    └─ conditions DB (PostgreSQL, append-only)
                                                                            │              │
 offline analysis ◄──── menu reconstruction for any (run, LS) ◄────────────┼──────────────┘
 (figures, results)     + accepted-event archive (ROOT files via uproot)    │
```

Design rules:

- **Fast path vs slow control.** Per-event logic lives in RTL and the emulator hot loop: deterministic, no allocation, no locks, no I/O. Everything adaptive lives in the supervisor and acts only at lumisection boundaries through registers. This is the same split as real firmware vs online software.
- **Registers are the only interface.** The supervisor never calls into the emulator; it reads and writes an address table over IPbus, as it would with a real board. Swapping the emulator for hardware changes a URI, not code.
- **Counters are latched.** At each lumisection boundary the RTL copies live counters into shadow registers, so the supervisor reads a consistent snapshot while counting continues.
- **Fail safe.** Exceeding the bandwidth budget is the failure that hurts DAQ; losing some physics for a few lumisections is recoverable. Every ambiguous situation resolves to the safe menu.
- **Everything is versioned.** No threshold, model or RTL build is applied without a menu key in the conditions DB first.

## 5. Components and technology choices

| Component | Choice | Reason |
|---|---|---|
| ML | Python 3.12, Keras 3, HGQ2, da4ml >= 0.6 | The current fast-ML stack. HGQ2 gives per-weight quantization and resource estimates; da4ml emits Verilog directly and runs on macOS arm64, so no Vivado in the loop |
| Data | h5py + hdf5plugin, numpy; uproot for ROOT output | HDF5 is how the dataset ships; ROOT is what physicists open |
| Plots | matplotlib + mplhep | HEP-standard look |
| RTL | da4ml Verilog core + hand-written SystemVerilog wrapper | The control logic (registers, counters, latching) stays small and reviewable |
| Simulation | Verilator 5 | Fast, open-source, cycle-accurate, used across HEP |
| Emulator | C++23, CMake, Catch2 v3, Asio for UDP | Verilator emits C++; C++ is the language of CMS online and offline software. C++23 because the control path uses `std::expected` (section 7), which C++20 lacks |
| Supervisor | Go (current stable), stdlib `log/slog`, `pgx`, `sqlc`, `goose`, Prometheus client | Single static binary, simple concurrency, easy to test. The IPbus boundary keeps the supervisor language-neutral |
| Control protocol | IPbus 2.0 over UDP | CERN-developed register protocol used on CMS boards. uHAL connects with a URI like `ipbusudp-2.0://localhost:50001` plus an address-table XML. We implement the target side and a Go client from the public spec |
| Conditions DB | PostgreSQL 18 | Real constraints (append-only via revoked UPDATE/DELETE + trigger), transactions |
| Observability | Prometheus + Grafana, provisioned as code | What CERN monitoring stacks use |
| Packaging | Docker Compose, images pinned by digest | One command, any machine |
| Python tooling | uv (lockfile), ruff, mypy --strict, pytest, hypothesis | Fast, reproducible, strict |
| C++ tooling | clang-format, clang-tidy, ASan/UBSan/TSan builds in CI | Catches memory and concurrency bugs early |
| Go tooling | gofmt, golangci-lint, `go test -race`, native fuzzing | Standard |
| CI | GitHub Actions: lint, unit, bit-exact, e2e, docs | Every claim in the README is re-proven on every push |

Deliberately excluded: Kafka, Kubernetes, LLM features, a custom web frontend, blockchain or "tamper-proof" language, novelty claims.

## 6. Repository layout

Directories appear when their gate starts; empty placeholders are not committed.

```
ratekeeper/
├── README.md                  # first screen: what, figure, one command, three numbers
├── LICENSE, NOTICE            # Apache-2.0; third-party data and credits in NOTICE
├── CITATION.cff               # D4
├── Makefile                   # the only entry point: check, data, reproduce, rtl, demo, e2e, figures
├── docker-compose.yml         # W3
├── address_table/
│   └── trigger_top.xml        # uHAL-format address table; single source of truth for registers
├── ml/                        # Python package `ratekeeper`
│   ├── pyproject.toml, uv.lock
│   ├── src/ratekeeper/{data,features,models,quant,reference,export,provenance,replay}/
│   └── tests/
├── rtl/
│   ├── generated/             # da4ml output, regenerated in CI and diff-checked
│   ├── src/                   # hand-written SystemVerilog (trigger_top.sv, packages)
│   └── tests/                 # Verilator equivalence harness
├── l1emu/                     # C++23 emulator
│   ├── CMakeLists.txt, CMakePresets.json
│   ├── src/{replay,ipbus,core,faults}/
│   └── tests/
├── supervisor/                # Go
│   ├── cmd/{supervisor,rkctl}/
│   ├── internal/{runcontrol,controller,ipbus,conditions,metrics,operator,lhc}/
│   └── migrations/
├── tests/golden/              # cross-language fixtures every language tests against
├── analysis/                  # one script per result figure
├── deploy/{prometheus,grafana}/
├── e2e/                       # scenario definitions + runner
├── docs/
│   ├── DESIGN.md, results.md, limitations.md, data.md
│   └── adr/                   # architecture decision records
└── paper/                     # technical note (LaTeX)
```

## 7. Code style and conventions

- **One way to run things**: every action is a Makefile target. No "run this notebook".
- **No notebooks in the repo.** Analysis is scripts with fixed seeds that write figures to `docs/figures/`.
- **Typed everywhere**: mypy strict, Go's types, C++ with `-Wall -Wextra -Werror`.
- **Fixed-point is explicit**: every fixed-point quantity carries its format (total bits, integer bits, signedness) in its type or name, in all three languages.
- **Units in names**: `rate_hz`, `window_ls`, `latency_ns`.
- **Configuration**: YAML validated by pydantic (Python), struct tags + validation (Go); every config is hashed into provenance.
- **Errors**: never swallowed. Go wraps with `%w`; C++ uses `std::expected` on the control path, never exceptions in the hot loop.
- **Logs**: structured (JSON) with run and lumisection numbers on every line.
- **Comments explain why, not what.** Every non-obvious constant cites its source (paper section, spec page).
- **Docs-as-code**: each significant decision gets an ADR (context, options, decision, consequences), written when the decision is made.

## 8. Testing strategy

| Layer | What | Tool |
|---|---|---|
| Unit | Feature transforms, rate maths, controller step, IPbus packet encode/decode, conditions queries | pytest, Catch2, go test |
| Property | Controller never violates clamps or slew limit; menu key stable under field reordering; IPbus decode(encode(x)) == x | hypothesis, Go fuzzing |
| Golden cross-language | Same provenance hash, same fixed-point rounding and same timing constants in Python, C++, Go (and SystemVerilog where relevant) | shared JSON fixtures in `tests/golden/` |
| Bit-exact | HGQ2 fixed-point == integer reference == Verilator RTL, every event in the eval set | Python + Verilator |
| Protocol | IPbus target against our Go client; fuzzed malformed packets never crash the emulator; (D2) against CERN's uHAL | Go fuzz, libFuzzer, uHAL in a container |
| Physics regression | Signal efficiency at fixed rate and rate stability metrics stay within tolerance of committed baselines | pytest on fixture |
| End to end | Full stack in Compose; scenario runner drives a run and asserts on DB + metrics | e2e runner in Go |
| Sanitizers | Emulator under ASan/UBSan/TSan | CI matrix |

End-to-end scenarios (each a YAML file with expected outcomes):

1. Nominal run: configure, start, 200 lumisections, stop. Rate within budget tolerance; one IOV per threshold change; offline menu reconstruction matches what was applied for 1,000 random events.
2. Pileup ramp: rate held; fixed menu drifts (baseline comparison).
3. Sudden spike (noise burst injected): controller reacts within N lumisections; budget never exceeded beyond the stated transient bound.
4. Lost IPbus packets / delayed replies: reliability mechanism retries; no double-applied writes.
5. Stale counters (emulator stops latching): supervisor detects staleness, goes to safe menu, raises alarm.
6. Emulator crash and restart: supervisor detects, reconfigures from the conditions DB, resumes; IOVs show the gap.
7. Out-of-bounds operator override: rejected, recorded with reason.
8. Supervisor crash and restart mid-run: recovers state from the conditions DB, no duplicate IOVs.

## 9. Results the project must produce

Each is one script in `analysis/`, one figure, one paragraph.

1. **Reproduction**: fixed menu vs PD controller on the paper's real-data run (HT and AD paths).
2. **Quantization Pareto**: signal efficiency at fixed background rate vs model bit budget and estimated LUTs.
3. **Tail discretization**: rate as a function of threshold in LSB steps; the size of a one-step rate jump; resulting limit-cycle chattering under the PD controller; mitigation (more output bits, deadband, dithered or prescaled fractional threshold) and its cost.
4. **Update-window study**: rate variance and tracking lag vs window length (12 min down to 1 LS), in two regimes: the sparse open-data stream, and full-rate counting statistics (at 1 kHz one LS holds about 23k accepts, so Poisson noise is 1/sqrt(23300), about 0.65%). Shows when faster control helps (sudden changes) and when it doesn't (slow pileup drift).
5. **Measured cost model**: latency and resources from Vivado on XCKU5P replace the paper's toy computational-cost model; rerun its cost-aware menu case with measured numbers.
6. **Fault tolerance**: budget compliance across all e2e fault scenarios, one table.

## 10. Reproducibility and provenance

- `make reproduce` goes from raw Zenodo files to every figure with no manual step.
- Pinned everything: `uv.lock`, `go.sum`, CMake dependencies by commit and archive hash, GitHub Actions by commit SHA, Docker images by digest, Verilator and da4ml versions recorded.
- Seeds fixed and logged; training is deterministic on CPU (document any GPU non-determinism).
- Every artifact has a content hash; the conditions DB stores hashes, never paths.
- The repo records the exact Vivado version, part and clock constraint used for W5.

## 11. Conditions DB model (sketch)

- `dataset(hash, zenodo_doi, file, sha256)`
- `model(hash, dataset_hash, hgq2_config, git_sha, created_at)`
- `rtl_build(hash, model_hash, da4ml_version, part, clock_ns, verilog_sha256)`
- `menu(key, rtl_hash, threshold_lsb, prescale, controller_params_json)`: key = hash of canonical JSON
- `iov(run, since_ls, menu_key, cause, actor, created_at)`: since-only IOVs (validity runs until the next `since`), so the table stays append-only
- `ls_summary(run, ls, n_seen, n_accepted, rate_hz, threshold_lsb, state, flags)`
- UPDATE and DELETE revoked; a trigger rejects them. One query answers "which menu applied to (run, ls)?".

## 12. Risks and fallbacks

| Risk | Fallback |
|---|---|
| HGQ2 → da4ml tracing fails for the chosen architecture | Simplify the encoder to dense layers only (the paper's model is a single dense bottleneck, which da4ml handles); hls4ml as backup |
| Open data lacks real lumisection timing | Explicit synthetic event-time model with documented assumptions; NPV ordering as in the paper |
| IPbus reliability mechanism takes too long | Ship read/write/RMW without resend first, add reliability as a wall item |
| uHAL container won't build | Keep our own conformance suite from the spec; D2 stays decoration |
| Vivado VM problems | Report da4ml's own resource estimate, clearly labelled as an estimate |
| Verilator versions differ between Linux apt and macOS Homebrew | From F6 on, the bit-exact gate runs in a pinned Verilator container image; local versions only lint |

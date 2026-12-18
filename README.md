# ratekeeper

An open-source emulation of a self-adjusting anomaly-detection trigger for the LHC, built end to end: from the neural network, down to the chip logic that runs it, to the control software that keeps it at its rate budget.

![A whole recorded LHC run replayed through the trigger's hardware simulation. With a fixed threshold the rate of kept events falls from 244 kHz to 19 kHz; under the supervisor it stays near the 100 kHz budget and recovers from an injected burst of detector noise](docs/figures/closed_loop_run283408.png)

*One recorded LHC run (CMS 2016 Open Data, Run 283408), replayed lumisection by lumisection through a cycle-accurate simulation of the trigger hardware. With a fixed threshold, the rate of kept events falls from 244 kHz to 19 kHz as conditions change. Under ratekeeper's supervisor it averages 96.7 kHz against a 100 kHz budget, and recovers after an injected burst of detector noise. Data: CMS 2016 Open Data; this is not a CMS result.*

## The problem

At the LHC, bunches of protons cross 40 million times a second, and almost all of those collisions have to be thrown away, because there is no way to store them all. The first filter, the Level-1 trigger, runs on FPGAs and has a few microseconds to decide whether to keep each collision.

Most trigger rules look for signatures physicists already expect. An *anomaly-detection* trigger works the other way round: a small neural network learns what ordinary collisions look like, and the trigger keeps the ones the network finds unusual. That gives physics nobody predicted a chance to be recorded. CMS has run triggers like this since 2024.

A fixed threshold on the anomaly score has a weakness. Conditions change during a run (for example, the number of overlapping collisions falls as the beams lose intensity), so the rate of kept events drifts. Too high, and the data-acquisition system downstream is overloaded. Too low, and physics is lost. A 2026 paper by Emami et al., ["Towards a Self-Driving Trigger at the LHC"](https://arxiv.org/abs/2601.08910), proposed a trigger that adjusts its own threshold to hold the rate steady, and demonstrated it in offline software.

## What ratekeeper does

ratekeeper asks what it takes to run that idea as a real system, and builds each piece:

1. **Reproduces the paper** from its public data, and documents every place where the results differ and why.
2. **Turns the neural network into hardware.** The network is trained to work in integer arithmetic, then compiled to Verilog, the language FPGA logic is written in.
3. **Proves the hardware is exact.** The simulated Verilog gives the same answer as the software on every one of 5.1 million events, with zero mismatches.
4. **Runs it as a trigger.** A C++ emulator steps that logic clock cycle by clock cycle and exposes its settings and counters over IPbus, the protocol CERN uses to control electronics boards.
5. **Keeps the rate on budget.** A supervisor in Go reads the trigger's counters, adjusts the threshold, falls back to safe settings when something breaks, and records every setting in a database, so it is always possible to reconstruct afterwards which settings applied to any event.
6. **Breaks it on purpose.** Eight end-to-end tests inject failures (lost network packets, crashed processes, frozen counters, a bad operator command) and check from the database that the system recovered and never applied a setting it did not record.

## What it found

- **Training the same network twice can give a very different trigger.** Changing only the random seed, the paper's recipe gives between 45.8% and 88.3% efficiency on top-quark pair events at the same background rate. One seed matches the published model (88.3% against 89.0%). A single training run is not a measurement. ([details](docs/RESULTS.md#seed-dependence))
- **Moving to integer hardware arithmetic costs nothing measurable**, and the generated hardware matches the software exactly. ([details](docs/RESULTS.md#f5-the-quantized-autoencoder-and-its-integer-reference))
- **The paper's controller is closer to instability than it looks.** The gain its figure needs is a factor of 2.4 below the point where the feedback loop starts to oscillate. At three times that gain, 77% or more of simulated runs swing by up to 130 kHz. ([details](docs/RESULTS.md#study-3-how-coarse-the-threshold-can-be))
- **Faster control helps with sudden problems, not slow drift, and only at full LHC counting rates.** Adjusting every 1 to 2 lumisections (a lumisection is about 23 seconds of beam) cuts the time a noise burst keeps the rate over budget from 83 lumisections to 9 to 11. In the public data, with only about 1.6 kept events per lumisection, shorter update windows just add noise. ([details](docs/RESULTS.md#study-4-the-update-window))
- **Soft detector noise is invisible to this model.** An extra jet below about 200 GeV barely moves the anomaly score, so only hard noise raises the rate. ([details](docs/RESULTS.md#open-questions))

## Key numbers

| | |
|---|---|
| **Hardware matches software** | The simulated Verilog equals the integer reference on all 5,108,498 evaluation events, 0 mismatches; the integer reference equals the trained quantized model on all 5,108,493 events it was checked on |
| **Speed and size** | 8 clock cycles, 22.2 ns at a 360 MHz clock; about 2,380 LUTs, 1,608 flip-flops and 26 DSP slices on Xilinx UltraScale+. These are estimates from the open-source Yosys tool; vendor synthesis with Vivado is still to come |
| **Rate control** | Mean 96.7 kHz against the 100 kHz budget, RMS deviation 29.7 kHz per update window outside the noise burst. A fixed threshold: mean 61.7 kHz, RMS deviation 73.2 kHz |

These numbers need the full 1.5 GB dataset, so they are produced locally. CI re-runs every check on a small committed sample of the data, including all eight failure scenarios. Every number, every difference from the paper, and the open questions are in [docs/RESULTS.md](docs/RESULTS.md).

## Status

**Done:** reproduction of the paper, the quantized model, the Verilog and its exactness check, the emulator, the supervisor and its database, the eight failure scenarios, a container stack, and four of six planned studies.

**Not yet:** the study of accuracy against chip size, a cost model built from measured hardware numbers, and vendor synthesis with Vivado, which needs a licensed machine. The full build plan and its checkpoints are in [docs/DESIGN.md](docs/DESIGN.md), and the detailed state is [below](#build-state).

## Try it

Reproducing the paper's figures needs only git, make and [uv](https://docs.astral.sh/uv/):

```bash
git clone https://github.com/flawnull/ratekeeper.git && cd ratekeeper
make data        # downloads and verifies 1.5 GB from Zenodo, about 8 minutes
make reproduce   # the paper's figures, about 3 minutes
```

To run the whole system in containers (database, emulator, supervisor, Prometheus) with only Docker and uv:

```bash
make compose-up      # builds the images, starts the stack on a looping replay
make compose-check   # supervisor running, settings recorded, metrics scraped
make compose-down
```

The supervisor's status is then at http://127.0.0.1:8080/status and Prometheus at http://127.0.0.1:9090.

The full chain, step by step, needs the [development toolchain](#development) and PostgreSQL:

```bash
make quantize-ad     # quantization-aware training, exactness check on 5.1 M events
make rtl-export      # Verilog with da4ml, plus test vectors
make rtl-bitexact    # the Verilog against the integer reference, every event
make replay          # the run, cut into lumisections, for the emulator
export RATEKEEPER_PG_DSN="$(make -s pg-start)"
make closed-loop     # the figure at the top: about a minute per run
make e2e             # the eight failure scenarios
```

`git diff docs/figures/` shows whether anything changed.

## How it fits together

```
 replay of Run 283408          l1emu (C++23)                            supervisor (Go)
 by lumisection  ───────▶  Verilated trigger_top  ◀── IPbus 2.0/UDP ──▶  run control FSM
                           ├ qae_score (da4ml RTL)                       PD controller + safeguards
                           ├ threshold, double-buffered                  │
                           └ per-lumisection counters                    ▼
                                                                  conditions DB (PostgreSQL)
                                                                  menus by content hash, IOVs,
                                                                  lumisections, alarms
```

- **Model.** The paper's autoencoder with a two-dimensional bottleneck, trained with quantization-aware training in [HGQ2](https://github.com/calad0i/HGQ2) on fixed-point inputs that represent the Level-1 jets exactly. ratekeeper's own integer reference reproduces it bit for bit.
- **Hardware logic.** [da4ml](https://github.com/calad0i/da4ml) generates the scorer as a 7-stage pipeline. A hand-written `trigger_top` adds the threshold register, the comparator and double-buffered per-lumisection counters. Both are verified under Verilator: the scorer against the integer reference on every event, `trigger_top` against a randomized reference model.
- **Emulator.** Replays recorded lumisections through the simulated trigger and serves its registers over IPbus 2.0, with the protocol's retransmission mechanism, a fuzzed packet parser, and hooks for injecting faults.
- **Supervisor.** Reads the counters, steers the threshold, falls back to a safe setting when counters stop updating, reconnects after a crash, and records each setting from the moment the trigger reports it in force, so offline reconstruction gives exactly what was applied.
- **Failure scenarios.** Eight scenarios run both processes against PostgreSQL and check the database afterwards: normal running, changing pileup, a noise burst, lost packets, frozen counters, an emulator crash, a rejected operator override, and a supervisor restart.

Every significant design choice has a short decision record in [docs/adr/](docs/adr/README.md), for example why registers over IPbus are the only interface between the two processes, and why the database refuses updates and deletions.

### Terms used here

| Term | Meaning |
|---|---|
| Level-1 (L1) trigger | The first, hardware-based filter that decides which collisions to keep |
| Lumisection (LS) | A fixed slice of LHC running time, 2^18 orbits or about 23.3 seconds; the unit in which rates are counted |
| Rate budget | How many kept events per second the systems downstream can absorb; 100 kHz here, following the paper |
| Menu | The set of trigger settings in force, here the anomaly threshold |
| IOV (interval of validity) | The range of lumisections during which one menu applied |
| RTL / Verilog | The description of digital logic that an FPGA is built from |
| IPbus | CERN's protocol for reading and writing registers on electronics boards over the network |
| Bit-exact | Identical output, bit for bit, not just close |

## Build state

| Checkpoint | Piece | State |
|---|---|---|
| F1 | Repo skeleton, toolchains, pre-commit, CI | done |
| F2 | Data pipeline | done: fetch, schema, fixture ([docs/data.md](docs/data.md)) |
| F3 | Reproduction of the paper | done: HT and AD paths ([docs/RESULTS.md](docs/RESULTS.md)) |
| F4 | Cross-language provenance hashing | done: Python, Go and C++ pass every vector in `tests/golden/provenance` |
| F5 | Quantized model + integer reference | done: equal on 5,108,493 events |
| F6 | Verilog, bit-exact under Verilator | done: Verilator `-Wall` clean, 0 mismatches on 5,108,498 events |
| W1 | Emulator, IPbus 2.0 target | done: replay, read/write/RMW, retransmission, fuzzed parser |
| W2 | Supervisor | done: state machine, controller (safeguards fuzzed), IPbus client, conditions DB |
| W3 | End-to-end scenarios, Compose stack | done: all eight scenarios pass; the Compose stack passes its smoke test |
| W4 | Studies | 1 (reproduction), 3 (threshold width), 4 (update window) and 6 (failures) done; 2 (accuracy against chip size) and 5 (measured cost model) not started |
| W5 | Vivado synthesis | not started (needs a licensed machine) |

## Credits

The method, the data preparation and the published autoencoder scores come from S. Emami, C. Tosciri, G. Salvi, Z. Ding, Y. Chen, A. Gandrakota, C. Herwig, D. W. Miller, J. Ngadiuba and N. Tran, "Towards a Self-Driving Trigger at the LHC: Adaptive Response in Real Time", [arXiv:2601.08910](https://arxiv.org/abs/2601.08910) (2026).

The data are their samples derived from CMS 2016 Open Data, published on Zenodo as [doi:10.5281/zenodo.17399948](https://doi.org/10.5281/zenodo.17399948) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). `make data` downloads them; they are not redistributed here. See [NOTICE](NOTICE).

The quantized model is trained with HGQ2 and compiled to Verilog with da4ml; the IPbus protocol is CERN's (C. Ghabrous Larrea et al., JINST 10 (2015) C02019).

## Development

Requirements: git, [uv](https://docs.astral.sh/uv/), Go, CMake >= 3.25, a C++23 compiler, Verilator >= 5. `uv` fetches Python 3.12 and every Python tool; `go.mod` pins the Go toolchain and Go downloads it if needed. The end-to-end targets also need PostgreSQL >= 14, the Compose targets Docker; `make rtl-synth` needs Yosys; `make fuzz-cpp` needs clang >= 19.

macOS:

```bash
brew install uv go cmake verilator postgresql yosys
```

Ubuntu 24.04:

```bash
sudo apt-get install -y cmake g++ verilator golang postgresql yosys && curl -LsSf https://astral.sh/uv/install.sh | sh
```

Then:

```bash
make doctor   # checks the toolchain
make setup    # installs pinned tools, Python dependencies and git hooks
make check    # every linter and test, in every language
```

`make help` lists every target.

## Layout

| Directory | Contents |
|---|---|
| `ml/` | Python package: data, training, quantization, integer reference |
| `analysis/` | One script per result; each writes figures and JSON to `docs/figures/` |
| `rtl/` | Hand-written SystemVerilog, the generated scorer, Verilator testbenches |
| `l1emu/` | C++23 trigger emulator and IPbus 2.0 target |
| `supervisor/` | Go supervisor, IPbus client, conditions DB, end-to-end runner |
| `e2e/` | End-to-end scenarios |
| `deploy/`, `docker-compose.yml` | Container images and the Compose stack |
| `address_table/` | uHAL address table of the trigger's registers |
| `tests/golden/` | Fixtures every language tests against |
| `docs/` | Design, results, register map, [decision records](docs/adr/README.md) |

## Licence

Apache-2.0, except the da4ml support modules in `rtl/generated/qae_score/static/`, which stay under LGPL-3.0 with their licence texts next to them. See [NOTICE](NOTICE) for data and third-party credits.

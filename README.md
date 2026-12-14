# ratekeeper

ratekeeper is a closed-loop emulation of an adaptive Level-1 anomaly-detection trigger: a quantized autoencoder compiled to Verilog and simulated bit-exactly, a trigger emulator that speaks IPbus, and a supervisor that holds the L1 accept rate at its budget one lumisection at a time, recording every menu in an append-only conditions database. It builds on "Towards a Self-Driving Trigger at the LHC" ([arXiv:2601.08910](https://arxiv.org/abs/2601.08910)).

**Status:** foundation (F1 to F6) and walls W1 to W3 done, with physics studies 1, 3, 4 and 6 of W4. Still open: studies 2 and 5, and Vivado synthesis (W5), which needs a licensed machine. Gates and their state are listed [below](#build-state).

![L1 accept rate and threshold per 31-lumisection window through CMS 2016 Open Data Run 283408, replayed through the trigger RTL: a fixed threshold drifts from 244 kHz to 19 kHz, while the supervisor holds a mean of 96.7 kHz against a 100 kHz budget and recovers from an injected noise burst](docs/figures/closed_loop_run283408.png)

Every recorded lumisection of Run 283408 replayed through the Verilated trigger, once with a fixed threshold and once under the supervisor, with a noisy calorimeter tower adding a 500 GeV jet to 2% of the events of lumisections 1200 to 1300. Rates are the trigger's own lumisection counters as the conditions database recorded them. Data: CMS 2016 Open Data; this is not a CMS result.

| | |
|---|---|
| **Bit-exact** | the RTL equals the integer reference and the HGQ2 model on all 5,108,498 evaluation events, 0 mismatches (`make quantize-ad`, `make rtl-bitexact`) |
| **Latency and size** | 8 clock cycles, 22.2 ns at the 360 MHz target clock; 2,380 LUTs, 1,608 flip-flops and 26 DSP48E2 on Xilinx UltraScale+ (`make rtl-synth`). Size is a Yosys estimate and timing is not yet verified: both await Vivado (W5) |
| **Rate** | mean 96.7 kHz against the 100 kHz budget, RMS deviation 29.7 kHz per 31-lumisection window outside the noise burst (its recovery included); the fixed menu: 61.7 kHz and 73.2 kHz (`make closed-loop`) |

The three rows need the 1.5 GB dataset, so they are produced locally; CI re-runs every gate on the committed fixture, including all eight end-to-end scenarios on a replay built from it. Numbers and every difference from the paper: [docs/RESULTS.md](docs/RESULTS.md).

## What it found

- **The paper's autoencoder is reproducible, but one training is not a measurement.** The same recipe, varied only in its random seed, gives 45.8% to 88.3% tt̄ efficiency at 0.25% background over nine seeds; one seed matches the published model (88.3% against 89.0%). Models that reconstruct the background better trigger worse. ([F3b](docs/RESULTS.md#seed-dependence))
- **Quantizing to the hardware's own input grids costs nothing measurable**, and the generated RTL equals the integer reference on every event. ([F5](docs/RESULTS.md#f5-the-quantized-autoencoder-and-its-integer-reference), [F6](docs/RESULTS.md#f6-the-rtl))
- **The controller gain the paper's figure needs sits a factor of 2.4 below instability.** Its loop gain at the operating point is 0.83; at three times the gain, 77% or more of simulated runs oscillate by up to 130 kHz. ([study 3](docs/RESULTS.md#study-3-how-coarse-the-threshold-can-be))
- **A faster loop helps against sudden changes, not slow drift, and only with full-rate counting.** Updating every 1 to 2 lumisections cuts the time a noise burst spends over budget from 83 lumisections to 9 to 11; with the open data's 1.6 accepts per lumisection, shorter windows only add noise. ([study 4](docs/RESULTS.md#study-4-the-update-window))
- **A soft noise jet does not look anomalous to this model.** Below about 200 GeV an added jet fills an empty jet slot and barely moves the score, so a realistic noise burst has to be hard. ([open question 7](docs/RESULTS.md#open-questions))

## Run it

Reproducing the paper's figures needs only git, make and [uv](https://docs.astral.sh/uv/):

```bash
git clone https://github.com/flawnull/ratekeeper.git && cd ratekeeper
make data        # downloads and verifies 1.5 GB from Zenodo, about 8 minutes
make reproduce   # the paper's HT and AD figures (F3), about 3 minutes
```

The whole chain needs the [development toolchain](#development) and PostgreSQL:

```bash
make quantize-ad     # F5: quantization-aware training, bit-exact check on 5.1 M events
make rtl-export      # F6: Verilog with da4ml, and test vectors
make rtl-bitexact    # F6: the RTL against the integer reference, every event
make replay          # the run, cut into its lumisections, for the emulator
export RATEKEEPER_PG_DSN="$(make -s pg-start)"
make closed-loop     # the figure above: about a minute per run
make e2e             # the eight fault scenarios
```

`git diff docs/figures/` shows whether anything changed.

To run the whole stack in containers (PostgreSQL, the emulator, the supervisor, Prometheus), with only Docker and uv:

```bash
make compose-up      # builds the images, starts the stack on a looping replay
make compose-check   # supervisor running, IOVs recorded, metrics scraped
make compose-down
```

The supervisor's status is then at http://127.0.0.1:8080/status and Prometheus at http://127.0.0.1:9090.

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

- **Model (F5).** The paper's d = 2 autoencoder, trained with quantization-aware training in [HGQ2](https://github.com/calad0i/HGQ2) on fixed-point inputs that hold the Level-1 jets exactly. ratekeeper's own int64 reference reproduces it bit for bit.
- **RTL (F6).** [da4ml](https://github.com/calad0i/da4ml) writes the scorer as a 7-stage pipeline; a hand-written `trigger_top` adds the threshold register, comparator and double-buffered lumisection counters. Both are verified under Verilator: the scorer against the integer reference on every event, `trigger_top` against a randomized reference model.
- **Emulator (W1).** Replays recorded lumisections through the Verilated trigger and serves its registers over IPbus 2.0, with the protocol's reliability mechanism, a libFuzzer harness, and fault injection.
- **Supervisor (W2).** Reads the counters, steers the threshold, falls back to a safe menu when counters go stale, reconnects after a crash, and records each interval of validity when the trigger reports the new threshold in force, so offline reconstruction gives exactly what was applied.
- **End to end (W3).** Eight scenarios run both processes against PostgreSQL and assert on the database: nominal, pileup ramp, noise burst, lost packets, stale counters, emulator crash, rejected override, supervisor restart.

## Build state

| Gate | Piece | State |
|---|---|---|
| F1 | Repo skeleton, toolchains, pre-commit, CI | done |
| F2 | Data pipeline | done: fetch, schema, fixture ([docs/data.md](docs/data.md)) |
| F3 | Float reproduction of the paper | done: HT and AD paths ([docs/RESULTS.md](docs/RESULTS.md)) |
| F4 | Cross-language provenance hashing | done: Python, Go and C++ pass every vector in `tests/golden/provenance` |
| F5 | Quantized model + integer reference | done: equal on 5,108,493 events |
| F6 | RTL, bit-exact under Verilator | done: Verilator `-Wall` clean, 0 mismatches on 5,108,498 events |
| W1 | Emulator, IPbus 2.0 target | done: replay, read/write/RMW, reliability, fuzzed parser |
| W2 | Supervisor | done: FSM, controller (safeguards fuzzed), IPbus client, conditions DB |
| W3 | End-to-end scenarios, Compose stack | done: all eight scenarios pass; the Compose stack passes its smoke test |
| W4 | Physics studies | studies 1 (reproduction), 3 (threshold width), 4 (update window) and 6 (fault scenarios) done; 2 (quantization Pareto front) and 5 (measured cost model) not started |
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
make doctor
```

```bash
make setup
```

```bash
make check
```

`make help` lists every target.

## Layout

| Directory | Contents |
|---|---|
| `ml/` | Python package: data, training, quantization, integer reference |
| `analysis/` | One script per result; each writes figures and JSON to `docs/figures/` |
| `rtl/` | Hand-written SystemVerilog, the generated scorer, Verilator testbenches |
| `l1emu/` | C++23 trigger emulator and IPbus 2.0 target |
| `supervisor/` | Go supervisor, IPbus client, conditions DB, e2e runner |
| `e2e/` | End-to-end scenarios |
| `deploy/`, `docker-compose.yml` | Container images and the Compose stack |
| `address_table/` | uHAL address table of the trigger's registers |
| `tests/golden/` | Fixtures every language tests against |
| `docs/` | Design, results, register map, [decision records](docs/adr/README.md) |

## Licence

Apache-2.0, except the da4ml support modules in `rtl/generated/qae_score/static/`, which stay under LGPL-3.0 with their licence texts next to them. See [NOTICE](NOTICE) for data and third-party credits.

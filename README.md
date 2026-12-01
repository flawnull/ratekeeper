# ratekeeper

A closed-loop emulation of an adaptive Level-1 anomaly-detection trigger: a quantized autoencoder compiled to Verilog and simulated bit-exactly, a trigger emulator that speaks IPbus, and a supervisor that holds the L1 accept rate at a bandwidth budget, one lumisection at a time.

Status: foundation in progress. No result in this repository is claimed until its gate in [docs/DESIGN.md](docs/DESIGN.md#3-build-order-foundation-walls-decoration) passes in CI.

| Gate | Piece | State |
|---|---|---|
| F1 | Repo skeleton, toolchains, pre-commit, CI | done |
| F2 | Data pipeline | done: fetch, schema, fixture ([docs/data.md](docs/data.md)) |
| F3 | Float reproduction of the paper | HT path done ([docs/RESULTS.md](docs/RESULTS.md)); AD path next |
| F4 | Cross-language provenance hashing | Python and golden vectors done; Go and C++ to come |
| F5 | Quantized model + integer reference | not started |
| F6 | RTL, bit-exact under Verilator | not started |

Data source: CMS 2016 Open Data, via the Zenodo release of arXiv:2601.08910. This is not a CMS result.

## Development

Requirements: git, [uv](https://docs.astral.sh/uv/), Go, CMake >= 3.25, a C++23 compiler, Verilator >= 5. `uv` fetches Python 3.12 and every Python tool; `go.mod` pins the Go toolchain and Go downloads it if needed.

macOS:

```bash
brew install uv go cmake verilator
```

Ubuntu 24.04:

```bash
sudo apt-get install -y cmake g++ verilator golang && curl -LsSf https://astral.sh/uv/install.sh | sh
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
| `ml/` | Python package: data, training, quantization, integer reference, export |
| `rtl/` | Hand-written SystemVerilog and Verilator testbenches |
| `l1emu/` | C++23 trigger emulator |
| `supervisor/` | Go trigger supervisor |
| `tests/golden/` | Fixtures every language tests against |
| `docs/` | Design, decision records, results |

## Licence

Apache-2.0. See [NOTICE](NOTICE) for data and third-party credits.

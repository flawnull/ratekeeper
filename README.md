# ratekeeper

ratekeeper is a closed-loop emulation of an adaptive Level-1 anomaly-detection trigger, built on the paper "Towards a Self-Driving Trigger at the LHC" ([arXiv:2601.08910](https://arxiv.org/abs/2601.08910)).

**Status:** foundation stage. The paper's real-data reproduction is done; quantization, RTL and the control plane are next. No result is claimed until its gate in [docs/DESIGN.md](docs/DESIGN.md#3-build-order-foundation-walls-decoration) passes in CI.

![Anomaly-detection trigger rate on CMS 2016 Open Data run 283408: a fixed threshold drifts from 112 kHz to 40 kHz, while the PD controller holds a mean of 94.5 kHz against a 100 kHz target](docs/figures/ad_rate_run283408.png)

Anomaly-detection trigger rate through run 283408, using the paper's published autoencoder scores. A fixed threshold loses rate as pileup falls; the PD controller keeps it near the 100 kHz budget. Data: CMS 2016 Open Data; this is not a CMS result. Numbers and every difference from the paper: [docs/RESULTS.md](docs/RESULTS.md).

## Reproduce the figures

This needs only git, make and [uv](https://docs.astral.sh/uv/); uv installs Python 3.12 and the pinned packages on first use.

```bash
git clone https://github.com/flawnull/ratekeeper.git && cd ratekeeper
make data        # downloads and verifies 1.5 GB from Zenodo, about 8 minutes
make reproduce   # regenerates every figure and number in docs/figures/
```

`git diff docs/figures/` then shows whether anything changed. `make reproduce` runs the HT and AD paths. `make ad-seed-scan` (about 15 minutes) runs separately. Working on the code needs the full toolchain under [Development](#development).

| Gate | Piece | State |
|---|---|---|
| F1 | Repo skeleton, toolchains, pre-commit, CI | done |
| F2 | Data pipeline | done: fetch, schema, fixture ([docs/data.md](docs/data.md)) |
| F3 | Float reproduction of the paper | done: HT and AD paths ([docs/RESULTS.md](docs/RESULTS.md)) |
| F4 | Cross-language provenance hashing | Python and golden vectors done; Go and C++ to come |
| F5 | Quantized model + integer reference | not started |
| F6 | RTL, bit-exact under Verilator | not started |

## Credits

The method, the data preparation and the published autoencoder scores come from S. Emami, C. Tosciri, G. Salvi, Z. Ding, Y. Chen, A. Gandrakota, C. Herwig, D. W. Miller, J. Ngadiuba and N. Tran, "Towards a Self-Driving Trigger at the LHC: Adaptive Response in Real Time", [arXiv:2601.08910](https://arxiv.org/abs/2601.08910) (2026).

The data are their samples derived from CMS 2016 Open Data, published on Zenodo as [doi:10.5281/zenodo.17399948](https://doi.org/10.5281/zenodo.17399948) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). `make data` downloads them; they are not redistributed here. See [NOTICE](NOTICE).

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

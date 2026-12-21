# ratekeeper: every action is a target here. `make help` lists them.
#
# Kept compatible with GNU Make 3.81, the version macOS ships, so a fresh
# clone works without installing a newer make.

SHELL := /bin/bash
.DEFAULT_GOAL := help

ROOT := $(abspath $(dir $(lastword $(MAKEFILE_LIST))))
TOOLS_DIR := $(ROOT)/.tools
TOOLS_BIN := $(TOOLS_DIR)/bin

# Pinned tool versions. Bump each one in its own commit.
GOLANGCI_LINT_VERSION := v2.15.0
CLANG_FORMAT_VERSION := 23.1.5
CLANG_TIDY_VERSION := 23.1.4
PRE_COMMIT_VERSION := 4.7.0

# golangci-lint must be built with a Go at least as new as the one go.mod
# targets, so build it with exactly that toolchain.
GO_VERSION := $(shell awk '/^go /{print $$2}' $(ROOT)/supervisor/go.mod)
GOLANGCI_LINT := $(TOOLS_BIN)/golangci-lint-$(GOLANGCI_LINT_VERSION)-go$(GO_VERSION)
UVX := uvx --quiet
CLANG_FORMAT := $(UVX) --from clang-format==$(CLANG_FORMAT_VERSION) clang-format
CLANG_TIDY := $(UVX) --from clang-tidy==$(CLANG_TIDY_VERSION) clang-tidy
PRE_COMMIT := $(UVX) --from pre-commit==$(PRE_COMMIT_VERSION) pre-commit

# Zenodo record 10.5281/zenodo.17399948: CMS 2016 Open Data samples released
# with arXiv:2601.08910 (CC BY 4.0). A published record's files never change.
ZENODO_RECORD := 17399948
DATA_DIR := $(ROOT)/data
FIXTURE_DIR := $(ROOT)/tests/fixtures

# C++ build preset: dev, asan or tsan (see l1emu/CMakePresets.json).
PRESET ?= dev
# libFuzzer needs clang; clang 19 or later for std::expected with libstdc++ 13.
FUZZ_CXX ?= clang++

CXX_SOURCES = $(shell git -C $(ROOT) ls-files 'l1emu/*.cpp' 'l1emu/*.hpp')
CXX_TIDY_SOURCES = $(shell git -C $(ROOT) ls-files 'l1emu/*.cpp')
RTL_SOURCES := rtl/src/lhc_pkg.sv
RTL_BUILD := $(ROOT)/build/rtl
RTL_GEN := rtl/generated/qae_score
RTL_GEN_SOURCES = $(wildcard $(RTL_GEN)/*.v) $(wildcard $(RTL_GEN)/static/*.v)
RTL_VECTORS := $(ROOT)/tests/golden/rtl/qae_vectors.bin

.PHONY: help
help: ## List targets
	@grep -E '^[a-zA-Z0-9_-]+:.*## ' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS = ":.*## "}; {printf "  \033[36m%-14s\033[0m %s\n", $$1, $$2}'

.PHONY: doctor
doctor: ## Check that required toolchains are installed
	@scripts/doctor.sh

.PHONY: setup
setup: doctor tools ## Install pinned tools, Python deps and git hooks
	cd ml && uv sync --locked
	$(PRE_COMMIT) install --install-hooks

.PHONY: tools
tools: $(GOLANGCI_LINT) ## Install pinned tool binaries into .tools/

$(GOLANGCI_LINT):
	@mkdir -p $(TOOLS_BIN)
	cd supervisor && GOTOOLCHAIN=go$(GO_VERSION) GOBIN=$(TOOLS_BIN) go install github.com/golangci/golangci-lint/v2/cmd/golangci-lint@$(GOLANGCI_LINT_VERSION)
	mv $(TOOLS_BIN)/golangci-lint $@

# ---------------------------------------------------------------- aggregate

.PHONY: check
check: lint test ## Run every lint and test (the F1 gate)
	@echo "make check: all passed"

.PHONY: lint
lint: lint-py lint-go lint-cpp lint-rtl ## Run all linters and format checks

.PHONY: test
test: test-py test-go test-cpp test-rtl ## Run all tests

.PHONY: fmt
fmt: ## Format all sources in place
	cd ml && uv run ruff format . ../analysis && uv run ruff check --fix . ../analysis
	cd supervisor && gofmt -w .
	$(CLANG_FORMAT) -i $(CXX_SOURCES)

# ---------------------------------------------------------------- data

.PHONY: data
data: ## Download and verify the Zenodo dataset into data/ (about 1.5 GB)
	cd ml && uv run --locked python -m ratekeeper.data.fetch --record $(ZENODO_RECORD) --dest $(DATA_DIR)

.PHONY: inspect
inspect: ## Describe every file in data/ and rewrite the schema section of docs/data.md
	cd ml && uv run --locked python -m ratekeeper.data.inspect --data-dir $(DATA_DIR) --doc $(ROOT)/docs/data.md

.PHONY: inspect-fixture
inspect-fixture: ## Describe every file of the committed fixture (printed to stdout)
	cd ml && uv run --locked python -m ratekeeper.data.inspect --data-dir $(FIXTURE_DIR)

.PHONY: fixture
fixture: ## Rebuild tests/fixtures/ from data/ (seeded, deterministic)
	cd ml && uv run --locked python -m ratekeeper.data.fixture build --data-dir $(DATA_DIR) --out $(FIXTURE_DIR)

# ---------------------------------------------------------------- reproduction

.PHONY: reproduce
reproduce: reproduce-ht reproduce-ad ## Regenerate every reproduction figure and number from data/

.PHONY: reproduce-ht
reproduce-ht: ## Reproduce the paper's real-data HT figures (fixed menu vs PD) into docs/figures/
	cd ml && uv run --locked python ../analysis/reproduce_ht.py --data-dir $(DATA_DIR) --out-dir $(ROOT)/docs/figures

.PHONY: ad-seed-scan
ad-seed-scan: ## Retrain the autoencoder under 9 seeds and record the spread (about 15 min; not in reproduce)
	cd ml && uv run --locked python ../analysis/ad_seed_scan.py --data-dir $(DATA_DIR) --out-dir $(ROOT)/docs/figures

.PHONY: ad-recipe-scan
ad-recipe-scan: ## Retrain the autoencoder with the authors' earlier recipes, 5 seeds each (about 25 min; needs ad-seed-scan)
	cd ml && uv run --locked python ../analysis/ad_recipe_scan.py --data-dir $(DATA_DIR) --out-dir $(ROOT)/docs/figures

.PHONY: ad-stability
ad-stability: ## Why the seed decided the trigger, the fix, and the comparison with a plain HT cut
	cd ml && uv run --locked python ../analysis/ad_stability.py --data-dir $(DATA_DIR) --out-dir $(ROOT)/docs/figures

.PHONY: quantize-ad
quantize-ad: ## F5: train the quantized autoencoder and check its integer reference bit for bit
	cd ml && uv run --locked python ../analysis/quantize_ad.py --data-dir $(DATA_DIR) --out-dir $(ROOT)/docs/figures --model-dir $(ROOT)/build/models

.PHONY: rtl-export
rtl-export: ## F6: write the quantized model as Verilog (rtl/generated) and its test vectors
	cd ml && uv run --locked python ../analysis/export_rtl.py --data-dir $(DATA_DIR) --fixture-dir $(FIXTURE_DIR) \
		--model-dir $(ROOT)/build/models --rtl-dir $(ROOT)/rtl --golden-dir $(ROOT)/tests/golden/rtl --build-dir $(ROOT)/build/rtl

.PHONY: replay
replay: ## W1: write the emulator's replay files (Run 283408 by lumisection, and the fixture's)
	cd ml && uv run --locked python ../analysis/make_replay.py --data-dir $(DATA_DIR) --out $(ROOT)/build/replay/run283408.rkrp \
		--fixture-dir $(FIXTURE_DIR) --fixture-out $(ROOT)/tests/golden/replay/fixture.rkrp \
		--synthetic-out $(ROOT)/build/replay/ci.rkrp

.PHONY: replay-ci
replay-ci: ## W3: write the synthetic replay (fixture events, pileup ramp) that CI's e2e runs on
	cd ml && uv run --locked python ../analysis/make_replay.py --fixture-dir $(FIXTURE_DIR) \
		--fixture-out $(ROOT)/tests/golden/replay/fixture.rkrp --synthetic-out $(ROOT)/build/replay/ci.rkrp

.PHONY: reproduce-ad
reproduce-ad: ## Reproduce the AD figures and compare a retrained autoencoder (model cached in build/models/)
	cd ml && uv run --locked python ../analysis/reproduce_ad.py --data-dir $(DATA_DIR) --out-dir $(ROOT)/docs/figures --model-dir $(ROOT)/build/models

# ---------------------------------------------------------------- python

.PHONY: lint-py
lint-py: ## Python: ruff and mypy --strict
	cd ml && uv run --locked ruff check . ../analysis
	cd ml && uv run --locked ruff format --check . ../analysis
	cd ml && uv run --locked mypy

.PHONY: test-py
test-py: ## Python: pytest
	cd ml && uv run --locked pytest

# ---------------------------------------------------------------- go

.PHONY: lint-go
lint-go: $(GOLANGCI_LINT) ## Go: gofmt, go vet, golangci-lint
	@unformatted="$$(cd supervisor && gofmt -l .)"; \
	if [ -n "$$unformatted" ]; then echo "gofmt needed:"; echo "$$unformatted"; exit 1; fi
	cd supervisor && go vet ./...
	cd supervisor && $(GOLANGCI_LINT) run ./...

.PHONY: test-go
test-go: ## Go: go test -race
	cd supervisor && go test -race -count=1 ./...

.PHONY: fuzz-go
fuzz-go: ## Go: run each fuzz target for FUZZTIME (default 30s)
	cd supervisor && go test -run='^$$' -fuzz=FuzzLumisectionHoldsOrbitsPerLS -fuzztime=$${FUZZTIME:-30s} ./internal/lhc
	cd supervisor && go test -run='^$$' -fuzz=FuzzCanonicalFormIsFixedPoint -fuzztime=$${FUZZTIME:-30s} ./internal/provenance
	cd supervisor && go test -run='^$$' -fuzz=FuzzToWords -fuzztime=$${FUZZTIME:-30s} ./internal/ipbus
	cd supervisor && go test -run='^$$' -fuzz=FuzzSafeguardsHold -fuzztime=$${FUZZTIME:-30s} ./internal/control

# ---------------------------------------------------------------- c++

.PHONY: build-cpp
build-cpp: ## C++: configure and build (PRESET=dev|asan|tsan)
	cd l1emu && cmake --preset $(PRESET) && cmake --build --preset $(PRESET) --parallel

.PHONY: fuzz-cpp
fuzz-cpp: ## C++: libFuzzer on the IPbus target for FUZZTIME_S seconds (needs clang)
	cd l1emu && cmake --preset fuzz -DCMAKE_CXX_COMPILER=$(FUZZ_CXX) && cmake --build --preset fuzz --parallel
	@mkdir -p $(ROOT)/build/l1emu/fuzz/corpus
	$(ROOT)/build/l1emu/fuzz/l1emu_fuzz_ipbus -max_total_time=$${FUZZTIME_S:-30} \
		$(ROOT)/build/l1emu/fuzz/corpus $(ROOT)/l1emu/fuzz/seeds

.PHONY: lint-cpp
lint-cpp: ## C++: clang-format check
	$(CLANG_FORMAT) --dry-run --Werror $(CXX_SOURCES)

.PHONY: tidy-cpp
tidy-cpp: build-cpp ## C++: clang-tidy (needs a configured build for compile_commands.json)
	$(CLANG_TIDY) --quiet -p $(ROOT)/build/l1emu/$(PRESET) $(CXX_TIDY_SOURCES)

.PHONY: test-cpp
test-cpp: build-cpp ## C++: ctest (PRESET=dev|asan|tsan)
	cd l1emu && ctest --preset $(PRESET)

.PHONY: build-go
build-go: ## Go: build the supervisor and the e2e runner into build/bin
	cd supervisor && go build -o $(ROOT)/build/bin/supervisor ./cmd/supervisor
	cd supervisor && go build -o $(ROOT)/build/bin/e2e ./cmd/e2e

# ---------------------------------------------------------------- end to end (W3)

.PHONY: pg-start
pg-start: ## Start a local PostgreSQL for the conditions database; prints the DSN to export
	@scripts/pg_local.sh start

.PHONY: pg-stop
pg-stop: ## Stop the local PostgreSQL
	@scripts/pg_local.sh stop

.PHONY: e2e
e2e: build-cpp build-go replay-ci ## W3: every end-to-end scenario (needs RATEKEEPER_PG_DSN)
	@test -n "$$RATEKEEPER_PG_DSN" || (echo "set RATEKEEPER_PG_DSN; make pg-start prints one"; exit 1)
	build/bin/e2e -scenarios e2e/scenarios -replay build/replay/ci.rkrp -out build/e2e

.PHONY: study-discretization
study-discretization: ## W4 study 3: rate steps and controller chatter against a coarser threshold
	cd ml && uv run --locked python ../analysis/study_discretization.py --data-dir $(DATA_DIR) --out-dir $(ROOT)/docs/figures

.PHONY: study-window
study-window: ## W4 study 4: control quality against the update window, sparse and full-rate counting
	cd ml && uv run --locked python ../analysis/study_window.py --data-dir $(DATA_DIR) --out-dir $(ROOT)/docs/figures

.PHONY: study-faults
study-faults: ## W4 study 6: rate budget compliance across the fault scenarios (reads make e2e's reports)
	cd ml && uv run --locked python ../analysis/fault_tolerance.py --reports $(ROOT)/build/e2e --out-dir $(ROOT)/docs/figures

.PHONY: compose-up
compose-up: replay-ci ## Build the images and start the stack: PostgreSQL, l1emu, supervisor, Prometheus
	@# A new run number each time: the emulator starts again at lumisection 1,
	@# and a run's lumisection numbers only increase (docs/adr/0006).
	RATEKEEPER_RUN=$$(date +%s) docker compose up -d --build

.PHONY: compose-check
compose-check: ## Smoke-test the running stack (status, IOVs in the database, metrics, Prometheus)
	scripts/compose_check.sh

.PHONY: compose-down
compose-down: ## Stop the stack and delete its database volume
	docker compose down -v

.PHONY: closed-loop
closed-loop: build-cpp build-go ## The headline run: Run 283408, fixed menu vs controller, with a noise burst (needs make replay)
	@test -n "$$RATEKEEPER_PG_DSN" || (echo "set RATEKEEPER_PG_DSN; make pg-start prints one"; exit 1)
	@test -f build/replay/run283408.rkrp || (echo "run make replay first"; exit 1)
	build/bin/e2e -scenarios e2e/full -replay build/replay/run283408.rkrp -out build/e2e/full
	cd ml && uv run --locked python ../analysis/closed_loop.py --reports $(ROOT)/build/e2e/full --out-dir $(ROOT)/docs/figures

# ---------------------------------------------------------------- rtl

.PHONY: lint-rtl
lint-rtl: ## RTL: Verilator lint -Wall
	verilator --lint-only -Wall --top-module lhc_pkg_tb $(RTL_SOURCES) rtl/tests/lhc_pkg_tb.sv
	verilator --lint-only -Wall --top-module trigger_top -I$(RTL_GEN) rtl/src/trigger_top.sv $(RTL_GEN_SOURCES)

# Builds a Verilator C++ testbench: $(call verilate_tb,top,testbench.cpp)
define verilate_tb
	verilator --cc --exe --build -j 0 -Wall -O3 --top-module $(1) -I$(RTL_GEN) \
		-CFLAGS "-O2 -std=c++20 -I$(ROOT)/rtl/tests -I$(ROOT)/$(RTL_GEN)" \
		--Mdir $(RTL_BUILD)/$(1) $(2) $(RTL_GEN_SOURCES) $(3) > $(RTL_BUILD)/$(1).log
endef

.PHONY: test-rtl
test-rtl: ## RTL: Verilator testbenches (fixture vectors for the generated scorer)
	@mkdir -p $(RTL_BUILD)
	verilator --binary -Wall --top-module lhc_pkg_tb --Mdir $(RTL_BUILD)/lhc_pkg_tb \
		$(RTL_SOURCES) rtl/tests/lhc_pkg_tb.sv
	$(RTL_BUILD)/lhc_pkg_tb/Vlhc_pkg_tb
	$(call verilate_tb,qae_score_wrapper,$(ROOT)/rtl/tests/qae_vectors_tb.cpp)
	$(RTL_BUILD)/qae_score_wrapper/Vqae_score_wrapper $(RTL_VECTORS)
	$(call verilate_tb,trigger_top,$(ROOT)/rtl/tests/trigger_top_tb.cpp,rtl/src/trigger_top.sv)
	$(RTL_BUILD)/trigger_top/Vtrigger_top $(RTL_VECTORS)

.PHONY: rtl-synth
rtl-synth: ## RTL: Yosys synthesis of trigger_top for UltraScale+ (logic size, no timing)
	python3 scripts/synth_rtl.py rtl docs/figures/rtl_synth.json

.PHONY: rtl-bitexact
rtl-bitexact: ## F6 gate: generated RTL equals the integer reference on the whole evaluation set
	@test -f $(RTL_BUILD)/qae_vectors_full.bin || (echo "run make rtl-export first"; exit 1)
	@mkdir -p $(RTL_BUILD)
	$(call verilate_tb,qae_score_wrapper,$(ROOT)/rtl/tests/qae_vectors_tb.cpp)
	$(RTL_BUILD)/qae_score_wrapper/Vqae_score_wrapper $(RTL_BUILD)/qae_vectors_full.bin $(ROOT)/docs/figures/rtl_bitexact.json

# ---------------------------------------------------------------- repo hygiene

.PHONY: pre-commit
pre-commit: ## Run every pre-commit hook on every file
	$(PRE_COMMIT) run --all-files

.PHONY: check-identity
check-identity: ## Check commit author/committer emails are noreply (RANGE=base..head)
	scripts/check-commit-identity.sh $${RANGE:-HEAD}

.PHONY: clean
clean: ## Remove build outputs (keeps .tools and the Python venv)
	rm -rf build

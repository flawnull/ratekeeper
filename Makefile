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

CXX_SOURCES = $(shell git -C $(ROOT) ls-files 'l1emu/*.cpp' 'l1emu/*.hpp')
CXX_TIDY_SOURCES = $(shell git -C $(ROOT) ls-files 'l1emu/*.cpp')
RTL_SOURCES := rtl/src/lhc_pkg.sv
RTL_BUILD := $(ROOT)/build/rtl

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

# ---------------------------------------------------------------- c++

.PHONY: build-cpp
build-cpp: ## C++: configure and build (PRESET=dev|asan|tsan)
	cd l1emu && cmake --preset $(PRESET) && cmake --build --preset $(PRESET) --parallel

.PHONY: lint-cpp
lint-cpp: ## C++: clang-format check
	$(CLANG_FORMAT) --dry-run --Werror $(CXX_SOURCES)

.PHONY: tidy-cpp
tidy-cpp: build-cpp ## C++: clang-tidy (needs a configured build for compile_commands.json)
	$(CLANG_TIDY) --quiet -p $(ROOT)/build/l1emu/$(PRESET) $(CXX_TIDY_SOURCES)

.PHONY: test-cpp
test-cpp: build-cpp ## C++: ctest (PRESET=dev|asan|tsan)
	cd l1emu && ctest --preset $(PRESET)

# ---------------------------------------------------------------- rtl

.PHONY: lint-rtl
lint-rtl: ## RTL: Verilator lint -Wall
	verilator --lint-only -Wall --top-module lhc_pkg_tb $(RTL_SOURCES) rtl/tests/lhc_pkg_tb.sv

.PHONY: test-rtl
test-rtl: ## RTL: build and run Verilator testbenches
	@mkdir -p $(RTL_BUILD)
	verilator --binary -Wall --top-module lhc_pkg_tb --Mdir $(RTL_BUILD)/lhc_pkg_tb \
		$(RTL_SOURCES) rtl/tests/lhc_pkg_tb.sv
	$(RTL_BUILD)/lhc_pkg_tb/Vlhc_pkg_tb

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

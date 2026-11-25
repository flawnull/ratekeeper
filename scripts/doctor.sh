#!/usr/bin/env bash
# Checks that the toolchains `make check` needs are installed, and says how to
# install whatever is missing. Exits non-zero if anything is missing.
set -uo pipefail

missing=0
os="$(uname -s)"

hint() {
  case "$os" in
    Darwin) echo "      install: brew install $1" ;;
    *)      echo "      install: $2" ;;
  esac
}

ok()   { printf '  ok    %-10s %s\n' "$1" "$2"; }
fail() { printf '  MISS  %-10s %s\n' "$1" "$2"; missing=1; }

# version_ge A B: true if version A >= version B
version_ge() { [ "$(printf '%s\n%s\n' "$2" "$1" | sort -V | head -1)" = "$2" ]; }

echo "ratekeeper toolchain check ($os $(uname -m))"

if command -v git >/dev/null; then ok git "$(git --version | awk '{print $3}')"; else fail git "not found"; hint git "apt-get install git"; fi

if command -v uv >/dev/null; then
  ok uv "$(uv --version | awk '{print $2}')"
else
  fail uv "not found (manages Python 3.12 and all Python tools)"
  hint uv "curl -LsSf https://astral.sh/uv/install.sh | sh"
fi

if command -v go >/dev/null; then
  # go.mod pins the toolchain; an older local go downloads it automatically.
  ok go "$(go env GOVERSION) (go.mod pins $(awk '/^go /{print $2}' supervisor/go.mod))"
else
  fail go "not found"
  hint go "see https://go.dev/doc/install"
fi

if command -v cmake >/dev/null; then
  v="$(cmake --version | awk 'NR==1{print $3}')"
  if version_ge "$v" 3.25; then ok cmake "$v"; else fail cmake "$v (need >= 3.25)"; hint cmake "pip install cmake, or see https://cmake.org/download/"; fi
else
  fail cmake "not found"; hint cmake "apt-get install cmake"
fi

cxx="${CXX:-c++}"
if command -v "$cxx" >/dev/null; then
  if printf '#include <expected>\nint main() { std::expected<int, int> e{0}; return *e; }\n' \
      | "$cxx" -std=c++23 -x c++ - -o /dev/null 2>/dev/null; then
    ok "c++" "$("$cxx" --version | head -1)"
  else
    fail "c++" "$cxx cannot compile C++23 <expected> (need GCC >= 12 or Clang/Apple Clang >= 16)"
    hint "llvm" "apt-get install g++-13"
  fi
else
  fail "c++" "no C++ compiler"; hint "llvm" "apt-get install g++"
fi

if command -v verilator >/dev/null; then
  v="$(verilator --version | awk '{print $2}')"
  if version_ge "$v" 5.0; then ok verilator "$v"; else fail verilator "$v (need >= 5.0)"; hint verilator "build from source: https://verilator.org/guide/latest/install.html"; fi
else
  fail verilator "not found"; hint verilator "apt-get install verilator"
fi

if [ "$missing" -ne 0 ]; then
  echo "Some tools are missing. Install them and run 'make doctor' again."
  exit 1
fi
echo "All required tools found."

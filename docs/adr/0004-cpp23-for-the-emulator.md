# 0004. C++23 for the emulator, with std::expected on the control path

- Status: accepted
- Date: 2026-12-10 (decided in DESIGN.md rev 3, 2026-11-25)

## Context

Verilator turns the RTL into C++, so the emulator around it is most direct
in C++. The emulator has two kinds of code: the per-event hot loop, which
must not allocate or throw, and the control path (IPbus decoding, register
access), where every malformed packet or bus error must be reported, not
crash the process. libFuzzer feeds the IPbus parser arbitrary bytes.

## Options

- C++20 with error codes or exceptions. Cost: error codes are easy to
  ignore; exceptions in a packet parser that is fuzzed and runs next to the
  hot loop make the failure paths hard to see.
- C++23 with `std::expected`. Cost: needs GCC 13 or clang 19+ with a
  matching standard library; clang 18 cannot use libstdc++ 13's
  `std::expected`, which is why the fuzz target builds with clang 20.

## Decision

The emulator is C++23. Functions on the control path return
`std::expected<T, E>`, marked `[[nodiscard]]`; nothing on the hot loop
throws. UDP uses POSIX sockets directly rather than Asio, which DESIGN.md
proposed: one socket and one thread do not need an asynchronous framework.

## Consequences

Every failure on the control path has a type and must be handled to compile
cleanly under `-Werror`. The IPbus parser ran 15.46 million fuzzed inputs
without a crash under ASan and UBSan. CI pins compilers that support C++23
(GCC 13 on Linux, Apple clang on macOS, clang 20 for fuzzing).

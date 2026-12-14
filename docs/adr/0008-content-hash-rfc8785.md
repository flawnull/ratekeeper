# 0008. Content hash: SHA-256 of RFC 8785 canonical JSON, one implementation per language

- Status: accepted
- Date: 2026-12-10

## Context

Every artifact (dataset file, model, RTL build, menu) needs an identity that
does not depend on where it is stored or how its fields are ordered, and
that Python, C++ and Go compute identically (F4 gate). The conditions
database keys menus by it (0006), so a mismatch between languages would make
the supervisor and offline analysis disagree about which menu ran.

## Options

- Hash the file bytes. Cost: whitespace and key order change the hash.
- Hash a language-specific serialization (pickle, protobuf). Cost: not
  reproducible across languages without a shared schema compiler.
- SHA-256 of the JSON Canonicalization Scheme (RFC 8785): sorted keys by
  UTF-16 code units, ECMAScript number formatting, I-JSON limits. Cost:
  number formatting must be exact in each language.

## Decision

A content hash is `sha256:` followed by the hex SHA-256 of the RFC 8785
form. Python, C++ and Go each implement canonicalization, and all three are
tested against `tests/golden/provenance/` (canonical forms, numbers given by
their IEEE 754 bits, invalid inputs, dataset records). Values outside
I-JSON, such as integers beyond 2^53 or lone surrogates, are rejected rather
than hashed.

## Consequences

A menu written by the supervisor in Go and a menu rebuilt in Python from the
same fields have the same key. The Go implementation is fuzzed and the
Python one property-tested; C++ runs the golden vectors only. The hard part,
shortest round-trip number formatting, has its own golden vectors.

// Content hashes for artifacts: datasets, models, RTL builds and menus.
//
// A content hash is "sha256:" + the SHA-256 of the RFC 8785 (JCS) canonical
// JSON of a description of the artifact. The same rule lives in Python
// (ml/src/ratekeeper/provenance) and Go (supervisor/internal/provenance). All
// three are tested against tests/golden/provenance/.
//
// Our own implementation of https://www.rfc-editor.org/rfc/rfc8785:
//
// - Objects: members sorted by key, comparing keys as UTF-16 code units
//   (section 3.2.3). No whitespace anywhere.
// - Strings: escaped as ECMAScript JSON.stringify does: \" \\ \b \f \n \r \t,
//   other controls below U+0020 as \u00xx in lowercase hex; everything else is
//   written as UTF-8 (section 3.2.2.2).
// - Numbers: IEEE 754 doubles written with the ECMAScript Number-to-String
//   algorithm (ECMA-262 Number::toString; RFC 8785 section 3.2.2.3).
// - Input must be I-JSON (RFC 7493): valid UTF-8 without lone surrogates, no
//   NaN or infinity, no repeated member names.
#pragma once

#include <array>
#include <cstddef>
#include <cstdint>
#include <expected>
#include <span>
#include <string>
#include <string_view>
#include <type_traits>
#include <utility>
#include <variant>
#include <vector>

namespace l1emu::provenance {

enum class ErrorKind : std::uint8_t {
    syntax,     // the text is not JSON (RFC 8259)
    not_ijson,  // the value is not I-JSON (RFC 7493), so it has no canonical form
};

struct Error {
    ErrorKind kind;
    std::string message;
};

struct Value;
using Array = std::vector<Value>;
using Member = std::pair<std::string, Value>;
// Members keep their insertion order; canonicalize() sorts them.
using Object = std::vector<Member>;

// A JSON value. Every number is a double, as RFC 8785 requires; build integers
// with integer(), which refuses values a double cannot hold exactly.
struct Value {
    using Variant = std::variant<std::nullptr_t, bool, double, std::string, Array, Object>;
    Variant data;  // NOLINT(misc-non-private-member-variables-in-classes): plain data

    // Implicit on purpose, so that nested literals read like JSON.
    // NOLINTBEGIN(cppcoreguidelines-explicit-constructor,misc-explicit-constructor)
    Value(std::nullptr_t n = nullptr) : data(n) {}
    Value(bool b) : data(b) {}
    Value(double x) : data(x) {}
    Value(std::string s) : data(std::move(s)) {}
    Value(const char* s) : data(std::string(s)) {}
    Value(Array a) : data(std::move(a)) {}
    Value(Object o) : data(std::move(o)) {}
    // NOLINTEND(cppcoreguidelines-explicit-constructor,misc-explicit-constructor)

    // Integers must go through integer(), so none converts silently.
    template <typename T>
        requires std::is_integral_v<T> && (!std::is_same_v<T, bool>)
    Value(T) = delete;
};

// Largest integer magnitude a double represents exactly, so every JSON parser
// reads the same value back (RFC 7493, section 2.2).
inline constexpr std::int64_t max_safe_integer = 9'007'199'254'740'991;  // 2^53 - 1

// Nesting limit, so hostile input cannot exhaust the stack. Python's json
// module stops near 1000 levels; Go uses the same 512.
inline constexpr int max_depth = 512;

// Names the hash function in every content hash.
inline constexpr std::string_view hash_prefix = "sha256:";

// An exact integer, or not_ijson if |n| > 2^53 - 1.
[[nodiscard]] std::expected<Value, Error> integer(std::int64_t n);
[[nodiscard]] std::expected<Value, Error> integer(std::uint64_t n);

// Reads JSON text (RFC 8259). Every number is read as a double, so
// 9007199254740993 reads as 9007199254740992. Rejects lone surrogates and
// numbers that overflow to infinity (not_ijson); numbers that underflow read
// as zero. A repeated member name keeps its last value, as Python's json does.
[[nodiscard]] std::expected<Value, Error> parse_json(std::string_view text);

// The RFC 8785 canonical UTF-8 encoding of a value.
[[nodiscard]] std::expected<std::string, Error> canonicalize(const Value& value);

// parse_json() then canonicalize(): the form the golden vectors test.
[[nodiscard]] std::expected<std::string, Error> canonicalize_json_text(std::string_view text);

// hash_prefix + lowercase hex SHA-256 of the canonical form.
[[nodiscard]] std::expected<std::string, Error> content_hash(const Value& description);

// Describes one dataset file by what it contains, not where or when it was
// fetched. "kind" keeps descriptions of different artifact types from colliding.
[[nodiscard]] std::expected<Value, Error> dataset_file_description(std::string doi,
                                                                   std::string file,
                                                                   std::uint64_t size_bytes,
                                                                   std::string sha256_hex);

// SHA-256 (FIPS 180-4).
using Sha256Digest = std::array<std::uint8_t, 32>;
[[nodiscard]] Sha256Digest sha256(std::string_view bytes) noexcept;

// Lowercase hex.
[[nodiscard]] std::string to_hex(std::span<const std::uint8_t> bytes);

}  // namespace l1emu::provenance

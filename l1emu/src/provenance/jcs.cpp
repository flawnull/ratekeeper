// RFC 8785 serialization and the content hash. The rules are listed in
// provenance.hpp.
#include <algorithm>
#include <array>
#include <charconv>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <expected>
#include <format>
#include <memory>
#include <string>
#include <string_view>
#include <system_error>
#include <utility>
#include <variant>
#include <vector>

#include "provenance/provenance.hpp"
#include "provenance/utf8.hpp"

namespace l1emu::provenance {

namespace {

// ECMA-262 Number::toString writes plain decimals while the decimal exponent n
// (value = 0.digits * 10^n) satisfies min_plain_exponent < n <= max_plain_exponent.
constexpr int max_plain_exponent = 21;
constexpr int min_plain_exponent = -6;

std::unexpected<Error> not_ijson(std::string message) {
    return std::unexpected(Error{.kind = ErrorKind::not_ijson, .message = std::move(message)});
}

// ECMAScript Number::toString for a finite double.
std::expected<void, Error> write_number(std::string& out, double x) {
    if (!std::isfinite(x)) {
        return not_ijson("NaN and infinity are not JSON numbers");
    }
    if (x == 0) {
        out += '0';  // also for -0
        return {};
    }
    if (x < 0) {
        out += '-';
        x = -x;
    }
    // Without a precision, std::to_chars writes the shortest digit string that
    // round-trips, which is the "k as small as possible" rule of
    // Number::toString. The form is d.ddde±XX, so x = 0.digits * 10^(XX+1).
    std::array<char, 32> buf{};  // the longest is 23 chars: 1.7976931348623157e+308
    const auto [end, ec] =
        std::to_chars(buf.data(), std::to_address(buf.end()), x, std::chars_format::scientific);
    if (ec != std::errc{}) {
        return not_ijson("number does not fit the formatting buffer");
    }
    const std::string_view text(buf.data(), end);
    const std::size_t e_pos = text.find('e');
    std::string digits;
    for (const char c : text.substr(0, e_pos)) {
        if (c != '.') {
            digits += c;
        }
    }
    while (digits.size() > 1 && digits.back() == '0') {
        digits.pop_back();
    }
    const std::string_view exp_text = text.substr(e_pos + 1);
    int exp = 0;
    const std::string_view exp_digits = exp_text.substr(1);  // from_chars rejects a sign
    std::from_chars(std::to_address(exp_digits.begin()), std::to_address(exp_digits.end()), exp);
    if (exp_text.front() == '-') {
        exp = -exp;
    }

    const auto k = static_cast<int>(digits.size());
    const int n = exp + 1;
    if (k <= n && n <= max_plain_exponent) {
        out += digits;
        out.append(static_cast<std::size_t>(n - k), '0');
    } else if (0 < n && n <= max_plain_exponent) {
        const auto split = static_cast<std::size_t>(n);
        out.append(digits, 0, split);
        out += '.';
        out.append(digits, split);
    } else if (min_plain_exponent < n && n <= 0) {
        out += "0.";
        out.append(static_cast<std::size_t>(-n), '0');
        out += digits;
    } else {
        out += digits.front();
        if (k > 1) {
            out += '.';
            out.append(digits, 1);
        }
        out += std::format("e{}{}", n - 1 >= 0 ? '+' : '-', std::abs(n - 1));
    }
    return {};
}

std::expected<void, Error> write_string(std::string& out, std::string_view s) {
    if (!utf8::is_valid(s)) {
        return not_ijson("string is not valid UTF-8 or holds a surrogate");
    }
    out += '"';
    for (const char c : s) {
        switch (c) {
            case '"':
                out += "\\\"";
                break;
            case '\\':
                out += "\\\\";
                break;
            case '\b':
                out += "\\b";
                break;
            case '\f':
                out += "\\f";
                break;
            case '\n':
                out += "\\n";
                break;
            case '\r':
                out += "\\r";
                break;
            case '\t':
                out += "\\t";
                break;
            default:
                if (static_cast<unsigned char>(c) < 0x20U) {
                    out += std::format("\\u{:04x}", static_cast<unsigned>(c));
                } else {
                    out += c;
                }
        }
    }
    out += '"';
    return {};
}

std::expected<void, Error> write_value(std::string& out, const Value& value, int depth);

std::expected<void, Error> write_array(std::string& out, const Array& items, int depth) {
    out += '[';
    bool first = true;
    for (const Value& item : items) {
        if (!first) {
            out += ',';
        }
        first = false;
        if (auto r = write_value(out, item, depth + 1); !r) {
            return r;
        }
    }
    out += ']';
    return {};
}

std::expected<void, Error> write_object(std::string& out, const Object& members, int depth) {
    struct Key {
        std::u16string utf16;
        const Member* member;
    };
    std::vector<Key> keys;
    keys.reserve(members.size());
    for (const Member& m : members) {
        if (!utf8::is_valid(m.first)) {
            return not_ijson("member name is not valid UTF-8 or holds a surrogate");
        }
        keys.push_back({.utf16 = utf8::to_utf16(m.first), .member = &m});
    }
    std::ranges::sort(keys, {}, &Key::utf16);
    if (std::ranges::adjacent_find(keys, {}, &Key::utf16) != keys.end()) {
        return not_ijson("repeated member name (RFC 7493 section 2.3)");
    }
    out += '{';
    bool first = true;
    for (const Key& key : keys) {
        if (!first) {
            out += ',';
        }
        first = false;
        if (auto r = write_string(out, key.member->first); !r) {
            return r;
        }
        out += ':';
        if (auto r = write_value(out, key.member->second, depth + 1); !r) {
            return r;
        }
    }
    out += '}';
    return {};
}

std::expected<void, Error> write_value(std::string& out, const Value& value, int depth) {
    if (depth > max_depth) {
        return not_ijson(std::format("nested deeper than {} levels", max_depth));
    }
    const auto& v = value.data;
    if (std::holds_alternative<std::nullptr_t>(v)) {
        out += "null";
    } else if (const auto* b = std::get_if<bool>(&v)) {
        out += *b ? "true" : "false";
    } else if (const auto* x = std::get_if<double>(&v)) {
        return write_number(out, *x);
    } else if (const auto* s = std::get_if<std::string>(&v)) {
        return write_string(out, *s);
    } else if (const auto* a = std::get_if<Array>(&v)) {
        return write_array(out, *a, depth);
    } else {
        return write_object(out, std::get<Object>(v), depth);
    }
    return {};
}

}  // namespace

std::expected<Value, Error> integer(std::int64_t n) {
    if (n > max_safe_integer || n < -max_safe_integer) {
        return not_ijson(std::format("integer {} is not exactly representable as a double", n));
    }
    return Value(static_cast<double>(n));
}

std::expected<Value, Error> integer(std::uint64_t n) {
    if (n > static_cast<std::uint64_t>(max_safe_integer)) {
        return not_ijson(std::format("integer {} is not exactly representable as a double", n));
    }
    return Value(static_cast<double>(n));
}

std::expected<std::string, Error> canonicalize(const Value& value) {
    std::string out;
    if (auto r = write_value(out, value, 0); !r) {
        return std::unexpected(std::move(r).error());
    }
    return out;
}

std::expected<std::string, Error> canonicalize_json_text(std::string_view text) {
    return parse_json(text).and_then(canonicalize);
}

std::expected<std::string, Error> content_hash(const Value& description) {
    return canonicalize(description).transform([](const std::string& canonical) {
        return std::string(hash_prefix) + to_hex(sha256(canonical));
    });
}

std::expected<Value, Error> dataset_file_description(std::string doi, std::string file,
                                                     std::uint64_t size_bytes,
                                                     std::string sha256_hex) {
    return integer(size_bytes).transform([&](Value size) {
        return Value(Object{
            {"kind", "dataset_file"},
            {"doi", std::move(doi)},
            {"file", std::move(file)},
            {"size_bytes", std::move(size)},
            {"sha256", std::move(sha256_hex)},
        });
    });
}

}  // namespace l1emu::provenance

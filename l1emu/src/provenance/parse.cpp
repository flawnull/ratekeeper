// A strict JSON reader (RFC 8259) for canonicalization. See parse_json() in
// provenance.hpp for what it accepts.
#include <cmath>
#include <cstddef>
#include <cstdlib>
#include <expected>
#include <format>
#include <optional>
#include <string>
#include <string_view>
#include <utility>

#include "provenance/provenance.hpp"
#include "provenance/utf8.hpp"

namespace l1emu::provenance {

namespace {

class Parser {
  public:
    explicit Parser(std::string_view text) : s_(text) {}

    std::expected<Value, Error> document() {
        skip_space();
        auto v = value(0);
        if (!v) {
            return v;
        }
        skip_space();
        if (i_ != s_.size()) {
            return syntax_error("unexpected text after the value");
        }
        return v;
    }

  private:
    std::string_view s_;
    std::size_t i_ = 0;

    [[nodiscard]] std::unexpected<Error> syntax_error(std::string_view what) const {
        return std::unexpected(Error{
            .kind = ErrorKind::syntax,
            .message = std::format("invalid JSON at byte {}: {}", i_, what),
        });
    }

    static std::unexpected<Error> not_ijson(std::string message) {
        return std::unexpected(Error{.kind = ErrorKind::not_ijson, .message = std::move(message)});
    }

    [[nodiscard]] bool at_end() const noexcept { return i_ >= s_.size(); }
    [[nodiscard]] char peek() const { return s_.at(i_); }

    void skip_space() {
        while (!at_end() && (peek() == ' ' || peek() == '\t' || peek() == '\n' || peek() == '\r')) {
            ++i_;
        }
    }

    std::expected<Value, Error> value(int depth) {
        if (depth > max_depth) {
            return not_ijson(std::format("nested deeper than {} levels", max_depth));
        }
        if (at_end()) {
            return syntax_error("unexpected end of text");
        }
        const char c = peek();
        if (c == '{') {
            return object(depth);
        }
        if (c == '[') {
            return array(depth);
        }
        if (c == '"') {
            return string().transform([](std::string s) { return Value(std::move(s)); });
        }
        if (c == '-' || (c >= '0' && c <= '9')) {
            return number();
        }
        for (const auto& [text, literal] : {
                 std::pair{std::string_view("true"), Value(true)},
                 std::pair{std::string_view("false"), Value(false)},
                 std::pair{std::string_view("null"), Value(nullptr)},
             }) {
            if (s_.substr(i_).starts_with(text)) {
                i_ += text.size();
                return literal;
            }
        }
        return syntax_error("unexpected character");
    }

    std::expected<Value, Error> object(int depth) {
        ++i_;  // {
        Object members;
        skip_space();
        if (!at_end() && peek() == '}') {
            ++i_;
            return Value(std::move(members));
        }
        while (true) {
            skip_space();
            if (at_end() || peek() != '"') {
                return syntax_error("expected a string key");
            }
            auto key = string();
            if (!key) {
                return std::unexpected(std::move(key).error());
            }
            skip_space();
            if (at_end() || peek() != ':') {
                return syntax_error("expected ':'");
            }
            ++i_;
            skip_space();
            auto v = value(depth + 1);
            if (!v) {
                return v;
            }
            add_member(members, std::move(*key), std::move(*v));
            skip_space();
            if (at_end()) {
                return syntax_error("unterminated object");
            }
            if (peek() == ',') {
                ++i_;
            } else if (peek() == '}') {
                ++i_;
                return Value(std::move(members));
            } else {
                return syntax_error("expected ',' or '}'");
            }
        }
    }

    // The last of repeated names wins, as in Python's json module.
    static void add_member(Object& members, std::string key, Value v) {
        for (Member& m : members) {
            if (m.first == key) {
                m.second = std::move(v);
                return;
            }
        }
        members.emplace_back(std::move(key), std::move(v));
    }

    std::expected<Value, Error> array(int depth) {
        ++i_;  // [
        Array items;
        skip_space();
        if (!at_end() && peek() == ']') {
            ++i_;
            return Value(std::move(items));
        }
        while (true) {
            skip_space();
            auto v = value(depth + 1);
            if (!v) {
                return v;
            }
            items.push_back(std::move(*v));
            skip_space();
            if (at_end()) {
                return syntax_error("unterminated array");
            }
            if (peek() == ',') {
                ++i_;
            } else if (peek() == ']') {
                ++i_;
                return Value(std::move(items));
            } else {
                return syntax_error("expected ',' or ']'");
            }
        }
    }

    std::expected<std::string, Error> string() {
        ++i_;  // opening quote
        std::string out;
        while (true) {
            if (at_end()) {
                return syntax_error("unterminated string");
            }
            const char c = peek();
            if (c == '"') {
                ++i_;
                return out;
            }
            if (c == '\\') {
                if (auto r = escape(out); !r) {
                    return std::unexpected(std::move(r).error());
                }
            } else if (static_cast<unsigned char>(c) < 0x20U) {
                return syntax_error("control character in string");
            } else {
                const std::size_t start = i_;
                if (!utf8::next(s_, i_)) {
                    return syntax_error("text is not valid UTF-8");
                }
                out.append(s_.substr(start, i_ - start));
            }
        }
    }

    std::expected<void, Error> escape(std::string& out) {
        ++i_;  // backslash
        if (at_end()) {
            return syntax_error("unterminated escape");
        }
        const char c = peek();
        ++i_;
        switch (c) {
            case '"':
            case '\\':
            case '/':
                out += c;
                return {};
            case 'b':
                out += '\b';
                return {};
            case 'f':
                out += '\f';
                return {};
            case 'n':
                out += '\n';
                return {};
            case 'r':
                out += '\r';
                return {};
            case 't':
                out += '\t';
                return {};
            case 'u':
                break;
            default:
                return syntax_error("unknown escape");
        }
        auto cp = hex4();
        if (!cp) {
            return std::unexpected(std::move(cp).error());
        }
        if (utf8::is_surrogate(*cp)) {
            auto pair = low_surrogate(*cp);
            if (!pair) {
                return std::unexpected(std::move(pair).error());
            }
            cp = *pair;
        }
        utf8::append(out, *cp);
        return {};
    }

    // Completes a surrogate pair whose first half is high.
    std::expected<char32_t, Error> low_surrogate(char32_t high) {
        auto lone = not_ijson(std::format("lone surrogate U+{:04X} (RFC 7493 section 2.1)",
                                          static_cast<unsigned>(high)));
        if (high >= utf8::low_surrogate_first || !s_.substr(i_).starts_with("\\u")) {
            return lone;
        }
        i_ += 2;
        auto low = hex4();
        if (!low) {
            return low;
        }
        if (*low < utf8::low_surrogate_first || *low > utf8::surrogate_last) {
            return lone;
        }
        return 0x10000 + ((high - utf8::surrogate_first) << 10U) +
               (*low - utf8::low_surrogate_first);
    }

    std::expected<char32_t, Error> hex4() {
        if (s_.size() - i_ < 4) {
            return syntax_error("short \\u escape");
        }
        char32_t v = 0;
        for (int k = 0; k < 4; ++k) {
            const char c = peek();
            char32_t d = 0;
            if (c >= '0' && c <= '9') {
                d = static_cast<char32_t>(c - '0');
            } else if (c >= 'a' && c <= 'f') {
                d = static_cast<char32_t>(c - 'a' + 10);
            } else if (c >= 'A' && c <= 'F') {
                d = static_cast<char32_t>(c - 'A' + 10);
            } else {
                return syntax_error("bad \\u escape");
            }
            v = (v << 4U) | d;
            ++i_;
        }
        return v;
    }

    std::size_t digits() {
        std::size_t n = 0;
        while (!at_end() && peek() >= '0' && peek() <= '9') {
            ++i_;
            ++n;
        }
        return n;
    }

    std::expected<Value, Error> number() {
        const std::size_t start = i_;
        if (peek() == '-') {
            ++i_;
        }
        if (!at_end() && peek() == '0') {
            ++i_;
        } else if (digits() == 0) {
            return syntax_error("expected a digit");
        }
        if (!at_end() && peek() == '.') {
            ++i_;
            if (digits() == 0) {
                return syntax_error("expected a digit after '.'");
            }
        }
        if (!at_end() && (peek() == 'e' || peek() == 'E')) {
            ++i_;
            if (!at_end() && (peek() == '+' || peek() == '-')) {
                ++i_;
            }
            if (digits() == 0) {
                return syntax_error("expected a digit in the exponent");
            }
        }
        // std::strtod rounds correctly on glibc and macOS. std::from_chars
        // for double would avoid the locale, but libc++ on the macOS CI
        // runner does not provide it yet. ratekeeper never calls setlocale,
        // so the decimal point is '.'.
        const std::string text(s_.substr(start, i_ - start));
        const double x = std::strtod(text.c_str(), nullptr);
        if (std::isinf(x)) {
            return not_ijson(std::format("{} overflows a double", text));
        }
        return Value(x);  // ERANGE without infinity is underflow: 0 or a subnormal
    }
};

}  // namespace

std::expected<Value, Error> parse_json(std::string_view text) { return Parser(text).document(); }

}  // namespace l1emu::provenance

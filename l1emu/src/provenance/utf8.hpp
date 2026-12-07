// UTF-8 helpers shared by the JSON reader and writer. Internal to provenance.
#pragma once

#include <cstddef>
#include <cstdint>
#include <optional>
#include <string>
#include <string_view>

namespace l1emu::provenance::utf8 {

inline constexpr char32_t max_code_point = 0x10FFFF;
inline constexpr char32_t surrogate_first = 0xD800;
inline constexpr char32_t low_surrogate_first = 0xDC00;
inline constexpr char32_t surrogate_last = 0xDFFF;

[[nodiscard]] constexpr bool is_surrogate(char32_t cp) noexcept {
    return surrogate_first <= cp && cp <= surrogate_last;
}

// Decodes the code point starting at byte i and advances i past it. Returns
// nullopt for anything RFC 3629 forbids: stray continuation bytes, overlong
// forms, encoded surrogates, values above U+10FFFF, or a truncated sequence.
[[nodiscard]] constexpr std::optional<char32_t> next(std::string_view s, std::size_t& i) {
    const auto lead = static_cast<std::uint8_t>(s.at(i));
    if (lead < 0x80U) {
        ++i;
        return char32_t{lead};
    }
    std::size_t tail = 0;
    char32_t cp = 0;
    char32_t smallest = 0;
    if ((lead & 0xE0U) == 0xC0U) {
        tail = 1;
        cp = lead & 0x1FU;
        smallest = 0x80;
    } else if ((lead & 0xF0U) == 0xE0U) {
        tail = 2;
        cp = lead & 0x0FU;
        smallest = 0x800;
    } else if ((lead & 0xF8U) == 0xF0U) {
        tail = 3;
        cp = lead & 0x07U;
        smallest = 0x10000;
    } else {
        return std::nullopt;
    }
    if (s.size() - i <= tail) {
        return std::nullopt;
    }
    for (std::size_t k = 1; k <= tail; ++k) {
        const auto cont = static_cast<std::uint8_t>(s.at(i + k));
        if ((cont & 0xC0U) != 0x80U) {
            return std::nullopt;
        }
        cp = (cp << 6U) | (cont & 0x3FU);
    }
    if (cp < smallest || cp > max_code_point || is_surrogate(cp)) {
        return std::nullopt;
    }
    i += tail + 1;
    return cp;
}

[[nodiscard]] constexpr bool is_valid(std::string_view s) {
    for (std::size_t i = 0; i < s.size();) {
        if (!next(s, i)) {
            return false;
        }
    }
    return true;
}

// Appends a Unicode scalar value (not a surrogate) as UTF-8.
inline void append(std::string& out, char32_t cp) {
    const auto byte = [&out](char32_t b) { out.push_back(static_cast<char>(b)); };
    if (cp < 0x80) {
        byte(cp);
    } else if (cp < 0x800) {
        byte(0xC0U | (cp >> 6U));
        byte(0x80U | (cp & 0x3FU));
    } else if (cp < 0x10000) {
        byte(0xE0U | (cp >> 12U));
        byte(0x80U | ((cp >> 6U) & 0x3FU));
        byte(0x80U | (cp & 0x3FU));
    } else {
        byte(0xF0U | (cp >> 18U));
        byte(0x80U | ((cp >> 12U) & 0x3FU));
        byte(0x80U | ((cp >> 6U) & 0x3FU));
        byte(0x80U | (cp & 0x3FU));
    }
}

// UTF-16 code units of valid UTF-8, for RFC 8785 member ordering.
[[nodiscard]] inline std::u16string to_utf16(std::string_view valid) {
    std::u16string out;
    for (std::size_t i = 0; i < valid.size();) {
        const char32_t cp = next(valid, i).value_or(0);
        if (cp < 0x10000) {
            out.push_back(static_cast<char16_t>(cp));
        } else {
            const char32_t v = cp - 0x10000;
            out.push_back(static_cast<char16_t>(surrogate_first + (v >> 10U)));
            out.push_back(static_cast<char16_t>(low_surrogate_first + (v & 0x3FFU)));
        }
    }
    return out;
}

}  // namespace l1emu::provenance::utf8

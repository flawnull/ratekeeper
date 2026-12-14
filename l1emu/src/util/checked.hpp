// Bounds-checked element access for std::span, which gains .at() only in
// C++26. The IPbus parser reads hostile input, so an index that escaped its
// length check must stop the process, never read past the datagram.
#pragma once

#include <cstddef>
#include <cstdlib>
#include <span>

namespace l1emu::util {

template <typename T, std::size_t Extent>
[[nodiscard]] constexpr T& checked_at(std::span<T, Extent> s, std::size_t i) {
    if (i >= s.size()) {
        std::abort();
    }
    return s.subspan(i, 1).front();
}

}  // namespace l1emu::util

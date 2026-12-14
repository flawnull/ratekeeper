// Reader for the test-vector files analysis/export_rtl.py writes, and the
// lane packing the generated scorer expects. Shared by the RTL testbenches.
//
// File format, little-endian: "RKVEC001", u32 features, u32 reserved,
// u64 events; then per event, int16 inputs[features] and u32 score.
#pragma once

#include <array>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <stdexcept>
#include <string>
#include <vector>

namespace rtl_tests {

struct Vectors {
    std::size_t features = 0;
    std::size_t events = 0;
    std::vector<std::int16_t> inputs;  // events * features
    std::vector<std::uint32_t> scores;

    [[nodiscard]] const std::int16_t* event(std::size_t e) const {
        return inputs.data() + (e * features);
    }
};

inline Vectors read_vectors(const std::string& path) {
    std::ifstream in(path, std::ios::binary);
    if (!in) {
        throw std::runtime_error("cannot open " + path);
    }
    std::array<char, 8> magic{};
    std::uint32_t features = 0;
    std::uint32_t reserved = 0;
    std::uint64_t events = 0;
    in.read(magic.data(), magic.size());
    in.read(reinterpret_cast<char*>(&features), sizeof features);
    in.read(reinterpret_cast<char*>(&reserved), sizeof reserved);
    in.read(reinterpret_cast<char*>(&events), sizeof events);
    if (!in || std::memcmp(magic.data(), "RKVEC001", magic.size()) != 0) {
        throw std::runtime_error(path + " is not a ratekeeper vector file");
    }
    Vectors v;
    v.features = features;
    v.events = events;
    v.inputs.resize(events * features);
    v.scores.resize(events);
    for (std::size_t e = 0; e < events; ++e) {
        in.read(reinterpret_cast<char*>(v.inputs.data() + (e * features)),
                static_cast<std::streamsize>(features * sizeof(std::int16_t)));
        in.read(reinterpret_cast<char*>(&v.scores[e]), sizeof(std::uint32_t));
    }
    if (!in) {
        throw std::runtime_error(path + " is truncated");
    }
    return v;
}

// Packs 16-bit lanes into a Verilator wide signal: lane j holds bits
// [16j + 15 : 16j], two lanes per 32-bit word.
template <typename Wide>
void pack_lanes(Wide& wide, const std::int16_t* lanes, std::size_t n) {
    for (std::size_t w = 0; w < (n + 1) / 2; ++w) {
        const auto lo = static_cast<std::uint16_t>(lanes[2 * w]);
        const auto hi = (2 * w + 1 < n) ? static_cast<std::uint16_t>(lanes[(2 * w) + 1]) : 0U;
        wide[w] = static_cast<std::uint32_t>(lo) | (static_cast<std::uint32_t>(hi) << 16U);
    }
}

template <typename Wide>
void clear_lanes(Wide& wide, std::size_t n) {
    for (std::size_t w = 0; w < (n + 1) / 2; ++w) {
        wide[w] = 0;
    }
}

}  // namespace rtl_tests

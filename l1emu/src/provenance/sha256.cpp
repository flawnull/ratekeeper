// SHA-256 as specified in FIPS 180-4 (August 2015), section 6.2.
// Provenance hashing is not on the trigger path, so this favours clarity
// over speed.
#include <array>
#include <bit>
#include <cstddef>
#include <cstdint>
#include <span>
#include <string>
#include <string_view>

#include "provenance/provenance.hpp"

namespace l1emu::provenance {

namespace {

// First 32 bits of the fractional parts of the cube roots of the first 64
// primes (FIPS 180-4, section 4.2.2).
constexpr std::array<std::uint32_t, 64> round_constants{
    0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
    0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
    0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
    0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
    0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
    0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
    0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
    0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2,
};

// First 32 bits of the fractional parts of the square roots of the first 8
// primes (FIPS 180-4, section 5.3.3).
constexpr std::array<std::uint32_t, 8> initial_hash{
    0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a, 0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19,
};

constexpr std::size_t block_bytes = 64;

using Block = std::array<std::uint8_t, block_bytes>;

void compress(std::array<std::uint32_t, 8>& h, const Block& block) noexcept {
    std::array<std::uint32_t, 64> w{};
    for (std::size_t t = 0; t < 16; ++t) {
        w.at(t) = (std::uint32_t{block.at(4 * t)} << 24U) |
                  (std::uint32_t{block.at((4 * t) + 1)} << 16U) |
                  (std::uint32_t{block.at((4 * t) + 2)} << 8U) |
                  std::uint32_t{block.at((4 * t) + 3)};
    }
    for (std::size_t t = 16; t < 64; ++t) {
        const std::uint32_t w15 = w.at(t - 15);
        const std::uint32_t w2 = w.at(t - 2);
        const std::uint32_t s0 = std::rotr(w15, 7) ^ std::rotr(w15, 18) ^ (w15 >> 3U);
        const std::uint32_t s1 = std::rotr(w2, 17) ^ std::rotr(w2, 19) ^ (w2 >> 10U);
        w.at(t) = w.at(t - 16) + s0 + w.at(t - 7) + s1;
    }
    auto [a, b, c, d, e, f, g, hh] = h;
    for (std::size_t t = 0; t < 64; ++t) {
        const std::uint32_t big_s1 = std::rotr(e, 6) ^ std::rotr(e, 11) ^ std::rotr(e, 25);
        const std::uint32_t ch = (e & f) ^ (~e & g);
        const std::uint32_t t1 = hh + big_s1 + ch + round_constants.at(t) + w.at(t);
        const std::uint32_t big_s0 = std::rotr(a, 2) ^ std::rotr(a, 13) ^ std::rotr(a, 22);
        const std::uint32_t maj = (a & b) ^ (a & c) ^ (b & c);
        const std::uint32_t t2 = big_s0 + maj;
        hh = g;
        g = f;
        f = e;
        e = d + t1;
        d = c;
        c = b;
        b = a;
        a = t1 + t2;
    }
    const std::array<std::uint32_t, 8> working{a, b, c, d, e, f, g, hh};
    for (std::size_t i = 0; i < 8; ++i) {
        h.at(i) += working.at(i);
    }
}

}  // namespace

Sha256Digest sha256(std::string_view bytes) noexcept {
    std::array<std::uint32_t, 8> h = initial_hash;
    Block block{};
    std::size_t used = 0;
    for (const char ch : bytes) {
        block.at(used++) = static_cast<std::uint8_t>(ch);
        if (used == block_bytes) {
            compress(h, block);
            used = 0;
        }
    }
    // Padding (section 5.1.1): a 1 bit, zeros, then the length in bits as a
    // 64-bit big-endian integer, filling the last block.
    block.at(used++) = 0x80;
    if (used > block_bytes - 8) {
        while (used < block_bytes) {
            block.at(used++) = 0;
        }
        compress(h, block);
        used = 0;
    }
    while (used < block_bytes - 8) {
        block.at(used++) = 0;
    }
    const std::uint64_t bit_length = std::uint64_t{bytes.size()} * 8U;
    for (std::size_t i = 0; i < 8; ++i) {
        block.at(block_bytes - 1 - i) = static_cast<std::uint8_t>(bit_length >> (8U * i));
    }
    compress(h, block);

    Sha256Digest digest{};
    for (std::size_t i = 0; i < 8; ++i) {
        for (std::size_t j = 0; j < 4; ++j) {
            digest.at((4 * i) + j) = static_cast<std::uint8_t>(h.at(i) >> (24U - (8U * j)));
        }
    }
    return digest;
}

std::string to_hex(std::span<const std::uint8_t> bytes) {
    constexpr std::string_view digits = "0123456789abcdef";
    std::string out;
    out.reserve(2 * bytes.size());
    for (const std::uint8_t b : bytes) {
        out.push_back(digits.at(b >> 4U));
        out.push_back(digits.at(b & 0x0fU));
    }
    return out;
}

}  // namespace l1emu::provenance

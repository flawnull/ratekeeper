// IPbus 2.0: packet and transaction encoding, and transaction execution.
//
// Implemented from the "IPbus Protocol Version 2.0" specification
// (ipbus.web.cern.ch), the protocol of CERN's uHAL client and ipbus-firmware,
// described in C. Ghabrous Larrea et al., JINST 10 (2015) C02019. Every word
// is 32 bits. Conformance with uHAL itself is decoration D2 in docs/DESIGN.md.
//
// Packet header:      [31:28] version = 2, [27:24] reserved = 0,
//                     [23:8] packet ID, [7:4] byte-order qualifier = 0xf,
//                     [3:0] packet type (0 control, 1 status, 2 resend request).
// Transaction header: [31:28] version = 2, [27:16] transaction ID,
//                     [15:8] words, [7:4] type ID, [3:0] info code.
//
// The byte-order qualifier lets a target serve clients of either byte
// order: the first word is read big-endian, and if its low byte is not
// 0x?f it is read little-endian instead. Responses use the request's order.
//
// This file has no I/O: it turns words into words. The reliability
// mechanism (packet IDs, resend, status) is in target.hpp.
#pragma once

#include <cstddef>
#include <cstdint>
#include <expected>
#include <optional>
#include <span>
#include <string>
#include <vector>

namespace l1emu::ipbus {

inline constexpr std::uint32_t protocol_version = 2;
inline constexpr std::uint32_t byte_order_qualifier = 0xF;

enum class PacketType : std::uint8_t { control = 0x0, status = 0x1, resend = 0x2 };

enum class TransactionType : std::uint8_t {
    read = 0x0,
    write = 0x1,
    read_non_incrementing = 0x2,
    write_non_incrementing = 0x3,
    rmw_bits = 0x4,
    rmw_sum = 0x5,
    config_read = 0x6,
    config_write = 0x7,
};

enum class InfoCode : std::uint8_t {
    success = 0x0,
    bad_header = 0x1,
    read_error = 0x4,
    write_error = 0x5,
    read_timeout = 0x6,
    write_timeout = 0x7,
    request = 0xF,
};

struct PacketHeader {
    std::uint16_t id = 0;
    PacketType type = PacketType::control;
    friend bool operator==(const PacketHeader&, const PacketHeader&) = default;
};

struct TransactionHeader {
    std::uint16_t id = 0;  // 12 bits
    std::uint8_t words = 0;
    TransactionType type = TransactionType::read;
    InfoCode info = InfoCode::request;
    friend bool operator==(const TransactionHeader&, const TransactionHeader&) = default;
};

[[nodiscard]] constexpr std::uint32_t encode(const PacketHeader& h) noexcept {
    return (protocol_version << 28U) | (std::uint32_t{h.id} << 8U) | (byte_order_qualifier << 4U) |
           static_cast<std::uint32_t>(h.type);
}

[[nodiscard]] constexpr std::uint32_t encode(const TransactionHeader& h) noexcept {
    return (protocol_version << 28U) | ((std::uint32_t{h.id} & 0xFFFU) << 16U) |
           (std::uint32_t{h.words} << 8U) | (static_cast<std::uint32_t>(h.type) << 4U) |
           static_cast<std::uint32_t>(h.info);
}

// nullopt if the version, reserved bits, qualifier or type are wrong.
[[nodiscard]] std::optional<PacketHeader> decode_packet_header(std::uint32_t word) noexcept;

// nullopt if the version is not 2 or the type ID is not defined.
[[nodiscard]] std::optional<TransactionHeader> decode_transaction_header(
    std::uint32_t word) noexcept;

enum class ByteOrder : std::uint8_t { big, little };

struct Words {
    std::vector<std::uint32_t> words;
    ByteOrder order = ByteOrder::big;
};

// Splits a datagram into host-order words, detecting the byte order from the
// packet header. Fails if the length is not a whole number of words or no
// byte order yields a valid packet header.
[[nodiscard]] std::expected<Words, std::string> to_words(std::span<const std::uint8_t> datagram);

[[nodiscard]] std::vector<std::uint8_t> to_bytes(std::span<const std::uint32_t> words,
                                                 ByteOrder order);

// The register bus a target executes transactions on.
enum class BusFault : std::uint8_t { error, timeout };

class Bus {
  public:
    Bus() = default;
    virtual ~Bus() = default;
    Bus(const Bus&) = delete;
    Bus& operator=(const Bus&) = delete;
    Bus(Bus&&) = delete;
    Bus& operator=(Bus&&) = delete;

    [[nodiscard]] virtual std::expected<std::uint32_t, BusFault> read(std::uint32_t address) = 0;
    [[nodiscard]] virtual std::expected<void, BusFault> write(std::uint32_t address,
                                                              std::uint32_t value) = 0;
};

// Executes the transactions of a control packet (the words after the packet
// header) and returns the response transactions.
//
// Processing stops at the first transaction that fails: a malformed or
// truncated header is answered with bad_header; a bus fault is answered with
// the matching info code, a word count equal to the words completed before
// the fault, and, for reads, their data. Configuration space is not
// implemented and is answered with bad_header.
[[nodiscard]] std::vector<std::uint32_t> execute(std::span<const std::uint32_t> body, Bus& bus);

}  // namespace l1emu::ipbus

#include "ipbus/ipbus.hpp"

#include <array>
#include <cstddef>
#include <cstdint>
#include <expected>
#include <optional>
#include <span>
#include <string>
#include <vector>

#include "util/checked.hpp"

namespace l1emu::ipbus {

namespace {

using util::checked_at;

constexpr std::uint32_t nibble = 0xFU;

std::uint32_t load(std::span<const std::uint8_t> b, std::size_t at, ByteOrder order) {
    const auto byte = [&](std::size_t k) { return std::uint32_t{checked_at(b, at + k)}; };
    if (order == ByteOrder::big) {
        return (byte(0) << 24U) | (byte(1) << 16U) | (byte(2) << 8U) | byte(3);
    }
    return (byte(3) << 24U) | (byte(2) << 16U) | (byte(1) << 8U) | byte(0);
}

TransactionHeader reply(const TransactionHeader& req, std::uint8_t words, InfoCode info) noexcept {
    return {.id = req.id, .words = words, .type = req.type, .info = info};
}

InfoCode read_fault(BusFault f) noexcept {
    return f == BusFault::timeout ? InfoCode::read_timeout : InfoCode::read_error;
}

InfoCode write_fault(BusFault f) noexcept {
    return f == BusFault::timeout ? InfoCode::write_timeout : InfoCode::write_error;
}

// The words of one transaction: its header at body[at], then its operands.
class Cursor {
  public:
    Cursor(std::span<const std::uint32_t> body, std::size_t at) : body_(body), at_(at) {}

    [[nodiscard]] std::uint32_t header() const { return checked_at(body_, at_); }
    [[nodiscard]] std::size_t operands() const noexcept { return body_.size() - at_ - 1; }
    [[nodiscard]] std::uint32_t operand(std::size_t k) const {
        return checked_at(body_, at_ + 1 + k);
    }

  private:
    std::span<const std::uint32_t> body_;
    std::size_t at_;
};

// Each returns the number of words the transaction used, or 0 to stop.

std::size_t bad_header(const TransactionHeader& h, std::vector<std::uint32_t>& out) {
    out.push_back(encode(reply(h, 0, InfoCode::bad_header)));
    return 0;
}

std::size_t do_read(const TransactionHeader& h, const Cursor& c, Bus& bus,
                    std::vector<std::uint32_t>& out) {
    if (c.operands() < 1) {
        return bad_header(h, out);
    }
    const std::uint32_t base = c.operand(0);
    const bool incrementing = h.type == TransactionType::read;
    const std::size_t header_at = out.size();
    out.push_back(encode(reply(h, h.words, InfoCode::success)));
    for (std::uint32_t k = 0; k < h.words; ++k) {
        const auto v = bus.read(incrementing ? base + k : base);
        if (!v) {
            out.at(header_at) =
                encode(reply(h, static_cast<std::uint8_t>(k), read_fault(v.error())));
            return 0;
        }
        out.push_back(*v);
    }
    return 2;
}

std::size_t do_write(const TransactionHeader& h, const Cursor& c, Bus& bus,
                     std::vector<std::uint32_t>& out) {
    if (c.operands() < 1U + h.words) {
        return bad_header(h, out);
    }
    const std::uint32_t base = c.operand(0);
    const bool incrementing = h.type == TransactionType::write;
    for (std::uint32_t k = 0; k < h.words; ++k) {
        const auto r = bus.write(incrementing ? base + k : base, c.operand(1 + k));
        if (!r) {
            out.push_back(encode(reply(h, static_cast<std::uint8_t>(k), write_fault(r.error()))));
            return 0;
        }
    }
    out.push_back(encode(reply(h, h.words, InfoCode::success)));
    return 2U + h.words;
}

// RMWbits: X <= (X & A) | B. RMWsum: X <= X + A (mod 2^32). Both reply with
// the value before the change.
std::size_t do_rmw(const TransactionHeader& h, const Cursor& c, Bus& bus,
                   std::vector<std::uint32_t>& out) {
    const bool bits = h.type == TransactionType::rmw_bits;
    const std::size_t n_operands = bits ? 2 : 1;
    if (h.words != 1 || c.operands() < 1 + n_operands) {
        return bad_header(h, out);
    }
    const std::uint32_t address = c.operand(0);
    const auto old = bus.read(address);
    if (!old) {
        out.push_back(encode(reply(h, 0, read_fault(old.error()))));
        return 0;
    }
    const std::uint32_t updated =
        bits ? ((*old & c.operand(1)) | c.operand(2)) : *old + c.operand(1);
    if (const auto r = bus.write(address, updated); !r) {
        out.push_back(encode(reply(h, 0, write_fault(r.error()))));
        return 0;
    }
    out.push_back(encode(reply(h, 1, InfoCode::success)));
    out.push_back(*old);
    return 2 + n_operands;
}

std::size_t execute_one(const Cursor& c, Bus& bus, std::vector<std::uint32_t>& out) {
    const std::uint32_t word = c.header();
    const auto header = decode_transaction_header(word);
    if (!header || header->info != InfoCode::request) {
        // Echo what can be echoed of a header we cannot trust.
        out.push_back((word & ~nibble) | static_cast<std::uint32_t>(InfoCode::bad_header));
        return 0;
    }
    switch (header->type) {
        case TransactionType::read:
        case TransactionType::read_non_incrementing:
            return do_read(*header, c, bus, out);
        case TransactionType::write:
        case TransactionType::write_non_incrementing:
            return do_write(*header, c, bus, out);
        case TransactionType::rmw_bits:
        case TransactionType::rmw_sum:
            return do_rmw(*header, c, bus, out);
        case TransactionType::config_read:
        case TransactionType::config_write:
            return bad_header(*header, out);
    }
    return bad_header(*header, out);
}

}  // namespace

std::optional<PacketHeader> decode_packet_header(std::uint32_t word) noexcept {
    const std::uint32_t type = word & nibble;
    if ((word >> 28U) != protocol_version || ((word >> 24U) & nibble) != 0 ||
        ((word >> 4U) & nibble) != byte_order_qualifier || type > 2) {
        return std::nullopt;
    }
    return PacketHeader{
        .id = static_cast<std::uint16_t>((word >> 8U) & 0xFFFFU),
        .type = static_cast<PacketType>(type),
    };
}

std::optional<TransactionHeader> decode_transaction_header(std::uint32_t word) noexcept {
    const std::uint32_t type = (word >> 4U) & nibble;
    const std::uint32_t info = word & nibble;
    const bool known_info = info <= 1 || (info >= 4 && info <= 7) || info == nibble;
    if ((word >> 28U) != protocol_version || type > 7 || !known_info) {
        return std::nullopt;
    }
    return TransactionHeader{
        .id = static_cast<std::uint16_t>((word >> 16U) & 0xFFFU),
        .words = static_cast<std::uint8_t>((word >> 8U) & 0xFFU),
        .type = static_cast<TransactionType>(type),
        .info = static_cast<InfoCode>(info),
    };
}

std::expected<Words, std::string> to_words(std::span<const std::uint8_t> datagram) {
    if (datagram.empty() || datagram.size() % 4 != 0) {
        return std::unexpected("datagram is not a whole number of 32-bit words");
    }
    for (const ByteOrder order : {ByteOrder::big, ByteOrder::little}) {
        if (decode_packet_header(load(datagram, 0, order))) {
            Words w{.words = {}, .order = order};
            w.words.reserve(datagram.size() / 4);
            for (std::size_t at = 0; at < datagram.size(); at += 4) {
                w.words.push_back(load(datagram, at, order));
            }
            return w;
        }
    }
    return std::unexpected("no valid IPbus 2.0 packet header in either byte order");
}

std::vector<std::uint8_t> to_bytes(std::span<const std::uint32_t> words, ByteOrder order) {
    std::vector<std::uint8_t> out;
    out.reserve(words.size() * 4);
    for (const std::uint32_t w : words) {
        for (unsigned k = 0; k < 4; ++k) {
            const unsigned shift = order == ByteOrder::big ? 24U - (8U * k) : 8U * k;
            out.push_back(static_cast<std::uint8_t>(w >> shift));
        }
    }
    return out;
}

std::vector<std::uint32_t> execute(std::span<const std::uint32_t> body, Bus& bus) {
    std::vector<std::uint32_t> out;
    std::size_t at = 0;
    while (at < body.size()) {
        const std::size_t used = execute_one(Cursor(body, at), bus, out);
        if (used == 0) {
            break;
        }
        at += used;
    }
    return out;
}

}  // namespace l1emu::ipbus

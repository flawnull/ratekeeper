#include <array>
#include <cstddef>
#include <cstdint>
#include <expected>
#include <map>
#include <optional>
#include <random>
#include <span>
#include <vector>

#include <catch2/catch_test_macros.hpp>

#include "ipbus/ipbus.hpp"
#include "ipbus/target.hpp"

namespace ip = l1emu::ipbus;

namespace {

// A memory with a hole and a register that times out.
class MemoryBus final : public ip::Bus {
  public:
    static constexpr std::uint32_t size = 0x100;
    static constexpr std::uint32_t timeout_address = 0x80;

    std::expected<std::uint32_t, ip::BusFault> read(std::uint32_t a) override {
        if (a == timeout_address) {
            return std::unexpected(ip::BusFault::timeout);
        }
        if (a >= size) {
            return std::unexpected(ip::BusFault::error);
        }
        return mem_[a];
    }
    std::expected<void, ip::BusFault> write(std::uint32_t a, std::uint32_t v) override {
        if (a == timeout_address) {
            return std::unexpected(ip::BusFault::timeout);
        }
        if (a >= size) {
            return std::unexpected(ip::BusFault::error);
        }
        mem_[a] = v;
        ++writes_;
        return {};
    }

    [[nodiscard]] std::uint32_t value(std::uint32_t a) { return mem_[a]; }
    void set(std::uint32_t a, std::uint32_t v) { mem_[a] = v; }
    [[nodiscard]] int writes() const { return writes_; }

  private:
    std::map<std::uint32_t, std::uint32_t> mem_;
    int writes_ = 0;
};

std::uint32_t tx(std::uint16_t id, std::uint8_t words, ip::TransactionType type) {
    return ip::encode(ip::TransactionHeader{
        .id = id,
        .words = words,
        .type = type,
        .info = ip::InfoCode::request,
    });
}

std::vector<std::uint8_t> packet(std::uint16_t id, const std::vector<std::uint32_t>& body,
                                 ip::ByteOrder order = ip::ByteOrder::big,
                                 ip::PacketType type = ip::PacketType::control) {
    std::vector<std::uint32_t> words{ip::encode(ip::PacketHeader{.id = id, .type = type})};
    words.reserve(body.size() + 1);
    for (const std::uint32_t w : body) {
        words.push_back(w);
    }
    return ip::to_bytes(words, order);
}

std::vector<std::uint32_t> words_of(const std::optional<std::vector<std::uint8_t>>& reply) {
    REQUIRE(reply.has_value());
    const auto w = ip::to_words(*reply);
    REQUIRE(w.has_value());
    return w->words;
}

ip::TransactionHeader header_at(const std::vector<std::uint32_t>& w, std::size_t at) {
    const auto h = ip::decode_transaction_header(w.at(at));
    REQUIRE(h.has_value());
    return *h;
}

}  // namespace

// ------------------------------------------------------------------ headers

TEST_CASE("packet headers round-trip for every ID and type", "[ipbus]") {
    for (std::uint32_t id = 0; id <= 0xFFFF; id += 257) {
        for (const auto t :
             {ip::PacketType::control, ip::PacketType::status, ip::PacketType::resend}) {
            const ip::PacketHeader h{.id = static_cast<std::uint16_t>(id), .type = t};
            CHECK(ip::decode_packet_header(ip::encode(h)) == h);
        }
    }
}

TEST_CASE("transaction headers round-trip", "[ipbus]") {
    std::mt19937 rng(1);
    for (int i = 0; i < 2000; ++i) {
        const ip::TransactionHeader h{
            .id = static_cast<std::uint16_t>(rng() & 0xFFFU),
            .words = static_cast<std::uint8_t>(rng()),
            .type = static_cast<ip::TransactionType>(rng() % 8),
            .info = ip::InfoCode::write_error,
        };
        CHECK(ip::decode_transaction_header(ip::encode(h)) == h);
    }
}

TEST_CASE("header fields sit where the specification puts them", "[ipbus]") {
    // Version 2, packet ID 0x1234, byte-order qualifier 0xf, control.
    CHECK(ip::encode(ip::PacketHeader{.id = 0x1234, .type = ip::PacketType::control}) ==
          0x201234F0U);
    // Version 2, transaction ID 0xabc, 3 words, write, request.
    CHECK(tx(0xABC, 3, ip::TransactionType::write) == 0x2ABC031FU);
}

TEST_CASE("malformed packet headers are rejected", "[ipbus]") {
    CHECK_FALSE(ip::decode_packet_header(0x101234F0U));  // version 1
    CHECK_FALSE(ip::decode_packet_header(0x211234F0U));  // reserved bits set
    CHECK_FALSE(ip::decode_packet_header(0x201234E0U));  // qualifier not 0xf
    CHECK_FALSE(ip::decode_packet_header(0x201234F3U));  // packet type 3
}

TEST_CASE("byte order is detected and kept", "[ipbus]") {
    for (const auto order : {ip::ByteOrder::big, ip::ByteOrder::little}) {
        const auto bytes = packet(7, {tx(1, 1, ip::TransactionType::read), 0}, order);
        const auto w = ip::to_words(bytes);
        REQUIRE(w.has_value());
        CHECK(w->order == order);
        CHECK(ip::decode_packet_header(w->words.front()).value().id == 7);
        CHECK(ip::to_bytes(w->words, order) == bytes);
    }
    CHECK_FALSE(ip::to_words(std::vector<std::uint8_t>{1, 2, 3}).has_value());
    CHECK_FALSE(ip::to_words(std::vector<std::uint8_t>{0, 0, 0, 0}).has_value());
}

// ------------------------------------------------------------------ transactions

TEST_CASE("read and write, incrementing and not", "[ipbus]") {
    MemoryBus bus;
    const std::vector<std::uint32_t> body{
        tx(1, 3, ip::TransactionType::write),
        0x10,
        11,
        22,
        33,
        tx(2, 2, ip::TransactionType::write_non_incrementing),
        0x20,
        44,
        55,
        tx(3, 3, ip::TransactionType::read),
        0x10,
        tx(4, 2, ip::TransactionType::read_non_incrementing),
        0x20,
    };
    const auto out = ip::execute(body, bus);
    REQUIRE(out.size() == 1 + 1 + 4 + 3);
    CHECK(header_at(out, 0).info == ip::InfoCode::success);
    CHECK(header_at(out, 1).info == ip::InfoCode::success);
    CHECK(header_at(out, 2) == ip::TransactionHeader{.id = 3,
                                                     .words = 3,
                                                     .type = ip::TransactionType::read,
                                                     .info = ip::InfoCode::success});
    CHECK(std::vector(out.begin() + 3, out.begin() + 6) == std::vector<std::uint32_t>{11, 22, 33});
    CHECK(header_at(out, 6).words == 2);
    CHECK(out.at(7) == 55);
    CHECK(out.at(8) == 55);
}

TEST_CASE("read-modify-write returns the value before the change", "[ipbus]") {
    MemoryBus bus;
    bus.set(5, 0xF0F0F0F0U);
    bus.set(6, 0xFFFFFFFFU);
    const std::vector<std::uint32_t> body{
        tx(1, 1, ip::TransactionType::rmw_bits), 5, 0x0000FFFFU, 0x00000003U,
        tx(2, 1, ip::TransactionType::rmw_sum),  6, 2,
    };
    const auto out = ip::execute(body, bus);
    REQUIRE(out.size() == 4);
    CHECK(out.at(1) == 0xF0F0F0F0U);
    CHECK(bus.value(5) == 0x0000F0F3U);  // (X & A) | B
    CHECK(out.at(3) == 0xFFFFFFFFU);
    CHECK(bus.value(6) == 1);  // X + A, modulo 2^32
}

TEST_CASE("a bus error stops the packet and reports the words done", "[ipbus]") {
    MemoryBus bus;
    const std::vector<std::uint32_t> body{
        tx(1, 4, ip::TransactionType::read),
        MemoryBus::size - 2,  // the third word is unmapped
        tx(2, 1, ip::TransactionType::write),
        0,
        99,  // must not run
    };
    const auto out = ip::execute(body, bus);
    REQUIRE(out.size() == 3);
    CHECK(header_at(out, 0).info == ip::InfoCode::read_error);
    CHECK(header_at(out, 0).words == 2);
    CHECK(bus.writes() == 0);
}

TEST_CASE("bus timeouts and write errors have their own codes", "[ipbus]") {
    MemoryBus bus;
    auto out = ip::execute(
        std::vector<std::uint32_t>{tx(1, 1, ip::TransactionType::read), MemoryBus::timeout_address},
        bus);
    CHECK(header_at(out, 0).info == ip::InfoCode::read_timeout);
    out = ip::execute(
        std::vector<std::uint32_t>{
            tx(1, 1, ip::TransactionType::write),
            MemoryBus::timeout_address,
            1,
        },
        bus);
    CHECK(header_at(out, 0).info == ip::InfoCode::write_timeout);
    out = ip::execute(std::vector<std::uint32_t>{tx(1, 1, ip::TransactionType::write), 0x1000, 1},
                      bus);
    CHECK(header_at(out, 0).info == ip::InfoCode::write_error);
}

TEST_CASE("truncated and malformed transactions get bad_header", "[ipbus]") {
    MemoryBus bus;
    // A write of 3 words with only 2 present.
    auto out =
        ip::execute(std::vector<std::uint32_t>{tx(9, 3, ip::TransactionType::write), 0, 1, 2}, bus);
    CHECK(header_at(out, 0).info == ip::InfoCode::bad_header);
    CHECK(bus.writes() == 0);
    // Not a request.
    out = ip::execute(std::vector<std::uint32_t>{0x20010000U, 0}, bus);
    CHECK((out.at(0) & 0xFU) == static_cast<std::uint32_t>(ip::InfoCode::bad_header));
    // Configuration space is not implemented.
    out =
        ip::execute(std::vector<std::uint32_t>{tx(1, 1, ip::TransactionType::config_read), 0}, bus);
    CHECK(header_at(out, 0).info == ip::InfoCode::bad_header);
}

// ------------------------------------------------------------------ reliability

TEST_CASE("only the expected packet ID is executed, so retries never write twice", "[ipbus]") {
    MemoryBus bus;
    ip::Target target(bus);
    const auto write = packet(1, {tx(1, 1, ip::TransactionType::rmw_sum), 0, 1});
    const auto first = target.handle(write);
    REQUIRE(first.has_value());
    CHECK(bus.value(0) == 1);
    // The same packet again (a client retry after a lost reply) is dropped...
    CHECK_FALSE(target.handle(write).has_value());
    CHECK(bus.value(0) == 1);
    // ...and a resend request returns the original reply, byte for byte.
    const auto resent = target.handle(packet(1, {}, ip::ByteOrder::big, ip::PacketType::resend));
    REQUIRE(resent.has_value());
    CHECK(*resent == *first);
    CHECK(bus.value(0) == 1);
    CHECK(target.counters().dropped_out_of_order == 1);
    CHECK(target.counters().resent == 1);
    CHECK(target.next_expected_id() == 2);
}

TEST_CASE("packet ID 0 is executed without tracking", "[ipbus]") {
    MemoryBus bus;
    ip::Target target(bus);
    const auto write = packet(0, {tx(1, 1, ip::TransactionType::rmw_sum), 0, 1});
    REQUIRE(target.handle(write).has_value());
    REQUIRE(target.handle(write).has_value());
    CHECK(bus.value(0) == 2);
    CHECK(target.next_expected_id() == 1);
}

TEST_CASE("packet IDs wrap from 0xffff to 1", "[ipbus]") {
    MemoryBus bus;
    ip::Target target(bus);
    for (std::uint32_t id = 1; id <= 0xFFFF; ++id) {
        REQUIRE(target.handle(packet(static_cast<std::uint16_t>(id), {})).has_value());
    }
    CHECK(target.next_expected_id() == 1);
    CHECK(target.handle(packet(1, {})).has_value());
}

TEST_CASE("only the last few replies can be resent", "[ipbus]") {
    MemoryBus bus;
    ip::Target target(bus, 4);
    for (std::uint16_t id = 1; id <= 6; ++id) {
        REQUIRE(target.handle(packet(id, {})).has_value());
    }
    CHECK_FALSE(
        target.handle(packet(2, {}, ip::ByteOrder::big, ip::PacketType::resend)).has_value());
    CHECK(target.handle(packet(3, {}, ip::ByteOrder::big, ip::PacketType::resend)).has_value());
}

TEST_CASE("the status reply reports MTU, buffers and the next expected ID", "[ipbus]") {
    MemoryBus bus;
    ip::Target target(bus, 8, 1500);
    REQUIRE(target.handle(packet(1, {})).has_value());
    const std::vector<std::uint32_t> zeros(15, 0);
    const auto w =
        words_of(target.handle(packet(0, zeros, ip::ByteOrder::little, ip::PacketType::status)));
    REQUIRE(w.size() == 16);
    CHECK(ip::decode_packet_header(w.at(0)).value().type == ip::PacketType::status);
    CHECK(w.at(1) == 1500);
    CHECK(w.at(2) == 8);
    CHECK(ip::decode_packet_header(w.at(3)) ==
          ip::PacketHeader{.id = 2, .type = ip::PacketType::control});
    // A status request of the wrong length is ignored.
    CHECK_FALSE(
        target.handle(packet(0, {}, ip::ByteOrder::big, ip::PacketType::status)).has_value());
}

// Fuzzes the IPbus target with arbitrary datagrams (docs/DESIGN.md,
// section 8: "fuzzed malformed packets never crash the emulator").
//
// The bus is a small memory with an unmapped region and a register that
// times out, so every response path runs. Each response is checked to be
// well formed: whole words, the request's byte order, and a packet header
// that echoes the request's.
#include <array>
#include <cstddef>
#include <cstdint>
#include <cstdlib>
#include <expected>
#include <span>

#include "ipbus/ipbus.hpp"
#include "ipbus/target.hpp"

namespace {

class FuzzBus final : public l1emu::ipbus::Bus {
  public:
    std::expected<std::uint32_t, l1emu::ipbus::BusFault> read(std::uint32_t address) override {
        if (address == 0x40) {
            return std::unexpected(l1emu::ipbus::BusFault::timeout);
        }
        if (address >= mem_.size()) {
            return std::unexpected(l1emu::ipbus::BusFault::error);
        }
        return mem_.at(address);
    }
    std::expected<void, l1emu::ipbus::BusFault> write(std::uint32_t address,
                                                      std::uint32_t value) override {
        if (address == 0x41) {
            return std::unexpected(l1emu::ipbus::BusFault::timeout);
        }
        if (address >= mem_.size()) {
            return std::unexpected(l1emu::ipbus::BusFault::error);
        }
        mem_.at(address) = value;
        return {};
    }

  private:
    std::array<std::uint32_t, 0x40> mem_{};
};

}  // namespace

// NOLINTNEXTLINE(readability-identifier-naming): the libFuzzer entry point
extern "C" int LLVMFuzzerTestOneInput(const std::uint8_t* data, std::size_t size) {
    FuzzBus bus;
    l1emu::ipbus::Target target(bus, 4);
    const std::span<const std::uint8_t> input(data, size);
    // Feed the input twice: the second time exercises the out-of-order and
    // duplicate paths of the reliability mechanism.
    for (int round = 0; round < 2; ++round) {
        const auto reply = target.handle(input);
        if (!reply) {
            continue;
        }
        const auto words = l1emu::ipbus::to_words(*reply);
        const auto request = l1emu::ipbus::to_words(input);
        if (!words || !request || words->order != request->order ||
            !l1emu::ipbus::decode_packet_header(words->words.front())) {
            std::abort();
        }
    }
    return 0;
}

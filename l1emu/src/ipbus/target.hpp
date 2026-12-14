// The IPbus 2.0 target: reliability mechanism and status, around execute().
//
// Control packets carry an ID. ID 0 is "not tracked": executed, never
// cached. Otherwise the target executes only the packet whose ID is the
// next one it expects (1 to 0xFFFF, then 1 again), caches the response, and
// silently drops any other ID. A client that lost a response sends a resend
// request with that ID and gets the cached bytes back. So a write is never
// applied twice, however often the client retries; e2e scenario 4 checks
// this end to end.
//
// A status request is answered with the MTU, the number of response
// buffers, the next expected packet header, and the recent packet history.
#pragma once

#include <array>
#include <cstddef>
#include <cstdint>
#include <deque>
#include <optional>
#include <span>
#include <utility>
#include <vector>

#include "ipbus/ipbus.hpp"

namespace l1emu::ipbus {

class Target {
  public:
    static constexpr std::uint32_t default_mtu_bytes = 1500;
    static constexpr std::size_t default_buffers = 16;

    explicit Target(Bus& bus, std::size_t buffers = default_buffers,
                    std::uint32_t mtu_bytes = default_mtu_bytes);

    // Handles one datagram; returns the datagram to send back, if any.
    [[nodiscard]] std::optional<std::vector<std::uint8_t>> handle(
        std::span<const std::uint8_t> datagram);

    [[nodiscard]] std::uint16_t next_expected_id() const noexcept { return next_id_; }

    struct Counters {
        std::uint64_t executed = 0;
        std::uint64_t dropped_out_of_order = 0;
        std::uint64_t resent = 0;
        std::uint64_t malformed = 0;
    };
    [[nodiscard]] const Counters& counters() const noexcept { return counters_; }

  private:
    Bus* bus_;  // not owned; outlives the target
    std::size_t buffers_;
    std::uint32_t mtu_bytes_;
    std::uint16_t next_id_ = 1;
    std::deque<std::pair<std::uint16_t, std::vector<std::uint8_t>>> cache_;
    std::array<std::uint32_t, 4> received_{};
    std::array<std::uint32_t, 4> sent_{};
    Counters counters_;

    [[nodiscard]] std::vector<std::uint8_t> status(ByteOrder order) const;
};

}  // namespace l1emu::ipbus

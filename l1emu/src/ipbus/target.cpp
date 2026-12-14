#include "ipbus/target.hpp"

#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <optional>
#include <span>
#include <utility>
#include <vector>

#include "ipbus/ipbus.hpp"

namespace l1emu::ipbus {

namespace {

// A status request and its response are both a header plus 15 words.
constexpr std::size_t status_words = 16;

std::uint16_t following(std::uint16_t id) noexcept {
    return id == 0xFFFF ? 1 : static_cast<std::uint16_t>(id + 1);
}

// Keeps the four most recent headers, newest first.
void remember(std::array<std::uint32_t, 4>& history, std::uint32_t header) {
    for (std::size_t i = history.size() - 1; i > 0; --i) {
        history.at(i) = history.at(i - 1);
    }
    history.front() = header;
}

}  // namespace

Target::Target(Bus& bus, std::size_t buffers, std::uint32_t mtu_bytes)
    : bus_(&bus), buffers_(std::max<std::size_t>(buffers, 1)), mtu_bytes_(mtu_bytes) {}

std::vector<std::uint8_t> Target::status(ByteOrder order) const {
    std::vector<std::uint32_t> w;
    w.reserve(status_words);
    w.push_back(encode(PacketHeader{.id = 0, .type = PacketType::status}));
    w.push_back(mtu_bytes_);
    w.push_back(static_cast<std::uint32_t>(buffers_));
    w.push_back(encode(PacketHeader{.id = next_id_, .type = PacketType::control}));
    // Words 4 to 7 are the traffic history in the specification; this target
    // does not keep one and reports zeros.
    w.insert(w.end(), 4, 0);
    w.insert(w.end(), received_.begin(), received_.end());
    w.insert(w.end(), sent_.begin(), sent_.end());
    return to_bytes(w, order);
}

std::optional<std::vector<std::uint8_t>> Target::handle(std::span<const std::uint8_t> datagram) {
    auto parsed = to_words(datagram);
    if (!parsed) {
        ++counters_.malformed;
        return std::nullopt;
    }
    const std::vector<std::uint32_t>& words = parsed->words;
    const auto decoded = decode_packet_header(words.front());  // to_words checked it
    if (!decoded) {
        ++counters_.malformed;
        return std::nullopt;
    }
    const PacketHeader header = *decoded;

    switch (header.type) {
        case PacketType::status:
            if (words.size() != status_words) {
                ++counters_.malformed;
                return std::nullopt;
            }
            return status(parsed->order);

        case PacketType::resend: {
            const auto hit = std::ranges::find(
                cache_, header.id, &std::pair<std::uint16_t, std::vector<std::uint8_t>>::first);
            if (hit == cache_.end()) {
                return std::nullopt;
            }
            ++counters_.resent;
            return hit->second;
        }

        case PacketType::control: {
            const bool tracked = header.id != 0;
            if (tracked && header.id != next_id_) {
                ++counters_.dropped_out_of_order;
                return std::nullopt;
            }
            std::vector<std::uint32_t> response{words.front()};
            const auto body = std::span(words).subspan(1);
            const std::vector<std::uint32_t> replies = execute(body, *bus_);
            response.insert(response.end(), replies.begin(), replies.end());
            ++counters_.executed;
            remember(received_, words.front());
            remember(sent_, words.front());
            std::vector<std::uint8_t> bytes = to_bytes(response, parsed->order);
            if (tracked) {
                cache_.emplace_back(header.id, bytes);
                if (cache_.size() > buffers_) {
                    cache_.pop_front();
                }
                next_id_ = following(next_id_);
            }
            return bytes;
        }
    }
    return std::nullopt;
}

}  // namespace l1emu::ipbus

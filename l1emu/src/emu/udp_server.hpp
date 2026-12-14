// A UDP endpoint for an IPbus target, with optional packet loss and reply
// delay (e2e scenario 4). One thread receives, handles and replies; the
// target is only ever touched from that thread.
#pragma once

#include <atomic>
#include <chrono>
#include <cstdint>
#include <expected>
#include <memory>
#include <string>
#include <thread>

#include "emu/log.hpp"
#include "ipbus/target.hpp"

namespace l1emu::emu {

struct NetworkFaults {
    double drop_probability = 0.0;        // of each incoming datagram
    double drop_reply_probability = 0.0;  // of each reply, after the request ran
    std::chrono::milliseconds reply_delay{0};
    std::uint64_t seed = 1;
};

class UdpServer {
    struct Passkey {};

  public:
    UdpServer(Passkey /*unused*/, int fd, std::uint16_t port, ipbus::Target& target, Logger& log,
              NetworkFaults faults);

    // Binds host:port (port 0 picks a free port; see port()).
    [[nodiscard]] static std::expected<std::unique_ptr<UdpServer>, std::string> bind(
        const std::string& host, std::uint16_t port, ipbus::Target& target, Logger& log,
        NetworkFaults faults);
    ~UdpServer();
    UdpServer(const UdpServer&) = delete;
    UdpServer& operator=(const UdpServer&) = delete;
    UdpServer(UdpServer&&) = delete;
    UdpServer& operator=(UdpServer&&) = delete;

    [[nodiscard]] std::uint16_t port() const noexcept { return port_; }

    void start();
    void stop();

    [[nodiscard]] std::uint64_t dropped() const noexcept { return dropped_.load(); }
    [[nodiscard]] std::uint64_t dropped_replies() const noexcept { return dropped_replies_.load(); }

  private:
    void serve();

    int fd_;
    std::uint16_t port_;
    ipbus::Target& target_;
    Logger& log_;
    NetworkFaults faults_;
    std::atomic<bool> stop_{false};
    std::atomic<std::uint64_t> dropped_{0};
    std::atomic<std::uint64_t> dropped_replies_{0};
    std::thread thread_;
};

}  // namespace l1emu::emu

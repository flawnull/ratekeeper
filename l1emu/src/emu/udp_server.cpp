#include "emu/udp_server.hpp"

#include <arpa/inet.h>
#include <netinet/in.h>
#include <poll.h>
#include <sys/socket.h>
#include <unistd.h>

#include <array>
#include <cerrno>
#include <chrono>
#include <cstdint>
#include <expected>
#include <format>
#include <memory>
#include <random>
#include <span>
#include <string>
#include <system_error>
#include <thread>

namespace l1emu::emu {

namespace {

// Larger than any IPbus packet over standard Ethernet (1500-byte MTU).
constexpr std::size_t max_datagram = 9000;
constexpr int poll_ms = 50;

// The POSIX socket API takes IPv4 addresses through the generic sockaddr type.
sockaddr* as_sockaddr(sockaddr_in* a) {
    return reinterpret_cast<sockaddr*>(a);  // NOLINT(cppcoreguidelines-pro-type-reinterpret-cast)
}

}  // namespace

std::expected<std::unique_ptr<UdpServer>, std::string> UdpServer::bind(const std::string& host,
                                                                       std::uint16_t port,
                                                                       ipbus::Target& target,
                                                                       Logger& log,
                                                                       NetworkFaults faults) {
    const int fd = ::socket(AF_INET, SOCK_DGRAM, 0);
    if (fd < 0) {
        return std::unexpected(std::format("socket: {}", std::generic_category().message(errno)));
    }
    sockaddr_in addr{};
    addr.sin_family = AF_INET;
    addr.sin_port = htons(port);
    if (::inet_pton(AF_INET, host.c_str(), &addr.sin_addr) != 1) {
        ::close(fd);
        return std::unexpected(std::format("not an IPv4 address: {}", host));
    }
    if (::bind(fd, as_sockaddr(&addr), sizeof addr) != 0) {
        const std::string err = std::generic_category().message(errno);
        ::close(fd);
        return std::unexpected(std::format("bind {}:{}: {}", host, port, err));
    }
    socklen_t len = sizeof addr;
    ::getsockname(fd, as_sockaddr(&addr), &len);
    return std::make_unique<UdpServer>(Passkey{}, fd, ntohs(addr.sin_port), target, log, faults);
}

UdpServer::UdpServer(Passkey /*unused*/, int fd, std::uint16_t port, ipbus::Target& target,
                     Logger& log, NetworkFaults faults)
    : fd_(fd), port_(port), target_(target), log_(log), faults_(faults) {}

UdpServer::~UdpServer() {
    stop();
    ::close(fd_);
}

void UdpServer::start() {
    thread_ = std::thread([this] { serve(); });
}

void UdpServer::stop() {
    stop_.store(true);
    if (thread_.joinable()) {
        thread_.join();
    }
}

void UdpServer::serve() {
    std::mt19937_64 rng(faults_.seed);
    std::uniform_real_distribution<double> uniform(0.0, 1.0);
    std::array<std::uint8_t, max_datagram> buf{};
    while (!stop_.load()) {
        pollfd p{.fd = fd_, .events = POLLIN, .revents = 0};
        if (::poll(&p, 1, poll_ms) <= 0) {
            continue;
        }
        sockaddr_in peer{};
        socklen_t peer_len = sizeof peer;
        const auto n = ::recvfrom(fd_, buf.data(), buf.size(), 0, as_sockaddr(&peer), &peer_len);
        if (n <= 0) {
            continue;
        }
        if (faults_.drop_probability > 0 && uniform(rng) < faults_.drop_probability) {
            dropped_.fetch_add(1);
            continue;
        }
        const auto reply = target_.handle(std::span(buf.data(), static_cast<std::size_t>(n)));
        if (!reply) {
            continue;
        }
        // A lost reply: the request ran, so the client must fetch the reply
        // with a resend request rather than run the request again.
        if (faults_.drop_reply_probability > 0 && uniform(rng) < faults_.drop_reply_probability) {
            dropped_replies_.fetch_add(1);
            continue;
        }
        if (faults_.reply_delay.count() > 0) {
            std::this_thread::sleep_for(faults_.reply_delay);
        }
        if (::sendto(fd_, reply->data(), reply->size(), 0, as_sockaddr(&peer), peer_len) < 0) {
            // The request ran; the client recovers the reply with a resend request.
            log_.log("warn", "IPbus reply not sent", std::format(R"("errno":{})", errno));
        }
    }
}

}  // namespace l1emu::emu

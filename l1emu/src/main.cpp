// l1emu: the Level-1 trigger emulator.
//
// Replays a recorded run through the Verilated trigger (rtl/) and serves its
// registers over IPbus 2.0 on UDP, so that a run-control system (the Go
// supervisor, or CERN's uHAL) can configure it and read its rate counters.
// Logs are JSON lines on stderr; the first says which port it listens on.
#include <atomic>
#include <cctype>
#include <cerrno>
#include <charconv>
#include <chrono>
#include <cmath>
#include <csignal>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <exception>
#include <format>
#include <map>
#include <memory>
#include <optional>
#include <span>
#include <string>
#include <string_view>
#include <system_error>
#include <type_traits>
#include <vector>

#include "emu/log.hpp"
#include "emu/replay.hpp"
#include "emu/trigger_model.hpp"
#include "emu/udp_server.hpp"
#include "ipbus/target.hpp"
#include "util/checked.hpp"

namespace {

// Set by the signal handler; a signal handler can only reach a global.
// NOLINTNEXTLINE(cppcoreguidelines-avoid-non-const-global-variables)
std::atomic<bool> g_stop{false};

extern "C" void on_signal(int /*signal*/) { g_stop.store(true); }

constexpr std::string_view usage = R"(usage: l1emu --replay FILE [options]

  --replay FILE            replay file (make replay)
  --host ADDR              IPv4 address to listen on (default 127.0.0.1)
  --port N                 UDP port, 0 for any free port (default 50001)
  --ls-period-ms N         wall-clock time per lumisection (default 100)
  --max-ls N               stop after N lumisections (default: the whole file)
  --start-ls N             skip lumisections numbered below N
  --loop                   start again at the end of the file, continuing the
                           lumisection numbers
  --seed N                 seed for injected faults (default 1)
  --stale-after-ls N       fault: stop latching counters after N lumisections
  --crash-after-ls N       fault: exit abruptly after N lumisections
  --spike FIRST:LAST:FRAC[:PT]  fault: add a PT GeV (default 500) noisy-tower jet to FRAC of events
                           in lumisections FIRST..LAST
  --drop-rate P            fault: drop each incoming IPbus packet with probability P
  --drop-reply-rate P      fault: run each IPbus request, then drop its reply with probability P
  --reply-delay-ms N       fault: delay every IPbus reply by N ms
)";

void print(std::FILE* out, std::string_view text) {
    if (std::fwrite(text.data(), 1, text.size(), out) != text.size()) {
        std::terminate();  // nowhere left to report the failure
    }
}

template <typename T>
std::optional<T> parse_number(std::string_view s) {
    if constexpr (std::is_floating_point_v<T>) {
        // Floating-point std::from_chars is missing from Apple's libc++, so
        // doubles go through strtod, on a NUL-terminated copy, in the "C"
        // locale a fresh process starts in.
        const std::string text(s);
        if (text.empty() || std::isspace(static_cast<unsigned char>(text.front())) != 0) {
            return std::nullopt;
        }
        char* end = nullptr;
        errno = 0;
        const double v = std::strtod(text.c_str(), &end);
        if (errno != 0 || end != std::to_address(text.end()) || !std::isfinite(v)) {
            return std::nullopt;
        }
        return static_cast<T>(v);
    } else {
        T value{};
        const auto [end, ec] = std::from_chars(s.begin(), s.end(), value);
        if (ec != std::errc{} || end != s.end()) {
            return std::nullopt;
        }
        return value;
    }
}

std::optional<l1emu::emu::Spike> parse_spike(std::string_view v) {
    std::vector<std::string_view> parts;
    for (std::size_t at = 0; at <= v.size();) {
        const auto colon = v.find(':', at);
        const auto end = colon == std::string_view::npos ? v.size() : colon;
        parts.push_back(v.substr(at, end - at));
        at = end + 1;
    }
    if (parts.size() != 3 && parts.size() != 4) {
        return std::nullopt;
    }
    const auto first = parse_number<std::uint32_t>(parts.at(0));
    const auto last = parse_number<std::uint32_t>(parts.at(1));
    const auto fraction = parse_number<double>(parts.at(2));
    const auto pt = parts.size() == 4 ? parse_number<double>(parts.at(3))
                                      : std::optional<double>(l1emu::emu::default_spike_pt_gev);
    // pT is limited by the input format: 11 unsigned bits at 0.5 GeV.
    if (!first || !last || !fraction || !pt || *first > *last || *fraction < 0 || *fraction > 1 ||
        *pt <= 0 || *pt > 1023.5) {
        return std::nullopt;
    }
    return l1emu::emu::Spike{.first = *first, .last = *last, .fraction = *fraction, .pt_gev = *pt};
}

// The characters a JSON string cannot hold as they are.
std::string json_escape(std::string_view s) {
    std::string out;
    out.reserve(s.size());
    for (const char c : s) {
        switch (c) {
            case '"':
                out += "\\\"";
                break;
            case '\\':
                out += "\\\\";
                break;
            default:
                if (static_cast<unsigned char>(c) < 0x20) {
                    out += std::format("\\u{:04x}", static_cast<unsigned>(c));
                } else {
                    out += c;
                }
        }
    }
    return out;
}

struct Options {
    std::string replay;
    std::string host = "127.0.0.1";
    std::uint16_t port = 50001;
    l1emu::emu::ReplayOptions replay_options;
    l1emu::emu::NetworkFaults network;
};

template <typename T>
bool set_number(std::string_view v, T& out) {
    const auto n = parse_number<T>(v);
    if (n) {
        out = *n;
    }
    return n.has_value();
}

bool set_milliseconds(std::string_view v, std::chrono::milliseconds& out) {
    std::uint32_t n = 0;
    if (!set_number(v, n)) {
        return false;
    }
    out = std::chrono::milliseconds(n);
    return true;
}

bool set_replay(Options& o, std::string_view v) {
    o.replay = v;
    return !v.empty();
}
bool set_host(Options& o, std::string_view v) {
    o.host = v;
    return !v.empty();
}
bool set_port(Options& o, std::string_view v) { return set_number(v, o.port); }
bool set_period(Options& o, std::string_view v) {
    return set_milliseconds(v, o.replay_options.ls_period);
}
bool set_start_ls(Options& o, std::string_view v) {
    return set_number(v, o.replay_options.start_ls);
}
bool set_max_ls(Options& o, std::string_view v) {
    return set_number(v, o.replay_options.max_lumisections);
}
bool set_seed(Options& o, std::string_view v) {
    const bool ok = set_number(v, o.replay_options.seed);
    o.network.seed = o.replay_options.seed + 1;
    return ok;
}
bool set_stale(Options& o, std::string_view v) {
    std::uint64_t n = 0;
    const bool ok = set_number(v, n);
    o.replay_options.faults.stale_after_ls = n;
    return ok;
}
bool set_crash(Options& o, std::string_view v) {
    std::uint64_t n = 0;
    const bool ok = set_number(v, n);
    o.replay_options.faults.crash_after_ls = n;
    return ok;
}
bool set_spike(Options& o, std::string_view v) {
    o.replay_options.faults.spike = parse_spike(v);
    return o.replay_options.faults.spike.has_value();
}
bool set_drop_rate(Options& o, std::string_view v) {
    return set_number(v, o.network.drop_probability) && o.network.drop_probability >= 0 &&
           o.network.drop_probability <= 1;
}
bool set_drop_reply_rate(Options& o, std::string_view v) {
    return set_number(v, o.network.drop_reply_probability) &&
           o.network.drop_reply_probability >= 0 && o.network.drop_reply_probability <= 1;
}
bool set_delay(Options& o, std::string_view v) {
    return set_milliseconds(v, o.network.reply_delay);
}

// Each flag but --loop takes a value; a setter returns false if it is invalid.
using Setter = bool (*)(Options&, std::string_view);

const std::map<std::string_view, Setter>& setters() {
    static const std::map<std::string_view, Setter> table{
        {"--replay", set_replay},
        {"--host", set_host},
        {"--port", set_port},
        {"--ls-period-ms", set_period},
        {"--max-ls", set_max_ls},
        {"--start-ls", set_start_ls},
        {"--seed", set_seed},
        {"--stale-after-ls", set_stale},
        {"--crash-after-ls", set_crash},
        {"--spike", set_spike},
        {"--drop-rate", set_drop_rate},
        {"--drop-reply-rate", set_drop_reply_rate},
        {"--reply-delay-ms", set_delay},
    };
    return table;
}

std::optional<Options> parse(std::span<char*> args) {
    Options o;
    for (std::size_t i = 1; i < args.size(); ++i) {
        const std::string_view flag = l1emu::util::checked_at(args, i);
        if (flag == "--loop") {
            o.replay_options.loop = true;
            continue;
        }
        const auto setter = setters().find(flag);
        if (setter == setters().end() || i + 1 >= args.size()) {
            return std::nullopt;
        }
        ++i;
        if (!setter->second(o, l1emu::util::checked_at(args, i))) {
            return std::nullopt;
        }
    }
    if (o.replay.empty()) {
        return std::nullopt;
    }
    return o;
}

int run(const Options& options) {
    const auto file = l1emu::emu::read_replay(options.replay);
    if (!file) {
        print(stderr, std::format("l1emu: {}\n", file.error()));
        return 1;
    }
    l1emu::emu::Logger log(stderr, file->run);
    l1emu::emu::TriggerModel model;
    l1emu::emu::TriggerBus bus(model);
    l1emu::ipbus::Target target(bus);
    auto server =
        l1emu::emu::UdpServer::bind(options.host, options.port, target, log, options.network);
    if (!server) {
        log.log("error", "cannot listen",
                std::format(R"("error":"{}")", json_escape(server.error())));
        return 1;
    }
    if (std::signal(SIGINT, on_signal) == SIG_ERR || std::signal(SIGTERM, on_signal) == SIG_ERR) {
        log.log("error", "cannot install signal handlers");
        return 1;
    }
    (*server)->start();
    log.log("info", "listening",
            std::format(R"("host":"{}","port":{},"lumisections":{},"latency_cycles":{})",
                        options.host, (*server)->port(), file->lumisections.size(),
                        l1emu::emu::TriggerModel::latency_cycles()));

    l1emu::emu::Replayer replayer(*file, model, log, options.replay_options);
    const auto replayed = replayer.run(g_stop);
    (*server)->stop();
    const auto totals = model.totals();
    const auto& c = target.counters();
    log.log(
        "info", "stopped",
        std::format(
            R"("lumisections":{},"events":{},"accepts":{},"ipbus_executed":{},)"
            R"("ipbus_dropped_out_of_order":{},"ipbus_resent":{},"ipbus_lost_by_fault":{},"ipbus_replies_lost_by_fault":{})",
            replayed, totals.events, totals.accepts, c.executed, c.dropped_out_of_order, c.resent,
            (*server)->dropped(), (*server)->dropped_replies()));
    return 0;
}

}  // namespace

int main(int argc, char** argv) {
    try {
        const auto options = parse(std::span(argv, static_cast<std::size_t>(argc)));
        if (!options) {
            print(stderr, usage);
            return 2;
        }
        return run(*options);
    } catch (const std::exception& e) {
        print(stderr, "l1emu: ");
        print(stderr, e.what());
        print(stderr, "\n");
        return 1;
    } catch (...) {
        print(stderr, "l1emu: unknown exception\n");
        return 1;
    }
}

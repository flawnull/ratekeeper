#include "emu/replay.hpp"

#include "util/checked.hpp"

#include <algorithm>
#include <array>
#include <atomic>
#include <chrono>
#include <cstddef>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <expected>
#include <format>
#include <fstream>
#include <limits>
#include <random>
#include <span>
#include <string>
#include <thread>
#include <utility>
#include <vector>

namespace l1emu::emu {

namespace {

template <typename T>
bool read_le(std::ifstream& in, T& value) {
    std::array<char, sizeof(T)> raw{};
    if (!in.read(raw.data(), raw.size())) {
        return false;
    }
    value = 0;
    for (std::size_t k = 0; k < sizeof(T); ++k) {
        value |= static_cast<T>(static_cast<T>(static_cast<unsigned char>(raw.at(k))) << (8U * k));
    }
    return true;
}

// Values in the scorer's input format: value * 2^5 (rtl/generated/qae_score).
constexpr std::int16_t scale = 32;
constexpr std::int16_t masked = -1 * scale;

}  // namespace

std::expected<ReplayFile, std::string> read_replay(const std::string& path) {
    std::ifstream in(path, std::ios::binary | std::ios::ate);
    if (!in) {
        return std::unexpected(std::format("cannot open {}", path));
    }
    // Every size in the header is checked against what the file can hold
    // before anything is allocated, so a corrupt header cannot exhaust memory.
    const auto file_bytes = static_cast<std::uint64_t>(in.tellg());
    in.seekg(0);
    std::array<char, 8> magic{};
    in.read(magic.data(), magic.size());
    ReplayFile f;
    std::uint64_t n_ls = 0;
    if (!in || std::memcmp(magic.data(), "RKREPLY1", magic.size()) != 0 || !read_le(in, f.lanes) ||
        !read_le(in, f.run) || !read_le(in, n_ls)) {
        return std::unexpected(std::format("{} is not a ratekeeper replay file", path));
    }
    if (std::cmp_not_equal(f.lanes, TriggerModel::lanes())) {
        return std::unexpected(std::format("{} has {} lanes; the trigger takes {}", path, f.lanes,
                                           TriggerModel::lanes()));
    }
    constexpr std::uint64_t header_bytes = 8 + 4 + 4 + 8;
    constexpr std::uint64_t ls_header_bytes = 4 + 4;
    auto remaining = file_bytes - std::min(file_bytes, header_bytes);
    if (n_ls > remaining / ls_header_bytes) {
        return std::unexpected(std::format("{} is truncated", path));
    }
    f.lumisections.reserve(n_ls);
    for (std::uint64_t i = 0; i < n_ls; ++i) {
        Lumisection ls;
        if (!read_le(in, ls.number) || !read_le(in, ls.events)) {
            return std::unexpected(std::format("{} is truncated", path));
        }
        remaining -= ls_header_bytes;
        // The supervisor and the conditions database need increasing numbers.
        if (!f.lumisections.empty() && ls.number <= f.lumisections.back().number) {
            return std::unexpected(std::format("{}: lumisection {} does not follow {}", path,
                                               ls.number, f.lumisections.back().number));
        }
        const std::uint64_t lane_bytes = std::uint64_t{ls.events} * f.lanes * 2;
        if (lane_bytes > remaining) {
            return std::unexpected(std::format("{} is truncated", path));
        }
        remaining -= lane_bytes;
        ls.offset = f.inputs.size();
        const std::size_t n = std::size_t{ls.events} * f.lanes;
        f.inputs.resize(f.inputs.size() + n);
        for (std::size_t k = 0; k < n; ++k) {
            std::uint16_t v = 0;
            if (!read_le(in, v)) {
                return std::unexpected(std::format("{} is truncated", path));
            }
            f.inputs.at(ls.offset + k) = static_cast<std::int16_t>(v);
        }
        f.lumisections.push_back(ls);
    }
    if (remaining != 0) {
        return std::unexpected(
            std::format("{} has {} bytes after the last lumisection", path, remaining));
    }
    return f;
}

void add_noise_jet(std::span<std::int16_t> event, std::int16_t pt_code) {
    // A noisy calorimeter tower at eta = 0, phi = 0: codes round((eta + 5) * 32)
    // and round((phi + pi) * 32), as ratekeeper.models.quantized writes them.
    constexpr std::int16_t eta_code = 160;
    constexpr std::int16_t phi_code = 101;
    struct Jet {
        std::int16_t eta;
        std::int16_t phi;
        std::int16_t pt;
    };
    constexpr std::size_t n_jets = 8;
    std::array<Jet, n_jets + 1> jets{};
    for (std::size_t k = 0; k < n_jets; ++k) {
        jets.at(k) = Jet{
            .eta = util::checked_at(event, 3 * k),
            .phi = util::checked_at(event, (3 * k) + 1),
            .pt = util::checked_at(event, (3 * k) + 2),
        };
    }
    jets.back() = Jet{.eta = eta_code, .phi = phi_code, .pt = pt_code};
    // The model reads jets sorted by pT, highest first; masked slots (pT 0) last.
    std::ranges::stable_sort(jets, std::ranges::greater{}, &Jet::pt);
    for (std::size_t k = 0; k < n_jets; ++k) {
        util::checked_at(event, 3 * k) = jets.at(k).eta;
        util::checked_at(event, (3 * k) + 1) = jets.at(k).phi;
        util::checked_at(event, (3 * k) + 2) = jets.at(k).pt;
    }
}

Replayer::Replayer(const ReplayFile& file, TriggerModel& model, Logger& log, ReplayOptions options)
    : file_(&file), model_(&model), log_(&log), options_(options), rng_(options.seed) {}

void Replayer::play(const Lumisection& ls, std::uint32_t number, std::uint64_t index) {
    const Faults& faults = options_.faults;
    if (faults.crash_after_ls && index >= *faults.crash_after_ls) {
        log_->log("error", "injected crash");
        std::_Exit(3);
    }
    const bool stale = faults.stale_after_ls && index >= *faults.stale_after_ls;
    if (!stale) {
        model_->lumisection_strobe(number);
    } else if (index == *faults.stale_after_ls) {
        log_->log("warn", "injected fault: lumisection strobe stopped");
    }
    log_->set_lumisection(number);

    const std::size_t lanes = file_->lanes;
    const auto recorded =
        std::span(file_->inputs).subspan(ls.offset, std::size_t{ls.events} * lanes);
    const std::uint64_t injected = faults.spike ? inject(ls, number, recorded, *faults.spike) : 0;
    const auto events = injected > 0 ? std::span<const std::int16_t>(buffer_) : recorded;
    // Feed in chunks so that register accesses interleave with events.
    constexpr std::size_t chunk_events = 64;
    for (std::size_t at = 0; at < events.size(); at += chunk_events * lanes) {
        model_->feed(events.subspan(at, std::min(chunk_events * lanes, events.size() - at)));
    }
    model_->drain();
    const auto totals = model_->totals();
    log_->log(
        "info", "lumisection",
        std::format(R"("events":{},"injected":{},"total_events":{},"total_accepts":{},"stale":{})",
                    ls.events, injected, totals.events, totals.accepts, stale));
}

std::uint64_t Replayer::inject(const Lumisection& ls, std::uint32_t number,
                               std::span<const std::int16_t> recorded, const Spike& spike) {
    // Keyed on the played number, so a looped replay has the burst once.
    if (number < spike.first || number > spike.last) {
        return 0;
    }
    std::uniform_real_distribution<double> uniform(0.0, 1.0);
    const std::size_t lanes = file_->lanes;
    const auto pt_code = static_cast<std::int16_t>(spike.pt_gev * scale);
    buffer_.assign(recorded.begin(), recorded.end());
    std::uint64_t injected = 0;
    for (std::size_t e = 0; e < ls.events; ++e) {
        if (uniform(rng_) < spike.fraction) {
            add_noise_jet(std::span(buffer_).subspan(e * lanes, lanes), pt_code);
            ++injected;
        }
    }
    if (injected == 0) {
        buffer_.clear();
    }
    return injected;
}

std::uint64_t Replayer::run(const std::atomic<bool>& stop) {
    std::uint64_t replayed = 0;
    auto next = std::chrono::steady_clock::now();
    // Each pass of a looped replay continues the lumisection numbers, as a
    // longer run would: the supervisor and the conditions database need
    // them to increase within a run.
    const std::uint32_t pass_span =
        file_->lumisections.empty() ? 0 : file_->lumisections.back().number;
    std::uint32_t offset = 0;
    while (true) {
        for (const Lumisection& ls : file_->lumisections) {
            if (stop.load()) {
                return replayed;
            }
            if (ls.number < options_.start_ls) {
                continue;
            }
            play(ls, ls.number + offset, replayed);
            ++replayed;
            if (options_.max_lumisections != 0 && replayed >= options_.max_lumisections) {
                return replayed;
            }
            next += options_.ls_period;
            std::this_thread::sleep_until(next);
        }
        if (!options_.loop || stop.load()) {
            return replayed;
        }
        // The next pass ends at pass_span + offset + pass_span; stop rather
        // than let the 32-bit lumisection number wrap.
        if (pass_span == 0 || std::uint64_t{offset} + (2 * std::uint64_t{pass_span}) >
                                  std::numeric_limits<std::uint32_t>::max()) {
            log_->log("warn", "replay loop stopped: lumisection numbers would overflow");
            return replayed;
        }
        offset += pass_span;
    }
}

}  // namespace l1emu::emu

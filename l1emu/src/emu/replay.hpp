// Event replay: real lumisections of a recorded run, fed through the trigger
// at a chosen wall-clock pace, with optional injected faults.
//
// Time model. Open data keeps about 640 events per lumisection of Run 283408
// (zero-bias stream after the paper's selection), not the 9 * 10^8 bunch
// crossings of a real one. The replay keeps the recorded lumisection
// structure and replays each lumisection in a fixed wall-clock period; the
// trigger's counters count the recorded events. Rates follow the paper's
// convention, accept fraction times 40 MHz (docs/RESULTS.md, open question 5).
//
// Replay file, little-endian: "RKREPLY1", u32 lanes, u32 run number,
// u64 lumisections; then per lumisection u32 number, u32 events, and
// events * lanes int16 inputs. analysis/make_replay.py writes it.
#pragma once

#include <atomic>
#include <chrono>
#include <cstddef>
#include <cstdint>
#include <expected>
#include <optional>
#include <random>
#include <span>
#include <string>
#include <vector>

#include "emu/log.hpp"
#include "emu/trigger_model.hpp"

namespace l1emu::emu {

struct Lumisection {
    std::uint32_t number = 0;
    std::uint32_t events = 0;
    std::size_t offset = 0;  // into ReplayFile::lanes, in int16 values
};

struct ReplayFile {
    std::uint32_t lanes = 0;
    std::uint32_t run = 0;
    std::vector<Lumisection> lumisections;
    std::vector<std::int16_t> inputs;
};

[[nodiscard]] std::expected<ReplayFile, std::string> read_replay(const std::string& path);

// A noise burst (e2e scenario 3): in lumisections first..last, this
// fraction of events gets an extra jet of pt_gev from a noisy tower.
// The default is hard enough to raise the anomaly score: an added jet
// below about 200 GeV fills a masked slot and barely moves it
// (docs/RESULTS.md, open question 7).
inline constexpr double default_spike_pt_gev = 500.0;

struct Spike {
    std::uint32_t first = 0;
    std::uint32_t last = 0;
    double fraction = 0.0;
    double pt_gev = default_spike_pt_gev;
};

struct Faults {
    // e2e scenario 5: after this many lumisections, stop sending the
    // lumisection strobe, so the counters stop latching.
    std::optional<std::uint64_t> stale_after_ls;
    // e2e scenario 6: after this many lumisections, end the process abruptly.
    std::optional<std::uint64_t> crash_after_ls;
    std::optional<Spike> spike;
};

struct ReplayOptions {
    std::chrono::milliseconds ls_period{100};
    std::uint64_t max_lumisections = 0;  // 0: the whole file
    // Skip lumisections numbered below this: a restarted board resumes
    // later in the run (e2e scenario 6).
    std::uint32_t start_ls = 0;
    bool loop = false;
    std::uint64_t seed = 1;
    Faults faults;
};

// Adds a jet of pt_code (the scorer's pT format, GeV * 32) from a noisy tower
// to one event's 25 inputs, keeping the jets sorted by pT and at most eight.
void add_noise_jet(std::span<std::int16_t> event, std::int16_t pt_code);

class Replayer {
  public:
    // The file, model and log must outlive the replayer.
    Replayer(const ReplayFile& file, TriggerModel& model, Logger& log, ReplayOptions options);

    // Replays until the file (or max_lumisections) ends or stop becomes true.
    // Returns the number of lumisections replayed.
    std::uint64_t run(const std::atomic<bool>& stop);

  private:
    const ReplayFile* file_;
    TriggerModel* model_;
    Logger* log_;
    ReplayOptions options_;
    std::vector<std::int16_t> buffer_;
    std::mt19937_64 rng_;

    // Replays one lumisection under the CMS number `number` (the file's
    // number, offset on later passes of a loop); index counts lumisections
    // since the start.
    void play(const Lumisection& ls, std::uint32_t number, std::uint64_t index);
    // Copies the recorded events into buffer_ with the spike applied; returns
    // the number of events replaced (0 leaves buffer_ empty).
    std::uint64_t inject(const Lumisection& ls, std::uint32_t number,
                         std::span<const std::int16_t> recorded, const Spike& spike);
};

}  // namespace l1emu::emu

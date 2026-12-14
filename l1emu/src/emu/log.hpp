// Structured logs: one JSON object per line, with the run and lumisection
// numbers on every line (docs/DESIGN.md, section 7).
#pragma once

#include <atomic>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <format>
#include <mutex>
#include <string>
#include <string_view>

namespace l1emu::emu {

class Logger {
  public:
    explicit Logger(std::FILE* out, std::uint32_t run) : out_(out), run_(run) {}

    void set_lumisection(std::uint32_t ls) noexcept { ls_.store(ls); }

    // `fields` is extra JSON members, already formatted, e.g. R"("events":12)".
    void log(std::string_view level, std::string_view msg, std::string_view fields = {}) {
        const auto ms = std::chrono::duration_cast<std::chrono::milliseconds>(
                            std::chrono::system_clock::now().time_since_epoch())
                            .count();
        std::string line = std::format(
            R"({{"ts_ms":{},"level":"{}","component":"l1emu","run":{},"ls":{},"msg":"{}")", ms,
            level, run_, ls_.load(), msg);
        if (!fields.empty()) {
            line += ',';
            line += fields;
        }
        line += "}\n";
        const std::scoped_lock lock(mu_);
        // A log line that cannot be written has nowhere else to go.
        if (std::fputs(line.c_str(), out_) < 0 || std::fflush(out_) != 0) {
            failed_writes_.fetch_add(1);
        }
    }

  private:
    std::FILE* out_;
    std::uint32_t run_;
    std::atomic<std::uint32_t> ls_{0};
    std::mutex mu_;
    std::atomic<std::uint64_t> failed_writes_{0};
};

}  // namespace l1emu::emu

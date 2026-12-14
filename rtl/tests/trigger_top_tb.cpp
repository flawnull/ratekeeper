// Randomized, model-based test of trigger_top.
//
// A reference model in C++ follows the trigger's state in input order:
// events, lumisection strobes, threshold and enable writes. Because the
// valid bit and the strobe travel through the same delay line as the score,
// the RTL must reach the same state once the pipeline has drained. The test
// alternates two phases:
//
// - configure: with the pipeline drained, random register writes (legal and
//   illegal), then a read-back of every register, each checked against the
//   model, including bus_err;
// - stream: a burst of events from the vector file with random gaps and
//   random lumisection strobes; every decision (l1a, l1a_score) is checked
//   as it leaves the pipeline.
//
// Usage: Vtrigger_top <vectors.bin> [cycles]
#include <cinttypes>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <deque>
#include <exception>
#include <memory>
#include <random>
#include <string>

#include "Vtrigger_top.h"
#include "qae_score_params.hpp"
#include "vectors.hpp"
#include "verilated.h"

namespace {

// Register map; must match rtl/src/trigger_top.sv.
enum Addr : std::uint8_t {
    magic = 0x00,
    version = 0x01,
    ctrl = 0x02,
    threshold_next = 0x03,
    threshold_active = 0x04,
    ls_seq = 0x05,
    ls_events = 0x06,
    ls_accepts = 0x07,
    ls_threshold = 0x08,
    live_events = 0x09,
    live_accepts = 0x0A,
    latency = 0x0B,
    ls_number = 0x0C,
    live_ls_number = 0x0D,
};

constexpr std::uint32_t score_mask = (1U << qae::score_bits) - 1U;

struct Model {
    bool enable = false;
    std::uint32_t thr_next = score_mask;
    std::uint32_t thr_active = score_mask;
    std::uint32_t live_ev = 0, live_acc = 0, ls_ev = 0, ls_acc = 0, ls_thr = score_mask, seq = 0;
    std::uint32_t number_closed = 0, number_live = 0;

    bool event(std::uint32_t score) {
        const bool accept = enable && score >= thr_active;
        ++live_ev;
        live_acc += accept ? 1U : 0U;
        return accept;
    }
    void strobe(std::uint32_t number) {
        number_closed = number_live;
        number_live = number;
        ls_ev = live_ev;
        ls_acc = live_acc;
        ls_thr = thr_active;
        ++seq;
        thr_active = thr_next;
        live_ev = live_acc = 0;
    }
    [[nodiscard]] bool readable(std::uint8_t a) const { return a <= live_ls_number; }
    [[nodiscard]] std::uint32_t read(std::uint8_t a) const {
        switch (a) {
            case magic:
                return 0x524B5452U;
            case version:
                return 0x00010000U;
            case ctrl:
                return enable ? 1U : 0U;
            case threshold_next:
                return thr_next;
            case threshold_active:
                return thr_active;
            case ls_seq:
                return seq;
            case ls_events:
                return ls_ev;
            case ls_accepts:
                return ls_acc;
            case ls_threshold:
                return ls_thr;
            case live_events:
                return live_ev;
            case live_accepts:
                return live_acc;
            case latency:
                return static_cast<std::uint32_t>(qae::latency);
            case ls_number:
                return number_closed;
            case live_ls_number:
                return number_live;
            default:
                return 0;
        }
    }
};

struct Expected {
    bool accept;
    std::uint32_t score;
};

class Bench {
  public:
    explicit Bench(const rtl_tests::Vectors& v)
        : v_(v), top_(std::make_unique<Vtrigger_top>(&ctx_)) {
        top_->rst = 1;
        tick();
        tick();
        top_->rst = 0;
        tick();
    }
    ~Bench() { top_->final(); }
    Bench(const Bench&) = delete;
    Bench& operator=(const Bench&) = delete;
    Bench(Bench&&) = delete;
    Bench& operator=(Bench&&) = delete;

    std::uint64_t failures = 0, checks = 0, events = 0, strobes = 0;

    void configure(std::mt19937_64& rng) {
        drain();
        std::uniform_int_distribution<int> n_writes(0, 4);
        for (int w = n_writes(rng); w > 0; --w) {
            const auto roll = rng() % 10;
            if (roll < 5) {
                // Thresholds near real scores, so that both decisions happen.
                const auto s = v_.scores[rng() % v_.events];
                write(threshold_next, (rng() & 0xFF000000U) | ((s + rng() % 64) & score_mask));
            } else if (roll < 8) {
                write(ctrl, static_cast<std::uint32_t>(rng() % 4 != 0));
            } else {
                // Illegal: a read-only or unmapped register.
                write(static_cast<std::uint8_t>(threshold_active + rng() % 250),
                      static_cast<std::uint32_t>(rng()));
            }
        }
        for (std::uint8_t a = 0; a <= live_ls_number + 2; ++a) {
            read_and_check(a);
        }
    }

    void stream(std::mt19937_64& rng, int length) {
        std::uniform_int_distribution<int> gap(0, 3);
        for (int i = 0; i < length; ++i) {
            if (rng() % 97 == 0) {
                // CMS lumisection numbers, with gaps as in the open data.
                number_ += 1 + static_cast<std::uint32_t>(rng() % 3);
                top_->ls_strobe = 1;
                top_->ls_number = number_;
                model_.strobe(number_);
                ++strobes;
                tick();
                top_->ls_strobe = 0;
                top_->ls_number = 0;
            }
            const std::size_t e = next_event_++ % v_.events;
            rtl_tests::pack_lanes(top_->evt_features, v_.event(e), v_.features);
            top_->evt_valid = 1;
            pending_.push_back({model_.event(v_.scores[e]), v_.scores[e]});
            ++events;
            tick();
            top_->evt_valid = 0;
            for (int g = gap(rng); g > 0; --g) {
                tick();
            }
        }
    }

    void drain() {
        for (int i = 0; i < qae::latency + 2; ++i) {
            tick();
        }
        if (!pending_.empty()) {
            fail("decisions missing after the pipeline drained");
            pending_.clear();
        }
    }

  private:
    const rtl_tests::Vectors& v_;
    VerilatedContext ctx_;
    std::unique_ptr<Vtrigger_top> top_;
    Model model_;
    std::deque<Expected> pending_;
    std::size_t next_event_ = 0;
    std::uint32_t number_ = 100;

    void tick() {
        top_->clk = 0;
        top_->eval();
        top_->clk = 1;
        top_->eval();
        if (top_->l1a_valid != 0) {
            ++checks;
            if (pending_.empty()) {
                fail("decision without an event");
                return;
            }
            const Expected x = pending_.front();
            pending_.pop_front();
            if ((top_->l1a != 0) != x.accept || top_->l1a_score != x.score) {
                fail("decision l1a=" + std::to_string(top_->l1a) +
                     " score=" + std::to_string(top_->l1a_score) + ", expected " +
                     std::to_string(x.accept) + " " + std::to_string(x.score));
            }
        }
    }

    void write(std::uint8_t addr, std::uint32_t data) {
        top_->bus_en = 1;
        top_->bus_we = 1;
        top_->bus_addr = addr;
        top_->bus_wdata = data;
        tick();
        top_->bus_en = 0;
        top_->bus_we = 0;
        const bool legal = addr == ctrl || addr == threshold_next;
        ++checks;
        if ((top_->bus_err != 0) == legal) {
            fail("bus_err on write to " + std::to_string(addr));
        }
        if (addr == ctrl) {
            model_.enable = (data & 1U) != 0;
        } else if (addr == threshold_next) {
            model_.thr_next = data & score_mask;
        }
    }

    void read_and_check(std::uint8_t addr) {
        top_->bus_en = 1;
        top_->bus_we = 0;
        top_->bus_addr = addr;
        tick();
        top_->bus_en = 0;
        ++checks;
        const bool ok = model_.readable(addr);
        if ((top_->bus_err != 0) == ok) {
            fail("bus_err on read of " + std::to_string(addr));
        } else if (ok && top_->bus_rdata != model_.read(addr)) {
            fail("register " + std::to_string(addr) + " = " + std::to_string(top_->bus_rdata) +
                 ", expected " + std::to_string(model_.read(addr)));
        }
    }

    void fail(const std::string& what) {
        if (failures < 10) {
            std::fprintf(stderr, "FAIL: %s\n", what.c_str());
        }
        ++failures;
    }
};

}  // namespace

int main(int argc, char** argv) {
    if (argc < 2 || argc > 3) {
        std::fprintf(stderr, "usage: %s <vectors.bin> [rounds]\n", argv[0]);
        return 2;
    }
    rtl_tests::Vectors v;
    try {
        v = rtl_tests::read_vectors(argv[1]);
    } catch (const std::exception& e) {
        std::fprintf(stderr, "%s\n", e.what());
        return 2;
    }
    const int rounds = argc == 3 ? std::atoi(argv[2]) : 400;
    std::mt19937_64 rng(20261210);
    Bench bench(v);
    for (int r = 0; r < rounds; ++r) {
        bench.configure(rng);
        bench.stream(rng, 200 + static_cast<int>(rng() % 400));
    }
    bench.configure(rng);
    std::printf("trigger_top: %" PRIu64 " events, %" PRIu64 " lumisections, %" PRIu64
                " checks, %" PRIu64 " failures\n",
                bench.events, bench.strobes, bench.checks, bench.failures);
    return bench.failures == 0 ? 0 : 1;
}

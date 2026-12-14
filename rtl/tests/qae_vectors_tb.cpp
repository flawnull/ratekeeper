// F6 gate: the generated scorer equals the integer reference on every event.
//
// Streams one event per clock through qae_score_wrapper and compares each
// score, QAE_LATENCY cycles later, with the score the integer reference
// (ratekeeper.models.quantized.integer_forward) wrote into the vector file.
//
// Usage: Vqae_score_wrapper <vectors.bin> [result.json]
#include <cinttypes>
#include <cstdint>
#include <cstdio>
#include <exception>
#include <memory>

#include "Vqae_score_wrapper.h"
#include "qae_score_params.hpp"
#include "vectors.hpp"
#include "verilated.h"

int main(int argc, char** argv) {
    if (argc != 2 && argc != 3) {
        std::fprintf(stderr, "usage: %s <vectors.bin> [result.json]\n", argv[0]);
        return 2;
    }
    rtl_tests::Vectors v;
    try {
        v = rtl_tests::read_vectors(argv[1]);
    } catch (const std::exception& e) {
        std::fprintf(stderr, "%s\n", e.what());
        return 2;
    }
    if (v.features != static_cast<std::size_t>(qae::lanes) || v.events == 0) {
        std::fprintf(stderr, "vector file has %zu features and %zu events\n", v.features, v.events);
        return 2;
    }

    auto ctx = std::make_unique<VerilatedContext>();
    auto top = std::make_unique<Vqae_score_wrapper>(ctx.get());
    const auto latency = static_cast<std::uint64_t>(qae::latency);
    std::uint64_t mismatches = 0;
    for (std::uint64_t c = 0; c < v.events + latency; ++c) {
        if (c < v.events) {
            rtl_tests::pack_lanes(top->model_inp, v.event(c), v.features);
        } else {
            rtl_tests::clear_lanes(top->model_inp, v.features);
        }
        top->clk = 0;
        top->eval();
        top->clk = 1;
        top->eval();
        // After rising edge c, the output holds the event that entered latency - 1 edges earlier.
        if (c + 1 >= latency) {
            const std::uint64_t e = c + 1 - latency;
            if (e < v.events && top->model_out != v.scores[e]) {
                if (mismatches < 10) {
                    std::fprintf(stderr, "event %" PRIu64 ": RTL %u, reference %u\n", e,
                                 static_cast<unsigned>(top->model_out), v.scores[e]);
                }
                ++mismatches;
            }
        }
    }
    top->final();
    std::printf("qae_score: %zu events, %" PRIu64 " mismatches (latency %d cycles)\n", v.events,
                mismatches, qae::latency);
    if (argc == 3) {
        std::FILE* out = std::fopen(argv[2], "w");
        if (out == nullptr) {
            std::fprintf(stderr, "cannot write %s\n", argv[2]);
            return 2;
        }
        std::fprintf(out,
                     "{\"events\": %zu, \"mismatches\": %" PRIu64
                     ", \"latency_cycles\": %d, \"simulator\": \"Verilator %s\"}\n",
                     v.events, mismatches, qae::latency, VERILATOR_VERSION);
        std::fclose(out);
    }
    return mismatches == 0 ? 0 : 1;
}

#include "emu/trigger_model.hpp"

#include <cstddef>
#include <cstdint>
#include <expected>
#include <memory>
#include <mutex>
#include <span>

#include "Vtrigger_top.h"
#include "emu/registers.hpp"
#include "ipbus/ipbus.hpp"
#include "qae_score_params.hpp"
#include "util/checked.hpp"
#include "verilated.h"

namespace l1emu::emu {

namespace {

// Two 16-bit lanes per 32-bit word of the scorer's wide input.
void set_lanes(Vtrigger_top& top, std::span<const std::int16_t> lanes) {
    const auto n = static_cast<std::size_t>(qae::lanes);
    for (std::size_t w = 0; w < (n + 1) / 2; ++w) {
        const auto lo = static_cast<std::uint16_t>(util::checked_at(lanes, 2 * w));
        const auto hi =
            (2 * w) + 1 < n ? static_cast<std::uint16_t>(util::checked_at(lanes, (2 * w) + 1)) : 0U;
        // Verilator's wide-signal type has no checked accessor; w < (lanes + 1) / 2 words.
        // NOLINTNEXTLINE(cppcoreguidelines-pro-bounds-pointer-arithmetic)
        top.evt_features[w] =
            static_cast<std::uint32_t>(lo) | (static_cast<std::uint32_t>(hi) << 16U);
    }
}

}  // namespace

// NOLINTBEGIN(misc-non-private-member-variables-in-classes): the pimpl's state
struct TriggerModel::Impl {
    std::mutex mu;
    VerilatedContext ctx;
    std::unique_ptr<Vtrigger_top> top;
    Totals totals;

    Impl() {
        // The model is single-threaded; without this, Verilator 5 starts a
        // pool of idle worker threads sized to the machine's cores.
        ctx.threads(1);
        top = std::make_unique<Vtrigger_top>(&ctx);
    }

    // One rising edge; the caller holds mu.
    void tick() {
        top->clk = 0;
        top->eval();
        top->clk = 1;
        top->eval();
        if (top->l1a_valid != 0) {
            ++totals.events;
            totals.accepts += top->l1a != 0 ? 1U : 0U;
        }
    }
};
// NOLINTEND(misc-non-private-member-variables-in-classes)

TriggerModel::TriggerModel() : impl_(std::make_unique<Impl>()) {
    const std::scoped_lock lock(impl_->mu);
    impl_->top->rst = 1;
    for (int i = 0; i < 4; ++i) {
        impl_->tick();
    }
    impl_->top->rst = 0;
    impl_->tick();
}

TriggerModel::~TriggerModel() { impl_->top->final(); }

int TriggerModel::lanes() noexcept { return qae::lanes; }
int TriggerModel::latency_cycles() noexcept { return qae::latency; }

std::expected<std::uint32_t, ipbus::BusFault> TriggerModel::read(std::uint8_t address) {
    const std::scoped_lock lock(impl_->mu);
    auto& top = *impl_->top;
    top.bus_en = 1;
    top.bus_we = 0;
    top.bus_addr = address;
    impl_->tick();
    top.bus_en = 0;
    if (top.bus_err != 0) {
        return std::unexpected(ipbus::BusFault::error);
    }
    return top.bus_rdata;
}

std::expected<void, ipbus::BusFault> TriggerModel::write(std::uint8_t address,
                                                         std::uint32_t value) {
    const std::scoped_lock lock(impl_->mu);
    auto& top = *impl_->top;
    top.bus_en = 1;
    top.bus_we = 1;
    top.bus_addr = address;
    top.bus_wdata = value;
    impl_->tick();
    top.bus_en = 0;
    top.bus_we = 0;
    if (top.bus_err != 0) {
        return std::unexpected(ipbus::BusFault::error);
    }
    return {};
}

void TriggerModel::lumisection_strobe(std::uint32_t number) {
    const std::scoped_lock lock(impl_->mu);
    impl_->top->ls_strobe = 1;
    impl_->top->ls_number = number;
    impl_->tick();
    impl_->top->ls_strobe = 0;
    impl_->top->ls_number = 0;
}

void TriggerModel::feed(std::span<const std::int16_t> lanes) {
    const std::scoped_lock lock(impl_->mu);
    const auto n = static_cast<std::size_t>(qae::lanes);
    for (std::size_t at = 0; at + n <= lanes.size(); at += n) {
        set_lanes(*impl_->top, lanes.subspan(at, n));
        impl_->top->evt_valid = 1;
        impl_->tick();
    }
    impl_->top->evt_valid = 0;
}

void TriggerModel::drain() {
    // Every input, event or lumisection strobe, leaves the delay line within
    // latency + 1 cycles.
    const std::scoped_lock lock(impl_->mu);
    for (int i = 0; i <= qae::latency; ++i) {
        impl_->tick();
    }
}

TriggerModel::Totals TriggerModel::totals() {
    const std::scoped_lock lock(impl_->mu);
    return impl_->totals;
}

std::expected<std::uint32_t, ipbus::BusFault> TriggerBus::read(std::uint32_t address) {
    if (address > reg::last_address) {
        return std::unexpected(ipbus::BusFault::error);
    }
    return model_.read(static_cast<std::uint8_t>(address));
}

std::expected<void, ipbus::BusFault> TriggerBus::write(std::uint32_t address, std::uint32_t value) {
    if (address > reg::last_address) {
        return std::unexpected(ipbus::BusFault::error);
    }
    return model_.write(static_cast<std::uint8_t>(address), value);
}

}  // namespace l1emu::emu

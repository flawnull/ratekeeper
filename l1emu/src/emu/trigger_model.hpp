// The Verilated trigger (rtl/src/trigger_top.sv with the generated scorer),
// shared by the event replay and the IPbus target.
//
// Every method takes the model's lock, so register accesses from the IPbus
// thread interleave with event processing clock cycle by clock cycle, as
// they would on the FPGA. The Verilator headers stay out of this header.
#pragma once

#include <cstddef>
#include <cstdint>
#include <expected>
#include <memory>
#include <span>

#include "ipbus/ipbus.hpp"

namespace l1emu::emu {

class TriggerModel {
  public:
    // Builds the model and holds it in reset for a few cycles.
    TriggerModel();
    ~TriggerModel();
    TriggerModel(const TriggerModel&) = delete;
    TriggerModel& operator=(const TriggerModel&) = delete;
    TriggerModel(TriggerModel&&) = delete;
    TriggerModel& operator=(TriggerModel&&) = delete;

    [[nodiscard]] static int lanes() noexcept;
    [[nodiscard]] static int latency_cycles() noexcept;

    // One register access; takes one clock cycle.
    [[nodiscard]] std::expected<std::uint32_t, ipbus::BusFault> read(std::uint8_t address);
    [[nodiscard]] std::expected<void, ipbus::BusFault> write(std::uint8_t address,
                                                             std::uint32_t value);

    // Starts lumisection `number` (the CMS number): one clock cycle with
    // ls_strobe and no event.
    void lumisection_strobe(std::uint32_t number);

    // Feeds events, one per clock cycle. `lanes` holds lanes() int16 values
    // per event, in the scorer's input format.
    void feed(std::span<const std::int16_t> lanes);

    // Clocks the pipeline until every event and strobe fed so far has left it.
    void drain();

    struct Totals {
        std::uint64_t events = 0;
        std::uint64_t accepts = 0;
    };
    // Decisions seen at the trigger's output since construction.
    [[nodiscard]] Totals totals();

  private:
    struct Impl;
    std::unique_ptr<Impl> impl_;
};

// The IPbus view of the trigger: addresses 0x00 to 0xFF map to the trigger's
// register bus; anything else is a bus error.
class TriggerBus final : public ipbus::Bus {
  public:
    explicit TriggerBus(TriggerModel& model) : model_(model) {}

    [[nodiscard]] std::expected<std::uint32_t, ipbus::BusFault> read(
        std::uint32_t address) override;
    [[nodiscard]] std::expected<void, ipbus::BusFault> write(std::uint32_t address,
                                                             std::uint32_t value) override;

  private:
    TriggerModel& model_;
};

}  // namespace l1emu::emu

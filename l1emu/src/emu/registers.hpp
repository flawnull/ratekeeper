// The trigger's register map, as seen over IPbus. One 32-bit word per
// address. tests/golden/registers.json is the reference; test_emulator.cpp
// checks these values and the Verilated trigger against it.
#pragma once

#include <cstdint>

namespace l1emu::reg {

inline constexpr std::uint32_t magic = 0x00;             // RO, "RKTR"
inline constexpr std::uint32_t version = 0x01;           // RO
inline constexpr std::uint32_t ctrl = 0x02;              // RW, bit 0: enable
inline constexpr std::uint32_t threshold_next = 0x03;    // RW, active from the next lumisection
inline constexpr std::uint32_t threshold_active = 0x04;  // RO
inline constexpr std::uint32_t ls_seq = 0x05;            // RO, lumisection boundaries since reset
inline constexpr std::uint32_t ls_events = 0x06;       // RO, events in the last closed lumisection
inline constexpr std::uint32_t ls_accepts = 0x07;      // RO, accepts in it
inline constexpr std::uint32_t ls_threshold = 0x08;    // RO, threshold in force during it
inline constexpr std::uint32_t live_events = 0x09;     // RO
inline constexpr std::uint32_t live_accepts = 0x0A;    // RO
inline constexpr std::uint32_t latency = 0x0B;         // RO, scorer latency in clock cycles
inline constexpr std::uint32_t ls_number = 0x0C;       // RO, number of the last closed lumisection
inline constexpr std::uint32_t live_ls_number = 0x0D;  // RO, number of the lumisection in progress

// The trigger's bus decodes 8 address bits; IPbus addresses above are unmapped.
inline constexpr std::uint32_t last_address = 0xFF;

inline constexpr std::uint32_t magic_value = 0x524B5452;  // "RKTR"
inline constexpr std::uint32_t version_value = 0x00010000;

}  // namespace l1emu::reg

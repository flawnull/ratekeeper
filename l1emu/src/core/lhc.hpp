// LHC and CMS timing constants.
//
// The same values live in Python (ml/src/ratekeeper/lhc.py), Go
// (supervisor/internal/lhc) and SystemVerilog (rtl/src/lhc_pkg.sv). All four
// are tested against tests/golden/lhc_constants.json, which also lists the
// sources.
#pragma once

#include <cstdint>

namespace l1emu::lhc {

// Bunch slots per LHC orbit: 35640 RF buckets, one slot every 10 (CERN-2004-003).
inline constexpr std::uint32_t bx_per_orbit = 3564;

// A CMS lumisection is 2^18 orbits (arXiv:2104.01927).
inline constexpr std::uint32_t orbits_per_ls_log2 = 18;
inline constexpr std::uint64_t orbits_per_ls = std::uint64_t{1} << orbits_per_ls_log2;
inline constexpr std::uint64_t bx_per_ls = std::uint64_t{bx_per_orbit} * orbits_per_ls;

// 400.789 MHz LHC RF divided by 10.
inline constexpr double bunch_clock_hz = 40'078'900.0;
inline constexpr double bx_period_ns = 1e9 / bunch_clock_hz;
inline constexpr double orbit_hz = bunch_clock_hz / bx_per_orbit;
inline constexpr double ls_duration_s = static_cast<double>(bx_per_ls) / bunch_clock_hz;

// Lumisection number containing a zero-based orbit index within a run.
// Lumisections are numbered from 1, as in CMS.
[[nodiscard]] constexpr std::uint64_t lumisection_of_orbit(std::uint64_t orbit_index) noexcept {
    return (orbit_index >> orbits_per_ls_log2) + 1;
}

static_assert(bx_per_ls == 934'281'216);
static_assert(lumisection_of_orbit(orbits_per_ls - 1) == 1);
static_assert(lumisection_of_orbit(orbits_per_ls) == 2);

}  // namespace l1emu::lhc

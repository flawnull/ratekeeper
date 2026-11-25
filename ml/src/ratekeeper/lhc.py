"""LHC and CMS timing constants.

The same values live in Go (supervisor/internal/lhc), C++ (l1emu/src/core/lhc.hpp)
and SystemVerilog (rtl/src/lhc_pkg.sv). All four are tested against
tests/golden/lhc_constants.json, which also lists the sources.
"""

from typing import Final

BX_PER_ORBIT: Final = 3564
"""Bunch slots per LHC orbit: 35640 RF buckets, one slot every 10 (CERN-2004-003)."""

ORBITS_PER_LS_LOG2: Final = 18
"""A CMS lumisection is 2^18 orbits (arXiv:2104.01927)."""

ORBITS_PER_LS: Final = 1 << ORBITS_PER_LS_LOG2
BX_PER_LS: Final = BX_PER_ORBIT * ORBITS_PER_LS

BUNCH_CLOCK_HZ: Final = 40_078_900.0
"""400.789 MHz RF / 10. The '40 MHz' bunch-crossing clock; one period is about 24.95 ns."""

BX_PERIOD_NS: Final = 1e9 / BUNCH_CLOCK_HZ
ORBIT_HZ: Final = BUNCH_CLOCK_HZ / BX_PER_ORBIT
LS_DURATION_S: Final = BX_PER_LS / BUNCH_CLOCK_HZ


def lumisection_of_orbit(orbit_index: int) -> int:
    """Return the lumisection number containing a zero-based orbit index within a run.

    Lumisections are numbered from 1, as in CMS.
    """
    if orbit_index < 0:
        msg = f"orbit_index must be non-negative, got {orbit_index}"
        raise ValueError(msg)
    return (orbit_index >> ORBITS_PER_LS_LOG2) + 1

// Package lhc holds LHC and CMS timing constants.
//
// The same values live in Python (ml/src/ratekeeper/lhc.py), C++
// (l1emu/src/core/lhc.hpp) and SystemVerilog (rtl/src/lhc_pkg.sv). All four
// are tested against tests/golden/lhc_constants.json, which also lists the
// sources.
package lhc

const (
	// BXPerOrbit is the number of bunch slots per LHC orbit: 35640 RF
	// buckets, one slot every 10 (CERN-2004-003).
	BXPerOrbit = 3564

	// OrbitsPerLSLog2 is log2 of the orbits in a CMS lumisection, which is
	// 2^18 orbits (arXiv:2104.01927).
	OrbitsPerLSLog2 = 18

	// OrbitsPerLS is the number of orbits in one lumisection.
	OrbitsPerLS = 1 << OrbitsPerLSLog2

	// BXPerLS is the number of bunch crossings in one lumisection.
	BXPerLS = BXPerOrbit * OrbitsPerLS

	// BunchClockHz is the 400.789 MHz LHC RF divided by 10.
	BunchClockHz = 40_078_900.0

	// BXPeriodNs is one bunch-crossing period, about 24.95 ns.
	BXPeriodNs = 1e9 / BunchClockHz

	// OrbitHz is the LHC revolution frequency.
	OrbitHz = BunchClockHz / BXPerOrbit

	// LSDurationS is the length of one lumisection, about 23.3 s.
	LSDurationS = BXPerLS / BunchClockHz
)

// LumisectionOfOrbit returns the lumisection number that contains a
// zero-based orbit index within a run. Lumisections are numbered from 1, as
// in CMS.
func LumisectionOfOrbit(orbitIndex uint64) uint64 {
	return orbitIndex>>OrbitsPerLSLog2 + 1
}

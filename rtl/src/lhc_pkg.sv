// LHC and CMS timing constants for the hand-written RTL.
// Mirrors tests/golden/lhc_constants.json; ml/tests/test_lhc.py checks the literals below.
package lhc_pkg;

  // Bunch slots per LHC orbit: 35640 RF buckets, one slot every 10 (CERN-2004-003).
  localparam int unsigned BX_PER_ORBIT = 3564;

  // Width of a bunch-crossing counter that wraps once per orbit.
  localparam int unsigned BX_COUNTER_BITS = $clog2(BX_PER_ORBIT);

  // A CMS lumisection is 2^18 orbits (arXiv:2104.01927). A power of two, so the
  // lumisection boundary is a carry out of an 18-bit orbit counter.
  localparam int unsigned ORBITS_PER_LS_LOG2 = 18;
  localparam int unsigned ORBITS_PER_LS = 1 << ORBITS_PER_LS_LOG2;

endpackage : lhc_pkg

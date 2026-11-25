// Checks the derived parameters of lhc_pkg in simulation. It also proves that
// the simulator toolchain can build and run a SystemVerilog testbench.
module lhc_pkg_tb;
  import lhc_pkg::*;

  initial begin
    if (BX_COUNTER_BITS != 12) $fatal(1, "BX_COUNTER_BITS = %0d, want 12", BX_COUNTER_BITS);
    if (ORBITS_PER_LS != 262144) $fatal(1, "ORBITS_PER_LS = %0d, want 262144", ORBITS_PER_LS);
    // The BX counter must hold BX_PER_ORBIT - 1 but not need a wider bus.
    if ((1 << BX_COUNTER_BITS) < BX_PER_ORBIT) $fatal(1, "BX counter too narrow");
    if ((1 << (BX_COUNTER_BITS - 1)) >= BX_PER_ORBIT) $fatal(1, "BX counter too wide");
    $display("lhc_pkg_tb: PASS");
    $finish;
  end
endmodule : lhc_pkg_tb

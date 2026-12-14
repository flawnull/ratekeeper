# 0005. da4ml as the RTL backend, hls4ml as a cross-check

- Status: accepted (the hls4ml cross-check, D7, is not built)
- Date: 2026-12-10 (decided in DESIGN.md rev 3, 2026-11-25)

## Context

The quantized model has to become synthesizable RTL whose output equals the
integer reference on every event (F6 gate). The usual route in HEP, hls4ml,
goes through a vendor high-level-synthesis tool (Vitis HLS), which needs a
Linux x86 machine and a licence step, and whose output is harder to diff.
da4ml (github.com/calad0i/da4ml) traces an HGQ2 model into a netlist of shifts and adds
and writes pipelined Verilog directly, on any platform.

## Options

- hls4ml with Vitis HLS. Cost: a vendor tool in the loop; CI cannot run it.
- Hand-written RTL for the network. Cost: weeks of work, and every
  retraining would need a rewrite.
- da4ml. Cost: a younger tool (version 0.6.0 here), LGPL-3.0 licensed.

## Decision

da4ml 0.6.0 generates the scorer (`rtl/generated/qae_score/`), cut for a
2.78 ns clock with a delay budget of 5 adders per stage. The trigger logic
around it (`rtl/src/trigger_top.sv`) is hand-written SystemVerilog. hls4ml
stays a planned cross-check of resources (D7).

## Consequences

The whole chain from training to Verilog runs in CI without vendor tools,
and the scorer equals the integer reference on 5,108,498 events. da4ml's
support modules are LGPL-3.0 and are committed with their licence texts
(0011). Resource numbers so far come from Yosys, which is an estimate; a
vendor synthesis run (W5) is still needed for numbers on a named part.

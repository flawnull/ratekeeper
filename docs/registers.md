# Trigger register map

The trigger (`rtl/src/trigger_top.sv`) exposes 32-bit registers on a simple register bus; the emulator maps IPbus 2.0 word addresses 0x00 to 0xFF onto it, and any other address is a bus error. `tests/golden/registers.json` is the reference: the RTL, the uHAL address table (`address_table/trigger_top.xml`), `l1emu/src/emu/registers.hpp`, `supervisor/internal/ipbus/registers.go` and the table below are each tested against it, and the C++ test also checks every access type and reset value on the Verilated trigger.

| Address | Name | Access | Meaning |
|---|---|---|---|
| 0x00 | `MAGIC` | RO | `0x524B5452`, "RKTR" |
| 0x01 | `VERSION` | RO | `0x00010000` |
| 0x02 | `CTRL` | RW | bit 0: enable. 0 after reset |
| 0x03 | `THRESHOLD_NEXT` | RW | 24-bit threshold in score units; takes effect at the next lumisection boundary |
| 0x04 | `THRESHOLD_ACTIVE` | RO | the threshold in force now |
| 0x05 | `LS_SEQ` | RO | lumisection boundaries since reset |
| 0x06 | `LS_EVENTS` | RO | events in the last closed lumisection |
| 0x07 | `LS_ACCEPTS` | RO | accepts in it |
| 0x08 | `LS_THRESHOLD` | RO | the threshold in force during it |
| 0x09 | `LIVE_EVENTS` | RO | events so far in the lumisection in progress |
| 0x0A | `LIVE_ACCEPTS` | RO | accepts so far in it |
| 0x0B | `LATENCY` | RO | scorer latency in clock cycles (8) |
| 0x0C | `LS_NUMBER` | RO | CMS number of the last closed lumisection |
| 0x0D | `LIVE_LS_NUMBER` | RO | CMS number of the lumisection in progress |

Writing a read-only register or reading an unmapped one sets the bus error flag, which the IPbus target reports as a bus error on write or read.

## Timing

A lumisection boundary is a one-cycle strobe, in a cycle without an event, carrying the CMS lumisection number. The strobe and the number travel through delay lines as long as the scorer's pipeline, so they reach the counters in the order the events arrived. At the boundary:

- `LS_EVENTS`, `LS_ACCEPTS` and `LS_THRESHOLD` take the live values and the live counters clear;
- `LS_NUMBER` takes `LIVE_LS_NUMBER`, which takes the new number;
- `THRESHOLD_ACTIVE` takes `THRESHOLD_NEXT`;
- `LS_SEQ` increments.

So a threshold written during lumisection L is in force from the next boundary onward, and `LS_THRESHOLD` of each closed lumisection says which threshold it ran with. The supervisor records an IOV only once a closed lumisection reports the new threshold, so the conditions database and the hardware cannot disagree about where an IOV starts.

`CTRL` travels with the events in the same way: an enable or disable applies to the events that arrive after the write, not to those already in the scorer.

Counters saturate at 2^32 − 1. Reset leaves the trigger disabled at threshold 2^24 − 1: it accepts nothing until configured.

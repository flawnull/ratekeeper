#!/usr/bin/env python3
"""Synthesize trigger_top with Yosys for Xilinx UltraScale+ and record cell counts.

This is an open-source estimate: Yosys maps the design onto UltraScale+
primitives (LUTs, carry chains, DSP48E2, flip-flops) without placement or
routing, so it gives logic size but no timing. Vivado on a licensed machine
(W5 in docs/DESIGN.md) is what gives official utilization and timing.

Usage: synth_rtl.py <rtl-dir> <out.json>
"""

import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

FAMILY = "xcup"  # Yosys's name for Xilinx UltraScale+


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print(__doc__, file=sys.stderr)
        return 2
    rtl, out = Path(argv[1]), Path(argv[2])
    yosys = shutil.which("yosys")
    if yosys is None:
        print("yosys not found; install it (apt-get install yosys, brew install yosys)", file=sys.stderr)
        return 1
    gen = rtl / "generated" / "qae_score"
    # da4ml's lookup_table module reads a memory file at elaboration; this
    # design has no tables, so the module is not instantiated.
    sources = [p for p in sorted(gen.rglob("*.v")) if p.name != "lookup_table.v"]
    sources.append(rtl / "src" / "trigger_top.sv")
    with tempfile.TemporaryDirectory() as tmp:
        stat = Path(tmp) / "stat.txt"
        script = (
            f"read_verilog -sv -I{gen} {' '.join(map(str, sources))}; "
            f"synth_xilinx -family {FAMILY} -top trigger_top -flatten; "
            f"tee -q -o {stat} stat"
        )
        run = subprocess.run([yosys, "-q", "-p", script], capture_output=True, text=True, check=False)
        if run.returncode != 0:
            print(run.stdout + run.stderr, file=sys.stderr)
            return 1
        text = stat.read_text()
    cells = {m[1]: int(m[2]) for m in re.finditer(r"^\s+(\w+)\s+(\d+)$", text, re.MULTILINE)}
    version = subprocess.run([yosys, "-V"], capture_output=True, text=True, check=True).stdout.strip()
    luts = sum(n for name, n in cells.items() if re.fullmatch(r"LUT\d", name))
    flops = sum(n for name, n in cells.items() if name.startswith("FD"))
    provenance = json.loads((gen / "PROVENANCE.json").read_text())
    record = {
        "tool": version,
        "family": "Xilinx UltraScale+ (yosys synth_xilinx -family xcup)",
        "top": "trigger_top",
        "spec_hash": provenance["spec_hash"],
        "luts": luts,
        "flip_flops": flops,
        "srl16": cells.get("SRL16E", 0),
        "dsp48e2": cells.get("DSP48E2", 0),
        "carry": cells.get("CARRY4", 0) + cells.get("CARRY8", 0),
        "cells": cells,
        "note": "Yosys estimate without place and route: logic size only, no timing.",
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(record, indent=2) + "\n")
    print(f"trigger_top on UltraScale+ (Yosys): {luts} LUTs, {flops} FFs, {record['dsp48e2']} DSPs")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))

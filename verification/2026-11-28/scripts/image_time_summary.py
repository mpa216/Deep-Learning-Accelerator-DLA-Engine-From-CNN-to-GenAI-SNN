#!/usr/bin/env python3
"""Time to generate one image, from the PROBE lines of logs/image_time.txt (gan_probe.sv).

    python3 verification/2026-11-28/scripts/image_time_summary.py

The chip runs at 25 MHz (40 ns, the signed-off clock). The testbench clocks at 100 MHz, which changes only the
simulated ns, never the cycle count, so silicon time = cycles x 40 ns. Writes data/image_time.json."""
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
V = os.path.dirname(HERE)
CLK_NS = 40.0
text = open(os.path.join(V, "logs", "image_time.txt")).read()
runs = {}
for block in re.split(r"^######## ", text, flags=re.M)[1:]:
    tag = block.split()[0]
    m = re.search(r"PROBE (.*)", block)
    w = re.search(r">> \S+ rc=(\d+) wall=(\d+)s pixels_sha256=(\w*)", block)
    if not m:
        runs[tag] = {"status": "pending"}
        continue
    kv = dict(x.split("=") for x in m.group(1).split())
    cyc, busy = int(kv["cycles_after_reset"]), int(kv["busy_cycles"])
    runs[tag] = {
        "status": "PASS" if "PASS: all 784 pixels" in block else "FAIL",
        "cycles_after_reset": cyc, "busy_cycles": busy, "starts": int(kv["starts"]),
        "byte_writes": int(kv["byte_writes"]), "c_reads": int(kv["c_reads"]),
        "sclk_rising_edges": int(kv["sclk_rising_edges"]),
        "silicon_s_at_25MHz": round(cyc * CLK_NS * 1e-9, 4),
        "compute_ms_at_25MHz": round(busy * CLK_NS * 1e-6, 3),
        "compute_share_pct": round(100.0 * busy / cyc, 3),
        "busy_cycles_per_start": round(busy / int(kv["starts"]), 1),
        "rtl_sim_wall_s": int(w.group(2)) if w else None,
        "pixels_sha256_prefix": w.group(3) if w else None,
    }
out = {"clock_ns": CLK_NS, "note": "cmos6/lvds6: SCLK = clk/6 (testbench as committed); cmos8: SCLK = clk/8 (the "
       "host timing LVDS_INTEGRATION.md s6 recommends). Expected pixels sha256 prefix ff462dabdd123a7b "
       "(tb/data/g300_int8/g300_int8_expected.memh).", "runs": runs}
json.dump(out, open(os.path.join(V, "data", "image_time.json"), "w"), indent=1)
for tag, r in runs.items():
    if r.get("status") == "pending":
        print(f"{tag}: pending")
    else:
        print(f"{tag}: {r['status']}  {r['cycles_after_reset']:,} cycles = {r['silicon_s_at_25MHz']} s at 25 MHz; "
              f"compute {r['busy_cycles']:,} cycles = {r['compute_ms_at_25MHz']} ms ({r['compute_share_pct']} %); "
              f"RTL sim {r['rtl_sim_wall_s']} s")

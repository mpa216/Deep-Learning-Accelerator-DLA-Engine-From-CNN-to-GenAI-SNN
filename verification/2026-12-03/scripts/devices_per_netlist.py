#!/usr/bin/env python3
"""Per-netlist device models and our own (non-via) cell names, for the device-type record.

    python3 verification/2026-12-03/scripts/devices_per_netlist.py      (inside apic_headless)
"""
import importlib.util
import json
from pathlib import Path

import klayout.db as kdb

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("rules", HERE / "check_organizer_rules.py")
rules = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rules)

ROOT = rules.ROOT
cfg = json.loads((ROOT / "lvs_config.json").read_text())
env = {"UPRJ_ROOT": str(ROOT), "TOP_SOURCE": cfg["TOP_SOURCE"]}
env["TOP_LAYOUT"] = rules.expand(cfg["TOP_LAYOUT"], env)
files = [Path(rules.expand(f, env)) for f in cfg["LVS_SPICE_FILES"]]
defined = set()
parsed = {}
for f in files:
    sub, _, models = rules.parse_spice(f)
    parsed[f] = models
    defined |= {s.lower() for s in sub}
for f, models in parsed.items():
    leaves = {m: n for m, n in models.items() if m.lower() not in defined}
    print(f"{f.name}: " + ", ".join(f"{m} x{n}" for m, n in sorted(leaves.items(), key=lambda x: -x[1])))

ly = kdb.Layout()
ly.read(rules.expand(cfg["LAYOUT_FILE"], env))
top = ly.top_cells()[0]
used = set(top.called_cells())
shared = set()
for ci in top.each_child_cell():
    c = ly.cell(ci)
    if c.name.startswith(rules.SHARED_IP):
        shared |= set(c.called_cells()) | {ci}
own = sorted(ly.cell(ci).name for ci in used - shared)
vias = [n for n in own if n.startswith("VIA_")]
print(f"own cells: {len(own)} ({len(vias)} flow-generated VIA_* cells)")
print("own non-via cells: " + ", ".join(n for n in own if not n.startswith("VIA_")))

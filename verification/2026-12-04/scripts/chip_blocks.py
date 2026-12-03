#!/usr/bin/env python3
"""List the blocks placed in a chip-level GDS and how their cells are named.

    python3 verification/2026-12-04/scripts/chip_blocks.py <chip.gds> [<container cell>]     (inside apic_headless)

Prints the children of the container cell (default: the largest child of the top), with size and origin, and the
most common cell-name prefixes in the whole file (the integration renames cells per team, e.g. A56__...).
"""
import re
import sys
from collections import Counter

import klayout.db as kdb

ly = kdb.Layout()
ly.read(sys.argv[1])
dbu = ly.dbu
top = max(ly.top_cells(), key=lambda t: t.bbox().area())
if len(sys.argv) > 2:
    box = ly.cell(sys.argv[2])
else:
    box = max((ly.cell(i.cell_index) for i in top.each_inst()), key=lambda c: c.bbox().area())
print(f"container '{box.name}': {box.child_instances()} instances")
rows = []
for inst in box.each_inst():
    c = ly.cell(inst.cell_index)
    b = inst.bbox()
    rows.append((b.area(), c.name, inst.cell_inst.size(), inst.trans, b))
rows.sort(reverse=True)
for area, name, n, t, b in rows[:25]:
    print(f"  {name:45s} x{n:<3d} {str(t):28s} extent ({b.left*dbu:.3f}, {b.bottom*dbu:.3f}, {b.right*dbu:.3f}, "
          f"{b.top*dbu:.3f})  {b.width()*dbu:.2f} x {b.height()*dbu:.2f}")
pref = Counter()
for c in ly.each_cell():
    m = re.match(r"^([A-Za-z0-9]+?)__", c.name)
    pref[m.group(1) if m else "(no X__ prefix)"] += 1
print("cell-name prefixes (text before the first '__'):", ", ".join(f"{p} {n}" for p, n in pref.most_common(15)))
hits = [c.name for c in ly.each_cell() if re.search(r"dfxtp_2|sram256x8m8wm1$|lvds_rx|sec_esd|dla_engine", c.name)]
print(f"cells whose names look like ours ({len(hits)}):", ", ".join(sorted(hits)[:20]))

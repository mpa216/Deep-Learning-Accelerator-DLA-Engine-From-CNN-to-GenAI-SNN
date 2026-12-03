#!/usr/bin/env python3
"""Measure the drawn transistor gates (COMP x Poly2) of standard cells in a GDS, to compare with the spice.

    python3 verification/2026-12-03/scripts/gate_widths.py <gds> <cell> [<cell> ...]      (inside apic_headless)

For each cell: every gate rectangle, its type (n = outside Nwell, p = inside Nwell), L (along the current, the
narrow side crossing poly) and W (along the poly).  GF180MCU layers: COMP 22/0, Poly2 30/0, Nwell 21/0.
"""
import sys

import klayout.db as kdb

ly = kdb.Layout()
ly.read(sys.argv[1])
li = {k: ly.find_layer(*k) for k in [(22, 0), (30, 0), (21, 0)]}
dbu = ly.dbu
used = ly.top_cells()[0].called_cells()
for name in sys.argv[2:]:
    c = ly.cell(name)
    if c is None:
        print(f"{name}: not in this GDS")
        continue
    region = {k: kdb.Region(c.begin_shapes_rec(v)) if v is not None else kdb.Region() for k, v in li.items()}
    gates = region[(22, 0)] & region[(30, 0)]
    nwell = region[(21, 0)]
    rows = []
    for poly in gates.each():
        b = poly.bbox()
        kind = "p" if not (kdb.Region(poly) & nwell).is_empty() else "n"
        # poly runs along the gate's longer side; W is that side, L the shorter one
        w, l = max(b.width(), b.height()) * dbu, min(b.width(), b.height()) * dbu
        rows.append((kind, round(w, 3), round(l, 3)))
    rows.sort()
    print(f"{name}: {len(rows)} gates, used in chip: {c.cell_index() in used}")
    for kind in "np":
        ws = [f"W={w}/L={l}" for k, w, l in rows if k == kind]
        print(f"  {kind}fet: {', '.join(ws)}")

#!/usr/bin/env python3
"""Standard-cell fill per floorplan region on a placed ODB (read-only diagnosis of a detailed-placement failure).
   openroad-librelane -no_init -exit -python region_density.py <design.odb>
Fill = standard-cell area (diodes included, macros/taps excluded) inside a region / row area of the region
(rows only exist outside macros + halos, so this is the fill the legalizer actually has to work with)."""
import sys

import odb

db = odb.dbDatabase.create()
odb.read_db(db, sys.argv[1])
blk = db.getChip().getBlock()
u = blk.getDbUnitsPerMicron()

# row area per region
rows = [r.getBBox() for r in blk.getRows()]
REG = {  # name: (x0, y0, x1, y1) in um -- geometry of runs acv_mb_esd2/esd3 (CORE y from 20, A row 203.49 since esd4, B row 514.78)
    "bottom strip (below A row)": (40, 20, 1600, 203.49),
    "mid channel (A top 428.42 .. B bottom 514.78)": (40, 428.42, 1600, 514.78),
    "mid channel x 900-1250": (900, 428.42, 1250, 514.78),
    "channel B top 739.71 .. receiver 800.15": (40, 739.71, 1600, 800.15),
    "west channel (x 40-190)": (40, 20, 189.9, 1070),
    "north-east (x 771-1600, y 740-1070)": (771.05, 739.71, 1600, 1070),
    "whole core": (40, 20, 1600, 1070),
}


def ov(a, b):
    x0, y0 = max(a[0], b[0]), max(a[1], b[1])
    x1, y1 = min(a[2], b[2]), min(a[3], b[3])
    return max(0, x1 - x0) * max(0, y1 - y0)


res = {}
for name, (x0, y0, x1, y1) in REG.items():
    R = (x0 * u, y0 * u, x1 * u, y1 * u)
    rarea = sum(ov(R, (r.xMin(), r.yMin(), r.xMax(), r.yMax())) for r in rows)
    carea, ndiode = 0, 0
    for it in blk.getInsts():
        m = it.getMaster()
        if m.isBlock() or not it.isPlaced():
            continue
        if "tap" in m.getName() or "endcap" in m.getName():
            continue
        b = it.getBBox()
        a = ov(R, (b.xMin(), b.yMin(), b.xMax(), b.yMax()))
        carea += a
        if "diode" in m.getName() and a > 0:
            ndiode += 1
    res[name] = (rarea / u / u, carea / u / u, ndiode)
    print(f"{name:40s} rows {rarea / u / u:10.0f} um2  cells {carea / u / u:10.0f} um2  fill {100 * carea / max(rarea, 1):5.1f} %  diodes {ndiode}")

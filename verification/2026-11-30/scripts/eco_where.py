#!/usr/bin/env python3
"""Where did the ECO diodes land, relative to the cells whose pins they protect?  (read-only)
   openroad-librelane -no_init -exit -python eco_where.py <design.odb>"""
import sys

import odb

db = odb.dbDatabase.create()
odb.read_db(db, sys.argv[1])
blk = db.getChip().getBlock()
u = blk.getDbUnitsPerMicron()


def centre(inst):
    b = inst.getBBox()
    return (b.xMin() + b.xMax()) / 2 / u, (b.yMin() + b.yMax()) / 2 / u


for inst in blk.getInsts():
    if not inst.getName().startswith("eco_diode_"):
        continue
    dx, dy = centre(inst)
    nets = [it.getNet() for it in inst.getITerms()
            if it.getNet() is not None and it.getNet().getSigType() not in ("POWER", "GROUND")]
    for net in nets:
        sinks = [it for it in net.getITerms()
                 if it.getInst().getName() != inst.getName()
                 and not it.getInst().getMaster().getName().endswith("diode_2")]
        best = None
        for it in sinks:
            sx, sy = centre(it.getInst())
            dist = abs(sx - dx) + abs(sy - dy)
            if best is None or dist < best[0]:
                best = (dist, it.getInst().getName() + "/" + it.getMTerm().getName(), sx, sy)
        print(f"{inst.getName()} net {net.getName()} at ({dx:.2f}, {dy:.2f}) {inst.getPlacementStatus()}; "
              f"nearest cell pin {best[1]} at ({best[2]:.2f}, {best[3]:.2f}), {best[0]:.1f} um away")

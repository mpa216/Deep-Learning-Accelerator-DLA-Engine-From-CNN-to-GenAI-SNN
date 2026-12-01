#!/usr/bin/env python3
"""Loads on the receiver outputs u_lvds/RX0_O (forwarded clock), RX1_O (data), RX2_O (frame) and EN in a placed ODB:
every pin on each net, its master and position, and the half-perimeter wire length (read-only diagnosis).
   openroad-librelane -no_init -exit -python rx_out_nets.py <design.odb>"""
import sys

import odb

db = odb.dbDatabase.create()
odb.read_db(db, sys.argv[1])
blk = db.getChip().getBlock()
u = blk.getDbUnitsPerMicron()
inst = blk.findInst("u_lvds")
for it in inst.getITerms():
    nm = it.getMTerm().getName()
    if nm not in ("RX0_O", "RX1_O", "RX2_O", "EN"):
        continue
    net = it.getNet()
    ok, px, py = it.getAvgXY()
    xs, ys, rows = [px], [py], []
    for o in net.getITerms():
        if o.getInst().getName() == "u_lvds":
            continue
        okk, ox, oy = o.getAvgXY()
        xs.append(ox)
        ys.append(oy)
        rows.append(f"{o.getInst().getName()}/{o.getMTerm().getName()} ({o.getInst().getMaster().getName().split('__')[-1]}) "
                    f"at ({ox / u:.1f}, {oy / u:.1f}), {abs(ox - px) / u + abs(oy - py) / u:.0f} um from the pin")
    print(f"{nm}: net {net.getName()}, pin at ({px / u:.1f}, {py / u:.1f}), {len(rows)} loads, "
          f"HPWL {(max(xs) - min(xs) + max(ys) - min(ys)) / u:.0f} um")
    for r in rows[:8]:
        print("    " + r)

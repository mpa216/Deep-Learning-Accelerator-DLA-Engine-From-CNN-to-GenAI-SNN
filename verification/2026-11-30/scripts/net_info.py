#!/usr/bin/env python3
"""Driver, sinks, positions and routed wire length per layer of the named nets in a routed ODB (read-only).
   openroad-librelane -no_init -exit -python net_info.py <design.odb> <net> [<net> ...]"""
import sys

import odb

db = odb.dbDatabase.create()
odb.read_db(db, sys.argv[1])
blk = db.getChip().getBlock()
u = blk.getDbUnitsPerMicron()
D = odb.dbWireDecoder
for name in sys.argv[2:]:
    net = blk.findNet(name)
    if net is None:
        print(name, "not found")
        continue
    print(f"== {name}")
    for it in net.getITerms():
        ok, x, y = it.getAvgXY()
        io = it.getMTerm().getIoType()
        print(f"   {io:6s} {it.getInst().getName()}/{it.getMTerm().getName()} "
              f"({it.getInst().getMaster().getName().split('__')[-1]}) at ({x / u:.1f}, {y / u:.1f})")
    for bt in net.getBTerms():
        print(f"   PORT   {bt.getName()}")
    w = net.getWire()
    per = {}
    if w is not None:
        dec = odb.dbWireDecoder()
        dec.begin(w)
        layer, prev = None, None
        op = dec.next()
        while op != D.END_DECODE:
            if op in (D.PATH, D.JUNCTION, D.SHORT, D.VWIRE):
                layer, prev = dec.getLayer(), None
            elif op in (D.POINT, D.POINT_EXT):
                p = dec.getPoint() if op == D.POINT else dec.getPoint_ext()[:2]
                if prev is not None and layer is not None:
                    per[layer.getName()] = per.get(layer.getName(), 0) + abs(p[0] - prev[0]) + abs(p[1] - prev[1])
                prev = p
            elif op in (D.VIA, D.TECH_VIA):
                v = dec.getVia() if op == D.VIA else dec.getTechVia()
                if layer is not None:
                    bl, tl = v.getBottomLayer(), v.getTopLayer()
                    layer = tl if layer.getName() == bl.getName() else bl
            op = dec.next()
    print("   routed um per layer:", {k: round(v / u, 1) for k, v in sorted(per.items())},
          "total", round(sum(per.values()) / u, 1))

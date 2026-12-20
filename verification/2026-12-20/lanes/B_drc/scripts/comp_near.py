#!/usr/bin/env python3
"""Lane B (B3 evidence): COMP shapes and N-well fingers next to the PR #6 rectangles.

usage: python3 comp_near.py FIX.gds [TOPCELL]

Works in TOPCELL coordinates (default: the SRAM macro top). Lists
 - the merged NWELL polygons (original = FIX minus the two rectangles) that touch the
   window around the added rectangles, as their edges' extents;
 - every COMP piece within 1.0 um of the added rectangles: N or P implant, inside or
   outside the original N-well, its bbox and its distance to the added rectangles.
"""
import sys

import klayout.db as kdb

FIX = sys.argv[1]
TOP = sys.argv[2] if len(sys.argv) > 2 else "gf180mcu_ocd_ip_sram__sram256x8m8wm1"
ly = kdb.Layout()
ly.read(FIX)
dbu = ly.dbu
top = ly.cell(TOP)
pre = ly.cell("ypredec1_3v256x8m81")
rects_local = [kdb.DBox(20.2, 19.605, 43.245, 20.99), kdb.DBox(20.2, 22.585, 43.245, 23.92)]
it = top.begin_instances_rec()
it.targets = [pre.cell_index()]
t = None
while not it.at_end():
    t = it.trans() * it.inst_trans()
    break
added = kdb.Region([kdb.Box(r.to_itype(dbu)).transformed(t) for r in rects_local])
win = added.bbox().enlarged(int(3 / dbu), int(3 / dbu))


def flat(ln, dt):
    idx = ly.find_layer(ln, dt)
    r = kdb.Region(top.begin_shapes_rec_touching(idx, win))
    return (r & kdb.Region(win)).merged()


nw_fix = flat(21, 0)
nw_orig = (nw_fix - added).merged()  # the rectangles add only gap area (+0.005 overlap)
# exact original = fix NWELL without the two drawn rectangles: rebuild from drawn shapes
idx = ly.find_layer(21, 0)
nw_orig_exact = kdb.Region()
rit = top.begin_shapes_rec_touching(idx, win)
while not rit.at_end():
    sh = rit.shape()
    if rit.cell().name == "ypredec1_3v256x8m81" and sh.dbox in rects_local:
        rit.next()
        continue
    nw_orig_exact.insert(sh.polygon.transformed(rit.trans()))
    rit.next()
nw_orig_exact = (nw_orig_exact & kdb.Region(win)).merged()
print(f"window (um) {win.to_dtype(dbu)}; added rects (top um): "
      + "; ".join(str(p.bbox().to_dtype(dbu)) for p in added.each()))
print(f"orig NWELL polygons in window: {nw_orig_exact.count()}")
for p in nw_orig_exact.each():
    print(f"  orig NWELL poly bbox {p.bbox().to_dtype(dbu)} points={p.num_points()}")
    # horizontal edges with y inside the rect y-span +-1 um
    for e in p.each_edge():
        if e.dy() == 0:
            y = e.p1.y * dbu
            if 35.9 <= y <= 42.5:
                x0, x1 = sorted((e.p1.x * dbu, e.p2.x * dbu))
                print(f"     horiz edge y={y:.3f} x={x0:.3f}..{x1:.3f}")
comp = flat(22, 0)
np_ = flat(32, 0)
pp_ = flat(31, 0)
near = comp.interacting(added.sized(int(1.0 / dbu)))
print(f"COMP pieces within 1.0 um of the added rectangles: {near.count()}")
for p in near.each():
    r = kdb.Region(p)
    kind = "N" if not (r & np_).is_empty() else ("P" if not (r & pp_).is_empty() else "?")
    inside = "inside" if (r - nw_orig_exact).is_empty() else (
        "outside" if (r & nw_orig_exact).is_empty() else "partly-in")
    ep = added.separation_check(r, int(2.0 / dbu))
    d = min([e.distance() for e in ep.each()], default=None)
    print(f"  {kind}COMP {inside} orig NWELL  bbox {p.bbox().to_dtype(dbu)}  "
          f"dist to added = {d*dbu if d is not None else 'n/a'}")

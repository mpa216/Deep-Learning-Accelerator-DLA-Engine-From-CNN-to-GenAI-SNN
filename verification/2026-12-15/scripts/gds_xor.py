#!/usr/bin/env python3
"""Where does a re-routed GDS differ from the previous one?  Flat XOR per layer (hierarchical deep mode), and for
the layers up to Metal1 whether every difference lies inside one of the given cells' instances.

usage (KLayout Python):  gds_xor.py <old.gds> <new.gds> <top> cell [cell ...]
"""
import sys

import klayout.db as db

old_p, new_p, top_name = sys.argv[1:4]
cells = set(sys.argv[4:])
A, B = db.Layout(), db.Layout()
A.read(old_p)
B.read(new_p)
dss = db.DeepShapeStore()
ta, tb = A.cell(top_name), B.cell(top_name)
layers = sorted({(L.get_info(li).layer, L.get_info(li).datatype) for L in (A, B) for li in L.layer_indexes()})
# boxes of the instances of the swapped cells, in top coordinates (both layouts place them identically)
inst_boxes = db.Region()
for inst in tb.each_inst():
    if B.cell(inst.cell_index).name in cells:
        inst_boxes.insert(inst.bbox())
inst_boxes.merge()
FEOL_M1 = {(21, 0), (22, 0), (30, 0), (31, 0), (32, 0), (33, 0), (34, 0), (204, 0)}
print(f"{'layer':>8} {'old polys':>10} {'new polys':>10} {'xor polys':>10} {'xor area um2':>13}  outside swapped cells")
for ld in layers:
    ra = db.Region(ta.begin_shapes_rec(A.layer(*ld)), dss)
    rb = db.Region(tb.begin_shapes_rec(B.layer(*ld)), dss)
    x = (ra ^ rb)
    if x.is_empty():
        continue
    xf = x.dup().flatten()  # flat copy for counting / area
    out = ""
    if ld in FEOL_M1:
        outside = xf - inst_boxes
        out = f"{outside.count()} polys" if not outside.is_empty() else "none"
    print(f"{ld[0]:>5}/{ld[1]:<2} {ra.count():>10} {rb.count():>10} {xf.count():>10} {xf.area() * A.dbu ** 2:>13.2f}  {out}")
print(f"swapped-cell instances: {sum(1 for i in tb.each_inst() if B.cell(i.cell_index).name in cells)}")

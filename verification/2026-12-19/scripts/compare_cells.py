#!/usr/bin/env python3
"""Per-cell geometric comparison of the shared IP inside our chip GDS against upstream's GDS.
usage: compare_cells.py <chip.gds> <upstream_lib.gds> <cells.txt> [--recursive]
For every cell name in cells.txt: per-layer XOR of all shapes (cell + its children, in cell coordinates)
and comparison of text labels (layer, string, position). Prints one line per cell, then a summary."""
import sys
import klayout.db as db

chip_p, up_p, cells_p = sys.argv[1:4]
A, B = db.Layout(), db.Layout()
A.read(chip_p)
B.read(up_p)
print(f"dbu chip {A.dbu}  upstream {B.dbu}")
scale = B.dbu / A.dbu  # map upstream integer coords onto chip dbu
tB = db.ICplxTrans(scale) if abs(scale - 1) > 1e-12 else db.ICplxTrans()
names = [l.split()[0] for l in open(cells_p) if l.strip()]

def layers_of(L):
    return {(L.get_info(li).layer, L.get_info(li).datatype): li for li in L.layer_indexes()}
la, lb = layers_of(A), layers_of(B)
dss = db.DeepShapeStore()
n_same = n_diff = n_missing = 0
for name in names:
    ca, cb = A.cell(name), B.cell(name)
    if ca is None or cb is None:
        print(f"{name:45s} MISSING in {'chip' if ca is None else 'upstream'}")
        n_missing += 1
        continue
    diffs = []
    for ld in sorted(set(la) | set(lb)):
        ra = db.Region(ca.begin_shapes_rec(la[ld])) if ld in la else db.Region()
        rb = db.Region(cb.begin_shapes_rec(lb[ld])) if ld in lb else db.Region()
        if ra.count() == 0 and rb.count() == 0:
            continue    # text-only layer (labels are compared below); Region.is_empty() is not reliable there
        if tB.is_mag():
            rb = rb.transformed(tB)
        x = ra ^ rb
        if x.count() > 0:
            diffs.append(f"{ld[0]}/{ld[1]}:{x.count()}polys/{x.area() * A.dbu ** 2:.4f}um2")
    texts = []
    for ld in sorted(set(la) | set(lb)):
        def labels(c, L, li, tr):
            out = set()
            it = c.begin_shapes_rec(li)
            while not it.at_end():
                sh = it.shape()
                if sh.is_text():
                    t = sh.text.transformed(it.trans()).transformed(tr)
                    out.add((t.string, t.x, t.y))
                it.next()
            return out
        sa = labels(ca, A, la[ld], db.ICplxTrans()) if ld in la else set()
        sb = labels(cb, B, lb[ld], tB) if ld in lb else set()
        if sa != sb:
            texts.append(f"{ld[0]}/{ld[1]}: chip-only {sorted(sa - sb)[:3]} up-only {sorted(sb - sa)[:3]}")
    bba, bbb = ca.bbox(), cb.bbox().transformed(tB)
    if not diffs and not texts and bba == bbb:
        n_same += 1
        print(f"{name:45s} identical")
    else:
        n_diff += 1
        print(f"{name:45s} DIFFERENT bbox_equal={bba == bbb} xor[{', '.join(diffs)}] labels[{'; '.join(texts)}]")
print(f"SUMMARY: {n_same} identical, {n_diff} different, {n_missing} missing, of {len(names)}")

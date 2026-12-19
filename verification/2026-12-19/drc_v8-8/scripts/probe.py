"""Dump Nwell / tap / PCOMP geometry around a point of the bare SRAM cell and
measure tap distances. Usage: probe.py GDS CELL x y radius"""
import sys, math, klayout.db as kdb
gds, cellname = sys.argv[1], sys.argv[2]
cx, cy, rad = map(float, sys.argv[3:6])
ly = kdb.Layout(); ly.read(gds)
cell = ly.cell(cellname)
um = lambda v: int(round(v / ly.dbu))
def L(l, d=0):
    li = ly.find_layer(l, d)
    return kdb.Region(cell.begin_shapes_rec(li)) if li is not None else kdb.Region()
NW, COMP, NP, PP, CO = L(21), L(22), L(32), L(31), L(33)
nw = NW.merged()
ncomp = COMP & NP; pcomp = COMP & PP
win = kdb.Box(um(cx - rad), um(cy - rad), um(cx + rad), um(cy + rad))
W = kdb.Region(win)
print("window", win.to_dtype(ly.dbu))
for p in (nw & W).each():
    print("NWELL piece", p.bbox().to_dtype(ly.dbu))
nw_hit = nw.interacting(W)
print("Nwell polygons touching window:")
for p in nw_hit.each():
    print("   bbox", p.bbox().to_dtype(ly.dbu), "area %.1f um2" % (p.area() * ly.dbu ** 2), "pts", p.num_points())
taps = (ncomp & nw)
print("taps (NCOMP in NW) within window+15:")
W2 = kdb.Region(win.enlarged(um(15), um(15)))
for p in (taps & W2).each():
    hasco = not (CO & kdb.Region(p)).is_empty()
    print("   tap", p.bbox().to_dtype(ly.dbu), "contact" if hasco else "NO-CONTACT")
print("PCOMP in NW within window:")
pd = (pcomp & nw) & W
for p in pd.merged().each():
    bb = p.bbox()
    # nearest tap (Euclidean, any Nwell)
    best = None
    for t in taps.each():
        d = p.to_dtype(ly.dbu)
        # distance between farthest PCOMP corner and nearest tap: approximate by the box
        tb = t.bbox()
        dx = max(tb.left - bb.right, bb.left - tb.right, 0)
        dy = max(tb.bottom - bb.top, bb.bottom - tb.top, 0)
        dist = math.hypot(dx, dy) * ly.dbu
        if best is None or dist < best[0]:
            best = (dist, tb)
    print("   pcomp", bb.to_dtype(ly.dbu), "nearest tap (box-to-box) %.2f um at %s" % (best[0], best[1].to_dtype(ly.dbu)))

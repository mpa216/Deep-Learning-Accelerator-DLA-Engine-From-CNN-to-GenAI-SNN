"""Approximate GF180 LU.4c_LV check (Calibre text: "Max. Nwell tap outside DNWELL
space to any point in the boundary of Pcomp inside Nwell = 15 (LV); for Nwell to
Ncomp space outside DNWELL < 1.0um").  Usage: lucheck.py GDS CELL [x0 y0 x1 y1]
Prints the PCOMP-in-Nwell boundary parts farther than 15 um from any Nwell tap,
for Nwells closer than 1.0 um to an NCOMP outside Nwell/DNWELL."""
import sys, math, klayout.db as kdb

gds, cellname = sys.argv[1], sys.argv[2]
ly = kdb.Layout(); ly.read(gds)
cell = ly.cell(cellname)
um = lambda v: int(round(v / ly.dbu))

def L(l, d=0):
    li = ly.find_layer(l, d)
    if li is None:
        return kdb.Region()
    return kdb.Region(cell.begin_shapes_rec(li))

NW, DNW, COMP, NP, PP = L(21), L(12), L(22), L(32), L(31)
DG = L(55)
print("shapes: NW %d COMP %d NP %d PP %d DNW %d DG %d" % (NW.count(), COMP.count(), NP.count(), PP.count(), DNW.count(), DG.count()))
nw = (NW - DNW).merged()
ncomp = COMP & NP
pcomp = COMP & PP
ntap = ncomp & nw
pdiff = (pcomp & nw) - DG          # LV only (outside DUALGATE)
ncomp_psub = ncomp - NW - DNW
# Nwell polygons closer than 1.0 um to an NCOMP in Psub
near = ncomp_psub.sized(um(0.999))
nw_c = nw.interacting(near)
print("nwell polys %d, of which within 1.0um of psub NCOMP: %d" % (nw.count(), nw_c.count()))

n = 64
r = um(15.0)
circle = kdb.Polygon([kdb.Point(int(r * math.cos(2 * math.pi * i / n)), int(r * math.sin(2 * math.pi * i / n))) for i in range(n)])
taps_c = ntap & nw_c
cover = taps_c.minkowski_sum(circle).merged() if taps_c.count() else kdb.Region()
pd_c = pdiff & nw_c
viol = pd_c.edges().outside_part(cover)
print("PCOMP-in-Nwell shapes checked: %d ; violating edge pieces: %d" % (pd_c.count(), viol.count()))
win = None
if len(sys.argv) >= 7:
    x0, y0, x1, y1 = map(float, sys.argv[3:7])
    win = kdb.Box(um(x0), um(y0), um(x1), um(y1))
for e in viol.each():
    de = e.to_dtype(ly.dbu)
    tag = ""
    if win is not None and win.overlaps(e.bbox()) or (win is not None and win.contains(e.p1)):
        tag = "  <-- in window"
    print("  %s%s" % (de, tag))

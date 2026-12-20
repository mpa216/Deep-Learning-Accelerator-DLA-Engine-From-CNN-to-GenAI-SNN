"""x10_metric_bracket.py GDS CELL : LU.4-style in-well tap reach on the WHOLE macro with two growth stencils that bracket any
Calibre 'SIZE ntap BY 15 INSIDE OF NWELL [STEP s]' variant:
  L1  = diamond steps (Manhattan reach, the strictest plausible; reach <= Euclidean)   -> if 0 here, every variant passes
  Linf= square steps  (Calibre's default orthogonal SIZE; the most lenient)
Wells: ALL N-wells outside DNWELL (no NW-to-NCOMP qualification), LV only (minus DUALGATE). Step 0.25 um, 60 steps."""
import sys, klayout.db as kdb
gds, cellname = sys.argv[1], sys.argv[2]
ly = kdb.Layout(); ly.read(gds); cell = ly.cell(cellname); dbu = ly.dbu
def L(l, d=0):
    li = ly.find_layer(l, d)
    return kdb.Region(cell.begin_shapes_rec(li)) if li is not None else kdb.Region()
NW, DNW, COMP, NP, PP, DG = L(21), L(12), L(22), L(32), L(31), L(55)
nw = (NW - DNW).merged()
ntap = ((COMP & NP) & nw).merged()
pdiff = ((COMP & PP) & nw) - DG
s = int(round(0.25 / dbu))
stencils = {"L1": kdb.Polygon([kdb.Point(s, 0), kdb.Point(0, s), kdb.Point(-s, 0), kdb.Point(0, -s)]),
            "Linf": kdb.Polygon(kdb.Box(-s, -s, s, s))}
for name, st in stencils.items():
    cover = ntap.dup()
    for _ in range(60):
        cover = (cover.minkowski_sum(st) & nw).merged()
    viol = pdiff.edges().outside_part(cover)
    print(f"{name}: PCOMP-in-NW edge pieces with in-well tap reach > 15 um: {viol.count()}")
    for e in sorted(viol.each(), key=lambda e: (e.bbox().left, e.bbox().bottom))[:40]:
        print("    ", e.to_dtype(dbu))

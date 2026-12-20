"""[laneA variant of lucheck2.py: growth step and polygon order are parameters --step S --ngon N; default 0.25/16 = lucheck2.py]
LU.4c_LV-style check with the tap distance measured INSIDE the Nwell (geodesic),
the way a Calibre 'SIZE ntap BY 15 INSIDE OF nwell' growth measures it.
Usage: lucheck2.py GDS CELL [--bridge x0,y0,x1,y1 ...]
Prints the PCOMP-in-Nwell boundary pieces farther than 15 um (in-well path) from
any Nwell tap, for Nwells closer than 1.0 um to an NCOMP in Psub (LV only).
--bridge adds Nwell rectangles (cell coordinates, um) before checking, to test a fix."""
import sys, math, klayout.db as kdb

args = sys.argv[1:]
bridges = []
STEP_ARG, NGON_ARG = 0.25, 16
if "--step" in args:
    i = args.index("--step"); STEP_ARG = float(args[i + 1]); del args[i:i + 2]
if "--ngon" in args:
    i = args.index("--ngon"); NGON_ARG = int(args[i + 1]); del args[i:i + 2]
while "--bridge" in args:
    i = args.index("--bridge")
    bridges.append(tuple(map(float, args[i + 1].split(","))))
    del args[i:i + 2]
gds, cellname = args[0], args[1]
ly = kdb.Layout(); ly.read(gds)
cell = ly.cell(cellname)
um = lambda v: int(round(v / ly.dbu))

def L(l, d=0):
    li = ly.find_layer(l, d)
    return kdb.Region(cell.begin_shapes_rec(li)) if li is not None else kdb.Region()

NW, DNW, COMP, NP, PP, DG = L(21), L(12), L(22), L(32), L(31), L(55)
for b in bridges:
    NW.insert(kdb.Box(um(b[0]), um(b[1]), um(b[2]), um(b[3])))
nw = (NW - DNW).merged()
ncomp = COMP & NP
pcomp = COMP & PP
ntap = ncomp & nw
pdiff = (pcomp & nw) - DG
ncomp_psub = ncomp - NW - DNW
nw_c = nw.interacting(ncomp_psub.sized(um(0.999)))

STEP, R = STEP_ARG, 15.0
n = NGON_ARG
print("growth step %.3f um, %d-gon, %d steps" % (STEP, n, int(round(R / STEP))))
rs = um(STEP)
disk = kdb.Polygon([kdb.Point(int(round(rs * math.cos(2 * math.pi * (i + 0.5) / n))),
                              int(round(rs * math.sin(2 * math.pi * (i + 0.5) / n)))) for i in range(n)])
cover = (ntap & nw_c).merged()
for _ in range(int(round(R / STEP))):
    cover = (cover.minkowski_sum(disk) & nw_c).merged()
viol = (pdiff & nw_c).edges().outside_part(cover)
print("bridges:", bridges if bridges else "none")
print("violating PCOMP edge pieces (in-well distance > %.0f um): %d" % (R, viol.count()))
for e in sorted(viol.each(), key=lambda e: (e.bbox().left, e.bbox().bottom)):
    print("   ", e.to_dtype(ly.dbu))

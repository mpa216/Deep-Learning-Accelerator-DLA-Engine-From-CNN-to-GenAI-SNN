"""x3_psub_and_xor.py ORIG.gds FIX.gds CELL
(1) all-layer flattened XOR orig vs fix (merged regions), per layer: polygons and area of orig-not-fix / fix-not-orig.
(2) the added N-well A = NW_fix - NW_orig: its contact with the ORIGINAL P-substrate (mouth edges), COMP/POLY under it.
(3) distances from A to: NCOMP outside NW, PCOMP outside NW (P-taps), other N-well islands, LVPWELL, DNWELL, DUALGATE, NAT.
(4) P-substrate side (GF180 LU.3: Psub tap -> every boundary point of NCOMP outside NWELL): raster geodesic distance
    measured OUTSIDE the N-well, in a window around the fix, orig vs fix (h = 0.1 um, 16 directions)."""
import sys, math, numpy as np, klayout.db as kdb, shapely
from shapely.geometry import Polygon, MultiPolygon
from shapely.ops import unary_union
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra
fo, ff, cellname = sys.argv[1:4]
def load(f):
    ly = kdb.Layout(); ly.read(f); return ly
lo, lf = load(fo), load(ff); dbu = lo.dbu
def R(ly, l, d=0):
    li = ly.find_layer(l, d); c = ly.cell(cellname)
    return kdb.Region(c.begin_shapes_rec(li)) if li is not None else kdb.Region()
# (1) XOR
layers = sorted({(i.layer, i.datatype) for ly in (lo, lf) for i in ly.layer_infos()})
print("(1) flattened XOR per layer (orig-not-fix / fix-not-orig: polygons, um2)")
for (l, d) in layers:
    a, b = R(lo, l, d).merged(), R(lf, l, d).merged()
    x1, x2 = a - b, b - a
    if x1.count() or x2.count():
        print(f"   {l}/{d}: orig-not-fix {x1.count()} ({x1.area()*dbu*dbu:.5f}) | fix-not-orig {x2.count()} ({x2.area()*dbu*dbu:.5f})")
        for p in x2.each(): print("        fix-not-orig piece", p.bbox().to_dtype(dbu), "rect" if p.is_box() else "poly")
    else:
        pass
print(f"   layers compared: {len(layers)}; any layer not listed above is identical")
NWo, NWf = R(lo, 21).merged(), R(lf, 21).merged()
A = (NWf - NWo).merged()
# (2) mouth edges: boundary of A that is NOT shared with the original N-well
mouth = A.edges() - NWo.edges()
print(f"(2) added N-well A: {A.count()} pieces, {A.area()*dbu*dbu:.5f} um2; boundary not shared with the original N-well:")
for e in mouth.merged().each(): print("      ", e.to_dtype(dbu), f"length {e.length()*dbu:.3f}")
COMP, NP, PP, POLY = R(lf, 22), R(lf, 32), R(lf, 31), R(lf, 30)
print(f"    COMP under A: {(COMP & A).count()}  POLY2 under A: {(POLY & A).count()} pieces")
print(f"    original-P-sub pockets = A; COMP inside pockets: {(COMP & A).count()} (0 => dead-end pockets hold no tap and no device)")
# (3) distances from A
def mind(reg, lim=5.0):
    if reg.is_empty(): return None
    ep = A.separation_check(reg, int(lim/dbu), False, kdb.Region.Euclidian)
    return min((p.distance()*dbu for p in ep.each()), default=None)
ncomp_ps = (COMP & NP) - NWf; pcomp_ps = (COMP & PP) - NWf
isl_fix = NWf.interacting(A)
others = NWf - isl_fix
print("(3) min distance (um, searched up to 5 um; None = nothing within 5 um) from A to:")
for name, reg in (("NCOMP outside NW", ncomp_ps), ("PCOMP outside NW (P-tap)", pcomp_ps), ("other N-well islands", others),
                  ("LVPWELL 204/0", R(lf, 204)), ("DNWELL 12/0", R(lf, 12)), ("DUALGATE 55/0", R(lf, 55)), ("NAT 5/0", R(lf, 5))):
    print(f"    {name:28s} {mind(reg)}")
# island-level NW->NCOMP spacing (the LU.3/LU.4 'y' parameter) orig vs fix
for tag, nw in (("orig", NWo), ("fix", NWf)):
    isl = nw.interacting(kdb.Region(kdb.Box(int(133.5/dbu), int(39.1/dbu), int(133.6/dbu), int(39.2/dbu))))
    nc = (COMP & NP) - nw
    ep = isl.separation_check(nc, int(2.0/dbu), False, kdb.Region.Euclidian)
    print(f"    [{tag}] island->NCOMP-outside-NW pairs < 2.0 um: {ep.count()}, min {min(p.distance()*dbu for p in ep.each()):.3f} um")
# (4) P-sub geodesic, window around the fix
wx0, wy0, wx1, wy1 = 95.0, 20.0, 170.0, 60.0
h = 0.1
win = kdb.Region(kdb.Box(int(wx0/dbu), int(wy0/dbu), int(wx1/dbu), int(wy1/dbu)))
def topoly(reg):
    ps = []
    for p in reg.merged().each():
        hull = [(q.x*dbu, q.y*dbu) for q in p.each_point_hull()]
        holes = [[(q.x*dbu, q.y*dbu) for q in p.each_point_hole(k)] for k in range(p.holes())]
        ps.append(Polygon(hull, holes))
    return unary_union(ps) if ps else Polygon()
nx, ny = int(round((wx1-wx0)/h)), int(round((wy1-wy0)/h))
xs = wx0 + (np.arange(nx)+0.5)*h; ys = wy0 + (np.arange(ny)+0.5)*h
XX, YY = np.meshgrid(xs, ys, indexing="ij")
dirs = sorted({(dx, dy) for dx in range(-2, 3) for dy in range(-2, 3) if (dx or dy) and math.gcd(abs(dx), abs(dy)) == 1})
res = {}
for tag, nw in (("orig", NWo), ("fix", NWf)):
    psub = win - nw
    P = topoly(psub)
    inside = shapely.contains_xy(P, XX, YY)
    idx = -np.ones((nx, ny), dtype=np.int64); n = int(inside.sum()); idx[inside] = np.arange(n)
    I, J = np.nonzero(inside); rows, cols, wts = [], [], []
    for dx, dy in dirs:
        m = max(abs(dx), abs(dy)); ok = np.ones(I.shape, bool)
        for k in range(1, m+1):
            ii = I + int(round(dx*k/m)); jj = J + int(round(dy*k/m))
            valid = (ii >= 0) & (ii < nx) & (jj >= 0) & (jj < ny); ok &= valid
            ok[valid] &= inside[ii[valid], jj[valid]]
        rows.append(idx[I[ok], J[ok]]); cols.append(idx[I[ok]+dx, J[ok]+dy]); wts.append(np.full(int(ok.sum()), h*math.hypot(dx, dy)))
    G = csr_matrix((np.concatenate(wts), (np.concatenate(rows), np.concatenate(cols))), shape=(n, n))
    taps = topoly(((COMP & PP) - nw) & win); tg = shapely.contains_xy(taps, XX, YY) & inside
    D = dijkstra(G, directed=True, indices=idx[tg], min_only=True)
    ncs = topoly(((COMP & NP) - nw) & win); ng = shapely.contains_xy(ncs, XX, YY) & inside
    res[tag] = (idx, inside, D, ng)
    fin = D[idx[ng]]; fin = fin[np.isfinite(fin)]
    print(f"(4) [{tag}] window ({wx0},{wy0};{wx1},{wy1}) P-sub cells {n}, P-tap cells {int(tg.sum())}, NCOMP-outside-NW cells {int(ng.sum())}, "
          f"max P-sub distance P-tap -> NCOMP cell {fin.max():.3f} um, unreachable NCOMP cells {int(ng.sum())-fin.size}")
io, ino, Do, ngo = res["orig"]; iF, inF, DF, ngF = res["fix"]
assert (ngo == ngF).all()
both = ngo & ino & inF
do = Do[io[both]]; df = DF[iF[both]]
diff = df - do
print(f"(4) NCOMP-outside-NW cells compared: {int(both.sum())}; fix - orig distance: max {np.nanmax(diff):+.6f}  min {np.nanmin(diff):+.6f} um; "
      f"cells with |diff| > 1e-9: {int((np.abs(diff) > 1e-9).sum())}")
allc = ino & inF
dd = DF[iF[allc]] - Do[io[allc]]
fin = np.isfinite(dd)
print(f"(4) all P-sub cells present in both: {int(allc.sum())}; fix - orig: max {dd[fin].max():+.6f} min {dd[fin].min():+.6f}; "
      f"changed cells {int((np.abs(dd[fin]) > 1e-9).sum())}")

"""x1_geodesic.py GDS CELL TAG
Independent in-well (geodesic) N-tap distance for the N-well island that holds the ypredec1 tap strip,
computed on a raster (h = 0.05 um) with a 32-direction Dijkstra (scipy), NOT the Minkowski growth of
lucheck2 and NOT a visibility graph. Two tap models:
  T = every N-tap (COMP&NPLUS&NWELL) in the island counts      (what we believe Calibre does)
  C = the horizontal tap strip (122,38.925;144.965,39.485) does NOT count (kingmohd's hypothesis)
Prints, per model, the PCOMP boundary pieces farther than 15 um and the max distance per PCOMP,
then compares the pieces with the 14 Calibre LU.4c_LV edges (converted to SRAM-local um)."""
import sys, math, numpy as np, klayout.db as kdb, shapely
from shapely.geometry import Polygon, box
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra

gds, cellname, tag = sys.argv[1], sys.argv[2], sys.argv[3]
ly = kdb.Layout(); ly.read(gds); top = ly.cell(cellname); dbu = ly.dbu
def R(l, d=0):
    li = ly.find_layer(l, d)
    return kdb.Region(top.begin_shapes_rec(li)) if li is not None else kdb.Region()
NW, COMP, NP, PP = R(21).merged(), R(22), R(32), R(31)
probe = kdb.Region(kdb.Box(int(133.5/dbu), int(39.1/dbu), int(133.6/dbu), int(39.2/dbu)))
isl = NW.interacting(probe)
assert isl.count() == 1
ip = list(isl.each())[0]
assert ip.holes() == 0
poly = Polygon([(q.x*dbu, q.y*dbu) for q in ip.each_point_hull()])
taps = [p.bbox().to_dtype(dbu) for p in ((COMP & NP) & isl).merged().each()]
pcs = sorted([p.bbox().to_dtype(dbu) for p in ((COMP & PP) & isl).merged().each()], key=lambda b: (b.left, b.bottom))
h = 0.05
x0, y0, x1, y1 = poly.bounds
nx, ny = int(math.ceil((x1-x0)/h)), int(math.ceil((y1-y0)/h))
xs = x0 + (np.arange(nx)+0.5)*h; ys = y0 + (np.arange(ny)+0.5)*h
XX, YY = np.meshgrid(xs, ys, indexing="ij")
inside = shapely.contains_xy(poly, XX, YY)
idx = -np.ones((nx, ny), dtype=np.int64); n = int(inside.sum()); idx[inside] = np.arange(n)
# 32-direction stencil: primitive vectors with |dx|,|dy| <= 3
dirs = sorted({(dx, dy) for dx in range(-3, 4) for dy in range(-3, 4) if (dx or dy) and math.gcd(abs(dx), abs(dy)) == 1})
rows, cols, wts = [], [], []
I, J = np.nonzero(inside)
for dx, dy in dirs:
    m = max(abs(dx), abs(dy))
    ok = np.ones(I.shape, bool)
    for k in range(1, m+1):            # every intermediate raster cell along the move must be in the well
        ii = I + int(round(dx*k/m)); jj = J + int(round(dy*k/m))
        valid = (ii >= 0) & (ii < nx) & (jj >= 0) & (jj < ny)
        ok &= valid
        ok[valid] &= inside[ii[valid], jj[valid]]
    a = idx[I[ok], J[ok]]; b = idx[I[ok]+dx, J[ok]+dy]
    rows.append(a); cols.append(b); wts.append(np.full(a.shape, h*math.hypot(dx, dy)))
G = csr_matrix((np.concatenate(wts), (np.concatenate(rows), np.concatenate(cols))), shape=(n, n))
print(f"[{tag}] island bbox ({x0:.3f},{y0:.3f};{x1:.3f},{y1:.3f}) area {poly.area:.4f} um2, raster h={h} um, "
      f"{n} well cells, {G.nnz} moves, {len(dirs)} directions")
print(f"[{tag}] taps: " + "; ".join(str(t) for t in taps))
def is_strip(t): return abs(t.left-122.0) < 1e-6 and abs(t.bottom-38.925) < 1e-6
def src_nodes(tlist):
    s = []
    for t in tlist:
        m = inside & (XX > t.left) & (XX < t.right) & (YY > t.bottom) & (YY < t.top)
        s.append(idx[m])
    return np.unique(np.concatenate(s))
def dist_at(D, x, y):
    i = int((x-x0)/h); j = int((y-y0)/h)
    best = None
    for di in (-1, 0, 1):
        for dj in (-1, 0, 1):
            ii, jj = i+di, j+dj
            if 0 <= ii < nx and 0 <= jj < ny and inside[ii, jj]:
                v = D[idx[ii, jj]] + math.hypot(x-xs[ii], y-ys[jj])
                best = v if best is None else min(best, v)
    return best
# Calibre LU.4c_LV edges, chip coords -> A56 (A56 at (350,1460), m0) -> SRAM (189.90,514.78)
cal_chip = [(674.753,911.265,678.82,911.265),(674.755,900.76,678.82,900.76),(675.115,908.62,678.82,908.62),
            (675.119,903.45,678.82,903.45),(678.82,900.76,678.82,903.45),(678.82,908.62,678.82,911.265),
            (679.38,900.76,684.54,900.76),(679.38,900.76,679.38,903.45),(679.38,903.45,684.54,903.45),
            (679.38,908.62,684.54,908.62),(679.38,908.62,679.38,911.265),(679.38,911.265,684.54,911.265),
            (684.54,900.76,684.54,903.45),(684.54,908.62,684.54,911.265)]
def loc(x, y): return (round(x-350-189.90, 3), round(1460-y-514.78, 3))
cal = []
for (a, b, c, d) in cal_chip:
    p, q = loc(a, b), loc(c, d)
    cal.append((min(p[0], q[0]), min(p[1], q[1]), max(p[0], q[0]), max(p[1], q[1])))
for model, tl in (("T", taps), ("C", [t for t in taps if not is_strip(t)])):
    D = dijkstra(G, directed=True, indices=src_nodes(tl), min_only=True)
    pieces = []; worst = []
    for b in pcs:
        edges = [((b.left, b.bottom), (b.right, b.bottom)), ((b.right, b.bottom), (b.right, b.top)),
                 ((b.left, b.top), (b.right, b.top)), ((b.left, b.bottom), (b.left, b.top))]
        wmax = 0.0
        for (pa, pb) in edges:
            L = math.hypot(pb[0]-pa[0], pb[1]-pa[1]); ns = max(2, int(L/0.005)+1)
            run = None
            for k in range(ns):
                t = k/(ns-1); x = pa[0]+t*(pb[0]-pa[0]); y = pa[1]+t*(pb[1]-pa[1])
                d = dist_at(D, x, y); wmax = max(wmax, d)
                if d > 15.0:
                    run = (x, y, x, y) if run is None else (run[0], run[1], x, y)
                elif run is not None:
                    pieces.append(run); run = None
            if run is not None: pieces.append(run)
        worst.append((b, wmax))
    print(f"[{tag}] model {model}: PCOMP boundary pieces > 15 um: {len(pieces)}")
    for p in sorted(pieces):
        print(f"      ({p[0]:.3f},{p[1]:.3f})-({p[2]:.3f},{p[3]:.3f})")
    print(f"[{tag}] model {model}: max in-well tap distance per PCOMP (um):")
    for b, w in worst:
        print(f"      {str(b):32s} {w:7.3f}")
    # compare to Calibre: for each Calibre edge, the matching piece (same line), start/end offsets
    if model == "T" or model == "C":
        print(f"[{tag}] model {model} vs Calibre (local um): edge | matching piece | d_start d_end")
        unmatched = list(pieces)
        for e in cal:
            horiz = abs(e[1]-e[3]) < 1e-6
            best = None
            for p in unmatched:
                if horiz and abs(p[1]-e[1]) < 1e-3 and abs(p[3]-e[1]) < 1e-3 and min(p[2], e[2]) > max(p[0], e[0]) - 0.5:
                    best = p
                if (not horiz) and abs(p[0]-e[0]) < 1e-3 and abs(p[2]-e[0]) < 1e-3 and min(p[3], e[3]) > max(p[1], e[1]) - 0.5:
                    best = p
            if best:
                unmatched.remove(best)
                ds = (min(best[0], best[2]) - e[0]) if horiz else (min(best[1], best[3]) - e[1])
                de = (max(best[0], best[2]) - e[2]) if horiz else (max(best[1], best[3]) - e[3])
                print(f"      {e} | ({best[0]:.3f},{best[1]:.3f})-({best[2]:.3f},{best[3]:.3f}) | {ds:+.3f} {de:+.3f}")
            else:
                print(f"      {e} | NONE")
        print(f"[{tag}] model {model}: pieces not matching any Calibre edge: {len(unmatched)}")
        for p in unmatched: print(f"      ({p[0]:.3f},{p[1]:.3f})-({p[2]:.3f},{p[3]:.3f})")

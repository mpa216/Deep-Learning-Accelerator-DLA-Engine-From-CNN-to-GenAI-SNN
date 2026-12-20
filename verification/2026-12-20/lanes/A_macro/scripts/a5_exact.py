"""A5 (exact): in-well geodesic distance from the boundary of selected PCOMP shapes to the nearest N-tap,
by a visibility graph (shortest paths inside a polygonal domain bend only at its reflex vertices; the last
leg ends at the nearest point of a convex tap piece).  Domain = the qualifying N-well island holding the
PCOMP (NWELL - DNWELL, as lucheck2.py), clipped to the PCOMP bbox grown by WIN um; sources = N-taps
(COMP & NPLUS) inside it, split into convex trapezoids.  The PCOMP boundary is sampled every SAMPLE um.
Usage: python3 a5_exact.py GDS CELL BOXFILE [--win 30] [--sample 0.01]
BOXFILE lines: left bottom right top (um or dbu integers; PCOMP bbox)"""
import sys, math, heapq, time
import numpy as np, shapely
from shapely.geometry import Polygon, LineString, Point, box
from shapely.geometry.polygon import orient
from shapely.ops import nearest_points
import klayout.db as kdb
args = sys.argv[1:]
WIN, SAMPLE = 30.0, 0.01
if '--win' in args: i = args.index('--win'); WIN = float(args[i + 1]); del args[i:i + 2]
if '--sample' in args: i = args.index('--sample'); SAMPLE = float(args[i + 1]); del args[i:i + 2]
gds, cellname, boxfile = args[:3]
ly = kdb.Layout(); ly.read(gds); cell = ly.cell(cellname); dbu = ly.dbu
um = lambda v: int(round(v / dbu))
def L(l, d=0):
    li = ly.find_layer(l, d)
    return kdb.Region(cell.begin_shapes_rec(li)) if li is not None else kdb.Region()
NW, DNW, COMP, NP, PP, DG = L(21), L(12), L(22), L(32), L(31), L(55)
nw = (NW - DNW).merged(); ncomp = COMP & NP; pcomp = COMP & PP
ntap = (ncomp & nw).merged(); pdiff = ((pcomp & nw) - DG)
nw_c = nw.interacting((ncomp - NW - DNW).sized(um(0.999)))
P = (pdiff & nw_c).merged()
def kpoly2shp(p):   # klayout Polygon (dbu) -> shapely Polygon (dbu units, float)
    hull = [(pt.x, pt.y) for pt in p.each_point_hull()]
    holes = [[(pt.x, pt.y) for pt in p.each_point_hole(h)] for h in range(p.holes())]
    return orient(Polygon(hull, holes), 1.0)          # exterior CCW, holes CW: interior on the left
def reflex_vertices(poly):
    out = []
    for ring in [poly.exterior] + list(poly.interiors):
        c = list(ring.coords)[:-1]; m = len(c)
        for k in range(m):
            (x0, y0), (x1, y1), (x2, y2) = c[k - 1], c[k], c[(k + 1) % m]
            if (x1 - x0) * (y2 - y1) - (y1 - y0) * (x2 - x1) < 0: out.append((x1, y1))
    return out
boxes = []
for ln in open(boxfile):
    if not ln.strip() or ln.startswith('#'): continue
    v = list(map(float, ln.split()[:4]))
    if max(abs(x) for x in v) < 5000: v = [um(x) for x in v]      # given in um
    boxes.append(tuple(int(x) for x in v))
print('%s | exact in-well geodesic, window +-%.1f um, boundary sample %.3f um' % (gds.split('/')[-1], WIN, SAMPLE))
for bx in boxes:
    t0 = time.time()
    kb = kdb.Box(*bx)
    cand = [p for p in P.each() if p.bbox() == kb]
    if not cand: print('  PCOMP', kdb.Box(*bx).to_dtype(dbu), 'not found among PCOMP-in-qualifying-well'); continue
    pc = cand[0]
    well = nw_c.interacting(kdb.Region(pc))
    win = kb.enlarged(um(WIN), um(WIN))
    dom_k = (well & kdb.Region(win)).merged().interacting(kdb.Region(pc))
    assert dom_k.count() == 1, dom_k.count()
    dom = kpoly2shp(list(dom_k.each())[0]); shapely.prepare(dom)
    taps = []
    for tp in (ntap & dom_k).each():
        for tz in tp.decompose_trapezoids():
            taps.append(Polygon([(q.x, q.y) for q in tz.each_point()]))
    nodes = reflex_vertices(dom)
    def d0(pt):          # direct (straight, visible) distance to the nearest point of each convex tap piece
        best, arg = math.inf, None
        P0 = Point(pt)
        for T in taps:
            if T.covers(P0): return 0.0, pt
            q = nearest_points(P0, T)[1]
            seg = LineString([pt, (q.x, q.y)])
            if dom.covers(seg):
                dd = P0.distance(q)
                if dd < best: best, arg = dd, (q.x, q.y)
        return best, arg
    N = len(nodes)
    dist = [d0(v)[0] for v in nodes]
    # visibility among nodes
    nb = [[] for _ in range(N)]
    if N > 1:
        I, J = np.triu_indices(N, 1)
        segs = shapely.linestrings(np.stack([np.array(nodes)[I], np.array(nodes)[J]], axis=1))
        vis = shapely.covers(dom, segs)
        for i, j in zip(I[vis], J[vis]):
            w = math.dist(nodes[i], nodes[j]); nb[i].append((j, w)); nb[j].append((i, w))
    pq = [(d, i) for i, d in enumerate(dist) if d < math.inf]; heapq.heapify(pq)
    done = [False] * N
    while pq:
        d, i = heapq.heappop(pq)
        if done[i]: continue
        done[i] = True
        for j, w in nb[i]:
            if d + w < dist[j]: dist[j] = d + w; heapq.heappush(pq, (dist[j], j))
    # sample the PCOMP boundary
    pts = []
    hull = [(q.x, q.y) for q in pc.each_point_hull()]
    step = SAMPLE / dbu
    for k in range(len(hull)):
        a, b = np.array(hull[k], float), np.array(hull[(k + 1) % len(hull)], float)
        nseg = max(1, int(math.ceil(np.linalg.norm(b - a) / step)))
        for t in range(nseg): pts.append(tuple(a + (b - a) * t / nseg))
    pts = np.array(pts)
    nodes_a = np.array(nodes) if N else np.zeros((0, 2)); dist_a = np.array(dist) if N else np.zeros(0)
    fin = np.isfinite(dist_a)
    res = np.empty(len(pts)); via_direct = np.zeros(len(pts), bool)
    for s, pt in enumerate(pts):
        dd, _ = d0(tuple(pt))
        best = dd
        if N and fin.any():
            cand_i = np.where(fin & (dist_a + np.hypot(*(nodes_a - pt).T) < best))[0]
            if len(cand_i):
                segs = shapely.linestrings(np.stack([np.repeat(pt[None, :], len(cand_i), 0), nodes_a[cand_i]], axis=1))
                ok = shapely.covers(dom, segs)
                if ok.any():
                    tot = dist_a[cand_i[ok]] + np.hypot(*(nodes_a[cand_i[ok]] - pt).T)
                    best = min(best, tot.min())
        res[s] = best; via_direct[s] = (best == dd)
    # Euclidean (straight, ignoring the well) distance to the nearest tap for comparison
    eu = np.array([min(Point(p).distance(T) for T in taps) for p in pts]) if taps else np.full(len(pts), np.inf)
    imax, imin = int(np.argmax(res)), int(np.argmin(res))
    print('  PCOMP %-38s | taps in window %d, reflex nodes %d, samples %d | farthest boundary point %s: in-well %.3f um (straight %.3f) -> margin to 15 um: %.3f | nearest approach %.3f um (straight %.3f) | %.0f s'
          % (pc.bbox().to_dtype(dbu), len(taps), N, len(pts), tuple(np.round(pts[imax] * dbu, 3)), res[imax] * dbu,
             eu[imax] * dbu, 15 - res[imax] * dbu, res[imin] * dbu, eu[imin] * dbu, time.time() - t0))
    print('        geodesic == straight (no detour) on %.1f%% of the samples; max (geodesic - straight) %.3f um'
          % (100.0 * np.mean(np.abs(res - eu) < 1e-6 / dbu * 1000 * 0.001), (res - eu).max() * dbu))

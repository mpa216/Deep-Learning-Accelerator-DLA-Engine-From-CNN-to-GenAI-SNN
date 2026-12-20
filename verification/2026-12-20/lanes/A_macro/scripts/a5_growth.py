"""A5: in-well (geodesic) N-tap distance of every PCOMP-in-Nwell shape, by stepwise growth of the N-taps
inside the N-well (same construction as lucheck2.py, but recording, for each PCOMP polygon, the growth step
at which it is first touched (nearest approach) and the step at which its whole boundary is covered
(farthest boundary point, the LU.4c quantity)).  Growth continues until every PCOMP is covered (cap CAP um).
Usage: python3 a5_growth.py GDS CELL STEP_um NGON [--allwells] [--cap 40] [--flag FILE]
Bounds for a polygon first fully covered at step k (step s, n-gon):  (k-1)*s*cos(pi/n) < d <= k*s
(the upper bound ignores corner cutting by one hop, at most ~s per bend)."""
import sys, math, time, klayout.db as kdb
args = sys.argv[1:]
allwells = '--allwells' in args
if allwells: args.remove('--allwells')
cap = 40.0
if '--cap' in args:
    i = args.index('--cap'); cap = float(args[i + 1]); del args[i:i + 2]
flagfile = None
if '--flag' in args:
    i = args.index('--flag'); flagfile = args[i + 1]; del args[i:i + 2]
gds, cellname, STEP, n = args[0], args[1], float(args[2]), int(args[3])
ly = kdb.Layout(); ly.read(gds); cell = ly.cell(cellname); dbu = ly.dbu
um = lambda v: int(round(v / dbu))
def L(l, d=0):
    li = ly.find_layer(l, d)
    return kdb.Region(cell.begin_shapes_rec(li)) if li is not None else kdb.Region()
NW, DNW, COMP, NP, PP, DG = L(21), L(12), L(22), L(32), L(31), L(55)
nw = (NW - DNW).merged()
ncomp = COMP & NP; pcomp = COMP & PP
ntap = ncomp & nw
pdiff = (pcomp & nw) - DG
ncomp_psub = ncomp - NW - DNW
nw_c = nw if allwells else nw.interacting(ncomp_psub.sized(um(0.999)))
P = (pdiff & nw_c).merged()
polys = list(P.each())
key = lambda p: (p.bbox().left, p.bbox().bottom, p.bbox().right, p.bbox().top)
idx = {key(p): i for i, p in enumerate(polys)}
print('%s | wells used: %s (%d of %d N-well islands) | PCOMP-in-well polygons: %d | N-taps in these wells: %d | step %.3f um, %d-gon'
      % (gds.split('/')[-1], 'ALL' if allwells else 'qualifying (NCOMP-in-Psub < 1.0 um)', nw_c.count(), nw.count(),
         len(polys), (ntap & nw_c).merged().count(), STEP, n))
wells_no_tap = nw_c.not_interacting(ntap)
print('wells (used) without any N-tap: %d, holding %d PCOMP polygons' % (wells_no_tap.count(), P.interacting(wells_no_tap).count()))
rs = um(STEP)
disk = kdb.Polygon([kdb.Point(int(round(rs * math.cos(2 * math.pi * (i + 0.5) / n))),
                              int(round(rs * math.sin(2 * math.pi * (i + 0.5) / n)))) for i in range(n)])
cover = (ntap & nw_c).merged()
edges = P.edges()
touch = {}; full = {}
def record(k):
    for p in P.interacting(cover).each():
        touch.setdefault(idx[key(p)], k)
    unc = edges.outside_part(cover)
    notfull = set(idx[key(p)] for p in P.interacting(unc).each()) if not unc.is_empty() else set()
    for i in range(len(polys)):
        if i not in full and i not in notfull: full[i] = k
    return unc.count()
t0 = time.time()
k = 0; left = record(0)
K = int(round(cap / STEP))
while left and k < K:
    k += 1
    cover = (cover.minkowski_sum(disk) & nw_c).merged()
    left = record(k)
    if k % 50 == 0: print('  step %d (%.1f um): uncovered PCOMP edge pieces %d, %.0f s' % (k, k * STEP, left, time.time() - t0))
c = math.cos(math.pi / n)
lo = lambda k: max(0.0, (k - 1) * STEP * c); hi = lambda k: k * STEP
print('growth finished at step %d (%.2f um), uncovered edge pieces left: %d, %.0f s' % (k, k * STEP, left, time.time() - t0))
never = [i for i in range(len(polys)) if i not in full]
print('PCOMP polygons never fully covered within %.1f um: %d' % (cap, len(never)))
for i in never[:20]: print('    ', polys[i].bbox().to_dtype(dbu))
over = [i for i in full if hi(full[i]) > 15.0 and lo(full[i]) > 15.0]
amb = [i for i in full if hi(full[i]) > 15.0 >= lo(full[i])]
print('PCOMP polygons whose farthest boundary point is > 15 um (certain): %d; straddling 15 um within the step bounds: %d' % (len(over), len(amb)))
order = sorted(full, key=lambda i: -full[i])
print('worst 12 PCOMP polygons (farthest boundary point to nearest N-tap, in-well):')
for i in order[:12]:
    print('   PCOMP %-40s farthest %6.3f < d <= %6.3f um (margin to 15: >= %6.3f) | nearest approach <= %6.3f um'
          % (polys[i].bbox().to_dtype(dbu), lo(full[i]), hi(full[i]), 15 - hi(full[i]), hi(touch.get(i, 0))))
if flagfile:
    print('formerly flagged PCOMP (from %s):' % flagfile)
    for ln in open(flagfile):
        b = tuple(map(int, ln.split()))
        i = idx.get(b)
        if i is None: print('   ', b, 'not found'); continue
        print('   PCOMP %-40s farthest %6.3f < d <= %6.3f um (margin >= %6.3f) | nearest approach %6.3f < d <= %6.3f um'
              % (polys[i].bbox().to_dtype(dbu), lo(full[i]), hi(full[i]), 15 - hi(full[i]), lo(touch[i]), hi(touch[i])))
# machine-readable table
out = gds.split('/')[-1].replace('.gds', '') + '_growth_%g_%d%s.tsv' % (STEP, n, '_all' if allwells else '')
with open(out, 'w') as f:
    f.write('left_um\tbottom_um\tright_um\ttop_um\tfull_step\tfar_lo_um\tfar_hi_um\ttouch_step\n')
    for i in order:
        b = polys[i].bbox()
        f.write('%.3f\t%.3f\t%.3f\t%.3f\t%d\t%.3f\t%.3f\t%d\n' % (b.left * dbu, b.bottom * dbu, b.right * dbu, b.top * dbu,
                                                              full[i], lo(full[i]), hi(full[i]), touch.get(i, -1)))
print('table:', out)

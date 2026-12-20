"""A2: what lies under the N-well added by PR #6 in the (flattened) fixed macro, plus the COMP
neighbourhood of the added rectangles.
Usage: python3 a2_under.py ORIG.gds FIX.gds TOPCELL"""
import sys, klayout.db as kdb
orig_p, fix_p, top = sys.argv[1:4]
A = kdb.Layout(); A.read(orig_p); B = kdb.Layout(); B.read(fix_p)
dbu = B.dbu; ta, tb = A.cell(top), B.cell(top)
um = lambda v: int(round(v / dbu))
def L(ly, cell, l, d=0):
    li = ly.find_layer(l, d)
    return kdb.Region(cell.begin_shapes_rec(li)).merged() if li is not None else kdb.Region()
# added area = flattened NWELL(fix) - NWELL(orig); full rectangles = PR #6 rects in top coordinates
added = L(B, tb, 21) - L(A, ta, 21)
TR = kdb.DCplxTrans(1, 0, False, 101.825, 17.42)          # ypredec1 placement found in A1
rects = kdb.Region([kdb.DBox(*r).transformed(TR).to_itype(dbu) for r in
                    [(20.2, 19.605, 43.245, 20.99), (20.2, 22.585, 43.245, 23.92)]])
print('added NWELL area (fix - orig) %.5f um2 in %d polys; full PR6 rects area %.5f um2'
      % (added.area() * dbu * dbu, added.count(), rects.area() * dbu * dbu))
names = {22: 'COMP', 32: 'NPLUS', 31: 'PPLUS', 30: 'POLY2', 33: 'CONTACT', 12: 'DNWELL', 55: 'DUALGATE',
         204: 'LVPWELL', 34: 'METAL1', 0: 'PRBNDRY', 35: 'VIA1', 36: 'METAL2'}
R = {k: L(B, tb, k) for k in names}
print('\n-- layers under the added N-well (fix, flattened). Columns: overlap with added area | with the full PR6 rects')
for k in (22, 32, 31, 30, 33, 12, 55, 204, 34, 35, 36, 0):
    a, f = R[k] & added, R[k] & rects
    print('  %-9s %3d/0: present in macro: %-5s | added-area overlap %3d polys %9.5f um2 | full-rect overlap %3d polys %9.5f um2'
          % (names[k], k, not R[k].is_empty(), a.count(), a.area() * dbu * dbu, f.count(), f.area() * dbu * dbu))
    if k in (32, 31, 30, 33) and not f.is_empty():
        for p in R[k].interacting(rects).each():
            q = kdb.Region(p) & rects
            print('       shape', p.bbox().to_dtype(dbu), ' part under rect', q.bbox().to_dtype(dbu))
# CONTACT under the rect: on what does it land?
co = R[33] & rects
if not co.is_empty():
    print('  contacts under rect: on POLY2 %d, on COMP %d, total %d'
          % (co.interacting(R[30]).count(), co.interacting(R[22]).count(), co.count()))
# COMP neighbourhood
comp = R[22]; nw_fix = L(B, tb, 21); nw_orig = L(A, ta, 21)
print('\n-- COMP within 3.0 um of the full PR6 rects (fix). type, bbox, min distance to rects, in which N-well')
near = comp.interacting(rects.sized(um(3.0)))
for p in sorted(near.each(), key=lambda p: (p.bbox().left, p.bbox().bottom)):
    pr = kdb.Region(p)
    t = ('NCOMP' if not (pr & R[32]).is_empty() else '') + ('PCOMP' if not (pr & R[31]).is_empty() else '')
    # exact min distance polygon<->rects
    dmin = 1e18
    for r in rects.each():
        dd = kdb.Region(p).separation_check(kdb.Region(r), um(10.0), False, kdb.Metrics.Euclidian)
        for ep in dd.each():
            dmin = min(dmin, ep.distance())
        if not (kdb.Region(p) & kdb.Region(r)).is_empty(): dmin = 0
    inwell_orig = not (pr - nw_orig).is_empty() and 'partly/no' or 'inside'
    inwell_fix = not (pr - nw_fix).is_empty() and 'partly/no' or 'inside'
    out_orig = (pr & nw_orig).is_empty(); out_fix = (pr & nw_fix).is_empty()
    print('   %-6s %-38s dist %6.3f um | N-well orig: %s fix: %s'
          % (t or '?', str(p.bbox().to_dtype(dbu)), dmin * dbu if dmin < 1e17 else float('nan'),
             'outside' if out_orig else inwell_orig, 'outside' if out_fix else inwell_fix))
# NCOMP outside any N-well (Psub) near the new well: spacing to the new N-well edges
ncomp_psub = (comp & R[32]) - nw_fix - R[12]
sp = nw_fix.separation_check(ncomp_psub, um(3.0), False, kdb.Metrics.Euclidian).interacting(rects.sized(um(0.01)))
print('\n-- NCOMP in Psub spacing to fixed N-well, pairs touching the added rects (< 3 um):', sp.count())
for ep in sp.each():
    print('     ', ep.to_dtype(dbu), ' dist %.3f' % (ep.distance() * dbu))
# PCOMP in Psub (substrate taps) near the new well
pcomp_psub = (comp & R[31]) - nw_fix
sp2 = nw_fix.separation_check(pcomp_psub, um(3.0), False, kdb.Metrics.Euclidian).interacting(rects.sized(um(0.01)))
print('-- PCOMP in Psub spacing to fixed N-well, pairs touching the added rects (< 3 um):', sp2.count())
for ep in sp2.each():
    print('     ', ep.to_dtype(dbu), ' dist %.3f' % (ep.distance() * dbu))
# LVPWELL near the new well
sp3 = nw_fix.separation_check(R[204], um(3.0), False, kdb.Metrics.Euclidian).interacting(rects.sized(um(0.01)))
print('-- LVPWELL spacing to fixed N-well, pairs touching the added rects (< 3 um):', sp3.count(),
      ' | LVPWELL overlapping added area:', (R[204] & added).count())

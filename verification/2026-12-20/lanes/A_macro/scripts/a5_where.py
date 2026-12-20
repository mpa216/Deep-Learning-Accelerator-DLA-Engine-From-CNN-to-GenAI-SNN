"""Context for a PCOMP spot: cell path of the COMP shape(s) covering a point, and the nearest N-tap.
Usage: python3 a5_where.py GDS TOP x y   (um, top-cell coordinates)"""
import sys, klayout.db as kdb
gds, top, x, y = sys.argv[1], sys.argv[2], float(sys.argv[3]), float(sys.argv[4])
ly = kdb.Layout(); ly.read(gds); t = ly.cell(top); dbu = ly.dbu
pt = kdb.DBox(x - 0.002, y - 0.002, x + 0.002, y + 0.002).to_itype(dbu)
for lname, (l, d) in (('COMP', (22, 0)), ('NWELL', (21, 0))):
    li = ly.find_layer(l, d)
    it = t.begin_shapes_rec_touching(li, pt)
    seen = set()
    while not it.at_end():
        path = ' / '.join([top] + [e.inst().cell.name for e in it.path()] + [ly.cell(it.cell_index()).name])
        if path not in seen:
            seen.add(path); print('%-6s at (%.3f,%.3f): %s  shape bbox(top) %s' % (lname, x, y, path, it.shape().bbox().transformed(it.trans()).to_dtype(dbu)))
        it.next()
L = lambda l: kdb.Region(t.begin_shapes_rec(ly.find_layer(l, 0)))
ntap = (L(22) & L(32) & L(21)).merged()
near = ntap.interacting(kdb.Region(pt.enlarged(kdb.Vector(int(12 / dbu), int(12 / dbu)))))
import math
def segdist(px, py, e):
    ax, ay, bx, by = e.p1.x, e.p1.y, e.p2.x, e.p2.y
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / L2))
    return math.hypot(px - ax - t * dx, py - ay - t * dy)
px, py = x / dbu, y / dbu
cands = []
for q in near.each():
    inside = q.inside(kdb.Point(int(round(px)), int(round(py))))
    d = 0.0 if inside else min(segdist(px, py, e) for e in q.each_edge())
    cands.append((d, q))
cands.sort(key=lambda a: a[0])
for d, q in cands[:3]:
    print('N-tap (COMP&NPLUS&NWELL) %s: straight distance %.3f um' % (q.bbox().to_dtype(dbu), d * dbu))

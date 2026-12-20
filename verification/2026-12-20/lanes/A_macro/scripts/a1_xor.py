"""A1: flattened XOR of every layer present in either GDS (orig vs fix), text comparison,
and the placements of ypredec1_3v256x8m81 inside the macro top cell.
Usage: python3 a1_xor.py ORIG.gds FIX.gds TOPCELL"""
import sys, klayout.db as kdb

orig_p, fix_p, top = sys.argv[1:4]
SUB = 'ypredec1_3v256x8m81'
NEW_LOCAL = [(20.2, 19.605, 43.245, 20.99), (20.2, 22.585, 43.245, 23.92)]   # PR #6, cell-local um

def load(p):
    ly = kdb.Layout(); ly.read(p); return ly
A, B = load(orig_p), load(fix_p)
assert A.dbu == B.dbu, (A.dbu, B.dbu)
dbu = A.dbu
ta, tb = A.cell(top), B.cell(top)
print('dbu', dbu, '| top', top, '| cells orig', A.cells(), 'fix', B.cells())
print('top bbox orig', ta.dbbox(), 'fix', tb.dbbox())

def layers(ly):
    return {(ly.get_info(i).layer, ly.get_info(i).datatype): i for i in ly.layer_indexes()}
LA, LB = layers(A), layers(B)
keys = sorted(set(LA) | set(LB))
print('layers: orig %d, fix %d, union %d; only-in-orig %s; only-in-fix %s'
      % (len(LA), len(LB), len(keys), sorted(set(LA) - set(LB)), sorted(set(LB) - set(LA))))

def flat(ly, cell, li):
    if li is None: return kdb.Region(), []
    r = kdb.Region(cell.begin_shapes_rec(li)); r.merge()
    txt = []
    it = cell.begin_shapes_rec(li)
    while not it.at_end():
        s = it.shape()
        if s.is_text():
            t = s.text.transformed(it.trans())
            txt.append((t.string, t.x, t.y))
        it.next()
    return r, sorted(txt)

ndiff_layers = 0
diffs = {}
for k in keys:
    ra, xa = flat(A, ta, LA.get(k))
    rb, xb = flat(B, tb, LB.get(k))
    x = ra ^ rb
    tdiff = len(set(xa) ^ set(xb))
    status = 'IDENTICAL' if x.is_empty() and tdiff == 0 else 'DIFFERS'
    if status == 'DIFFERS':
        ndiff_layers += 1; diffs[k] = (ra, rb, x)
    print('layer %3d/%-3d polys(merged) orig %6d fix %6d area_um2 orig %12.4f fix %12.4f | xor polys %d area %.4f | texts orig %d fix %d, text-diff %d -> %s'
          % (k[0], k[1], ra.count(), rb.count(), ra.area() * dbu * dbu, rb.area() * dbu * dbu,
             x.count(), x.area() * dbu * dbu, len(xa), len(xb), tdiff, status))
print('layers that differ: %d -> %s' % (ndiff_layers, sorted(diffs)))

for k, (ra, rb, x) in diffs.items():
    print('\n== layer %s detail' % (k,))
    print('  fix-only (added) polys:', (rb - ra).count(), 'orig-only (removed) polys:', (ra - rb).count())
    for p in (rb - ra).each():
        print('   added   ', p.to_dtype(dbu), ' bbox', p.bbox().to_dtype(dbu), ' area %.5f um2' % (p.area() * dbu * dbu))
    for p in (ra - rb).each():
        print('   removed ', p.to_dtype(dbu))

# placements of the sub cell, with full transformation to the top
print('\n== placements of %s in %s' % (SUB, top))
for nm, ly, t in (('orig', A, ta), ('fix', B, tb)):
    sc = ly.cell(SUB)
    it = kdb.RecursiveInstanceIterator(ly, t)
    it.targets = [sc.cell_index()]
    pl = []
    while not it.at_end():
        if it.inst_cell().cell_index() == sc.cell_index():
            tr = it.dtrans() * it.inst_dtrans()
            path = [e.inst().cell.name for e in it.path()] + [SUB]
            pl.append((tr, path))
        it.next()
    print('  %s: %d placement(s)' % (nm, len(pl)))
    for tr, path in pl:
        print('    total transform', tr, ' path', ' / '.join([top] + path))
        if nm == 'fix':
            for r in NEW_LOCAL:
                b = kdb.DBox(*r).transformed(tr)
                print('     PR6 rect cell-local', r, '-> top', b)
    print('  parent cells of %s: %s' % (SUB, [ly.cell(c).name for c in sc.each_parent_cell()]))

"""Lane C, check C1 (analysis of the strmxor output).
Usage (container): python3 c1_xor_analyze.py MAIN.gds PATCHED.gds XOR.gds
1. Lists the layers of MAIN and PATCHED (what strmxor compared) and every layer of XOR.gds with shapes.
2. Finds every placement of ypredec1_3v256x8m81 under dla_engine_chip in MAIN (full transformation),
   transforms the two PR #6 rectangles (cell-local) to A56 coordinates -> 16 expected rectangles.
3. expected XOR = expected rectangles minus MAIN's flattened NWELL there (the XOR of merged layers only
   shows the part not already covered by N-well).  Compares it exactly with XOR.gds 21/0.
4. Locates every XOR piece: which SRAM instance footprint holds it, SRAM-local and ypredec1-local coords."""
import sys
import klayout.db as kdb

TOP, SRAM, CELL = 'dla_engine_chip', 'gf180mcu_ocd_ip_sram__sram256x8m8wm1', 'ypredec1_3v256x8m81'
LOCAL = [kdb.DBox(20.2, 19.605, 43.245, 20.99), kdb.DBox(20.2, 22.585, 43.245, 23.92)]   # PR #6, cell-local um

main_p, pat_p, xor_p = sys.argv[1:4]
M, P, X = kdb.Layout(), kdb.Layout(), kdb.Layout()
M.read(main_p); P.read(pat_p); X.read(xor_p)
lays = lambda ly: sorted((ly.get_info(li).layer, ly.get_info(li).datatype) for li in ly.layer_indexes())
print('layers in MAIN   (%d): %s' % (len(lays(M)), lays(M)))
print('layers in PATCHED(%d): same list as MAIN: %s' % (len(lays(P)), lays(P) == lays(M)))
xl = {}
for li in X.layer_indexes():
    r = kdb.Region()
    for c in X.each_cell():
        it = c.begin_shapes_rec(li)
        if c.is_top():
            r.insert(it)
    if not r.is_empty():
        xl[(X.get_info(li).layer, X.get_info(li).datatype)] = r.merged()
print('XOR output: top cells %s; layers with shapes: %s' % ([c.name for c in X.top_cells()], {k: v.count() for k, v in xl.items()}))

# expected rectangles from the placements of ypredec1 in MAIN
top = M.cell(TOP)
yc = M.cell(CELL)
placements = []
it = top.begin_instances_rec()
it.targets = [yc.cell_index()]
while not it.at_end():
    if it.inst_cell().cell_index() == yc.cell_index():
        full = it.dtrans() * it.inst_dtrans()          # ypredec1-local um -> A56 um
        path = [TOP] + [M.cell(e.inst().cell_index).name for e in it.path()] + [CELL]
        placements.append((full, path))
    it.next()
print('placements of %s under %s: %d' % (CELL, TOP, len(placements)))

srams = [(inst.bbox(), inst.dcplx_trans) for inst in top.each_inst() if inst.cell_index == M.cell(SRAM).cell_index()]
srams.sort(key=lambda s: (s[0].bottom, s[0].left))
def which_sram(ib):                       # integer boxes (dbu) to avoid float round-off
    return [k for k, (bb, t) in enumerate(srams) if bb.contains(ib.p1) and bb.contains(ib.p2)]

nw_m = M.layer(21, 0)
exp_boxes = []                            # (integer box in A56 dbu, ypredec1->A56 transform, local box)
for full, path in placements:
    for lb in LOCAL:
        exp_boxes.append(((full * lb).to_itype(M.dbu), full, lb))
exp = kdb.Region()
mainnw = kdb.Region()
for ib, _, _ in exp_boxes:
    exp.insert(ib)
    mainnw.insert(top.begin_shapes_rec_overlapping(nw_m, ib))
exp.merge(); mainnw.merge()
overlap = (exp & mainnw).merged()
print('expected rectangles: %d (2 per placement); merged %d; overlap with MAIN N-well already there: %d piece(s), area %.6f um2' % (
    len(exp_boxes), exp.count(), overlap.count(), overlap.area() * M.dbu ** 2))
exp_xor = (exp - mainnw).merged()
got = xl.get((21, 0), kdb.Region())
others = {k: v.count() for k, v in xl.items() if k != (21, 0)}
diff = got ^ exp_xor
print('XOR 21/0 pieces: %d ; expected pieces: %d ; XOR 21/0 == expected (exact, dbu level): %s' % (got.count(), exp_xor.count(), diff.is_empty()))
print('XOR on any other layer: %s' % (others if others else 'none'))

print('\nthe %d XOR pieces (A56 um) with their SRAM instance and local coordinates:' % got.count())
rows, per = [], {}
for poly in got.each():
    ib = poly.bbox()
    k = which_sram(ib)
    owner = [(eb, full, lb) for (eb, full, lb) in exp_boxes if eb.contains(ib.p1) and eb.contains(ib.p2)]
    if len(k) == 1 and len(owner) == 1:
        eb, full, lb = owner[0]
        st = srams[k[0]][1]
        db = ib.to_dtype(M.dbu)
        frac = poly.area() / eb.area()
        rows.append((k[0], db, poly.is_box(), st.inverted() * db, full.inverted() * db, lb, ib == eb, frac))
        per[k[0]] = per.get(k[0], 0) + 1
    else:
        rows.append((None, ib.to_dtype(M.dbu), poly.is_box(), None, None, None, False, 0.0))
        per[None] = per.get(None, 0) + 1
for k, db, rect, sl, yl, lb, samebb, frac in sorted(rows, key=lambda r: (r[1].bottom, r[1].left)):
    print('  SRAM#%s @%s A56 %s | SRAM-local %s | ypredec1-local %s | PR#6 rect %s | bbox==rect %s | plain rect %s | area %.4f of rect' % (
        k, srams[k][1].disp if k is not None else '?', db, sl, yl, lb, samebb, rect, frac))
print('pieces per SRAM instance:', {('SRAM#%s @ %s' % (k, srams[k][1].disp if k is not None else 'NONE')): n for k, n in sorted(per.items(), key=lambda kv: str(kv[0]))})
# where the rectangles overlap pre-existing N-well (ypredec1-local, first placement)
f0 = placements[0][0]
print('pre-existing N-well inside the PR #6 rectangles, ypredec1-local um (placement 0):',
      [str((f0.inverted() * p.to_dtype(M.dbu)).bbox()) for p in overlap.each() if which_sram(p.bbox()) == which_sram(exp_boxes[0][0])])
p0 = placements[0]
print('\nexample placement path of %s: %s ; full transform %s' % (CELL, ' / '.join(p0[1]), p0[0]))
org = sorted(set(str(srams[which_sram((full * LOCAL[0]).to_itype(M.dbu))[0]][1].inverted() * full.disp.to_p()) for full, _ in placements))
print('ypredec1 origin in SRAM-local um, over all placements:', org)
ok = diff.is_empty() and not others and got.count() == 16 and None not in per and all(v == 2 for v in per.values()) and len(per) == 8
print('\nC1 VERDICT: %s' % ('PASS: only 21/0 differs, 16 rectangles = 2 per SRAM x 8, at the PR #6 positions' if ok else 'CHECK DETAILS ABOVE'))

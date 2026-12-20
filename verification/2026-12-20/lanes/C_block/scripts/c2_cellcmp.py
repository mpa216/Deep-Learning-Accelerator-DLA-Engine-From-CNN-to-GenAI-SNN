"""Lane C, check C2: cell-by-cell geometric equality of a reference GDS against a test GDS.
Usage (container): python3 c2_cellcmp.py REF.gds TEST.gds [--max-detail N]
For EVERY cell of REF, the same-named cell of TEST is compared on
  * own shapes (non-recursive), per layer/datatype, as merged regions: (REF ^ TEST) must be empty;
    a layer that has shapes in only one of the two cells counts as a difference;
  * own text labels: multiset of (layer, datatype, string, position, orientation); text size/font/
    alignment are reported separately (presentation only, not counted as a difference);
  * child instances: arrays are expanded, then the multiset of (child cell name, integer transformation:
    displacement in dbu, angle, mirror, magnification) must match.
Prints a summary and the details of every differing cell (layers with differences and the XOR pieces,
in um, cell-local).  Exit code 0 if every REF cell has an identical same-named TEST cell."""
import sys
import klayout.db as kdb

args = sys.argv[1:]
maxd = 20
if '--max-detail' in args:
    i = args.index('--max-detail'); maxd = int(args[i + 1]); del args[i:i + 2]
ref_path, test_path = args[0], args[1]
R, T = kdb.Layout(), kdb.Layout()
R.read(ref_path); T.read(test_path)
print('REF ', ref_path, 'cells', R.cells(), 'dbu', R.dbu, 'top cells', [c.name for c in R.top_cells()])
print('TEST', test_path, 'cells', T.cells(), 'dbu', T.dbu, 'top cells', [c.name for c in T.top_cells()])
assert abs(R.dbu - T.dbu) < 1e-12, 'dbu differs: coordinates are compared in database units'

rlay = {(R.get_info(li).layer, R.get_info(li).datatype): li for li in R.layer_indexes()}
tlay = {(T.get_info(li).layer, T.get_info(li).datatype): li for li in T.layer_indexes()}


def own_layers(ly, lay, cell):
    return {k for k, li in lay.items() if not cell.shapes(li).is_empty()}


def texts(ly, lay, cell):
    out, pres = [], []
    for k, li in lay.items():
        for s in cell.shapes(li).each(kdb.Shapes.STexts):
            t = s.text
            out.append((k, t.string, t.trans.disp.x, t.trans.disp.y, t.trans.rot, t.trans.is_mirror()))
            pres.append((k, t.string, t.trans.disp.x, t.trans.disp.y, t.size, t.font, int(t.halign), int(t.valign)))
    return sorted(out), sorted(pres)


def insts(ly, cell):
    out, narr = [], 0
    for inst in cell.each_inst():
        nm = ly.cell(inst.cell_index).name
        ca = inst.cell_inst
        if ca.is_regular_array():
            narr += 1
        for t in ca.each_cplx_trans():
            out.append((nm, t.disp.x, t.disp.y, round(t.angle, 6), t.is_mirror(), round(t.mag, 9)))
    return sorted(out), narr


def shape_type_counts(cell, lay):
    c = {'box': 0, 'polygon': 0, 'path': 0, 'text': 0, 'other': 0}
    for li in lay.values():
        for s in cell.shapes(li).each():
            if s.is_box(): c['box'] += 1
            elif s.is_polygon() or s.is_simple_polygon(): c['polygon'] += 1
            elif s.is_path(): c['path'] += 1
            elif s.is_text(): c['text'] += 1
            else: c['other'] += 1
    return c


n_same, n_diff, n_missing, n_repr = 0, 0, 0, 0
details = []
for ci in range(R.cells()):
    rc = R.cell(ci)
    tc = T.cell(rc.name)
    if tc is None:
        n_missing += 1
        details.append((rc.name, ['MISSING in TEST']))
        continue
    problems = []
    lr, lt = own_layers(R, rlay, rc), own_layers(T, tlay, tc)
    for k in sorted(lr | lt):
        ra = kdb.Region(rc.shapes(rlay[k])) if k in lr else kdb.Region()
        tb = kdb.Region(tc.shapes(tlay[k])) if k in lt else kdb.Region()
        ra.merge(); tb.merge()
        x = ra ^ tb
        if not x.is_empty():
            only_t, only_r = (tb - ra), (ra - tb)
            problems.append('layer %d/%d: XOR %d piece(s), area %.6f um2; only-in-TEST %d piece(s), only-in-REF %d piece(s)' % (
                k[0], k[1], x.count(), x.area() * R.dbu ** 2, only_t.count(), only_r.count()))
            for p in list(only_t.each())[:maxd]:
                problems.append('     only in TEST: %s' % p.to_dtype(R.dbu))
            for p in list(only_r.each())[:maxd]:
                problems.append('     only in REF : %s' % p.to_dtype(R.dbu))
        elif (k in lr) != (k in lt):
            problems.append('layer %d/%d: shapes in only one cell but zero merged area (degenerate)' % k)
    tr, pr = texts(R, rlay, rc)
    tt, pt = texts(T, tlay, tc)
    if tr != tt:
        problems.append('texts differ: REF %d, TEST %d, only-in-REF %s, only-in-TEST %s' % (
            len(tr), len(tt), [x for x in tr if x not in tt][:maxd], [x for x in tt if x not in tr][:maxd]))
    ir, ar = insts(R, rc)
    it, at = insts(T, tc)
    if ir != it:
        sr, st = set(ir), set(it)
        problems.append('child instances differ: REF %d placements, TEST %d; only-in-REF %s; only-in-TEST %s' % (
            len(ir), len(it), sorted(sr - st)[:maxd], sorted(st - sr)[:maxd]))
    if problems:
        n_diff += 1
        details.append((rc.name, problems))
    else:
        n_same += 1
        # representation-only differences (not counted): arrays vs single refs, shape types, text presentation
        notes = []
        if ar != at:
            notes.append('instance arrays REF %d vs TEST %d (same placements)' % (ar, at))
        if pr != pt:
            notes.append('text presentation (size/font/alignment) differs')
        cr, ct = shape_type_counts(rc, rlay), shape_type_counts(tc, tlay)
        if cr != ct:
            notes.append('shape-type counts REF %s vs TEST %s (same merged geometry)' % (cr, ct))
        if notes:
            n_repr += 1
            if n_repr <= maxd:
                print('note (identical geometry) %s: %s' % (rc.name, '; '.join(notes)))

print('\nREF cells compared: %d' % R.cells())
print('  identical in TEST          : %d' % n_same)
print('  differing in TEST          : %d' % n_diff)
print('  missing in TEST            : %d' % n_missing)
print('  identical but stored differently (arrays/shape types/text presentation): %d' % n_repr)
for nm, pl in details:
    print('\nDIFF cell %s' % nm)
    for p in pl:
        print('   ', p)
sys.exit(0 if n_diff == 0 and n_missing == 0 else 1)

"""Lane C, check C3: submission invariants of two A56 GDS files (main vs patched), side by side.
Usage (container): python3 c3_invariants.py MAIN.gds PATCHED.gds
For each file: GDS LIBNAME / UNITS / BGNLIB time stamps / structure names (raw records, no KLayout),
then with KLayout: dbu, meta info, top cells, cell count, the SRAM cell (exists once, is hierarchical,
how many instances and where), the PR boundary 0/0 in the top cell, every text label in the top cell
(count + full content), every instance in the top cell.  Prints one line per invariant with both
values and SAME/DIFFERENT."""
import sys, struct, hashlib
import klayout.db as kdb

TOP = 'dla_engine_chip'
SRAM = 'gf180mcu_ocd_ip_sram__sram256x8m8wm1'


def raw_header(path):
    """LIBNAME, UNITS, BGNLIB stamps and the list of STRNAMEs straight from the GDS records."""
    b = open(path, 'rb').read()
    i, out, strn = 0, {}, []
    while i < len(b):
        n, rt, dt = struct.unpack('>HBB', b[i:i + 4])
        p = b[i + 4:i + n]
        if rt == 0x01:
            out['BGNLIB'] = struct.unpack('>12h', p)
        elif rt == 0x02:
            out['LIBNAME'] = p.rstrip(b'\0').decode('ascii', 'replace')
        elif rt == 0x03:
            out['UNITS_hex'] = p.hex()
        elif rt == 0x06:
            strn.append(p.rstrip(b'\0').decode('ascii', 'replace'))
        elif rt == 0x04:
            break
        i += n
    out['structures'] = len(strn)
    out['duplicate_structure_names'] = sorted({s for s in strn if strn.count(s) > 1}) if len(strn) < 5000 else 'skipped'
    out['ypredec1_structures'] = strn.count('ypredec1_3v256x8m81')
    out['structure_names_sha256'] = hashlib.sha256('\n'.join(sorted(strn)).encode()).hexdigest()[:16]
    return out


def kinfo(path):
    ly = kdb.Layout()
    ly.read(path)
    d = {}
    d['dbu'] = ly.dbu
    d['meta_info'] = sorted((m.name, str(m.value)) for m in ly.each_meta_info())
    d['top_cells'] = sorted(c.name for c in ly.top_cells())
    d['cell_count'] = ly.cells()
    d['cell_names_sha256'] = hashlib.sha256('\n'.join(sorted(ly.cell(i).name for i in range(ly.cells()))).encode()).hexdigest()[:16]
    top = ly.cell(TOP)
    # PR boundary 0/0 in the top cell (own shapes)
    li0 = ly.find_layer(0, 0)
    d['PR_boundary_0/0_top_cell_shapes'] = sorted(str(s.dbox if s.is_box() else s.dpolygon) for s in top.shapes(li0).each()) if li0 is not None else []
    # text labels in the top cell, all layers
    texts = []
    for li in ly.layer_indexes():
        inf = ly.get_info(li)
        for s in top.shapes(li).each(kdb.Shapes.STexts):
            t = s.dtext
            texts.append((inf.layer, inf.datatype, t.string, str(t.trans), round(t.size, 4), t.font, int(t.halign), int(t.valign)))
    texts.sort()
    d['top_text_count'] = len(texts)
    per_layer = {}
    for t in texts:
        per_layer[(t[0], t[1])] = per_layer.get((t[0], t[1]), 0) + 1
    d['top_text_count_per_layer'] = sorted(per_layer.items())
    d['top_texts_sha256'] = hashlib.sha256(repr(texts).encode()).hexdigest()[:16]
    d['_texts'] = texts
    # instances in the top cell
    insts = []
    for inst in top.each_inst():
        arr = inst.is_regular_array()
        insts.append((ly.cell(inst.cell_index).name, str(inst.dcplx_trans), arr, (inst.na, inst.nb, str(inst.da), str(inst.db)) if arr else ''))
    insts.sort()
    d['top_instance_count'] = len(insts)
    d['top_instances_sha256'] = hashlib.sha256(repr(insts).encode()).hexdigest()[:16]
    d['_insts'] = insts
    # the SRAM: one cell, hierarchical, placed 8 times in the top cell
    sc = ly.cell(SRAM)
    if sc is None:
        d['SRAM_cell'] = 'MISSING'
    else:
        d['SRAM_cell'] = 'present'
        d['SRAM_cells_with_that_name'] = sum(1 for i in range(ly.cells()) if ly.cell(i).name == SRAM)
        d['SRAM_child_instances(direct)'] = sc.child_instances()
        d['SRAM_called_cells(recursive)'] = len(sc.called_cells())
        d['SRAM_parent_cells'] = sorted(ly.cell(ci).name for ci in sc.each_parent_cell())
        si = [x for x in insts if x[0] == SRAM]
        d['SRAM_instances_in_top'] = len(si)
        d['SRAM_instance_trans'] = [x[1] for x in si]
        d['SRAM_instance_bbox_lower_left_um'] = sorted((round(inst.dbbox().left, 3), round(inst.dbbox().bottom, 3)) for inst in top.each_inst() if inst.cell_index == sc.cell_index())
        d['SRAM_bbox_um(cell-local)'] = str(sc.dbbox())
        # flat count of SRAM placements anywhere in the hierarchy
        it = top.begin_instances_rec()
        n = 0
        while not it.at_end():
            if it.inst_cell().cell_index() == sc.cell_index():
                n += 1
            it.next()
        d['SRAM_placements_flat(whole hierarchy)'] = n
    return d


paths = sys.argv[1:3]
R = [raw_header(p) for p in paths]
K = [kinfo(p) for p in paths]
print('A =', paths[0])
print('B =', paths[1])
allsame = True
for src, (a, b) in (('raw', R), ('klayout', K)):
    for k in a:
        if k.startswith('_'):
            continue
        same = a[k] == b[k]
        allsame &= same
        va, vb = a[k], b[k]
        if va == vb:
            print('[%s] %-40s SAME       %s' % (src, k, va))
        else:
            print('[%s] %-40s DIFFERENT  A=%s  B=%s' % (src, k, va, vb))
# full lists, so the record shows the content
ka = K[0]
print('\ntop-cell text labels of A (%d), first 12 and last 3 of the sorted list:' % len(ka['_texts']))
for t in ka['_texts'][:12] + [('...',)] + ka['_texts'][-3:]:
    print('   ', t)
print('text list A == B:', K[0]['_texts'] == K[1]['_texts'])
cnt = {}
for x in ka['_insts']:
    cnt[x[0]] = cnt.get(x[0], 0) + 1
print('\ntop-cell instances of A: %d in total, %d distinct cells; the 10 most used cells:' % (len(ka['_insts']), len(cnt)))
for nm, c in sorted(cnt.items(), key=lambda kv: -kv[1])[:10]:
    print('    %6d  %s' % (c, nm))
print('top-cell instances of cells placed at most 8 times (macros, IP):')
for x in ka['_insts']:
    if cnt[x[0]] <= 8:
        print('   ', x)
print('instance list A == B:', K[0]['_insts'] == K[1]['_insts'])
print('\nALL INVARIANTS IDENTICAL:', allsame and K[0]['_texts'] == K[1]['_texts'] and K[0]['_insts'] == K[1]['_insts'])

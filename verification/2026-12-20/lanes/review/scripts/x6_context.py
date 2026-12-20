"""x6_context.py A56.gds : (a) which SRAM / predecoder cells exist in A56; (b) for every placement of the SRAM, shapes that
do NOT come from the SRAM cell in a window = the fixed N-well island bbox + 5 um (layers that matter for wells/LU);
(c) the added N-well seen through each placement (flattened, A56 coordinates)."""
import sys, re, klayout.db as kdb
ly = kdb.Layout(); ly.read(sys.argv[1]); dbu = ly.dbu
tops = [c.name for c in ly.top_cells()]
top = ly.top_cell()
print(f"top cells: {tops}; cells: {ly.cells()}")
pat = re.compile(r'(sram|ypredec|xpredec|3v\d+x\d+m\d+)', re.I)
names = sorted(c.name for c in ly.each_cell())
sizes = sorted({m.group(0) for n in names for m in [re.search(r'3v(\d+x\d+)m81', n)] if m})
print(f"SRAM-family cell-name size tags: {sizes}")
print(f"cells named like an OCD SRAM top: {[n for n in names if n.startswith('gf180mcu_ocd_ip_sram__')]}")
print(f"predecoder cells: {[n for n in names if 'predec' in n]}")
sram = ly.cell("gf180mcu_ocd_ip_sram__sram256x8m8wm1")
insts = [i for i in top.each_inst() if i.cell_index == sram.cell_index()]
print(f"SRAM placements in top: {len(insts)}; total instances of the SRAM anywhere: {sram.parent_cells()} parent cell(s)")
# direct child cells of the top that are macros (non std-cell)
from collections import Counter
cc = Counter(ly.cell(i.cell_index).name for i in top.each_inst() if not ly.cell(i.cell_index).name.startswith('gf180mcu_as_sc_mcu7t3v3__'))
print(f"top-level non-std-cell instances: {dict(cc)}")
LAY = {"NWELL":(21,0),"DNWELL":(12,0),"COMP":(22,0),"POLY2":(30,0),"PPLUS":(31,0),"NPLUS":(32,0),"LVPWELL":(204,0),
       "DUALGATE":(55,0),"NAT":(5,0),"CONTACT":(33,0),"METAL1":(34,0),"PR_bndry":(0,0)}
isl = kdb.DBox(102.795, 33.355, 145.465, 44.89).enlarged(kdb.DVector(5, 5))
gaps = [kdb.DBox(122.025, 37.025, 145.07, 38.41), kdb.DBox(122.025, 40.005, 145.07, 41.34)]
for inst in sorted(insts, key=lambda i: (i.dcplx_trans.disp.y, i.dcplx_trans.disp.x)):
    t = inst.dcplx_trans
    w = t * isl
    out = []
    for nm, (l, d) in LAY.items():
        li = ly.find_layer(l, d)
        if li is None: continue
        it = top.begin_shapes_rec_touching(li, w)
        it.unselect_cells([sram.cell_index()])
        n = 0
        while not it.at_end():
            n += 1; it.next()
        if n: out.append(f"{nm}:{n}")
    nwli = ly.find_layer(21, 0)
    g = kdb.Region(top.begin_shapes_rec_touching(nwli, w))
    covered = all((kdb.Region((t * gb).to_itype(dbu)) - g).is_empty() for gb in gaps)
    print(f"  SRAM @ {t.disp} rot {t.angle} mirror {t.is_mirror()}: non-SRAM shapes in island window {w}: "
          f"{', '.join(out) if out else 'none'} | both gaps fully N-well in flattened A56: {covered}")

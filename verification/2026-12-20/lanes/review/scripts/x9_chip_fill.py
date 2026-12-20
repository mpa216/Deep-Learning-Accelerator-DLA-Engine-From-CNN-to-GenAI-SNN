"""x9_chip_fill.py CHIP.gds : in the organizers' chip, for each of A56's 8 SRAM placements, list the shapes that do NOT come
from the A56 SRAM cell inside the fixed-island window (SRAM-local (102.795,33.355;145.465,44.89) + 5 um), per layer and source,
and whether any of them overlaps the two N-well gaps that PR #6 fills."""
import sys, klayout.db as kdb
ly = kdb.Layout(); ly.read(sys.argv[1]); top = ly.top_cell(); dbu = ly.dbu
sram = [c for c in ly.each_cell() if c.name.endswith("gf180mcu_ocd_ip_sram__sram256x8m8wm1")]
print("SRAM cells in chip:", [c.name for c in sram])
isl = kdb.DBox(102.795, 33.355, 145.465, 44.89).enlarged(kdb.DVector(5, 5))
gaps = [kdb.DBox(122.025, 37.025, 145.07, 38.41), kdb.DBox(122.025, 40.005, 145.07, 41.34)]
for sc in sram:
    # all placements of this SRAM cell in top coordinates
    it = kdb.RecursiveInstanceIterator(ly, top); it.targets = [sc.cell_index()]
    pls = []
    while not it.at_end():
        pls.append(it.dtrans() * it.inst_dtrans()); it.next()
    pls = [p for p in pls if p is not None]
    print(f"{sc.name}: {len(pls)} placements")
    for t in pls:
        w = t * isl
        stats = {}; ingap = 0
        gw = [ (t * g) for g in gaps ]
        for li in ly.layer_indexes():
            info = ly.get_info(li)
            si = top.begin_shapes_rec_touching(li, w); si.unselect_cells([sc.cell_index()])
            while not si.at_end():
                path = [ly.cell(e.cell_inst().cell_index).name for e in si.path()]
                src = "/".join(path[:2]) if path else top.name
                stats[(str(info), src[:50])] = stats.get((str(info), src[:50]), 0) + 1
                b = (si.shape().dbbox().transformed(si.dtrans()) if hasattr(si, "dtrans") else None)
                if b is not None and info.layer in (21, 22, 30, 31, 32, 12, 204, 55, 5) and any(b.overlaps(g) for g in gw):
                    ingap += 1
                si.next()
        rel = {k: v for k, v in stats.items() if k[0].split('/')[0] in ('21', '22', '30', '31', '32', '12', '204', '55', '5', '33')}
        print(f"  placement disp {t.disp} mirror {t.is_mirror()} rot {t.angle}: non-SRAM well/diff/poly/contact shapes in window: "
              f"{rel if rel else 'none'}; other layers: {sorted(set(k[0] for k in stats) - set(k[0] for k in rel))}; "
              f"well/diff/poly shapes overlapping the gaps: {ingap}")

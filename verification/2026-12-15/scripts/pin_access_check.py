"""Would swapping std-cell layouts (old -> new) in a routed GDS keep every routing connection?
usage: python3 pin_access_check.py <design.gds> <top> <new_lib.gds> cell1 [cell2 ...]
For every instance of each cell in <top>, the top-level Metal1/Via1 shapes overlapping the instance are taken into
cell coordinates and compared with the Metal1 islands (nets) of the old cell (from design.gds) and the new cell."""
import sys, klayout.db as db
M1, M1LBL, V1 = (34, 0), (34, 10), (35, 0)
SPACE = 230  # Metal1 min spacing (dbu = 1 nm): 0.23 um
def islands(ly, cell):
    li = ly.layer(*M1); lt = ly.layer(*M1LBL)
    reg = db.Region(cell.begin_shapes_rec(li)).merged()
    texts = [(s.text_string, s.text_pos) for s in cell.shapes(lt).each() if s.is_text()]
    out = []
    for p in reg.each():
        names = sorted({t for t, pos in texts if p.inside(db.Point(pos.x, pos.y)) or p.bbox().contains(db.Point(pos.x, pos.y)) and db.Region(p).interacting(db.Region(db.Box(pos.x - 1, pos.y - 1, pos.x + 1, pos.y + 1))).count()})
        out.append(("/".join(names) if names else "internal", db.Region(p)))
    return out
design, top_name, newlib = sys.argv[1:4]
cells = sys.argv[4:]
L = db.Layout(); L.read(design)
N = db.Layout(); N.read(newlib)
top = L.cell(top_name)
lm1, lv1 = L.layer(*M1), L.layer(*V1)
def routing(li):
    # routing = shapes of the top cell itself + shapes inside via cells (VIA_*), never std cells or macros
    it = db.RecursiveShapeIterator(L, top, li)
    it.unselect_all_cells()
    it.select_cells("VIA_*")
    it.select_cells(top_name)
    return db.Region(it)
top_m1 = routing(lm1)
top_v1 = routing(lv1)
print(f"top-level Metal1 polygons {top_m1.count()}, Via1 {top_v1.count()}")
grand = {"inst": 0, "short": 0, "open": 0, "space": 0}
for cname in cells:
    oc, nc = L.cell(cname), N.cell(cname)
    old_isl, new_isl = islands(L, oc), islands(N, nc)
    print(f"\n### {cname}: old islands {[n for n, _ in old_isl]}  new islands {[n for n, _ in new_isl]}")
    insts = [i for i in top.each_inst() if i.cell_index == oc.cell_index()]
    stats = {"inst": len(insts), "via_on": {}, "m1_on": {}, "short": [], "open": [], "space": []}
    for inst in insts:
        t = inst.trans if not inst.is_complex() else None
        it = inst.cplx_trans if inst.is_complex() else db.ICplxTrans(inst.trans)
        bb = oc.bbox().transformed(it)
        inv = it.inverted()
        m1 = top_m1.interacting(db.Region(bb)).transformed(inv) & db.Region(oc.bbox())
        v1 = top_v1.interacting(db.Region(bb)).transformed(inv) & db.Region(oc.bbox())
        for kind, reg in (("via", v1), ("m1", m1)):
            for p in reg.merged().each():
                pr = db.Region(p)
                old_nets = sorted({n for n, r in old_isl if not (r & pr).is_empty()})
                new_nets = sorted({n for n, r in new_isl if not (r & pr).is_empty()})
                key = ",".join(old_nets) or "-"
                d = stats["via_on" if kind == "via" else "m1_on"]; d[key] = d.get(key, 0) + 1
                if kind == "via" and old_nets and not set(old_nets) <= set(new_nets):
                    stats["open"].append((inst.dcplx_trans.disp, kind, old_nets, new_nets))
                if set(new_nets) - set(old_nets):
                    stats["short"].append((inst.dcplx_trans.disp, kind, old_nets, new_nets))
                # spacing to other-net islands of the new cell (only for shapes that belong to one net):
                # exact Euclidean edge-to-edge distance below the Metal1 minimum space
                if kind == "m1":
                    bad = sorted({n for n, r in new_isl if n not in old_nets
                                  and pr.separation_check(r, SPACE, False, db.Metrics.Euclidian).count() > 0})
                    if bad and old_nets:
                        stats["space"].append((inst.dcplx_trans.disp, old_nets, bad))
    print(f"instances {stats['inst']}")
    print(f"  Via1 cuts by old net they land on:   {stats['via_on']}")
    print(f"  Metal1 routing pieces by old net:    {stats['m1_on']}")
    for k in ("short", "open", "space"):
        print(f"  {k}: {len(stats[k])}" + (f"  e.g. {stats[k][:3]}" if stats[k] else ""))
        grand[k] += len(stats[k])
    grand["inst"] += stats["inst"]
print("\nTOTAL", grand)

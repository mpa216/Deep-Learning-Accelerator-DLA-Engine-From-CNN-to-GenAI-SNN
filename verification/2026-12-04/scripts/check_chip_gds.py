#!/usr/bin/env python3
"""Check A56 inside a chip-level integration GDS from the organizers (e.g. SSCS_2026_09.v8.gds).

    python3 verification/2026-12-04/scripts/check_chip_gds.py <chip.gds> [<our gds>]      (inside apic_headless)

Reports, expected next to actual where there is an expectation:
  1. the chip: top cell, die extent, PR boundary, the blocks placed in it
  2. A56: which cell it is, where it sits, its PR boundary, whether it is our CURRENT layout (LVDS macros, size)
  3. cell by cell against our gds/dla_engine_chip.gds: same-named cells with different content (a merge can
     silently replace one team's cell with another team's cell of the same name)
  4. the device marker layers of the whole chip, per block (what the chip's configuration form must cover)
"""
import sys
from collections import Counter, defaultdict
from pathlib import Path

import klayout.db as kdb

ROOT = Path(__file__).resolve().parents[3]
OURS = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "gds/dla_engine_chip.gds"
OUR_TOP = "dla_engine_chip"
DEVICE_LAYERS = {
    (55, 0): "Dualgate (5/6 V oxide)", (5, 0): "NAT (native)", (12, 0): "DNWELL", (62, 0): "Resistor (hi-R poly)",
    (110, 5): "RES_MK", (49, 0): "SAB", (117, 5): "CAP_MK (MIM)", (75, 0): "FuseTop (MIM top plate)",
    (166, 5): "MOS_CAP_MK", (115, 5): "DIODE_MK", (24, 5): "ESD_MK", (241, 0): "Schottky", (178, 0): "ZENER",
    (118, 5): "LVS_BJT", (226, 0): "LDMOS", (220, 0): "POLYFUSE", (151, 5): "IND_MK", (108, 5): "SramCore",
    (227, 0): "FHRES", (123, 5): "HVPOLYRS", (112, 1): "V5_XTOR",
}


def um(v, dbu):
    return round(v * dbu, 3)


def box_um(b, dbu):
    return (um(b.left, dbu), um(b.bottom, dbu), um(b.right, dbu), um(b.top, dbu))


def placements(ly, ci, top_ci):
    """All transformations of cell ci in the top cell's coordinates (walks parent instances)."""
    out = []

    def walk(c, t):
        if c == top_ci:
            out.append(t)
            return
        for pi in ly.cell(c).each_parent_inst():
            inst = pi.child_inst()
            # ia maps the child into the parent: apply t (original cell -> child) first, then ia
            for ia in inst.cell_inst.each_cplx_trans():
                walk(pi.parent_cell_index(), ia * t)

    walk(ci, kdb.ICplxTrans())
    return out


def signature(ly, c, mapname=lambda n: n):
    """Cheap content signature of ONE cell (not its children): per layer the shape count and bbox, plus the
    sorted list of instances (child name, mapped back to our naming, + transformation)."""
    sig = []
    for li in ly.layer_indexes():
        s = c.shapes(li)
        if not s.is_empty():
            info = ly.get_info(li)
            sig.append((info.layer, info.datatype, s.size(), str(c.bbox(li))))
    inst = sorted((mapname(ly.cell(i.cell_index).name), str(i.cplx_trans), i.cell_inst.size()) for i in c.each_inst())
    return (tuple(sorted(sig)), tuple(inst))


def main():
    chip_path = sys.argv[1]
    C = kdb.Layout()
    C.read(chip_path)
    dbu = C.dbu
    tops = C.top_cells()
    print(f"== 1. chip {Path(chip_path).name}: dbu {dbu} um, {C.cells()} cells, top cell(s): "
          f"{', '.join(t.name for t in tops)}")
    top = max(tops, key=lambda t: t.bbox().area())
    pr = C.find_layer(0, 0)
    print(f"   top '{top.name}': extent {box_um(top.bbox(), dbu)} um "
          f"({um(top.bbox().width(), dbu)} x {um(top.bbox().height(), dbu)})")
    if pr is not None:
        print(f"   PR_bndry (0/0) shapes in the top cell: {[box_um(s.bbox(), dbu) for s in top.shapes(pr).each()]}")
    kids = Counter()
    first = {}
    for inst in top.each_inst():
        name = C.cell(inst.cell_index).name
        kids[name] += inst.cell_inst.size()
        first.setdefault(name, inst)
    big = sorted(((n, k) for n, k in kids.items()), key=lambda x: -C.cell(first[x[0]].cell_index).bbox().area())
    print(f"   {sum(kids.values())} instances of {len(kids)} cells in the top; the 15 largest:")
    for n, k in big[:15]:
        inst = first[n]
        b = inst.bbox()
        print(f"     {n:42s} x{k:<4d} at {box_um(b, dbu)}  ({um(b.width(), dbu)} x {um(b.height(), dbu)})")

    # ---- 2. find A56: the integration renames our top to A56_<top> and every sub-cell to A56__<name>
    a56 = next((c for c in C.each_cell() if c.name == OUR_TOP or c.name.endswith("_" + OUR_TOP)), None)
    if a56 is None:
        print("\n== 2. A56 not found")
        return
    team = a56.name[:-len(OUR_TOP)].rstrip("_")
    sub_prefix = f"{team}__" if team else ""

    def to_ours(name):
        if name == a56.name:
            return OUR_TOP
        return name[len(sub_prefix):] if sub_prefix and name.startswith(sub_prefix) else name

    called = {to_ours(C.cell(ci).name) for ci in a56.called_cells()}
    print(f"\n== 2. A56 = cell '{a56.name}' (sub-cells renamed '{sub_prefix}<name>')")
    pl = placements(C, a56.cell_index(), top.cell_index())
    print(f"   cell '{a56.name}': {len(pl)} placement(s): " +
          "; ".join(f"origin ({um(t.disp.x, dbu)}, {um(t.disp.y, dbu)}) rot {t.angle:g} mirror {t.is_mirror()}"
                    for t in pl))
    a_pr = [box_um(s.bbox(), dbu) for s in a56.shapes(pr).each()] if pr is not None else []
    print(f"   its PR_bndry: {a_pr}   expected for the current layout: [(0.0, 0.0, 1620.0, 1110.0)]")
    print(f"   its extent: {box_um(a56.bbox(), dbu)}")
    lv = [n for n in ("lvds_rx_x3", "a56_sec_esd") if n in called]
    print(f"   LVDS macros inside: {lv or 'none'}   expected: ['lvds_rx_x3', 'a56_sec_esd']")
    labels = set()
    for li in C.layer_indexes():
        for s in a56.shapes(li).each():
            if s.is_text():
                labels.add(s.text_string)
    print(f"   top-level labels: {len(labels)}; LVDS_* labels: {sorted(l for l in labels if l.startswith('LVDS'))}")
    current = bool(lv) and a_pr == [(0.0, 0.0, 1620.0, 1110.0)]
    print(f"   VERDICT: {'our CURRENT layout (LVDS, 1620 x 1110)' if current else 'NOT our current layout'}")
    # what reaches furthest right inside the A56 cell (diagnoses an unexpected width)
    far = []
    for li in C.layer_indexes():
        b = a56.bbox(li) if hasattr(a56, "bbox") else a56.bbox_per_layer(li)
        if not b.empty():
            far.append((b.right, f"{C.get_info(li).layer}/{C.get_info(li).datatype}"))
    far.sort(reverse=True)
    print(f"   layers reaching furthest right (x um): {[(um(x, dbu), l) for x, l in far[:4]]}")

    # ---- 2b. blocks next to A56: overlaps now, and where our CURRENT outline (0,0)-(1620,1110) would land
    parent = C.cell(next(a56.each_parent_cell()))
    blocks2 = []
    for inst in parent.each_inst():
        c = C.cell(inst.cell_index)
        if c.name[:1] == "A" and c.name[1:3].isdigit():
            blocks2.append((c.name, inst.bbox()))
    t56 = pl[0] if pl else kdb.ICplxTrans()
    mine_now = (kdb.Box(0, 0, int(round(1620 / dbu)), int(round(1110 / dbu)))).transformed(t56)
    print(f"\n== 2b. project blocks in '{parent.name}': " +
          "; ".join(f"{n} {box_um(b, dbu)}" for n, b in blocks2))
    for i, (n1, b1) in enumerate(blocks2):
        for n2, b2 in blocks2[i + 1:]:
            ov = b1 & b2
            if not ov.empty() and ov.area() > 0:
                print(f"   OVERLAP {n1} / {n2}: {um(ov.width(), dbu)} x {um(ov.height(), dbu)} um at {box_um(ov, dbu)}")
    for n, b in blocks2:
        if n == a56.name:
            continue
        ov = mine_now & b
        if not ov.empty() and ov.area() > 0:
            print(f"   current A56 outline would OVERLAP {n}: {um(ov.width(), dbu)} x {um(ov.height(), dbu)} um")
        else:
            dx = max(b.left - mine_now.right, mine_now.left - b.right, 0)
            dy = max(b.bottom - mine_now.top, mine_now.bottom - b.top, 0)
            print(f"   current A56 outline {box_um(mine_now, dbu)} vs {n}: clear (gap x {um(dx, dbu)}, y {um(dy, dbu)} um)")

    # ---- 3. cell by cell against ours (chip names mapped back with to_ours)
    O = kdb.Layout()
    O.read(str(OURS))
    otop = O.cell(OUR_TOP)
    ours = {O.cell(ci).name for ci in otop.called_cells()} | {OUR_TOP}
    chip_by_ours = {to_ours(C.cell(ci).name): C.cell(ci) for ci in list(a56.called_cells()) + [a56.cell_index()]}
    missing = sorted(ours - set(chip_by_ours))
    extra = sorted(set(chip_by_ours) - ours)
    diff = []
    for name in sorted(ours & set(chip_by_ours)):
        if signature(O, O.cell(name)) != signature(C, chip_by_ours[name], to_ours):
            diff.append(name)
    print(f"\n== 3. our {len(ours)} cells vs A56 in the chip: {len(ours & set(chip_by_ours))} present, "
          f"{len(missing)} missing, {len(extra)} only in the chip, {len(diff)} with different content "
          f"(expected 0 / 0 / 0 for the current layout)")
    if missing:
        print(f"   missing: {', '.join(missing[:12])}{' ...' if len(missing) > 12 else ''}")
    if extra:
        print(f"   only in the chip: {', '.join(extra[:12])}{' ...' if len(extra) > 12 else ''}")
    if diff:
        print(f"   different: {', '.join(diff[:15])}{' ...' if len(diff) > 15 else ''}")

    # ---- 3b. GDS layers our current layout uses that the chip does not have at all (new mask / device types)
    def layer_set(ly, cells):
        out = set()
        for li in ly.layer_indexes():
            if any(not ly.cell(ci).shapes(li).is_empty() for ci in cells):
                out.add((ly.get_info(li).layer, ly.get_info(li).datatype))
        return out

    ours_l = layer_set(O, list(otop.called_cells()) + [otop.cell_index()])
    chip_l = layer_set(C, [c.cell_index() for c in C.each_cell()])
    new = sorted(ours_l - chip_l)
    print(f"\n== 3b. layers in our current layout but nowhere in this chip: "
          f"{[f'{l}/{d} ' + DEVICE_LAYERS.get((l, d), '') for l, d in new] or 'none'}")

    # ---- 4. device marker layers per top-level block
    blocks = {}
    for inst in top.each_inst():
        c = C.cell(inst.cell_index)
        if c.name not in blocks:
            blocks[c.name] = set(c.called_cells()) | {c.cell_index()}
    print("\n== 4. device marker layers in the chip, and which top-level cells carry them")
    for key, desc in DEVICE_LAYERS.items():
        li = C.find_layer(*key)
        if li is None:
            continue
        holders = {c.cell_index() for c in C.each_cell() if not c.shapes(li).is_empty()}
        if not holders:
            continue
        owners = sorted(n for n, cells in blocks.items() if holders & cells)
        print(f"   {key[0]}/{key[1]} {desc}: {', '.join(owners[:8])}{' ...' if len(owners) > 8 else ''}")


if __name__ == "__main__":
    main()

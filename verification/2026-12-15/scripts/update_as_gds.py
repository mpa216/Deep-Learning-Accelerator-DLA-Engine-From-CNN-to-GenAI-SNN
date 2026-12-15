#!/usr/bin/env python3
"""GDS half of update_as_cells.py: copy the named cells' layouts from the upstream library GDS into our snapshot's
per-cell GDS files (gds/<LIB>__<cell>.gds, one cell each, libname = cell name) and into our merged GDS
(<LIB>__merged.gds: the same cell replaced in place, every other cell untouched), then check both by XOR.

usage (KLayout Python, e.g. inside apic_headless):
  python3 update_as_gds.py <upstream merged gds> <our libs.ref/gf180mcu_as_sc_mcu7t3v3> cell...
"""
import sys
from pathlib import Path

import klayout.db as db

LIB = "gf180mcu_as_sc_mcu7t3v3"


def xor_count(ly_a, cell_a, ly_b, cell_b):
    """Number of XOR polygons between two cells (all layers, flat), plus text-label differences."""
    n = 0
    layers = {(i.layer, i.datatype) for ly in (ly_a, ly_b) for i in (ly.get_info(li) for li in ly.layer_indexes())}
    for ld in sorted(layers):
        ra = db.Region(cell_a.begin_shapes_rec(ly_a.layer(*ld)))
        rb = db.Region(cell_b.begin_shapes_rec(ly_b.layer(*ld)))
        n += (ra ^ rb).count()
        ta = sorted((t.text_string, t.text_pos.x, t.text_pos.y) for t in cell_a.shapes(ly_a.layer(*ld)).each() if t.is_text())
        tb = sorted((t.text_string, t.text_pos.x, t.text_pos.y) for t in cell_b.shapes(ly_b.layer(*ld)).each() if t.is_text())
        n += 0 if ta == tb else 1
    return n


def main():
    up_gds, our_dir, cells = sys.argv[1], Path(sys.argv[2]), sys.argv[3:]
    up = db.Layout()
    up.read(up_gds)
    # per-cell files
    for c in cells:
        name = f"{LIB}__{c}"
        src = up.cell(name)
        assert src is not None and src.child_cells() == 0, name
        out = db.Layout()
        out.dbu = up.dbu
        out.create_cell(name).copy_tree(src)
        opt = db.SaveLayoutOptions()
        opt.format = "GDS2"
        opt.libname = name
        path = our_dir / "gds" / f"{name}.gds"
        out.write(str(path), opt)
        chk = db.Layout()
        chk.read(str(path))
        print(f"per-cell {path.name}: written, XOR vs upstream = {xor_count(chk, chk.cell(name), up, src)}")
    # merged file
    mpath = our_dir / f"{LIB}__merged.gds"
    before = db.Layout()
    before.read(str(mpath))
    merged = db.Layout()
    merged.read(str(mpath))
    libname = merged.meta_info_value("libname") or f"{LIB}__and2_2"
    for c in cells:
        name = f"{LIB}__{c}"
        tgt = merged.cell(name)
        assert tgt is not None and tgt.child_cells() == 0, name
        tgt.clear()
        tgt.copy_tree(up.cell(name))
    opt = db.SaveLayoutOptions()
    opt.format = "GDS2"
    opt.libname = libname
    merged.write(str(mpath), opt)
    after = db.Layout()
    after.read(str(mpath))
    changed, unchanged = [], 0
    for cell in before.each_cell():
        x = xor_count(before, cell, after, after.cell(cell.name))
        if x:
            changed.append(cell.name)
        else:
            unchanged += 1
    print(f"merged {mpath.name}: {after.cells()} cells (was {before.cells()}); changed {changed}; unchanged {unchanged}")
    for c in cells:
        name = f"{LIB}__{c}"
        print(f"  merged {c} XOR vs upstream = {xor_count(after, after.cell(name), up, up.cell(name))}")


if __name__ == "__main__":
    main()

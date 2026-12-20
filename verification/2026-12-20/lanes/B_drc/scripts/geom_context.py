#!/usr/bin/env python3
"""Lane B (B3 evidence): geometric context of the two PR #6 NWELL rectangles.

usage: python3 geom_context.py ORIG.gds FIX.gds [TOPCELL]

1. Finds the NWELL (21/0) shapes that FIX adds to ypredec1_3v256x8m81 (cell-local).
2. Lists every placement of ypredec1_3v256x8m81 in TOPCELL (top coordinates of the
   added rectangles).
3. For each placement, in a window = added rectangles' bbox grown by 3 um, compares
   the flattened layout of ORIG and FIX: merged NWELL polygons; which other layers
   (DNWELL 12/0, LVPWELL 204/0, DUALGATE 55/0, COMP 22/0, NPLUS 32/0, PPLUS 31/0,
   POLY2 30/0, sramcore 108/5, v5_xtor 112/1, ymtp_mk 86/17, res_mk 110/5,
   NAT 5/0, ESD 24/0, guard_ring_mk 167/5) touch the added rectangles; minimum
   distance from the added rectangles to COMP / NCOMP / PCOMP outside the original
   NWELL; minimum NWELL width and minimum NWELL space/notch in the window before and
   after (Region.width_check / space_check with the NW.1a / NW.2a / NW.2b values).
"""
import sys

import klayout.db as kdb

ORIG, FIX = sys.argv[1], sys.argv[2]
TOP = sys.argv[3] if len(sys.argv) > 3 else None
CELL = "ypredec1_3v256x8m81"

L = {
    "NWELL": (21, 0), "DNWELL": (12, 0), "LVPWELL": (204, 0), "DUALGATE": (55, 0),
    "COMP": (22, 0), "NPLUS": (32, 0), "PPLUS": (31, 0), "POLY2": (30, 0),
    "sramcore": (108, 5), "v5_xtor": (112, 1), "ymtp_mk": (86, 17),
    "res_mk": (110, 5), "NAT": (5, 0), "ESD": (24, 0), "guard_ring_mk": (167, 5),
    "CONTACT": (33, 0), "METAL1": (34, 0),
}


def load(path):
    ly = kdb.Layout()
    ly.read(path)
    return ly


def top_of(ly):
    if TOP:
        return ly.cell(TOP)
    tops = [c for c in ly.top_cells()]
    return tops[0]


def li(ly, name):
    ln, dt = L[name]
    return ly.find_layer(ln, dt)


def local_region(ly, cell, name):
    """Shapes of one layer drawn in `cell` itself (no children), dbu units."""
    idx = li(ly, name)
    r = kdb.Region()
    if idx is not None:
        r.insert(cell.shapes(idx))
    return r


def flat_region(ly, cell, name, box=None):
    idx = li(ly, name)
    if idx is None:
        return kdb.Region()
    if box is None:
        it = cell.begin_shapes_rec(idx)
    else:
        it = cell.begin_shapes_rec_touching(idx, box)
    r = kdb.Region(it)
    if box is not None:
        r = r & kdb.Region(box)
    return r


def um(v, ly):
    return v * ly.dbu


def main():
    lo, lf = load(ORIG), load(FIX)
    dbu = lo.dbu
    co, cf = lo.cell(CELL), lf.cell(CELL)
    no = local_region(lo, co, "NWELL")
    nf = local_region(lf, cf, "NWELL")
    added = nf - no
    removed = no - nf
    print(f"[1] {CELL}: NWELL drawn shapes orig={no.count()} fix={nf.count()}; "
          f"area added={added.area()*dbu*dbu:.4f} um2 removed={removed.area()*dbu*dbu:.4f} um2")
    rects = [p for p in nf.each() if not (kdb.Region(p) - no).is_empty()]
    for p in rects:
        print(f"    added shape (cell-local um): {p.bbox().to_dtype(dbu)}")
    # also check the other layers in this cell are unchanged
    for name in L:
        a, b = local_region(lo, co, name), local_region(lf, cf, name)
        if not (a ^ b).is_empty():
            print(f"    NOTE layer {name} differs in {CELL} (drawn shapes)")
    addbox = added.bbox()
    to, tf = top_of(lo), top_of(lf)
    print(f"[2] top cell: orig={to.name} fix={tf.name}")
    # placements of CELL in top
    places = []
    it = to.begin_instances_rec()
    it.targets = [co.cell_index()]
    while not it.at_end():
        t = it.trans() * it.inst_trans()  # top <- cell
        places.append(t)
        it.next()
    print(f"    placements of {CELL} in {to.name}: {len(places)}")
    wins = []
    for k, t in enumerate(places):
        tb = addbox.transformed(t)
        print(f"    #{k}: trans={t.to_s()} -> added-rects bbox in top (um) {tb.to_dtype(dbu)}")
        wins.append((t, tb))
    grow = int(round(3.0 / dbu))
    for k, (t, tb) in enumerate(wins):
        win = tb.enlarged(grow, grow)
        add_top = added.transformed(t)
        print(f"[3] placement #{k}: window (um) {win.to_dtype(dbu)}")
        regs = {}
        for tag, ly, c in (("orig", lo, to), ("fix", lf, tf)):
            regs[tag] = {n: flat_region(ly, c, n, win).merged() for n in L}
        nwo, nwf = regs["orig"]["NWELL"], regs["fix"]["NWELL"]
        print(f"    merged NWELL polygons in window: orig={nwo.count()} fix={nwf.count()}")
        print(f"    fix NWELL - orig NWELL area = {(nwf - nwo).area()*dbu*dbu:.4f} um2 "
              f"(added rect area {add_top.area()*dbu*dbu:.4f}); orig-fix area = "
              f"{(nwo - nwf).area()*dbu*dbu:.4f}")
        newpart = nwf - nwo  # what is really new nwell after merging with existing
        for p in newpart.each():
            print(f"      new-NWELL piece (um): {p.bbox().to_dtype(dbu)} area "
                  f"{p.area()*dbu*dbu:.4f}")
        # touching/overlap with other layers
        for n in L:
            if n == "NWELL":
                continue
            r = regs["fix"][n]
            ov = (r & add_top)
            near = r.interacting(add_top.sized(int(round(1.0 / dbu))))
            if not ov.is_empty() or not near.is_empty():
                print(f"    layer {n}: overlap-with-added={ov.area()*dbu*dbu:.4f} um2, "
                      f"shapes within 1 um of added={near.count()}")
            else:
                print(f"    layer {n}: none within 1 um of the added rectangles")
        # distances from added rects to COMP classes defined by the ORIGINAL nwell
        comp = regs["fix"]["COMP"]
        ncomp = comp & regs["fix"]["NPLUS"]
        pcomp = comp & regs["fix"]["PPLUS"]
        for nm, r in (("COMP", comp), ("NCOMP outside orig NWELL", ncomp - nwo),
                      ("PCOMP outside orig NWELL", pcomp - nwo),
                      ("NCOMP outside fixed NWELL", ncomp - nwf),
                      ("PCOMP outside fixed NWELL", pcomp - nwf)):
            if r.is_empty():
                print(f"    min dist added-rect -> {nm}: none in window")
                continue
            # find the smallest separation by probing increasing distances
            ep = add_top.separation_check(r, int(round(3.0 / dbu)))
            ov = add_top & r
            dmin = None
            for e in ep.each():
                d = e.distance()
                dmin = d if dmin is None else min(dmin, d)
            s = f"{dmin*dbu:.3f} um" if dmin is not None else "> 3 um"
            print(f"    min dist added-rect -> {nm}: {s}; overlap area "
                  f"{ov.area()*dbu*dbu:.4f} um2")
        # width / space checks of merged nwell inside the window (NW.1a 0.86, NW.2a 0.6,
        # NW.2b 1.4); ignore artefacts on the window border by checking only edge pairs
        # that are not on the window border
        border = kdb.Region(win) - kdb.Region(win.enlarged(-2, -2))

        def wcheck(r, d):
            ep = r.width_check(int(round(d / dbu)))
            return [e for e in ep.each()
                    if not border.interacting(kdb.Region(e.polygon(1))).count()]

        def scheck(r, d):
            ep = r.space_check(int(round(d / dbu)))
            return [e for e in ep.each()
                    if not border.interacting(kdb.Region(e.polygon(1))).count()]

        for tag, r in (("orig", nwo), ("fix", nwf)):
            w = wcheck(r, 0.86)
            s06 = scheck(r, 0.6)
            s14 = scheck(r, 1.4)
            mins = min([e.distance() for e in s14], default=None)
            print(f"    {tag}: NWELL width<0.86: {len(w)}; space/notch<0.6: {len(s06)}; "
                  f"space/notch<1.4: {len(s14)}"
                  + (f" (smallest {mins*dbu:.3f} um)" if mins is not None else ""))
            for e in s14[:6]:
                print(f"       space<1.4 pair: {e.to_dtype(dbu)} d={e.distance()*dbu:.3f}")


if __name__ == "__main__":
    main()

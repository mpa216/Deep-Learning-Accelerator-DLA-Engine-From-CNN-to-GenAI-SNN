#!/usr/bin/env python3
"""Lane B negative control: a deliberately broken copy of the PR #6 fix.

usage: python3 make_mutant.py FIX.gds OUT.gds [GAP_UM]

In ypredec1_3v256x8m81 the two NWELL rectangles added by PR #6
    (20.2,19.605)-(43.245,20.99)  and  (20.2,22.585)-(43.245,23.92)   (cell-local um)
are replaced by copies shortened by GAP_UM (default 0.3) on the side that faces the
tap-strip finger (y 20.99..22.585), i.e. each leaves a GAP_UM gap to that finger:
    (20.2,19.605)-(43.245,20.99-GAP)  and  (20.2,22.585+GAP)-(43.245,23.92)
Purpose: show that the same deck run (deep, connectivity on) does flag N-well spacing
problems in exactly this spot: a 0.3 um same-net gap must give NW.2a_LV items
(min. 0.6 um), so the 0 items on the real fix are not a vacuous pass.
"""
import sys

import klayout.db as kdb

src, out = sys.argv[1], sys.argv[2]
gap = float(sys.argv[3]) if len(sys.argv) > 3 else 0.3
ly = kdb.Layout()
ly.read(src)
c = ly.cell("ypredec1_3v256x8m81")
li = ly.find_layer(21, 0)
targets = {
    (20.2, 19.605, 43.245, 20.99): kdb.DBox(20.2, 19.605, 43.245, 20.99 - gap),
    (20.2, 22.585, 43.245, 23.92): kdb.DBox(20.2, 22.585 + gap, 43.245, 23.92),
}
found = 0
for s in list(c.shapes(li).each()):
    b = s.dbox
    key = (round(b.left, 3), round(b.bottom, 3), round(b.right, 3), round(b.top, 3))
    if key in targets and abs(s.darea() - b.area()) < 1e-9:  # a rectangle
        new = targets[key]
        c.shapes(li).erase(s)
        c.shapes(li).insert(new)
        print(f"replaced {key} -> {new}")
        found += 1
if found != 2:
    sys.exit(f"ERROR: found {found} of the 2 PR #6 rectangles")
ly.write(out)
print(f"wrote {out}")

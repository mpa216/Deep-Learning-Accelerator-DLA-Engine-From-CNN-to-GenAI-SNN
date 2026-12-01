#!/usr/bin/env python3
"""Second floorplan patch for run acv_mb_esd2 (2026-11-30), after acv_mb_esd1 failed detailed placement (DPL-0036,
24 antenna diodes not legalized in the SRAM mid channel; core fill 65.3 % after diode insertion against 50.9 % in
acv_lvds7b, mid channel 77.2 %, verification/2026-11-30/scripts/region_density.py).
  * CORE_AREA south and east margins 40 -> 20 um (+51k um2 of rows). The template has pins only on the west
    (power weld zone) and north (LVDS pad drops) edges, which keep 40 um; the ACV interface file declares the whole
    1620 x 1110 um slot usable with no blockages. The core ring (offset 6, 2 x 1.6 um + 1.7 um) still fits.
  * A row 15.68 um (4 rows) lower: the mid channel between the SRAM rows widens from 55.00 to 70.68 um.
  * PL_MAX_DISPLACEMENT_Y 100 -> 200 um: a cell that cannot be legalized near its spot may move further.
Exact, counted substitutions; run from the worktree root."""
fn = "librelane/config_acv_lvds.yaml"
s = open(fn, encoding="utf8").read()


def rep(old, new, n=1):
    global s
    c = s.count(old)
    assert c == n, (c, old[:100])
    s = s.replace(old, new)


for x in ("189.90", "546.20", "902.50", "1258.80"):
    rep("location: [%s, 234.85]" % x, "location: [%s, 219.17]" % x)
rep("""      # ESD (2026-11-30): both rows 62.72 um (16 standard-cell rows) lower, y = 234.85 / 514.78, so the""",
    """      # ESD (2026-11-30, run acv_mb_esd2): the A row a further 15.68 um (4 rows) lower, y = 219.17, so the
      # mid channel is 70.68 um (was 55): run acv_mb_esd1 filled it to 77 % and could not legalize its diodes.
      # ESD (2026-11-30): both rows 62.72 um (16 standard-cell rows) lower, y = 234.85 / 514.78, so the""")
rep("""# LVDS: east edge 1580, was 1635 (the same 40 um margin on the narrower die).
CORE_AREA: [40, 40, 1580, 1070]""",
    """# LVDS: east edge 1580, was 1635 (the same 40 um margin on the narrower die).
# ESD/MODE B (2026-11-30, run acv_mb_esd2): south and east margins 20 um (core y from 20, x to 1600). Only the west
# (power weld) and north (LVDS pad drops) edges carry template pins, and they keep 40 um; the organizers' interface
# file (A56_ACV_interface.yaml) declares the whole slot usable, no blockages. The core ring (6 um offset, two 1.6 um
# rings 1.7 um apart) ends about 11 um outside the rows. +51k um2 of rows for the denser Mode B design.
CORE_AREA: [40, 20, 1600, 1070]""")
rep("""PL_TARGET_DENSITY_PCT: 62""",
    """PL_TARGET_DENSITY_PCT: 62
# ESD/MODE B (2026-11-30, run acv_mb_esd2): let the legalizer move a cell up to 200 um vertically (default 100) when
# its neighbourhood is full -- in run acv_mb_esd1 24 antenna diodes in the 55 um mid channel had nowhere to go.
PL_MAX_DISPLACEMENT_Y: 200""")
open(fn, "w", encoding="utf8").write(s)
print("patched", fn)

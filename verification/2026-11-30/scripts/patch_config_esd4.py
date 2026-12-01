#!/usr/bin/env python3
"""Floorplan room for run acv_mb_esd4 (2026-12-01), after acv_mb_esd2 routed DRC-clean but kept 3 antenna nets.
Diagnosis (verification/2026-11-30/scripts/region_density.py, net_info.py): after diode insertion the core was 61.1 %
full (acv_lvds7b: 50.9 %), the SRAM mid channel 71.1 %; the legalizer, allowed 200 um of vertical displacement, put
antenna diodes up to 250 um from the pins they protect (net82: hold1310/A at y 500, its diode at y 660), where they
connect only through the upper metals and protect nothing.  Changes:
  * macro halo 10 -> 5 um, for rows / tap cells (FP_MACRO_*_HALO) and the PDN rails (PDN_*_HALO) together, so
    every placed cell still gets rails; about +48k um2 of rows.  The ESD cells keep 5 + 5 = 10 um to any standard
    cell, the receiver 25 + 5 = 30 um, the SRAMs 5 um (same-potential wells; DRC re-checked at sign-off).
  * A row a further 15.68 um (4 rows) lower, y 219.17 -> 203.49: SRAM mid channel 70.68 -> 86.36 um.
  * PL_MAX_DISPLACEMENT_Y back to the default 100 um: a diode the legalizer cannot keep near its pin should fail the
    run, not land where it is useless.
  * PL_TARGET_DENSITY_PCT 62 -> 60: utilization at global placement drops to about 54.6 %; spread more evenly.
Exact, counted substitutions; run from the worktree root."""
fn = "librelane/config_acv_lvds.yaml"
s = open(fn, encoding="utf8").read()


def rep(old, new, n=1):
    global s
    c = s.count(old)
    assert c == n, (c, old[:100])
    s = s.replace(old, new)


for x in ("189.90", "546.20", "902.50", "1258.80"):
    rep("location: [%s, 219.17]" % x, "location: [%s, 203.49]" % x)
rep("""      # ESD (2026-11-30, run acv_mb_esd2): the A row a further 15.68 um (4 rows) lower, y = 219.17, so the""",
    """      # ESD (2026-12-01, run acv_mb_esd4): A row another 15.68 um lower, y = 203.49: mid channel 86.36 um (run
      # acv_mb_esd2 still filled the 70.68 um channel to 71 % and its antenna diodes ended up far from their pins).
      # ESD (2026-11-30, run acv_mb_esd2): the A row a further 15.68 um (4 rows) lower, y = 219.17, so the""")
rep("""# 446,383 um2 with padding): any growth of the RTL needs a higher target here.
PL_TARGET_DENSITY_PCT: 62
# ESD/MODE B (2026-11-30, run acv_mb_esd2): let the legalizer move a cell up to 200 um vertically (default 100) when
# its neighbourhood is full -- in run acv_mb_esd1 24 antenna diodes in the 55 um mid channel had nowhere to go.
PL_MAX_DISPLACEMENT_Y: 200""",
    """# 446,383 um2 with padding): any growth of the RTL needs a higher target here.
# ESD/MODE B (2026-12-01, run acv_mb_esd4): 60. With the 5 um halos below, utilization at global placement is about
# 54.6 % (acv_mb_esd2: 57.98 % at 62); a target a few points above it spreads the cells evenly, which leaves room
# next to every pin for its antenna diode.
PL_TARGET_DENSITY_PCT: 60
# (run acv_mb_esd2 raised PL_MAX_DISPLACEMENT_Y to 200: the legalizer then put antenna diodes up to 250 um from the
# pins they protect, where they protect nothing. Back to the default 100 um since acv_mb_esd4.)

# ESD/MODE B (2026-12-01, run acv_mb_esd4): 5 um macro halo (default 10) for the rows and tap cells AND for the PDN
# rails, which must match or cells placed in the 5-10 um band would get no rails. About +48k um2 of rows, which
# brings the post-diode fill down from 61 % (acv_mb_esd2) towards the 51 % of acv_lvds7b. Standard cells stay 10 um
# from the ESD devices (5 um cell margin + 5) and 30 um from the receiver's (25 um built-in margin + 5).
FP_MACRO_HORIZONTAL_HALO: 5
FP_MACRO_VERTICAL_HALO: 5
PDN_HORIZONTAL_HALO: 5
PDN_VERTICAL_HALO: 5""")
open(fn, "w", encoding="utf8").write(s)
print("patched", fn)

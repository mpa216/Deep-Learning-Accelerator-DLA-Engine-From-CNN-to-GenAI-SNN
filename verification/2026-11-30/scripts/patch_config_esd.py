#!/usr/bin/env python3
"""Floorplan + flow settings for the Mode B / secondary-ESD re-harden (2026-11-30), applied to
librelane/config_acv_lvds.yaml as exact, counted substitutions.  Run from the worktree root.

Geometry (um, chip coordinates):
  ESD row      six a56_sec_esd (89.495 x 75.65) at y 994.35 (top on the core top, 1070), x = 123.505 + 100 k
               (k = 0..5 for pads N02..N07): each ASIG5V bar (wrapper x 21.835-66.155) sits exactly under its
               pad's ASIG5V finger span (145.34 + 100 k .. 189.66 + 100 k); each to_gate stub (wrapper x
               27.635-56.235) spans the receiver's RX pin below it (P pins at 171.10-171.60 + 200 j, N pins at
               270.50-271.00 + 200 j).
  receiver     u_lvds at (121.05, 800.15): x unchanged (RX pins still under their pads), top edge 994.35 abuts
               the ESD row (was 875.80, top on the core top 1070).
  SRAM grid    y 297.57 -> 234.85 (A row) and 577.50 -> 514.78 (B row): -62.72 um = 16 standard-cell rows, so
               the B row's top (739.71) leaves a 60.44 um channel under the receiver (was 73.37 um).
"""
import json

fn = "librelane/config_acv_lvds.yaml"
s = open(fn, encoding="utf8").read()


def rep(old, new, n=1):
    global s
    c = s.count(old)
    assert c == n, (c, old[:100])
    s = s.replace(old, new)


DY = -62.72
for y_old in ("297.57", "577.50"):
    y_new = "%.2f" % (float(y_old) + DY)
    rep("location: [189.90, %s]" % y_old, "location: [189.90, %s]" % y_new)
    rep("location: [546.20, %s]" % y_old, "location: [546.20, %s]" % y_new)
    rep("location: [902.50, %s]" % y_old, "location: [902.50, %s]" % y_new)
    rep("location: [1258.80, %s]" % y_old, "location: [1258.80, %s]" % y_new)

rep("""      #   columns x = 189.90 / 546.20 / 902.50 / 1258.80   (55 um channels)
      #   rows    y = 297.57 (bottom, A) / 577.50 (top, B)  (55 um mid channel)""",
    """      #   columns x = 189.90 / 546.20 / 902.50 / 1258.80   (55 um channels)
      #   rows    y = 297.57 (bottom, A) / 577.50 (top, B)  (55 um mid channel)
      # ESD (2026-11-30): both rows 62.72 um (16 standard-cell rows) lower, y = 234.85 / 514.78, so the
      # receiver can move down under the new secondary-ESD row; B-row top 739.71, 60.44 um below the receiver.""")

rep("""  # LVDS: three-lane LVDS receiver hard macro (gf180mcuD 3.3 V, internals Metal1-Metal3,""",
    """  # LVDS: three-lane LVDS receiver hard macro (gf180mcuD 3.3 V, internals Metal1-Metal3,""")
rep("""    instances:
      u_lvds:
        location: [121.05, 875.80]
        orientation: N""",
    """    # ESD (2026-11-30): 75.65 um lower, y 800.15 (top edge 994.35), so the six secondary-ESD cells fit
    # between the pads and the receiver; x unchanged, so every RX pin still sits under its pad.
    instances:
      u_lvds:
        location: [121.05, 800.15]
        orientation: N

  # ESD (2026-11-30): six secondary-ESD cells, macros/a56_sec_esd/ = the organizers' io_secondary_5p0
  # (sscs-chipathon-2026 resources/Analog/secondary_ESD_m2.gds) mirrored about x and wrapped: 89.495 x 75.65 um,
  # ASIG5V on its top edge (Metal2 bar x 21.835-66.155 = the pad's finger span), to_gate on its bottom edge
  # (Metal2 stub x 27.635-56.235, over the receiver's RX pin), VDD/VSS as full-width Metal3 bars for the PDN.
  # One per pad N02..N07, top edge on the core top (1070), bottom edge on the receiver's top edge (994.35).
  a56_sec_esd:
    gds:
      - dir::../macros/a56_sec_esd/gds/a56_sec_esd.gds
    lef:
      - dir::../macros/a56_sec_esd/lef/a56_sec_esd.lef
    lib:
      "*_tt_025C_3v30":
        - dir::../macros/a56_sec_esd/lib/a56_sec_esd__tt_025C_3v30.lib
      "*_ss_125C_3v00":
        - dir::../macros/a56_sec_esd/lib/a56_sec_esd__ss_125C_3v00.lib
      "*_ff_n40C_3v60":
        - dir::../macros/a56_sec_esd/lib/a56_sec_esd__ff_n40C_3v60.lib
    instances:
      u_esd_sclk_p:              # N02, lane 0 P (LCLK)
        location: [123.505, 994.35]
        orientation: N
      u_esd_sclk_n:              # N03, lane 0 N
        location: [223.505, 994.35]
        orientation: N
      u_esd_mosi_p:              # N04, lane 1 P (DATA)
        location: [323.505, 994.35]
        orientation: N
      u_esd_mosi_n:              # N05, lane 1 N
        location: [423.505, 994.35]
        orientation: N
      u_esd_csn_p:               # N06, lane 2 P (FRAME_N)
        location: [523.505, 994.35]
        orientation: N
      u_esd_csn_n:               # N07, lane 2 N
        location: [623.505, 994.35]
        orientation: N""")

rep("""PL_TARGET_DENSITY_PCT: 50""",
    """# ESD/MODE B (2026-11-30): 62, was 50. The Mode B link adds about 48k um2 of cells and the ESD row takes
# 41k um2 of the core, so global placement's utilization rises from 48.4 % (acv_lvds7b) to about 59 %;
# the target density must stay above it (GPL stops otherwise).
PL_TARGET_DENSITY_PCT: 62""")

rep("""  - "u_lvds DVDD DVSS VDD VSS"          # LVDS: shared 3.3 V supply (handoff 14.7, v1)""",
    """  - "u_lvds DVDD DVSS VDD VSS"          # LVDS: shared 3.3 V supply (handoff 14.7, v1)
  - "u_esd_.* DVDD DVSS VDD VSS"        # ESD: diode rails of the six secondary-ESD cells (Metal3 bars)""")

rep("""RSZ_DONT_TOUCH_RX: "LVDS_.*\"""",
    """RSZ_DONT_TOUCH_RX: "LVDS_.*"
# (ESD: the receiver-side nets LVDS_G_* between the ESD cells and u_lvds match the same pattern.)

# ESD/MODE B (2026-11-30): review finding PHY-7 -- 1.7-2.3 mm unbuffered SRAM-address wires broke the Liberty
# max_transition at ss and drove the antenna re-rolls; split any net longer than 800 um during design repair
# (after global placement and again after global routing).  Post-route timing repair is on as well: the SRAM
# CEN pins now carry logic (the CEN fix) and need about 2 ns of hold padding at ss, best fixed on routed
# parasitics; it also re-checks the 100 MHz DDR input paths of the Mode B link.
DESIGN_REPAIR_MAX_WIRE_LENGTH: 800
GRT_DESIGN_REPAIR_MAX_WIRE_LENGTH: 800
RUN_POST_GRT_DESIGN_REPAIR: true
RUN_POST_GRT_RESIZER_TIMING: true""")

# receiver top-margin obstructions: y 1045-1070 -> 969.35-994.35 (the receiver moved down 75.65 um)
n0 = s.count(", 1045.0, ")
assert n0 == 21, n0
s = s.replace(", 1045.0, ", ", 969.35, ")
for xr in ("170.10", "269.50", "370.10", "469.50", "570.10", "669.50", "771.05"):
    c = s.count(", %s, 1070.0]" % xr)
    assert c == 3, (xr, c)
    s = s.replace(", %s, 1070.0]" % xr, ", %s, 994.35]" % xr)
rep("""# LVDS (phase 3): keep digital wires out of the receiver's top margin (chip y 1045-1070: the 25 um""",
    """# ESD (2026-11-30): the receiver moved down 75.65 um, so this strip is now y 969.35-994.35, directly under
# the secondary-ESD row (whose to_gate stubs land on the same RX pin windows).
# LVDS (phase 3): keep digital wires out of the receiver's top margin (chip y 1045-1070: the 25 um""")

open(fn, "w", encoding="utf8").write(s)
print("patched", fn)

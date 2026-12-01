#!/usr/bin/env python3
"""Flow settings for the receiver-output buffers (run acv_mb_esd3, 2026-11-30; review findings F1/F2), applied to
librelane/config_acv_lvds.yaml as exact, counted substitutions.  Run from the worktree root AFTER run acv_mb_esd2
has finished (its sign-off tail re-reads this file).

  * MANUAL_GLOBAL_PLACEMENTS: u_rxbuf_lclk / u_rxbuf_data / u_rxbuf_frm (clkbuff_4, 5.04 um wide) centred under the
    receiver pins RX0_O / RX1_O / RX2_O (chip x 320.91-321.19 / 420.91-421.19 / 520.91-521.19, on the receiver's
    bottom edge y 800.15), one row below the 10 um macro halo; detailed placement legalizes them.
  * RSZ_DONT_TOUCH_LIST: the resizer must not size, move or remove them (their nets LVDS_RX*_O are already
    dont-touch through RSZ_DONT_TOUCH_RX "LVDS_.*").
  * LINTER_INCLUDE_PDK_MODELS: the RTL now instantiates three standard cells under SYNTHESIS.
"""
fn = "librelane/config_acv_lvds.yaml"
s = open(fn, encoding="utf8").read()


def rep(old, new, n=1):
    global s
    c = s.count(old)
    assert c == n, (c, old[:100])
    s = s.replace(old, new)


rep('''RUN_POST_GRT_RESIZER_TIMING: true''',
    '''RUN_POST_GRT_RESIZER_TIMING: true

# MODE B (2026-11-30, run acv_mb_esd3; review findings F1/F2): each receiver output leaves the macro through one
# clkbuff_4 (rtl/dla_engine_chip.sv u_rxbuf_*) placed right under its pin, so RX0_O/RX1_O/RX2_O each drive about
# 10 um of wire plus one 4.5 fF input (Liberty max_capacitance 30 fF; in run acv_mb_esd2 RX0_O drove the CTS root
# buffer 773 um away, about 65 fF, and clock nets are never repaired). The SDC's DDR input delays sit on the
# data/frame buffer outputs, which the flow's OpenSTA does time (it ignores them on the macro's own pins).
MANUAL_GLOBAL_PLACEMENTS:
  u_rxbuf_lclk:
    location: [318.5, 782.0]
    orientation: N
  u_rxbuf_data:
    location: [418.5, 782.0]
    orientation: N
  u_rxbuf_frm:
    location: [518.5, 782.0]
    orientation: N
RSZ_DONT_TOUCH_LIST:
  - u_rxbuf_lclk
  - u_rxbuf_data
  - u_rxbuf_frm
# the RTL instantiates those three standard cells under SYNTHESIS, so the linter needs the cell models
LINTER_INCLUDE_PDK_MODELS: true''')
open(fn, "w", encoding="utf8").write(s)
print("patched", fn)

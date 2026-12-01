#!/usr/bin/env python3
"""constraints/dla_engine_chip_modeb.sdc for run acv_mb_esd3 (2026-11-30), review findings F1, F5, F6.
  F1: DDR input delays move from the receiver's output pins (ignored by the flow's OpenSTA 2.7: the macro has no
      Liberty arcs) to the outputs of the matched data / frame buffers u_rxbuf_data / u_rxbuf_frm (clkbuff_4 under the
      pins, rtl/dla_engine_chip.sv).  The clock stays defined on u_lvds/RX0_O, so the clock buffer u_rxbuf_lclk is in
      the timed clock path; the data buffer's own delay is not, so it is added as a bound: +BUF_MAX to the max delay,
      +BUF_MIN (0) to the min delay -- conservative for setup and for hold.  Sign-off checks the real buffer delays
      stay inside [BUF_MIN, BUF_MAX].
  F5: MISO_OUT's lclk-launched data was also checked against the clk-referenced output delay (and the clk-launched
      bridge data against the lclk one) through the CDC max_delay: false in both modes (LINK_SEL is static).
  F6: before CTS the clocks are ideal when LibreLane asks for it (OPENLANE_SDC_IDEAL_CLOCKS), as in its base.sdc.
Exact, counted substitutions; run from the worktree root."""
fn = "constraints/dla_engine_chip_modeb.sdc"
s = open(fn).read()


def rep(old, new, n=1):
    global s
    c = s.count(old)
    assert c == n, (c, old[:100])
    s = s.replace(old, new)


rep("""create_clock -name lclk -period $LCLK_PERIOD [get_pins u_lvds/RX0_O]
set_propagated_clock [all_clocks]""",
    """create_clock -name lclk -period $LCLK_PERIOD [get_pins u_lvds/RX0_O]
# ideal clocks before CTS when the flow asks for them (LibreLane's base.sdc idiom), propagated otherwise
if {[info exists ::env(OPENLANE_SDC_IDEAL_CLOCKS)] && $::env(OPENLANE_SDC_IDEAL_CLOCKS)} {
    unset_propagated_clock [all_clocks]
} else {
    set_propagated_clock [all_clocks]
}""")

rep("""# ---- Mode B source-synchronous inputs: data and frame lanes, both edges ----
set hs_in [get_pins {u_lvds/RX1_O u_lvds/RX2_O}]
set_input_delay -clock lclk             -max [expr {$UI / 2.0 + $SKEW}] $hs_in
set_input_delay -clock lclk             -min [expr {$UI / 2.0 - $SKEW}] $hs_in
set_input_delay -clock lclk -clock_fall -max [expr {$UI / 2.0 + $SKEW}] $hs_in -add_delay
set_input_delay -clock lclk -clock_fall -min [expr {$UI / 2.0 - $SKEW}] $hs_in -add_delay""",
    """# ---- Mode B source-synchronous inputs: data and frame lanes, both edges ----
# Each lane leaves the receiver through one clkbuff_4 under its pin (u_rxbuf_lclk / _data / _frm,
# rtl/dla_engine_chip.sv).  The delays sit on the data / frame buffer OUTPUTS: the flow's OpenSTA 2.7 ignores
# input delays on the receiver's own pins (the macro has no Liberty arcs; run acv_mb_esd2 showed "No paths found"),
# which left the capture flops untimed and unrepaired.  The clock is still defined on u_lvds/RX0_O, so its buffer
# u_rxbuf_lclk is part of the timed clock latency; the data buffer's delay is not, so it is added as a bound
# (BUF_MAX on the max delay, BUF_MIN on the min delay).  Sign-off checks that the buffers' real delays at every
# corner lie inside [BUF_MIN, BUF_MAX] (verification/2026-11-30/scripts/sta_modeb_post.sh).
set BUF_MAX 0.40
set BUF_MIN 0.00
set hs_in [get_pins {u_rxbuf_data/Y u_rxbuf_frm/Y}]
set_input_delay -clock lclk             -max [expr {$UI / 2.0 + $SKEW + $BUF_MAX}] $hs_in
set_input_delay -clock lclk             -min [expr {$UI / 2.0 - $SKEW + $BUF_MIN}] $hs_in
set_input_delay -clock lclk -clock_fall -max [expr {$UI / 2.0 + $SKEW + $BUF_MAX}] $hs_in -add_delay
set_input_delay -clock lclk -clock_fall -min [expr {$UI / 2.0 - $SKEW + $BUF_MIN}] $hs_in -add_delay""")

rep("""set_false_path -hold -from [get_clocks lclk] -to [get_clocks clk]
set_false_path -hold -from [get_clocks clk]  -to [get_clocks lclk]""",
    """set_false_path -hold -from [get_clocks lclk] -to [get_clocks clk]
set_false_path -hold -from [get_clocks clk]  -to [get_clocks lclk]
# MISO_OUT carries the bridge (clk) in Mode A and the link (lclk) in Mode B, and LINK_SEL is static: a clk-launched
# bit is never checked against the lclk output delay and vice versa.  These false paths outrank the CDC max_delay
# for the port paths only; the clk->clk and lclk->lclk output checks stay.
set_false_path -from [get_clocks lclk] -through [get_ports MISO_OUT] -to [get_clocks clk]
set_false_path -from [get_clocks clk]  -through [get_ports MISO_OUT] -to [get_clocks lclk]""")
open(fn, "w").write(s)
print("patched", fn)

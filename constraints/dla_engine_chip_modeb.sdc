# =============================================================================
# dla_engine_chip_modeb.sdc -- timing constraints for the Mode B chip (2026-11-30)
#
# Two clocks:
#   clk    core clock, pad W12, 25 MHz (40 ns)
#   lclk   the forwarded LVDS clock, defined on the receiver's lane-0 output pin
#          u_lvds/RX0_O.  100 MHz (10 ns) is the fastest supported rate: DDR on the
#          data lane = 200 Mb/s.  Slower host clocks (50 MHz = 100 Mb/s) only add margin.
#
# Source-synchronous inputs (data lane RX1_O, frame lane RX2_O): the host sends
# them centre-aligned, so at the receiver outputs a bit changes half a bit time
# (UI/2) after each LCLK edge, give or take SKEW (host + board + receiver lane
# mismatch; the receiver spec allows <= 1 ns of delay variation within one die).
# Both edges launch (DDR): rising- and falling-edge input delays.
#
# MISO in Mode B is launched by LCLK; the host samples it at a trained phase, so
# the block only has to deliver it within half an LCLK period of the LCLK edge
# at RX0_O (the pad's own A->PAD delay is outside this block).
#
# Clock-domain crossings (rtl/hs_link.v: two Gray-pointer FIFOs and one 2-FF
# flag synchroniser) are BOUNDED, not cut: set_max_delay of one LCLK period keeps
# the bits of a Gray pointer within one destination period of each other.
# set_clock_groups / a blanket false path would outrank these and leave them
# untimed, so neither is used.  Hold is not meaningful across the crossing.
#
# Validate: constraints/validate_sdc.tcl style, verification/2026-11-30/scripts/sta_modeb.sh
# =============================================================================

set CLK_PERIOD  40.0
set LCLK_PERIOD 10.0
set UI   [expr {$LCLK_PERIOD / 2.0}]
set SKEW 1.0

create_clock -name clk  -period $CLK_PERIOD  [get_ports clk]
create_clock -name lclk -period $LCLK_PERIOD [get_pins u_lvds/RX0_O]
# ideal clocks before CTS when the flow asks for them (LibreLane's base.sdc idiom), propagated otherwise
if {[info exists ::env(OPENLANE_SDC_IDEAL_CLOCKS)] && $::env(OPENLANE_SDC_IDEAL_CLOCKS)} {
    unset_propagated_clock [all_clocks]
} else {
    set_propagated_clock [all_clocks]
}
set_clock_transition 0.15 [get_clocks clk]
set_clock_uncertainty -setup 0.25 [get_clocks clk]
set_clock_uncertainty -hold  0.10 [get_clocks clk]
# receiver jitter and duty-cycle distortion on the forwarded clock
set_clock_uncertainty -setup 0.50 [get_clocks lclk]
set_clock_uncertainty -hold  0.20 [get_clocks lclk]

# ---- Mode B source-synchronous inputs: data and frame lanes, both edges ----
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
set_input_delay -clock lclk -clock_fall -min [expr {$UI / 2.0 - $SKEW + $BUF_MIN}] $hs_in -add_delay

# ---- clock-domain crossings: bounded ----
set_max_delay -ignore_clock_latency $LCLK_PERIOD -from [get_clocks lclk] -to [get_clocks clk]
set_max_delay -ignore_clock_latency $LCLK_PERIOD -from [get_clocks clk]  -to [get_clocks lclk]
set_false_path -hold -from [get_clocks lclk] -to [get_clocks clk]
set_false_path -hold -from [get_clocks clk]  -to [get_clocks lclk]
# MISO_OUT carries the bridge (clk) in Mode A and the link (lclk) in Mode B, and LINK_SEL is static: a clk-launched
# bit is never checked against the lclk output delay and vice versa.  These false paths outrank the CDC max_delay
# for the port paths only; the clk->clk and lclk->lclk output checks stay.
set_false_path -from [get_clocks lclk] -through [get_ports MISO_OUT] -to [get_clocks clk]
set_false_path -from [get_clocks clk]  -through [get_ports MISO_OUT] -to [get_clocks lclk]

# ---- asynchronous inputs: false paths (synchroniser-guarded) ----
# SCLK/MOSI/CS_N: the CMOS bridge's 2-FF synchronisers.  LINK_SEL: dla_link_sel's.
set_false_path -from [get_ports {SCLK_IN MOSI_IN CS_N_IN LINK_SEL}]
# pad-Y feedbacks of the output pads feed nothing
set_false_path -from [get_ports {MISO_IN busy_IN done_IN wb_done_IN}]

# ---- outputs ----
set IO_DELAY [expr {0.20 * $CLK_PERIOD}]
set data_outputs [get_ports {MISO_OUT busy_OUT done_OUT wb_done_OUT}]
set_output_delay $IO_DELAY -clock clk $data_outputs
set_output_delay [expr {$UI}] -clock lclk [get_ports MISO_OUT] -add_delay
set_load 0.050 $data_outputs

# rst_n: async-asserted reset, timed conservatively (as constraints/dla_engine_chip.sdc)
set_input_delay $IO_DELAY -clock clk [get_ports rst_n]
set_input_transition 0.50 [get_ports rst_n]

set_max_transition 1.50 [current_design]

#!/usr/bin/env python3
"""Receiver-output buffers (2026-11-30, run acv_mb_esd3; review findings F1 and F2).

F2: in run acv_mb_esd2 the forwarded-clock output u_lvds/RX0_O drove the CTS root buffer 773 um away (about 65 fF
    against the macro's Liberty max_capacitance of 30 fF; clock nets are never repaired), and RX1_O a repair buffer
    213 um away.
F1: the flow's OpenSTA (2.7, in openroad-librelane) ignores set_input_delay on the receiver's output pins (no
    Liberty arcs), so the DDR capture flops were never timed or repaired in-flow ("No paths found"); the same input
    delays on a standard-cell output pin ARE timed (verification/2026-11-30/work/sta27/test.log).
Fix: each lane leaves the receiver through one clkbuff_4 (u_rxbuf_lclk / u_rxbuf_data / u_rxbuf_frm) placed right
under its pin; the receiver-side nets are renamed LVDS_RX*_O (so RSZ_DONT_TOUCH_RX keeps the resizer off them);
the SDC puts the DDR input delays on the data/frame buffer outputs.  Simulation (no SYNTHESIS): plain wires.
Exact, counted substitutions on rtl/dla_engine_chip.sv; run from the worktree root."""
fn = "rtl/dla_engine_chip.sv"
s = open(fn).read()


def rep(old, new, n=1):
    global s
    c = s.count(old)
    assert c == n, (c, old[:100])
    s = s.replace(old, new)


rep("""        .RX0_O (rx_lclk),
        .RX1_O (rx_data),
        .RX2_O (rx_frm_n)
    );""",
    """        .RX0_O (LVDS_RX0_O),
        .RX1_O (LVDS_RX1_O),
        .RX2_O (LVDS_RX2_O)
    );

    // Receiver outputs (2026-11-30): each lane leaves the macro through ONE clkbuff_4 placed directly under its
    // output pin (librelane MANUAL_GLOBAL_PLACEMENTS, RSZ_DONT_TOUCH_LIST), so every RXk_O drives about 10 um of
    // wire plus one 4.5 fF input (its Liberty max_capacitance is 30 fF), and the forwarded clock and the data /
    // frame lanes pass through the same cell.  The nets on the receiver side are named LVDS_RX*_O, so the
    // resizer leaves them alone (RSZ_DONT_TOUCH_RX).  The SDC's DDR input delays sit on the data / frame buffer
    // outputs: the flow's timing engine ignores input delays on the macro's own pins (they have no Liberty arcs).
    // Simulation (no SYNTHESIS): plain wires.
`ifdef SYNTHESIS
    gf180mcu_as_sc_mcu7t3v3__clkbuff_4 u_rxbuf_lclk (.A(LVDS_RX0_O), .Y(rx_lclk));
    gf180mcu_as_sc_mcu7t3v3__clkbuff_4 u_rxbuf_data (.A(LVDS_RX1_O), .Y(rx_data));
    gf180mcu_as_sc_mcu7t3v3__clkbuff_4 u_rxbuf_frm  (.A(LVDS_RX2_O), .Y(rx_frm_n));
`else
    assign rx_lclk  = LVDS_RX0_O;
    assign rx_data  = LVDS_RX1_O;
    assign rx_frm_n = LVDS_RX2_O;
`endif""")
rep("""    wire rx_lclk, rx_data, rx_frm_n;    // receiver outputs: LCLK is a clock, the others are LCLK-synchronous""",
    """    wire LVDS_RX0_O, LVDS_RX1_O, LVDS_RX2_O;   // receiver output pins (30 fF max load each)
    wire rx_lclk, rx_data, rx_frm_n;    // after the output buffers: LCLK is a clock, the others are LCLK-synchronous""")
open(fn, "w").write(s)
print("patched", fn)

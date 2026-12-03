`timescale 1ns / 1ps
`default_nettype none

// ============================================================================
// dla_engine_chip -- CHIP-LEVEL (padframe-facing) top for Chipathon 2026
// project A56, block "ACV".
//
// Wraps the eight-macro accelerator core (dla_engine_top: A x4 + B x4 SRAM
// macros, flip-flop C buffer) with the 4-wire serial bridge
// (dla_serial_bridge) and the Mode B LVDS link (hs_link), and exposes ONLY the
// user pins of the ACV padframe (11 signed-off + 7 LVDS),
// each expanded to the gf180 I/O-cell terminals that the project floorplan
// template (A56_ACV.def) pins by name.  This is the design that hardens into
// the 1675 x 1110 um ACV project region via FP_DEF_TEMPLATE; the pad CELLS
// themselves live in the organiser's shared padring, outside this boundary.
//
// A56 ACV pin map (layout_announcement/A56.def_2026-12-02/.../A56_ACV_pad_map.yaml; the
// 11 CMOS pins W12-W22 are unchanged since the 2026-08-25 frame; pins land on the slots in info.yaml order):
//   W12 clk (in_s)   W13 rst_n (in_c)
//   W14 SCLK  W15 MOSI  W16 CS_N  W17 MISO  W18 busy  W19 done  W20 wb_done  (bi_24t)
//   W21 DVDD (dvdd)   W22 DVSS (dvss)
// LVDS integration, appended after DVSS on the free north slots of the same
// frame (librelane/A56_ACV_lvds.def).  Pin NAMES are unchanged since the Mode A
// version (the organizers' template pins them by name); their use is Mode B:
//   N01 LINK_SEL (in_c): link strap, pad pull-down = the CMOS bridge
//   N02/N03 LVDS_SCLK_P/N = LCLK, the forwarded clock lane (50-100 MHz)
//   N04/N05 LVDS_MOSI_P/N = DATA, DDR (one bit per LCLK edge, 100-200 Mb/s)
//   N06/N07 LVDS_CSN_P/N  = FRAME_N, LOW for every bit of a frame
//   (asig_5p0 analog pads -> one a56_sec_esd secondary-ESD cell per pad (u_esd_*, the organizers'
//    io_secondary_5p0: 90 ohm + 6 V diodes) -> the lvds_rx_x3 hard macro u_lvds, lanes 0/1/2)
//
// Two host links, selected by LINK_SEL (host rule: change it only while idle):
//   LINK_SEL = 0  the 4-wire CMOS bridge (SCLK/MOSI/CS_N/MISO), unchanged, about
//                 4 Mb/s; the receiver is off.  An unbonded strap reads 0.
//   LINK_SEL = 1  Mode B (rtl/hs_link.v): frames on the LVDS lanes at
//                 100-200 Mb/s, burst writes up to the core's one byte per clk,
//                 START, burst C reads returned on MISO at the LCLK rate.  The
//                 CMOS SCLK/MOSI/CS_N pins are ignored (the bridge sees CS_N high).
// Mode A (LVDS lanes into the bridge at the bridge's speed) is gone: it gave the
// same 1.73 s per image as the CMOS pins.
//
// Pad terminals (project's perspective):
//   bi_24t : *_IN = pad Y (pad->core, INPUT)   *_OUT = pad A (core->pad, OUTPUT)
//            *_OE = output-driver enable        *_IE  = input-receiver enable
//            *_CS = CMOS/schmitt threshold sel  *_SL  = slew-rate select
//            *_PU / *_PD = pad pull-up / pull-down enables
//   in_s/in_c : plain signal (pad Y) + *_PU / *_PD only.
//
// SCLK/MOSI/CS_N are host->chip inputs   -> OE=0, IE=1.
// MISO/busy/done/wb_done are chip->host  -> OE=1, IE=0.
// Pad options (2026-11-30, review findings DIG-8 / LVD-7 and "noisiest settings"):
//   SCLK/MOSI/CS_N    CS=1 Schmitt input (the bridge counts SCLK edges)
//   CS_N              PU=1 pull-up: an undriven chip-select reads "deselected"
//   rst_n             PD=1 pull-down: an undriven reset holds the chip in reset
//   busy/done/wb_done SL=1 slow slew (they toggle at most once per tile)
//   MISO              SL=0 fast slew: Mode B sends 50-100 Mb/s on it
// Everything else 0 (no other pulls); the external 3.3 V host drives every line.
//
// Power (DVDD/DVSS) is NOT an RTL port -- it is handled physically by the PDN
// via VDD_NETS/GND_NETS + FP_TEMPLATE_COPY_POWER_PINS, exactly as the core's
// own supplies are (the signed-off dla_engine_top has no power ports either).
// ============================================================================
module dla_engine_chip (
    // --- W12 clk (in_s) ---
    input  wire clk,
    output wire clk_PU,
    output wire clk_PD,
    // --- W13 rst_n (in_c) ---
    input  wire rst_n,
    output wire rst_n_PU,
    output wire rst_n_PD,

    // --- W14 SCLK (bi_24t, host -> chip) ---
    input  wire SCLK_IN,
    output wire SCLK_OUT,
    output wire SCLK_OE,
    output wire SCLK_IE,
    output wire SCLK_CS,
    output wire SCLK_SL,
    output wire SCLK_PU,
    output wire SCLK_PD,
    // --- W15 MOSI (bi_24t, host -> chip) ---
    input  wire MOSI_IN,
    output wire MOSI_OUT,
    output wire MOSI_OE,
    output wire MOSI_IE,
    output wire MOSI_CS,
    output wire MOSI_SL,
    output wire MOSI_PU,
    output wire MOSI_PD,
    // --- W16 CS_N (bi_24t, host -> chip) ---
    input  wire CS_N_IN,
    output wire CS_N_OUT,
    output wire CS_N_OE,
    output wire CS_N_IE,
    output wire CS_N_CS,
    output wire CS_N_SL,
    output wire CS_N_PU,
    output wire CS_N_PD,
    // --- W17 MISO (bi_24t, chip -> host) ---
    input  wire MISO_IN,
    output wire MISO_OUT,
    output wire MISO_OE,
    output wire MISO_IE,
    output wire MISO_CS,
    output wire MISO_SL,
    output wire MISO_PU,
    output wire MISO_PD,
    // --- W18 busy (bi_24t, chip -> host) ---
    input  wire busy_IN,
    output wire busy_OUT,
    output wire busy_OE,
    output wire busy_IE,
    output wire busy_CS,
    output wire busy_SL,
    output wire busy_PU,
    output wire busy_PD,
    // --- W19 done (bi_24t, chip -> host) ---
    input  wire done_IN,
    output wire done_OUT,
    output wire done_OE,
    output wire done_IE,
    output wire done_CS,
    output wire done_SL,
    output wire done_PU,
    output wire done_PD,
    // --- W20 wb_done (bi_24t, chip -> host) ---
    input  wire wb_done_IN,
    output wire wb_done_OUT,
    output wire wb_done_OE,
    output wire wb_done_IE,
    output wire wb_done_CS,
    output wire wb_done_SL,
    output wire wb_done_PU,
    output wire wb_done_PD,

    // --- N01 LINK_SEL (in_c): 0 = CMOS serial pins (default), 1 = LVDS lanes ---
    input  wire LINK_SEL,
    output wire LINK_SEL_PU,
    output wire LINK_SEL_PD,
    // --- N02..N07 LVDS pairs (asig_5p0 analog pads -> secondary ESD -> the receiver macro) ---
    inout  wire LVDS_SCLK_P,
    inout  wire LVDS_SCLK_N,
    inout  wire LVDS_MOSI_P,
    inout  wire LVDS_MOSI_N,
    inout  wire LVDS_CSN_P,
    inout  wire LVDS_CSN_N
);

    // ---- dedicated input pads: no pulls ----
    assign clk_PU   = 1'b0;  assign clk_PD   = 1'b0;
    assign rst_n_PU = 1'b0;  assign rst_n_PD = 1'b1;   // undriven reset = held in reset

    // ---- host -> chip input pads (SCLK/MOSI/CS_N): driver off, receiver on ----
    assign SCLK_OUT = 1'b0; assign SCLK_OE = 1'b0; assign SCLK_IE = 1'b1;
    assign SCLK_CS  = 1'b1; assign SCLK_SL = 1'b0; assign SCLK_PU = 1'b0; assign SCLK_PD = 1'b0;
    assign MOSI_OUT = 1'b0; assign MOSI_OE = 1'b0; assign MOSI_IE = 1'b1;
    assign MOSI_CS  = 1'b1; assign MOSI_SL = 1'b0; assign MOSI_PU = 1'b0; assign MOSI_PD = 1'b0;
    assign CS_N_OUT = 1'b0; assign CS_N_OE = 1'b0; assign CS_N_IE = 1'b1;
    assign CS_N_CS  = 1'b1; assign CS_N_SL = 1'b0; assign CS_N_PU = 1'b1; assign CS_N_PD = 1'b0;

    // ---- LVDS link (Mode B) ----
    // LINK_SEL pad: weak pull-down on, so an unbonded / undriven strap = CMOS.
    assign LINK_SEL_PU = 1'b0;
    assign LINK_SEL_PD = 1'b1;

    wire LVDS_RX0_O, LVDS_RX1_O, LVDS_RX2_O;   // receiver output pins (30 fF max load each)
    wire rx_lclk, rx_data, rx_frm_n;    // after the output buffers: LCLK is a clock, the others are LCLK-synchronous
    wire lvds_en, lvds_active;

    // Secondary ESD (2026-11-30): one a56_sec_esd hard macro (macros/a56_sec_esd/, the organizers'
    // io_secondary_5p0) per LVDS pad, placed between the pad and the receiver: ASIG5V = pad side,
    // to_gate = receiver side (a 90 ohm poly resistor in series, 4 x 100 um2 6 V diodes to each rail).
    // The receiver-side nets keep the LVDS_ prefix so RSZ_DONT_TOUCH_RX keeps the resizer off them too.
    // VDD/VSS reach DVDD/DVSS through the PDN (PDN_MACRO_CONNECTIONS), never in RTL.
    wire LVDS_G_SCLK_P, LVDS_G_SCLK_N, LVDS_G_MOSI_P, LVDS_G_MOSI_N, LVDS_G_CSN_P, LVDS_G_CSN_N;
    a56_sec_esd u_esd_sclk_p (.ASIG5V(LVDS_SCLK_P), .to_gate(LVDS_G_SCLK_P));
    a56_sec_esd u_esd_sclk_n (.ASIG5V(LVDS_SCLK_N), .to_gate(LVDS_G_SCLK_N));
    a56_sec_esd u_esd_mosi_p (.ASIG5V(LVDS_MOSI_P), .to_gate(LVDS_G_MOSI_P));
    a56_sec_esd u_esd_mosi_n (.ASIG5V(LVDS_MOSI_N), .to_gate(LVDS_G_MOSI_N));
    a56_sec_esd u_esd_csn_p  (.ASIG5V(LVDS_CSN_P),  .to_gate(LVDS_G_CSN_P));
    a56_sec_esd u_esd_csn_n  (.ASIG5V(LVDS_CSN_N),  .to_gate(LVDS_G_CSN_N));

    // Hard macro (LEF/GDS in macros/lvds_rx_x3/; SYNTHESIS = blackbox).  Its
    // VDD/VSS pins are tied to DVDD/DVSS by the PDN (PDN_MACRO_CONNECTIONS),
    // never in RTL.  Lane 0 = LCLK, lane 1 = DATA, lane 2 = FRAME_N
    // (RXk_O = 1 when P > N).  EN = 0 forces every output LOW: no LCLK edges.
    lvds_rx_x3 u_lvds (
        .RX0_P (LVDS_G_SCLK_P), .RX0_N (LVDS_G_SCLK_N),
        .RX1_P (LVDS_G_MOSI_P), .RX1_N (LVDS_G_MOSI_N),
        .RX2_P (LVDS_G_CSN_P),  .RX2_N (LVDS_G_CSN_N),
        .EN    (lvds_en),
        .RX0_O (LVDS_RX0_O),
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
    /* verilator lint_off PINMISSING */   // power pins: connected by the flow (PDN), never in RTL
    gf180mcu_as_sc_mcu7t3v3__clkbuff_4 u_rxbuf_lclk (.A(LVDS_RX0_O), .Y(rx_lclk));
    gf180mcu_as_sc_mcu7t3v3__clkbuff_4 u_rxbuf_data (.A(LVDS_RX1_O), .Y(rx_data));
    gf180mcu_as_sc_mcu7t3v3__clkbuff_4 u_rxbuf_frm  (.A(LVDS_RX2_O), .Y(rx_frm_n));
    /* verilator lint_on PINMISSING */
`else
    assign rx_lclk  = LVDS_RX0_O;
    assign rx_data  = LVDS_RX1_O;
    assign rx_frm_n = LVDS_RX2_O;
`endif

    // Synchronise the strap, enable the receiver, switch after its wake time.
    dla_link_sel #(.WAKE_CLKS(64)) u_link_sel (
        .clk          (clk),
        .rst_n        (rst_n),
        .link_sel_pad (LINK_SEL),
        .lvds_en      (lvds_en),
        .lvds_active  (lvds_active)
    );

    // ---- core <-> link nets ----
    wire        dla_start, dla_wr_en, dla_wr_sel, dla_rd_en;
    wire [9:0]  dla_wr_addr;
    wire signed [7:0]  dla_wr_data;
    wire [3:0]  dla_rd_addr;
    wire signed [23:0] dla_rd_data;
    wire        dla_wb_done, dla_done, dla_busy;

    // ---- legacy 4-wire CMOS bridge (LINK_SEL = 0), RTL unchanged ----
    // In Mode B it sees CS_N high, so CMOS-pin noise can never start a frame.
    wire        br_start, br_wr_en, br_wr_sel, br_rd_en, br_miso;
    wire [9:0]  br_wr_addr;
    wire signed [7:0] br_wr_data;
    wire [3:0]  br_rd_addr;
    wire        br_cs_n = lvds_active | CS_N_IN;

    dla_serial_bridge #(
        .AB_ADDR_W (10),
        .C_ADDR_W  (4),
        .DATA_W    (8),
        .ACC_W     (24)
    ) u_bridge (
        .clk      (clk),
        .rst_n    (rst_n),
        .sclk_pad (SCLK_IN),
        .mosi_pad (MOSI_IN),
        .cs_n_pad (br_cs_n),
        .miso_pad (br_miso),
        .start    (br_start),
        .wr_en    (br_wr_en),
        .wr_sel   (br_wr_sel),
        .wr_addr  (br_wr_addr),
        .wr_data  (br_wr_data),
        .rd_en    (br_rd_en),
        .rd_addr  (br_rd_addr),
        .rd_data  (dla_rd_data)
    );

    // ---- Mode B link (LINK_SEL = 1, after the receiver wake time) ----
    wire        hs_start, hs_wr_en, hs_wr_sel, hs_rd_en, hs_miso;
    wire [9:0]  hs_wr_addr;
    wire [7:0]  hs_wr_data;
    wire [3:0]  hs_rd_addr;

    hs_link u_hs (
        .clk     (clk),
        .rst_n   (rst_n),
        .enable  (lvds_active),
        .lclk    (rx_lclk),
        .din     (rx_data),
        .frm_n   (rx_frm_n),
        .miso    (hs_miso),
        .wr_en   (hs_wr_en),
        .wr_sel  (hs_wr_sel),
        .wr_addr (hs_wr_addr),
        .wr_data (hs_wr_data),
        .start   (hs_start),
        .rd_en   (hs_rd_en),
        .rd_addr (hs_rd_addr),
        .rd_data (dla_rd_data),
        // busy | done closes busy's one-clock notch between the MAC and the write-back
        .busy    (dla_busy | dla_done)
    );

    // ---- core port: whichever link is selected ----
    assign dla_start   = lvds_active ? hs_start   : br_start;
    assign dla_wr_en   = lvds_active ? hs_wr_en   : br_wr_en;
    assign dla_wr_sel  = lvds_active ? hs_wr_sel  : br_wr_sel;
    assign dla_wr_addr = lvds_active ? hs_wr_addr : br_wr_addr;
    assign dla_wr_data = lvds_active ? hs_wr_data : br_wr_data;
    assign dla_rd_en   = lvds_active ? hs_rd_en   : br_rd_en;
    assign dla_rd_addr = lvds_active ? hs_rd_addr : br_rd_addr;
    wire   miso        = lvds_active ? hs_miso    : br_miso;

    // Bare instantiation -- matches dla_engine_top's N=4/K=256/DATA_W=8/ACC_W=24
    // defaults, i.e. the exact configuration of the signed-off longtin core.
    dla_engine_top u_dla (
        .clk     (clk),
        .rst_n   (rst_n),
        .start   (dla_start),
        .wr_en   (dla_wr_en),
        .wr_sel  (dla_wr_sel),
        .wr_addr (dla_wr_addr),
        .wr_data (dla_wr_data),
        .rd_en   (dla_rd_en),
        .rd_addr (dla_rd_addr),
        .rd_data (dla_rd_data),
        .wb_done (dla_wb_done),
        .done    (dla_done),
        .busy    (dla_busy)
    );

    // ---- chip -> host output pads: drive A, output driver on, receiver off ----
    assign MISO_OUT    = miso;        assign MISO_OE    = 1'b1; assign MISO_IE    = 1'b0;
    assign MISO_CS     = 1'b0; assign MISO_SL     = 1'b0; assign MISO_PU     = 1'b0; assign MISO_PD     = 1'b0;
    assign busy_OUT    = dla_busy;    assign busy_OE    = 1'b1; assign busy_IE    = 1'b0;
    assign busy_CS     = 1'b0; assign busy_SL     = 1'b1; assign busy_PU     = 1'b0; assign busy_PD     = 1'b0;
    assign done_OUT    = dla_done;    assign done_OE    = 1'b1; assign done_IE    = 1'b0;
    assign done_CS     = 1'b0; assign done_SL     = 1'b1; assign done_PU     = 1'b0; assign done_PD     = 1'b0;
    assign wb_done_OUT = dla_wb_done; assign wb_done_OE = 1'b1; assign wb_done_IE = 1'b0;
    assign wb_done_CS  = 1'b0; assign wb_done_SL  = 1'b1; assign wb_done_PU  = 1'b0; assign wb_done_PD  = 1'b0;

    // ---- keep the unused pad-input feedbacks (Y of the output pads) alive ----
    wire _unused;
    assign _unused = &{1'b0, MISO_IN, busy_IN, done_IN, wb_done_IN};

endmodule

`default_nettype wire

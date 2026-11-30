`timescale 1ns / 1ps
`default_nettype none

// ============================================================================
// hs_link -- the Mode B LVDS link (2026-11-30): a source-synchronous, DDR,
// frame-based host link clocked by the forwarded LVDS clock lane.
//
//   LCLK domain (lclk = receiver lane 0)          clk domain (core clock)
//   hs_ddr_rx: DDR capture, bytes ──► RX FIFO ──► hs_ctrl: frames, CRC, core
//   hs_tx: MISO serialiser       ◄── TX FIFO ◄──          write/START/read port
//
// Clock domains cross only through the two hs_async_fifo instances (Gray
// pointers, 2-flip-flop synchronisers) and one 2-flip-flop synchroniser for the
// sticky RX-overflow flag.  constraints/dla_engine_chip_modeb.sdc bounds every
// crossing with set_max_delay instead of cutting it.
//
// Resets:
//   crst_n  clk domain:  a flip-flop that follows `enable` (Mode B on and awake),
//           cleared asynchronously by rst_n.  Mode B off = held in reset.
//   lrst_n  LCLK domain: asserted asynchronously while rst_n or crst_n is low,
//           released by a 2-flip-flop synchroniser on LCLK, so it needs two LCLK
//           edges after Mode B turns on (protocol: >= 8 idle LCLK periods first).
// ============================================================================
module hs_link (
    input  wire        clk,
    input  wire        rst_n,
    input  wire        enable,      // clk domain: Mode B selected and receiver awake
    // receiver lanes
    input  wire        lclk,
    input  wire        din,
    input  wire        frm_n,
    output wire        miso,
    // core
    output wire        wr_en,
    output wire        wr_sel,
    output wire [9:0]  wr_addr,
    output wire [7:0]  wr_data,
    output wire        start,
    output wire        rd_en,
    output wire [3:0]  rd_addr,
    input  wire [23:0] rd_data,
    input  wire        busy
);
    // ---- resets ----
    reg crst_q;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) crst_q <= 1'b0;
        else        crst_q <= enable;
    end
    wire crst_n = crst_q;

    wire     lrst_async_n = rst_n & crst_q;
    reg [1:0] lrst_sync;
    always @(posedge lclk or negedge lrst_async_n) begin
        if (!lrst_async_n) lrst_sync <= 2'b00;
        else               lrst_sync <= {lrst_sync[0], 1'b1};
    end
    wire lrst_n = lrst_sync[1];

    // ---- receive path ----
    wire       rx_push, rx_full, rx_empty, rx_pop, rx_ovf_l;
    wire [9:0] rx_wdata, rx_rdata;

    hs_ddr_rx u_rx (
        .lclk(lclk), .lrst_n(lrst_n), .din(din), .frm_n(frm_n),
        .push(rx_push), .pdata(rx_wdata), .full(rx_full), .ovf(rx_ovf_l)
    );

    hs_async_fifo #(.DW(10), .AW(4)) u_rx_fifo (
        .wclk(lclk), .wrst_n(lrst_n), .winc(rx_push), .wdata(rx_wdata), .wfull(rx_full),
        .rclk(clk),  .rrst_n(crst_n), .rinc(rx_pop),  .rdata(rx_rdata), .rempty(rx_empty)
    );

    reg [1:0] ovf_sync;
    always @(posedge clk or negedge crst_n) begin
        if (!crst_n) ovf_sync <= 2'b00;
        else         ovf_sync <= {ovf_sync[0], rx_ovf_l};
    end

    // ---- controller ----
    wire       tx_push, tx_full, tx_empty, tx_pop;
    wire [7:0] tx_wdata, tx_rdata;

    hs_ctrl u_ctrl (
        .clk(clk), .rst_n(crst_n),
        .rx_empty(rx_empty), .rx_data(rx_rdata), .rx_pop(rx_pop),
        .tx_full(tx_full), .tx_push(tx_push), .tx_data(tx_wdata),
        .wr_en(wr_en), .wr_sel(wr_sel), .wr_addr(wr_addr), .wr_data(wr_data),
        .start(start), .rd_en(rd_en), .rd_addr(rd_addr), .rd_data(rd_data),
        .busy(busy), .rx_ovf(ovf_sync[1])
    );

    // ---- transmit path ----
    hs_async_fifo #(.DW(8), .AW(3)) u_tx_fifo (
        .wclk(clk),  .wrst_n(crst_n), .winc(tx_push), .wdata(tx_wdata), .wfull(tx_full),
        .rclk(lclk), .rrst_n(lrst_n), .rinc(tx_pop),  .rdata(tx_rdata), .rempty(tx_empty)
    );

    hs_tx u_tx (
        .lclk(lclk), .lrst_n(lrst_n), .fifo_data(tx_rdata), .fifo_empty(tx_empty),
        .fifo_pop(tx_pop), .miso(miso)
    );
endmodule

`default_nettype wire

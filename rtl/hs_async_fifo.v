`timescale 1ns / 1ps
`default_nettype none

// ============================================================================
// hs_async_fifo -- dual-clock FIFO for the Mode B LVDS link (Cummings style).
//
// Binary + Gray pointers, AW+1 bits each (the extra MSB tells full from empty);
// only the Gray pointers cross clock domains, each through a 2-flip-flop
// synchroniser, so at most one bit of a crossing pointer changes per write or
// read clock.  The storage is a flip-flop array written in the write domain and
// read combinationally in the read domain ("first word fall-through"): rdata is
// the oldest entry whenever rempty is low.  An entry is only read after its
// write has propagated through the 2-flip-flop pointer synchroniser, so it has
// been stable for at least two read clocks.
//
//   wfull   registered; a write while wfull is ignored (the caller flags it)
//   rempty  registered; a read while rempty is ignored
//
// Resets: one per domain, each asynchronous assert (wrst_n / rrst_n come from
// the domain's own reset synchroniser, see hs_link.v).
// Formal: formal/hs_async_fifo.sby.  Tests: tb/hs_async_fifo_tb.sv.
// ============================================================================
module hs_async_fifo #(
    parameter integer DW = 10,
    parameter integer AW = 4            // depth 2**AW (AW >= 2)
) (
    // write side
    input  wire          wclk,
    input  wire          wrst_n,
    input  wire          winc,
    input  wire [DW-1:0] wdata,
    output reg           wfull,
    // read side
    input  wire          rclk,
    input  wire          rrst_n,
    input  wire          rinc,
    output wire [DW-1:0] rdata,
    output reg           rempty
);
    reg [DW-1:0] mem [0:(1<<AW)-1];

    reg [AW:0] wbin, wptr;              // write binary / Gray pointer   (wclk)
    reg [AW:0] rbin, rptr;              // read  binary / Gray pointer   (rclk)
    reg [AW:0] wq1_rptr, wq2_rptr;      // rptr synchronised into wclk
    reg [AW:0] rq1_wptr, rq2_wptr;      // wptr synchronised into rclk

    // ---------------- write domain ----------------
    wire          wpush  = winc & ~wfull;
    wire [AW:0]   wbin_n = wbin + {{AW{1'b0}}, wpush};
    wire [AW:0]   wgry_n = (wbin_n >> 1) ^ wbin_n;

    always @(posedge wclk or negedge wrst_n) begin
        if (!wrst_n) begin
            wbin     <= {(AW+1){1'b0}};
            wptr     <= {(AW+1){1'b0}};
            wq1_rptr <= {(AW+1){1'b0}};
            wq2_rptr <= {(AW+1){1'b0}};
            wfull    <= 1'b0;
        end else begin
            wbin     <= wbin_n;
            wptr     <= wgry_n;
            wq1_rptr <= rptr;
            wq2_rptr <= wq1_rptr;
            // full: next write pointer = synchronised read pointer with the two MSBs inverted
            wfull    <= (wgry_n == {~wq2_rptr[AW:AW-1], wq2_rptr[AW-2:0]});
        end
    end

    always @(posedge wclk) begin
        if (wpush) mem[wbin[AW-1:0]] <= wdata;
    end

    // ---------------- read domain ----------------
    wire          rpop   = rinc & ~rempty;
    wire [AW:0]   rbin_n = rbin + {{AW{1'b0}}, rpop};
    wire [AW:0]   rgry_n = (rbin_n >> 1) ^ rbin_n;

    always @(posedge rclk or negedge rrst_n) begin
        if (!rrst_n) begin
            rbin     <= {(AW+1){1'b0}};
            rptr     <= {(AW+1){1'b0}};
            rq1_wptr <= {(AW+1){1'b0}};
            rq2_wptr <= {(AW+1){1'b0}};
            rempty   <= 1'b1;
        end else begin
            rbin     <= rbin_n;
            rptr     <= rgry_n;
            rq1_wptr <= wptr;
            rq2_wptr <= rq1_wptr;
            rempty   <= (rgry_n == rq2_wptr);
        end
    end

    assign rdata = mem[rbin[AW-1:0]];
endmodule

`default_nettype wire

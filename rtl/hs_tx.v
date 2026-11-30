`timescale 1ns / 1ps
`default_nettype none

// ============================================================================
// hs_tx -- Mode B read-back serialiser, LCLK domain, drives MISO.
//
// Pops response bytes from the TX FIFO and sends each one as
//     1 start bit (HIGH), then 8 data bits MSB first
// one bit per LCLK period (SDR, launched on the LCLK rising edge), MISO LOW when
// idle.  At LCLK = 50-100 MHz that is 50-100 Mb/s on the CMOS MISO pad.  Because
// every byte carries its own start bit, a gap between bytes (TX FIFO briefly
// empty) is harmless: the host hunts for the next HIGH bit.  The host samples
// MISO at a fixed, trained delay after its own LCLK edge (the round trip
// receiver -> clock tree -> flip-flop -> pad -> board; TEST_PLAN Mode B).
// ============================================================================
module hs_tx (
    input  wire       lclk,
    input  wire       lrst_n,
    input  wire [7:0] fifo_data,   // first-word-fall-through data
    input  wire       fifo_empty,
    output reg        fifo_pop,
    output reg        miso
);
    reg        busy;
    reg  [2:0] cnt;
    reg  [7:0] sh;

    always @(posedge lclk or negedge lrst_n) begin
        if (!lrst_n) begin
            busy     <= 1'b0;
            cnt      <= 3'd0;
            sh       <= 8'd0;
            fifo_pop <= 1'b0;
            miso     <= 1'b0;
        end else begin
            fifo_pop <= 1'b0;
            if (!busy) begin
                if (!fifo_empty && !fifo_pop) begin    // start bit, take the byte
                    sh       <= fifo_data;
                    fifo_pop <= 1'b1;
                    miso     <= 1'b1;
                    busy     <= 1'b1;
                    cnt      <= 3'd0;
                end else begin
                    miso     <= 1'b0;
                end
            end else begin
                miso <= sh[7];
                sh   <= {sh[6:0], 1'b0};
                cnt  <= cnt + 3'd1;
                if (cnt == 3'd7) busy <= 1'b0;
            end
        end
    end
endmodule

`default_nettype wire

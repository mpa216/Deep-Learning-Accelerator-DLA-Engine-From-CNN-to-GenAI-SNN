`timescale 1ns / 1ps
`default_nettype none

// ============================================================================
// hs_ddr_rx -- Mode B receive deserialiser, LCLK domain.
//
// Lanes (outputs of the lvds_rx_x3 macro):
//   lclk    lane 0: forwarded clock from the host, 50-100 MHz
//   din     lane 1: data, DDR (one bit on each LCLK edge) = 100-200 Mb/s
//   frm_n   lane 2: frame marker, LOW for every bit of a frame
// The host sends data and frame centre-aligned: each bit is stable around the
// LCLK edge that samples it (e.g. an FPGA ODDR with a 90-degree shifted clock).
//
// Bit order: a frame starts on a RISING-edge bit, carries whole bytes, MSB first.
// Bit 2i of the frame is sampled on a rising edge, bit 2i+1 on the falling edge
// after it.  frm_n is sampled on the rising edge only, once per bit pair.
//
// Each rising edge sees the pair captured during the previous LCLK period:
//   {d_r, d_f} = {bit sampled at the previous rising edge, bit sampled at the
//                 falling edge after it},  f_r = frm_n at that rising edge.
// Four pairs make a byte.  Pushed into the RX FIFO as {tag, byte}:
//   tag 2'b01  first byte of a frame (SOF)
//   tag 2'b00  further byte
//   tag 2'b10  end-of-frame token, pushed one LCLK period after frm_n rises;
//              byte[0] = 1 if the frame did not end on a byte boundary
// The end of a frame is seen only on LCLK edges: the host keeps LCLK running for
// at least 4 periods with frm_n high after every frame (protocol rule, TEST_PLAN).
//
// ovf: sticky, a push found the FIFO full (byte or token lost).
// ============================================================================
module hs_ddr_rx (
    input  wire       lclk,
    input  wire       lrst_n,      // LCLK-domain reset (async assert, LCLK-synchronous release)
    input  wire       din,
    input  wire       frm_n,
    output reg        push,
    output reg  [9:0] pdata,       // {tag[1:0], byte[7:0]}
    input  wire       full,
    output reg        ovf
);
    localparam [1:0] TAG_DATA = 2'b00, TAG_SOF = 2'b01, TAG_EOF = 2'b10;

    // ---- DDR capture ----
    // The two data samples need no reset (they only matter inside a frame, whose
    // start is decided by f_r), so they map to the library's plain dfxtp_2 /
    // dfxtn_2: the falling-edge sample is a true negative-edge flip-flop, with
    // no inverter in its clock (the AS library has no negative-edge flip-flop
    // with reset).
    reg d_r, d_f;                  // rising- / falling-edge data samples
    reg f_r;                       // rising-edge frame sample
    always @(posedge lclk) d_r <= din;
    always @(negedge lclk) d_f <= din;
    always @(posedge lclk or negedge lrst_n) begin
        if (!lrst_n) f_r <= 1'b1;
        else         f_r <= frm_n;
    end

    // ---- byte assembly (rising edge) ----
    wire       in_frame = ~f_r;
    wire [1:0] pair     = {d_r, d_f};
    reg        prev_in;            // previous pair was in a frame
    reg        first;              // next byte is the first of its frame
    reg  [1:0] cnt;                // pairs collected in the current byte
    reg  [5:0] sh;

    always @(posedge lclk or negedge lrst_n) begin
        if (!lrst_n) begin
            prev_in <= 1'b0;
            first   <= 1'b0;
            cnt     <= 2'd0;
            sh      <= 6'd0;
            push    <= 1'b0;
            pdata   <= 10'd0;
            ovf     <= 1'b0;
        end else begin
            push    <= 1'b0;
            prev_in <= in_frame;
            if (in_frame) begin
                sh <= {sh[3:0], pair};
                if (!prev_in) begin                // first pair of a new frame
                    first <= 1'b1;
                    cnt   <= 2'd1;
                end else if (cnt == 2'd3) begin    // fourth pair: byte complete
                    push  <= 1'b1;
                    pdata <= {(first ? TAG_SOF : TAG_DATA), sh, pair};
                    first <= 1'b0;
                    cnt   <= 2'd0;
                    if (full) ovf <= 1'b1;
                end else begin
                    cnt <= cnt + 2'd1;
                end
            end else if (prev_in) begin            // frame just ended: end token
                push  <= 1'b1;
                pdata <= {TAG_EOF, 7'd0, (cnt != 2'd0)};
                cnt   <= 2'd0;
                first <= 1'b0;
                if (full) ovf <= 1'b1;
            end
        end
    end
endmodule

`default_nettype wire

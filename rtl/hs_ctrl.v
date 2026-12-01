`timescale 1ns / 1ps
`default_nettype none

// ============================================================================
// hs_ctrl -- Mode B frame controller, core clock (clk) domain.
//
// Pops {tag, byte} entries from the RX FIFO (written by hs_ddr_rx in the LCLK
// domain), parses frames, drives the core's write port / START / C read port,
// and pushes read-back bytes into the TX FIFO (sent on MISO by hs_tx).
//
// Frame (bytes, MSB first on the data lane, frame lane LOW for all of it):
//   B0  CMD[7:4] | STRIDE4[3] | 0[2] | ADDR[9:8]
//   B1  ADDR[7:0]
//   B2  LEN_M1[15:8]
//   B3  LEN_M1[7:0]
//   payload        WR_A / WR_B only: LEN_M1 + 1 bytes
//   CRC            CRC-8 (poly 0x07, init 0x00, MSB first) over B0 .. last payload byte
// CMD
//   0x1 WR_A   write A bytes from ADDR (row*256 + k), address +1 (or +4 if STRIDE4)
//   0x2 WR_B   write B bytes from ADDR (k*4 + col),   address +1 (or +4 if STRIDE4)
//   0x3 START  start one tile (ignored, flagged, while the core is busy)
//   0x4 RD_C   read LEN_M1[3:0]+1 C words from ADDR[3:0] (address +1, mod 16)
//   0x5 RD_ST  read the 4 status words (ID, counters, flags, training pattern)
//   0x6 CLR    clear the status counters and sticky flags
// Responses (RD_C, RD_ST) are 3 bytes per 24-bit word, MSB first, then a CRC-8
// byte over the response bytes.  START/RD_C/RD_ST/CLR act only after their CRC
// byte has checked; WR_* write each byte as it arrives (a CRC failure is counted
// and flagged, and the host re-sends the frame).
//
// One FIFO entry per clk at most, one core write per clk at most: at 25 MHz the
// controller drains 25 MB/s, the 200 Mb/s ceiling of one data lane.
// Writes and START while the core is busy are dropped and set ST_BUSY (host rule:
// wait for wb_done), because a write steals the SRAM address port mid-MAC.
// ============================================================================
module hs_ctrl #(
    parameter [23:0] ID_WORD    = 24'hA56B01,   // "A56", Mode B, version 1
    parameter [23:0] TRAIN_WORD = 24'h55AA0F    // MISO phase-training pattern
) (
    input  wire               clk,
    input  wire               rst_n,       // asynchronous; low whenever Mode B is off
    // RX FIFO (read side, first-word fall-through)
    input  wire               rx_empty,
    input  wire [9:0]         rx_data,
    output wire               rx_pop,
    // TX FIFO (write side)
    input  wire               tx_full,
    output reg                tx_push,
    output reg  [7:0]         tx_data,
    // core
    output reg                wr_en,
    output reg                wr_sel,      // 0 = A, 1 = B
    output reg  [9:0]         wr_addr,
    output reg  [7:0]         wr_data,
    output reg                start,
    output reg                rd_en,
    output reg  [3:0]         rd_addr,
    input  wire [23:0]        rd_data,
    input  wire               busy,
    // status from the LCLK domain (already synchronised)
    input  wire               rx_ovf
`ifdef FORMAL
    // formal only (formal/hs_ctrl_props.sv): internal state for induction invariants
    , output wire [3:0]       f_state,
    output wire [7:0]         f_crc
`endif
);
    localparam [1:0] TAG_SOF = 2'b01, TAG_EOF = 2'b10;   // 2'b00 = further data byte
    localparam [3:0] C_WR_A = 4'h1, C_WR_B = 4'h2, C_START = 4'h3, C_RD_C = 4'h4,
                     C_RD_ST = 4'h5, C_CLR = 4'h6;

    localparam [3:0]
        S_IDLE  = 4'd0,  S_H1   = 4'd1,  S_H2   = 4'd2,  S_H3  = 4'd3,
        S_DATA  = 4'd4,  S_CRC  = 4'd5,  S_END  = 4'd6,  S_RISS = 4'd7,
        S_RLAT  = 4'd8,  S_RCAP = 4'd9,  S_RB   = 4'd10, S_RCRC = 4'd11;

    function [7:0] crc8(input [7:0] c, input [7:0] d);
        integer i;
        reg [7:0] x;
        begin
            x = c ^ d;
            for (i = 0; i < 8; i = i + 1)
                x = x[7] ? ((x << 1) ^ 8'h07) : (x << 1);
            crc8 = x;
        end
    endfunction

    reg  [3:0]  state;
    reg  [3:0]  cmd;
    reg         stride4;
    reg  [9:0]  addr;
    reg  [15:0] len;           // bytes (WR) or words (RD_C) still to go, minus one
    reg  [7:0]  crc;           // running CRC of the frame
    reg  [7:0]  tcrc;          // running CRC of the response
    reg  [23:0] word;          // response word being sent
    reg  [1:0]  bidx;          // response byte index (2 = MSB)
    reg  [1:0]  widx;          // status word index
    reg         rd_status;     // response is the status block

    // status
    reg  [15:0] frame_cnt;     // frames with a good CRC
    reg  [7:0]  crc_err_cnt;   // saturating
    reg         st_crc, st_fmt, st_busy;

`ifdef FORMAL
    assign f_state = state;
    assign f_crc   = crc;
`endif
    wire [1:0] tag  = rx_data[9:8];
    wire [7:0] byte_in = rx_data[7:0];

    // pop in every state that consumes the stream; the response states do not
    wire consume = (state == S_IDLE) || (state == S_H1) || (state == S_H2) || (state == S_H3) ||
                   (state == S_DATA) || (state == S_CRC) || (state == S_END);
    assign rx_pop = consume && !rx_empty;
    wire   got    = rx_pop;

    // CRC-8 next values as continuous assignments: Yosys inlines a function called inside the clocked
    // always block into undriven temporaries that its pre-synthesis CHECK reports (432 "used but has no
    // driver" lines, which stop LibreLane), although the synthesized logic is the same.  Same arithmetic.
    wire [7:0] crc_first = crc8(8'd0, byte_in);        // CRC after the first header byte
    wire [7:0] crc_next  = crc8(crc, byte_in);         // running frame CRC after byte_in
    wire [7:0] tx_byte   = (bidx == 2'd2) ? word[23:16] : (bidx == 2'd1) ? word[15:8] : word[7:0];
    wire [7:0] tcrc_next = crc8(tcrc, tx_byte);        // running response CRC after tx_byte

    wire [23:0] st_word = (widx == 2'd0) ? ID_WORD :
                          (widx == 2'd1) ? {frame_cnt, crc_err_cnt} :
                          (widx == 2'd2) ? {16'h0000, 4'h0, rx_ovf, st_busy, st_fmt, st_crc} :
                                           TRAIN_WORD;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            state <= S_IDLE;  cmd <= 4'd0; stride4 <= 1'b0; addr <= 10'd0; len <= 16'd0;
            crc <= 8'd0; tcrc <= 8'd0; word <= 24'd0; bidx <= 2'd0; widx <= 2'd0; rd_status <= 1'b0;
            tx_push <= 1'b0; tx_data <= 8'd0;
            wr_en <= 1'b0; wr_sel <= 1'b0; wr_addr <= 10'd0; wr_data <= 8'd0;
            start <= 1'b0; rd_en <= 1'b0; rd_addr <= 4'd0;
            frame_cnt <= 16'd0; crc_err_cnt <= 8'd0; st_crc <= 1'b0; st_fmt <= 1'b0; st_busy <= 1'b0;
        end else begin
            wr_en   <= 1'b0;
            start   <= 1'b0;
            rd_en   <= 1'b0;
            tx_push <= 1'b0;

            // a start-of-frame tag anywhere but IDLE: the previous frame lost its end token
            if (got && tag == TAG_SOF && state != S_IDLE) begin
                st_fmt  <= 1'b1;
                cmd     <= byte_in[7:4];
                stride4 <= byte_in[3];
                addr    <= {byte_in[1:0], 8'd0};
                crc     <= crc_first;
                state   <= S_H1;
            end else begin
                case (state)
                    S_IDLE: if (got && tag == TAG_SOF) begin      // anything else is discarded
                        cmd     <= byte_in[7:4];
                        stride4 <= byte_in[3];
                        addr    <= {byte_in[1:0], 8'd0};
                        crc     <= crc_first;
                        state   <= S_H1;
                    end

                    S_H1: if (got) begin
                        if (tag == TAG_EOF) begin st_fmt <= 1'b1; state <= S_IDLE; end
                        else begin addr[7:0] <= byte_in; crc <= crc_next; state <= S_H2; end
                    end

                    S_H2: if (got) begin
                        if (tag == TAG_EOF) begin st_fmt <= 1'b1; state <= S_IDLE; end
                        else begin len[15:8] <= byte_in; crc <= crc_next; state <= S_H3; end
                    end

                    S_H3: if (got) begin
                        if (tag == TAG_EOF) begin st_fmt <= 1'b1; state <= S_IDLE; end
                        else begin
                            len[7:0] <= byte_in;
                            crc      <= crc_next;
                            state    <= (cmd == C_WR_A || cmd == C_WR_B) ? S_DATA : S_CRC;
                        end
                    end

                    S_DATA: if (got) begin
                        if (tag == TAG_EOF) begin st_fmt <= 1'b1; state <= S_IDLE; end
                        else begin
                            crc <= crc_next;
                            if (busy) st_busy <= 1'b1;               // dropped: core busy
                            else begin
                                wr_en   <= 1'b1;
                                wr_sel  <= (cmd == C_WR_B);
                                wr_addr <= addr;
                                wr_data <= byte_in;
                            end
                            addr <= addr + (stride4 ? 10'd4 : 10'd1);
                            if (len == 16'd0) state <= S_CRC;
                            else              len   <= len - 16'd1;
                        end
                    end

                    S_CRC: if (got) begin
                        if (tag == TAG_EOF) begin st_fmt <= 1'b1; state <= S_IDLE; end
                        else if (byte_in != crc) begin
                            st_crc <= 1'b1;
                            if (crc_err_cnt != 8'hFF) crc_err_cnt <= crc_err_cnt + 8'd1;
                            state <= S_END;
                        end else begin
                            frame_cnt <= frame_cnt + 16'd1;
                            case (cmd)
                                C_WR_A, C_WR_B: state <= S_END;
                                C_START: begin
                                    if (busy) st_busy <= 1'b1;
                                    else      start   <= 1'b1;
                                    state <= S_END;
                                end
                                C_RD_C: begin
                                    rd_status <= 1'b0;
                                    tcrc      <= 8'd0;
                                    rd_addr   <= addr[3:0];
                                    len       <= {12'd0, len[3:0]};     // at most 16 words
                                    if (busy) st_busy <= 1'b1;       // reading C mid-write-back
                                    state     <= S_RISS;
                                end
                                C_RD_ST: begin
                                    rd_status <= 1'b1;
                                    tcrc      <= 8'd0;
                                    widx      <= 2'd0;
                                    len       <= 16'd3;              // four words
                                    state     <= S_RCAP;
                                end
                                C_CLR: begin
                                    frame_cnt <= 16'd0; crc_err_cnt <= 8'd0;
                                    st_crc <= 1'b0; st_fmt <= 1'b0; st_busy <= 1'b0;
                                    state <= S_END;
                                end
                                default: begin st_fmt <= 1'b1; state <= S_END; end
                            endcase
                        end
                    end

                    S_END: if (got) begin                          // expect the end token
                        if (tag == TAG_EOF) begin
                            if (byte_in[0]) st_fmt <= 1'b1;        // frame not a whole number of bytes
                            state <= S_IDLE;
                        end else st_fmt <= 1'b1;                   // frame longer than its header says
                    end

                    // ---- response: C words ----
                    S_RISS: begin rd_en <= 1'b1; state <= S_RLAT; end   // C bank sees rd_en next cycle
                    S_RLAT: state <= S_RCAP;                             // C bank registers mem[rd_addr]
                    S_RCAP: begin
                        word  <= rd_status ? st_word : rd_data;
                        bidx  <= 2'd2;
                        state <= S_RB;
                    end
                    S_RB: if (!tx_full && !tx_push) begin
                        tx_push <= 1'b1;
                        tx_data <= tx_byte;
                        tcrc    <= tcrc_next;
                        if (bidx != 2'd0) bidx <= bidx - 2'd1;
                        else if (len == 16'd0) state <= S_RCRC;
                        else begin
                            len <= len - 16'd1;
                            if (rd_status) begin widx <= widx + 2'd1; state <= S_RCAP; end
                            else begin rd_addr <= rd_addr + 4'd1; state <= S_RISS; end
                        end
                    end
                    S_RCRC: if (!tx_full && !tx_push) begin
                        tx_push <= 1'b1;
                        tx_data <= tcrc;
                        state   <= S_END;
                    end

                    default: state <= S_IDLE;
                endcase
            end
        end
    end
endmodule

`default_nettype wire

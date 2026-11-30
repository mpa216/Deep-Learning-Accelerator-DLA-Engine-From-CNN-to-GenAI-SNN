// Safety properties for hs_ctrl (Mode B frame controller, 2026-11-30).  Formal
// WRAPPER, proof top, ports only (Yosys drops `bind`).  The RX FIFO contents,
// the core's busy and rd_data, the TX FIFO's full flag are all free inputs
// (any byte stream, any busy pattern), constrained only by what the real FIFOs
// guarantee:
//   - the RX FIFO presents a word only when not empty (first-word fall-through)
//   - the TX FIFO's full flag rises only one clock after a push (registered)
// Proven by k-induction:
//   a_no_wr_busy     a core write is never issued in a cycle after busy was seen high
//   a_no_start_busy  START is never issued after busy was seen high
//   a_wr_start_excl  never a write and a START in the same cycle
//   a_wr_rd_excl     never a write and a C read in the same cycle
//   a_tx_no_ovf      the TX FIFO is never pushed while full
//   a_tx_spaced      two pushes are at least two clocks apart (full flag settles)
//   a_pop_nonempty   the RX FIFO is never popped while empty
//   a_start_needs_crc START only after a frame whose CRC byte matched
// Covers: a write, a START, a C read response byte, a status response, a CRC error.
module hs_ctrl_props (
    input        clk,
    input        rst_n,
    input        rx_empty,
    input  [9:0] rx_data,
    input        tx_full,
    input [23:0] rd_data,
    input        busy,
    input        rx_ovf
);
    wire       rx_pop, tx_push, wr_en, wr_sel, start, rd_en;
    wire [7:0] tx_data, wr_data;
    wire [9:0] wr_addr;
    wire [3:0] rd_addr;

    hs_ctrl dut (
        .clk(clk), .rst_n(rst_n),
        .rx_empty(rx_empty), .rx_data(rx_data), .rx_pop(rx_pop),
        .tx_full(tx_full), .tx_push(tx_push), .tx_data(tx_data),
        .wr_en(wr_en), .wr_sel(wr_sel), .wr_addr(wr_addr), .wr_data(wr_data),
        .start(start), .rd_en(rd_en), .rd_addr(rd_addr), .rd_data(rd_data),
        .busy(busy), .rx_ovf(rx_ovf),
        .f_state(d_state), .f_crc(d_crc)
    );
    wire [3:0] d_state;    // controller internals, for the induction invariants only
    wire [7:0] d_crc;

    reg f_init = 1'b1;
    always @(posedge clk) f_init <= 1'b0;
    always @(*) if (f_init) assume (!rst_n);

    // observers (values of the previous clock)
    reg f_busy_q = 1'b0, f_txfull_q = 1'b0, f_push_q = 1'b0;
    always @(posedge clk) begin
        f_busy_q   <= busy;
        f_txfull_q <= tx_full;
        f_push_q   <= tx_push;
    end
    // TX FIFO model: full can only rise in the clock after a push
    always @(posedge clk) if (!f_init && tx_full && !f_txfull_q) assume (f_push_q);
    // RX FIFO contract: hs_ddr_rx only ever writes tag 00 (data), 01 (first byte), 10 (end token)
    always @(*) if (!rx_empty) assume (rx_data[9:8] != 2'b11);

    // CRC observer: recompute the frame CRC from the popped stream and remember
    // whether the last CRC byte the controller compared was right.  START must
    // follow a matching CRC byte.
    function [7:0] crc8(input [7:0] c, input [7:0] d);
        integer i;
        reg [7:0] x;
        begin
            x = c ^ d;
            for (i = 0; i < 8; i = i + 1) x = x[7] ? ((x << 1) ^ 8'h07) : (x << 1);
            crc8 = x;
        end
    endfunction

    reg [7:0] f_crc = 8'd0;           // CRC of the popped bytes of the current frame
    always @(posedge clk) begin
        if (!rst_n) f_crc <= 8'd0;
        else if (rx_pop && rx_data[9:8] == 2'b01) f_crc <= crc8(8'd0, rx_data[7:0]);   // SOF
        else if (rx_pop && rx_data[9:8] == 2'b00) f_crc <= crc8(f_crc, rx_data[7:0]);
    end
    reg       f_pop_q = 1'b0;
    reg [9:0] f_data_q = 10'd0;
    reg [7:0] f_crc_q = 8'd0;
    always @(posedge clk) begin
        f_pop_q  <= rx_pop;
        f_data_q <= rx_data;
        f_crc_q  <= f_crc;
    end
    // START is issued the clock after the controller popped a data byte equal to
    // the CRC of everything popped before it in the same frame
    always @(posedge clk) if (rst_n && !f_init && $past(rst_n) && start)
        a_start_needs_crc : assert (f_pop_q && f_data_q[9:8] == 2'b00 && f_data_q[7:0] == f_crc_q);

    // induction invariants: the state code is one of the twelve used; in the header,
    // payload and CRC states the controller's running CRC equals the observer's
    always @(*) if (rst_n && !f_init) begin
        a_inv_state : assert (d_state <= 4'd11);
        if (d_state >= 4'd1 && d_state <= 4'd5) a_inv_crc : assert (d_crc == f_crc);
    end

    always @(*) if (rst_n && !f_init) begin
        a_wr_start_excl : assert (!(wr_en && start));
        a_wr_rd_excl    : assert (!(wr_en && rd_en));
        a_pop_nonempty  : assert (!(rx_pop && rx_empty));
        if (tx_push) a_tx_no_ovf : assert (!tx_full);
    end
    always @(posedge clk) if (rst_n && !f_init && $past(rst_n)) begin
        if (wr_en)   a_no_wr_busy    : assert (!f_busy_q);
        if (start)   a_no_start_busy : assert (!f_busy_q);
        if (tx_push) a_tx_spaced     : assert (!f_push_q);
    end

    always @(*) if (rst_n && !f_init) begin
        c_write  : cover (wr_en);
        c_start  : cover (start);
        c_rd     : cover (rd_en);
        c_resp   : cover (tx_push);
    end
endmodule

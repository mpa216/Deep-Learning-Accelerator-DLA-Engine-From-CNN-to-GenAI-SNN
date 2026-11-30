// Safety properties for hs_async_fifo (Mode B link, 2026-11-30).  Formal WRAPPER
// (this module is the proof top and instantiates the RTL; Yosys drops `bind`).
// Two free clocks (SymbiYosys multiclock): the solver may order the write and
// read clock edges ANY way it likes, so every interleaving of two unrelated
// clocks is covered.  Observer counters count accepted writes and reads, so the
// properties need no access to the FIFO's internal pointers:
//   a_occ_bound    the FIFO never holds more than its depth (no overflow)
//   a_nonempty_ok  rempty LOW only when a word really is stored (no underflow)
//   a_notfull_ok   wfull LOW only when a slot really is free
//   a_data         a tracked word (any index, chosen by the solver) comes out
//                  with the value it went in with: no loss, reorder or corruption
//   (the Gray encoding itself -- one bit per pointer step -- is structural: binary +1
//    converted to Gray; the properties above check its end-to-end consequence)
// Small instance (DW 2, AW 2: depth 4) so bounded model checking reaches many
// wrap-arounds.  Mode: BMC to the depth in hs_async_fifo.sby.
module hs_async_fifo_props (
    input wclk, input rclk,
    input wrst_n, input rrst_n,
    input winc, input rinc,
    input [1:0] wdata
);
    localparam integer DW = 2, AW = 2, DEPTH = 1 << AW;
    wire        wfull, rempty;
    wire [DW-1:0] rdata;

    hs_async_fifo #(.DW(DW), .AW(AW)) dut (
        .wclk(wclk), .wrst_n(wrst_n), .winc(winc), .wdata(wdata), .wfull(wfull),
        .rclk(rclk), .rrst_n(rrst_n), .rinc(rinc), .rdata(rdata), .rempty(rempty)
    );

    // ---- reset: both domains start in reset; once released a domain stays out ----
    reg f_init = 1'b1;
    always @($global_clock) f_init <= 1'b0;
    always @(*) if (f_init) assume (!wrst_n && !rrst_n);
    reg f_w_rel = 1'b0, f_r_rel = 1'b0;
    always @($global_clock) begin
        if (wrst_n) f_w_rel <= 1'b1;
        if (rrst_n) f_r_rel <= 1'b1;
    end
    always @(*) begin
        if (f_w_rel) assume (wrst_n);
        if (f_r_rel) assume (rrst_n);
    end
    // the read side leaves reset no earlier than the write side (hs_link: crst_n first,
    // lrst_n two LCLK edges later is the RX FIFO's write side... both orders are legal;
    // keep both free -- no assumption here)

    // ---- observer: accepted writes / reads (counted on the domain's own clock) ----
    localparam integer CW = AW + 3;
    reg [CW-1:0] f_wcnt = 0, f_rcnt = 0;
    always @(posedge wclk) if (wrst_n && winc && !wfull)  f_wcnt <= f_wcnt + 1'b1;
    always @(posedge rclk) if (rrst_n && rinc && !rempty) f_rcnt <= f_rcnt + 1'b1;
    wire [CW-1:0] f_occ = f_wcnt - f_rcnt;

    // ---- tracked word ----
    (* anyconst *) reg [CW-1:0] f_idx;
    reg [DW-1:0] f_val = 0;
    reg          f_have = 1'b0;
    always @(posedge wclk) if (wrst_n && winc && !wfull && f_wcnt == f_idx) begin
        f_val  <= wdata;
        f_have <= 1'b1;
    end

    always @(*) if (!f_init && wrst_n && rrst_n) begin
        a_occ_bound   : assert (f_occ <= DEPTH);
        if (!rempty) a_nonempty_ok : assert (f_occ != 0);
        if (!wfull)  a_notfull_ok  : assert (f_occ != DEPTH);
        // the word at the head of the FIFO is the tracked one: it must carry its value
        if (!rempty && f_have && f_rcnt == f_idx) a_data : assert (rdata == f_val);
    end

    // ---- covers: the FIFO really fills and drains ----
    always @(*) if (!f_init && wrst_n && rrst_n) begin
        c_full  : cover (wfull && f_occ == DEPTH);
        c_wrap  : cover (f_rcnt == DEPTH + 1);      // one full lap of the pointers
    end
endmodule

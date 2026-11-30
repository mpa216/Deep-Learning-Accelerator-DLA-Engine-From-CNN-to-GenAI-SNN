`timescale 1ns / 1ps

// ============================================================================
// dla_engine_chip_modeb_tb -- the Mode B LVDS link on the whole chip, through
// the pads (2026-11-30).  Core clock 25 MHz (40 ns).  Checks, in order:
//   T1  LINK_SEL = 0: the CMOS bridge, d3004n4 column 0 -> the 4 signed-off goldens
//   T2  LINK_SEL = 1, LCLK 100 MHz (200 Mb/s): RD_ST returns the ID and training words
//   T3  all four B columns (one 1024-byte WR_B burst) + one 1024-byte WR_A burst,
//       START, RD_C of all 16 C words -> d3004n4x4 goldens; status counters
//   T4  STRIDE4 WR_B of column 0 only (the batch-1 layout) -> column 0 = d3004n4,
//       columns 1-3 unchanged
//   T5  a frame with a bad CRC is counted and flagged; CLR clears it
//   T6  WR_A sent before the tile finished: bytes during busy are dropped and
//       flagged, the result is unchanged
//   T7  LCLK stopped between frames and restarted (protocol: >= 4 idle periods)
//   T8  LCLK 50 MHz (100 Mb/s) with +-0.3 ns edge jitter, T3 again
//   T9  core clock slowed to 20 MHz under a 200 Mb/s burst: the RX FIFO overflows
//       and the sticky overflow flag is set (negative test of the detector)
//   T10 LINK_SEL = 0 again: the CMOS bridge reads the C words Mode B produced
// CMOS SCLK/MOSI/CS_N carry random noise during every Mode B test.
// Optional: +define+VCD.  GLS: +define+GLS with the netlist (see the run script).
// ============================================================================
module dla_engine_chip_modeb_tb;
    localparam int N = 4;
    localparam int K = 256;
    localparam int SCLK_HALF_PERIOD_CLKS = 3;

    reg clk;
    reg rst_n;
    real clk_half = 20.0;                     // 25 MHz
    initial begin clk = 1'b0; forever #(clk_half) clk = ~clk; end

    reg SCLK_IN, MOSI_IN, CS_N_IN;
    reg MISO_IN, busy_IN, done_IN, wb_done_IN;
    reg link_sel = 1'b0;
    reg lsclk_p = 1'b0, lsclk_n = 1'b1, lmosi_p = 1'b0, lmosi_n = 1'b1, lcsn_p = 1'b1, lcsn_n = 1'b0;
    wire LVDS_SCLK_P = lsclk_p, LVDS_SCLK_N = lsclk_n;
    wire LVDS_MOSI_P = lmosi_p, LVDS_MOSI_N = lmosi_n;
    wire LVDS_CSN_P  = lcsn_p,  LVDS_CSN_N  = lcsn_n;

    wire clk_PU, clk_PD, rst_n_PU, rst_n_PD;
    wire SCLK_OUT, SCLK_OE, SCLK_IE, SCLK_CS, SCLK_SL, SCLK_PU, SCLK_PD;
    wire MOSI_OUT, MOSI_OE, MOSI_IE, MOSI_CS, MOSI_SL, MOSI_PU, MOSI_PD;
    wire CS_N_OUT, CS_N_OE, CS_N_IE, CS_N_CS, CS_N_SL, CS_N_PU, CS_N_PD;
    wire MISO_OUT, MISO_OE, MISO_IE, MISO_CS, MISO_SL, MISO_PU, MISO_PD;
    wire busy_OUT, busy_OE, busy_IE, busy_CS, busy_SL, busy_PU, busy_PD;
    wire done_OUT, done_OE, done_IE, done_CS, done_SL, done_PU, done_PD;
    wire wb_done_OUT, wb_done_OE, wb_done_IE, wb_done_CS, wb_done_SL, wb_done_PU, wb_done_PD;

    dla_engine_chip dut (
        .clk(clk), .clk_PU(clk_PU), .clk_PD(clk_PD),
        .rst_n(rst_n), .rst_n_PU(rst_n_PU), .rst_n_PD(rst_n_PD),
        .SCLK_IN(SCLK_IN), .SCLK_OUT(SCLK_OUT), .SCLK_OE(SCLK_OE), .SCLK_IE(SCLK_IE),
        .SCLK_CS(SCLK_CS), .SCLK_SL(SCLK_SL), .SCLK_PU(SCLK_PU), .SCLK_PD(SCLK_PD),
        .MOSI_IN(MOSI_IN), .MOSI_OUT(MOSI_OUT), .MOSI_OE(MOSI_OE), .MOSI_IE(MOSI_IE),
        .MOSI_CS(MOSI_CS), .MOSI_SL(MOSI_SL), .MOSI_PU(MOSI_PU), .MOSI_PD(MOSI_PD),
        .CS_N_IN(CS_N_IN), .CS_N_OUT(CS_N_OUT), .CS_N_OE(CS_N_OE), .CS_N_IE(CS_N_IE),
        .CS_N_CS(CS_N_CS), .CS_N_SL(CS_N_SL), .CS_N_PU(CS_N_PU), .CS_N_PD(CS_N_PD),
        .MISO_IN(MISO_IN), .MISO_OUT(MISO_OUT), .MISO_OE(MISO_OE), .MISO_IE(MISO_IE),
        .MISO_CS(MISO_CS), .MISO_SL(MISO_SL), .MISO_PU(MISO_PU), .MISO_PD(MISO_PD),
        .busy_IN(busy_IN), .busy_OUT(busy_OUT), .busy_OE(busy_OE), .busy_IE(busy_IE),
        .busy_CS(busy_CS), .busy_SL(busy_SL), .busy_PU(busy_PU), .busy_PD(busy_PD),
        .done_IN(done_IN), .done_OUT(done_OUT), .done_OE(done_OE), .done_IE(done_IE),
        .done_CS(done_CS), .done_SL(done_SL), .done_PU(done_PU), .done_PD(done_PD),
        .wb_done_IN(wb_done_IN), .wb_done_OUT(wb_done_OUT), .wb_done_OE(wb_done_OE), .wb_done_IE(wb_done_IE),
        .wb_done_CS(wb_done_CS), .wb_done_SL(wb_done_SL), .wb_done_PU(wb_done_PU), .wb_done_PD(wb_done_PD),
        .LINK_SEL(link_sel),
        .LVDS_SCLK_P(LVDS_SCLK_P), .LVDS_SCLK_N(LVDS_SCLK_N),
        .LVDS_MOSI_P(LVDS_MOSI_P), .LVDS_MOSI_N(LVDS_MOSI_N),
        .LVDS_CSN_P(LVDS_CSN_P),   .LVDS_CSN_N(LVDS_CSN_N)
    );

    `include "bridge_host.svh"
    `include "hs_host.svh"

    // CMOS serial pins carry noise while Mode B is in use: the chip must ignore them
    reg cmos_noise = 1'b0;
    always #17 if (cmos_noise) {SCLK_IN, MOSI_IN, CS_N_IN} = $urandom;

    // ---- vectors ----
    reg signed [7:0]  wq   [0:(N*K)-1];      // A: W[row*K + k]
    reg signed [7:0]  xin  [0:K-1];          // d3004n4 input (B column 0)
    reg signed [7:0]  bias [0:N-1];
    reg signed [23:0] gold [0:N-1];          // d3004n4 goldens (with bias)
    reg signed [7:0]  b4   [0:(N*K)-1];      // four B columns, b4[col*K + k]
    reg signed [23:0] exp16 [0:(N*N)-1];     // raw C[row][col], no bias

    integer errors = 0;
    integer i, k, r, c;
    reg ok;
    reg signed [23:0] rd;

    task automatic check(input bit cond, input string what);
        if (cond) $display("  ok    %s", what);
        else begin $display("  FAIL  %s", what); errors = errors + 1; end
    endtask

    task automatic load_tile_modeb;          // T3 vectors: B all columns, A, START, wait
        begin
            for (k = 0; k < K; k = k + 1)
                for (c = 0; c < N; c = c + 1) hs_pl[k*N + c] = b4[c*K + k];
            hs_wr(1'b1, 10'd0, N*K, 1'b0);
            for (i = 0; i < N*K; i = i + 1) hs_pl[i] = wq[i];
            hs_wr(1'b0, 10'd0, N*K, 1'b0);
            hs_start();
            hs_wait_tile();
        end
    endtask

    task automatic check16(input string tag);
        integer m;
        begin
            hs_rdc(4'd0, 16, ok);
            check(ok, {tag, ": RD_C response complete, CRC good"});
            m = 0;
            for (i = 0; i < N*N; i = i + 1) if ($signed(hs_words[i]) !== exp16[i]) begin
                m = m + 1;
                $display("    C[%0d][%0d] got %0d expected %0d", i / N, i % N, $signed(hs_words[i]), exp16[i]);
            end
            check(m == 0, {tag, ": all 16 C words bit-exact"});
        end
    endtask

    integer t_start, t_end;

    initial begin
`ifdef VCD
        $dumpfile("dla_engine_chip_modeb_tb.vcd"); $dumpvars(0, dla_engine_chip_modeb_tb);
`endif
        rst_n = 1'b0; SCLK_IN = 1'b0; MOSI_IN = 1'b0; CS_N_IN = 1'b1;
        MISO_IN = 1'b0; busy_IN = 1'b0; done_IN = 1'b0; wb_done_IN = 1'b0;
        hs_lanes_idle();
        $readmemh("tb/data/d3004n4_weights.memh",  wq);
        $readmemh("tb/data/d3004n4_input.memh",    xin);
        $readmemh("tb/data/d3004n4_bias.memh",     bias);
        $readmemh("tb/data/d3004n4_expected.memh", gold);
        $readmemh("tb/data/d3004n4x4_b.memh",      b4);
        $readmemh("tb/data/d3004n4x4_expected.memh", exp16);
        clk_wait(5); rst_n = 1'b1; clk_wait(5);

        // ---------------- T1: CMOS bridge ----------------
        $display("T1 LINK_SEL = 0: CMOS bridge, d3004n4 column 0");
        check(MISO_SL === 1'b0 && busy_SL === 1'b1 && CS_N_PU === 1'b1 && rst_n_PD === 1'b1 && SCLK_CS === 1'b1,
              "pad options: MISO fast, status pins slow, CS_N pull-up, rst_n pull-down, Schmitt inputs");
        check(dut.u_lvds.EN === 1'b0, "receiver off while LINK_SEL = 0");
        for (k = 0; k < K; k = k + 1) br_write(2'b01, k*N, xin[k]);
        for (r = 0; r < N; r = r + 1) for (k = 0; k < K; k = k + 1) br_write(2'b00, r*K + k, wq[r*K + k]);
        br_start();
        wait (wb_done_OUT === 1'b1); clk_wait(2);
        for (r = 0; r < N; r = r + 1) begin
            br_read(r*N, rd);
            check(rd + bias[r] === gold[r], $sformatf("row %0d: %0d + bias = %0d (golden %0d)", r, rd, rd + bias[r], gold[r]));
        end

        // ---------------- T2: switch to Mode B ----------------
        $display("T2 LINK_SEL = 1, LCLK 100 MHz (200 Mb/s)");
        link_sel = 1'b1;
        wait (dut.u_lvds.EN === 1'b1);
        clk_wait(64 + 8);
`ifndef GLS
        check(dut.lvds_active === 1'b1, "link active after the 64-clock receiver wake");
`endif
        cmos_noise = 1'b1;
        hs_sdly = 3.5 + 5.0;
        hs_lclk_start(10.0);
        hs_rdst(ok);
        check(ok, "RD_ST response complete, CRC good");
        check(hs_words[0] === 24'hA56B01, $sformatf("ID word %06h (expected A56B01)", hs_words[0]));
        check(hs_words[3] === 24'h55AA0F, $sformatf("training word %06h (expected 55AA0F)", hs_words[3]));
        check(hs_words[2] === 24'h000000, $sformatf("no error flags (%06h)", hs_words[2]));

        // ---------------- T3: 16 C words over Mode B ----------------
        $display("T3 all four B columns + A over 1024-byte bursts, 16 C words read back");
        t_start = $time;
        load_tile_modeb();
        check16("T3");
        t_end = $time;
        $display("  T3 tile (2 x 1024-byte bursts + START + compute + 16-word read) took %0d ns = %0d core clocks",
                 t_end - t_start, (t_end - t_start) / 40);
        hs_rdst(ok);
        check(ok && hs_words[1][23:8] == 16'd6 && hs_words[1][7:0] == 8'd0 && hs_words[2] == 24'd0,
              $sformatf("status: %0d good frames (expected 6), %0d CRC errors, flags %06h",
                        hs_words[1][23:8], hs_words[1][7:0], hs_words[2]));

        // ---------------- T4: STRIDE4 column-0 write ----------------
        $display("T4 STRIDE4 WR_B of column 0 only (batch-1 layout), new data: the input reversed");
        for (k = 0; k < K; k = k + 1) hs_pl[k] = xin[K-1-k];
        hs_wr(1'b1, 10'd0, K, 1'b1);
        hs_start(); hs_wait_tile();
        hs_rdc(4'd0, 16, ok);
        check(ok, "RD_C response good");
        begin : t4
            integer m0, m1;
            reg signed [31:0] acc;
            m0 = 0; m1 = 0;
            for (r = 0; r < N; r = r + 1) begin
                acc = 0;
                for (k = 0; k < K; k = k + 1) acc = acc + wq[r*K + k] * xin[K-1-k];
                if ($signed(hs_words[r*N]) !== acc[23:0]) begin
                    m0 = m0 + 1;
                    $display("    C[%0d][0] got %0d expected %0d", r, $signed(hs_words[r*N]), acc);
                end
                for (c = 1; c < N; c = c + 1) if ($signed(hs_words[r*N + c]) !== exp16[r*N + c]) m1 = m1 + 1;
            end
            check(m0 == 0, "column 0 = W x (input reversed), computed here");
            check(m1 == 0, "columns 1-3 unchanged (stride 4 touched column 0 only)");
        end

        // ---------------- T5: CRC error ----------------
        $display("T5 bad CRC");
        hs_clr();
        for (i = 0; i < N*K; i = i + 1) hs_pl[i] = wq[i];
        hs_bad_crc = 1'b1;
        hs_wr(1'b0, 10'd0, N*K, 1'b0);       // same data as already stored: harmless
        hs_rdst(ok);
        check(ok && hs_words[1][7:0] == 8'd1 && hs_words[2][0] == 1'b1,
              $sformatf("CRC error counted (%0d) and flagged (flags %06h)", hs_words[1][7:0], hs_words[2]));
        hs_clr();
        hs_rdst(ok);
        check(ok && hs_words[1][7:0] == 8'd0 && hs_words[2] == 24'd0, "CLR cleared the counters and flags");

        // ---------------- T6: write while busy ----------------
        $display("T6 WR_A while the tile is still computing");
        load_tile_modeb();                    // restore all four columns
        hs_clr();
        hs_start();                           // no wait: the next frame arrives during the MAC
        for (i = 0; i < N*K; i = i + 1) hs_pl[i] = wq[i];
        hs_wr(1'b0, 10'd0, N*K, 1'b0);
        wait (wb_done_OUT === 1'b1);
        hs_rdst(ok);
        check(ok && hs_words[2][2] == 1'b1, $sformatf("busy error flagged (flags %06h)", hs_words[2]));
        check16("T6");

        // ---------------- T7: LCLK gated between frames ----------------
        $display("T7 LCLK stopped between frames, then restarted");
        hs_lclk_stop();
        clk_wait(50);
        hs_lclk_start(10.0);
        check16("T7");

        // ---------------- T8: 100 Mb/s with jitter ----------------
        $display("T8 LCLK 50 MHz (100 Mb/s), +-0.3 ns jitter on every edge");
        hs_lclk_stop();
        hs_jit = 0.3; hs_sdly = 3.5 + 10.0;
        hs_lclk_start(20.0);
        t_start = $time;
        load_tile_modeb();
        check16("T8");
        t_end = $time;
        $display("  T8 tile took %0d ns", t_end - t_start);
        hs_jit = 0.0;

        // ---------------- T9: overflow detector ----------------
        $display("T9 core clock 20 MHz under a 200 Mb/s burst (expect the overflow flag)");
        hs_lclk_stop();
        hs_sdly = 3.5 + 5.0;
        hs_lclk_start(10.0);
        hs_clr();
        @(posedge clk); clk_half = 25.0;      // 20 MHz: drains 20 MB/s, the burst brings 25 MB/s
        for (i = 0; i < N*K; i = i + 1) hs_pl[i] = wq[i];
        hs_wr(1'b0, 10'd0, N*K, 1'b0);
        @(posedge clk); clk_half = 20.0;
        clk_wait(100);
        hs_rdst(ok);
        check(ok && hs_words[2][3] == 1'b1, $sformatf("RX overflow flagged (flags %06h)", hs_words[2]));
        // the burst lost bytes: restore A before going back
        for (i = 0; i < N*K; i = i + 1) hs_pl[i] = wq[i];
        hs_wr(1'b0, 10'd0, N*K, 1'b0);

        // ---------------- T10: back to the CMOS bridge ----------------
        $display("T10 LINK_SEL = 0: the CMOS bridge reads what Mode B produced");
        hs_start(); hs_wait_tile();
        hs_lclk_stop();
        cmos_noise = 1'b0;
        SCLK_IN = 1'b0; MOSI_IN = 1'b0; CS_N_IN = 1'b1;
        link_sel = 1'b0;
        clk_wait(8);
        check(dut.u_lvds.EN === 1'b0, "receiver off");
        begin : t10
            integer m;
            m = 0;
            for (i = 0; i < N*N; i = i + 1) begin
                br_read(i, rd);
                if (rd !== exp16[i]) m = m + 1;
            end
            check(m == 0, "all 16 C words read over the CMOS bridge = d3004n4x4 goldens");
        end

        if (errors == 0) $display("PASS: Mode B link, all checks (T1-T10)");
        else             $display("FAIL: %0d checks failed", errors);
        $finish;
    end

    initial begin
        #50_000_000;
        $display("FAIL: timeout");
`ifndef GLS
        $display("  debug: ctrl state %0d, rx_empty %b, tx_empty %b, wb_done %b, hs_rn %0d, hs_lclk run %b T %0f, frames %0d",
                 dut.u_hs.u_ctrl.state, dut.u_hs.rx_empty, dut.u_hs.tx_empty, wb_done_OUT, hs_rn, hs_run, hs_T, hs_frames);
        $display("  debug: status frame_cnt %0d crc_err %0d fmt %b busy %b ovf %b",
                 dut.u_hs.u_ctrl.frame_cnt, dut.u_hs.u_ctrl.crc_err_cnt, dut.u_hs.u_ctrl.st_fmt,
                 dut.u_hs.u_ctrl.st_busy, dut.u_hs.ovf_sync[1]);
`endif
        $finish;
    end
endmodule

`timescale 1ns / 1ps

// ============================================================================
// dla_engine_chip_gan_b4_tb -- the full MNIST GAN generator (64 -> 256 -> 256
// -> 784) for FOUR images at once (batch 4) on dla_engine_chip, through the pads.
//
// Batching: B's four columns hold four images' activation vectors, so one weight
// tile (4 neurons x 256) is streamed ONCE for four images and C returns 4 neurons
// x 4 images.  The host requantises each C column with that image's own
// constants (tb/data/g300_batch4/quant4.memh), so every image is bit-identical to
// computing it alone (scripts/gen_g300_batch4_assets.py, lane 0 = the committed
// single-image golden).
//
// Build options:
//   +define+MODEB      host link = Mode B LVDS (tb/hs_host.svh), else the CMOS bridge
//   +define+LCLK_NS=20 Mode B LCLK period (default 10 ns = 100 MHz = 200 Mb/s)
//   +define+BATCH1     one image (lane 0, B column 0 only): the old schedule, for comparison
//   +define+GLS        gate-level netlist (hierarchical debug names unavailable)
// Core clock 25 MHz.  Prints the simulated time per batch and per image.
// ============================================================================
module dla_engine_chip_gan_b4_tb;
    localparam int N = 4;
    localparam int K = 256;
    localparam int SCLK_HALF_PERIOD_CLKS = 3;
`ifdef BATCH1
    localparam int NB = 1;
`else
    localparam int NB = 4;
`endif
`ifndef LCLK_NS
    `define LCLK_NS 10
`endif
    localparam int L0_OUT = 256, L0_IN = 64, L2_OUT = 256, L2_IN = 256, L4_OUT = 784, L4_IN = 256;
    localparam int FP_SHIFT = 20, LUT_SHIFT = 8, REQ_SHIFT = 16, REQ_SHIFT_L4 = 16;
    localparam longint TANH_MAX_FP = (64'sd4 <<< FP_SHIFT);
    localparam int LUT_SIZE = ((TANH_MAX_FP * 2) >>> LUT_SHIFT) + 1;

    reg clk, rst_n;
    initial begin clk = 1'b0; forever #20 clk = ~clk; end      // 25 MHz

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

    // ---- model, latents, constants, goldens ----
    reg signed [7:0]  w0 [0:(L0_OUT*L0_IN)-1];
    reg signed [7:0]  w2 [0:(L2_OUT*L2_IN)-1];
    reg signed [7:0]  w4 [0:(L4_OUT*L4_IN)-1];
    reg signed [7:0]  b0 [0:L0_OUT-1];
    reg signed [7:0]  b2 [0:L2_OUT-1];
    reg signed [7:0]  b4 [0:L4_OUT-1];
    reg signed [23:0] tanh_lut [0:LUT_SIZE-1];
    reg signed [7:0]  zq4  [0:4*L0_IN-1];        // lane*64 + k
    reg [63:0]        q4   [0:23];               // MA0[4] MB0[4] MA2[4] MB2[4] MW4[4] MB4[4]
    reg signed [7:0]  exp4 [0:4*L4_OUT-1];       // lane*784 + pixel

    reg signed [7:0]  h0q [0:4*L0_OUT-1];        // lane*256 + neuron
    reg signed [7:0]  h2q [0:4*L2_OUT-1];
    reg signed [7:0]  pix [0:4*L4_OUT-1];

    function automatic signed [7:0] act_in(input int lyr, input int lane, input int k);
        case (lyr)
            0:       act_in = zq4[lane*L0_IN + k];
            1:       act_in = h0q[lane*L0_OUT + k];
            default: act_in = h2q[lane*L2_OUT + k];
        endcase
    endfunction
    function automatic signed [7:0] wt(input int lyr, input int grow, input int k);
        case (lyr)
            0:       wt = w0[grow*L0_IN + k];
            1:       wt = w2[grow*L2_IN + k];
            default: wt = w4[grow*L4_IN + k];
        endcase
    endfunction
    function automatic signed [63:0] qc(input int which, input int lane);   // 0 MA0 .. 5 MB4
        qc = $signed(q4[which*4 + lane]);
    endfunction

    // ---- link-independent host operations ----
    integer lyr, in_dim, ntiles, tile, row, k, ln, i, c;
    logic signed [23:0] acc [0:N*N-1];        // C[row][col]
    logic signed [23:0] rd;
    reg ok;
    integer link_errors = 0;

    task automatic load_b(input int lyr_i);    // every lane's input vector, zero-padded to K
        begin
`ifdef MODEB
            if (NB == 4) begin
                for (k = 0; k < K; k = k + 1)
                    for (ln = 0; ln < N; ln = ln + 1)
                        hs_pl[k*N + ln] = (k < in_dim) ? act_in(lyr_i, ln, k) : 8'sd0;
                hs_wr(1'b1, 10'd0, N*K, 1'b0);
            end else begin
                for (k = 0; k < K; k = k + 1) hs_pl[k] = (k < in_dim) ? act_in(lyr_i, 0, k) : 8'sd0;
                hs_wr(1'b1, 10'd0, K, 1'b1);                          // STRIDE4: column 0 only
            end
`else
            for (k = 0; k < K; k = k + 1)
                for (ln = 0; ln < NB; ln = ln + 1)
                    br_write(2'b01, k*N + ln, (k < in_dim) ? act_in(lyr_i, ln, k) : 8'sd0);
`endif
        end
    endtask

    task automatic run_tile(input int lyr_i, input int t);
        begin
`ifdef MODEB
            for (row = 0; row < N; row = row + 1)
                for (k = 0; k < K; k = k + 1)
                    hs_pl[row*K + k] = (k < in_dim) ? wt(lyr_i, t*N + row, k) : 8'sd0;
            hs_wr(1'b0, 10'd0, N*K, 1'b0);
            hs_start();
            hs_wait_tile();
            if (NB == 4) begin
                hs_rdc(4'd0, 16, ok);                                   // all 16 words, one burst
                if (!ok) begin link_errors = link_errors + 1; $display("  link: bad RD_C response, layer %0d tile %0d", lyr_i, t); end
                for (i = 0; i < N*N; i = i + 1) acc[i] = hs_words[i];
            end else begin
                // batch 1: only column 0 is meaningful (columns 1-3 of B were never written;
                // in simulation they are X, so a 16-word burst would carry X and fail its CRC)
                for (row = 0; row < N; row = row + 1) begin
                    hs_rdc(row*N, 1, ok);
                    if (!ok) begin link_errors = link_errors + 1; $display("  link: bad RD_C response, layer %0d tile %0d", lyr_i, t); end
                    acc[row*N] = hs_words[0];
                end
            end
`else
            for (row = 0; row < N; row = row + 1)
                for (k = 0; k < K; k = k + 1)
                    br_write(2'b00, row*K + k, (k < in_dim) ? wt(lyr_i, t*N + row, k) : 8'sd0);
            br_start();
            wait (wb_done_OUT === 1'b0);
            wait (wb_done_OUT === 1'b1);
            clk_wait(2);
            for (row = 0; row < N; row = row + 1)
                for (ln = 0; ln < NB; ln = ln + 1) begin
                    br_read(row*N + ln, rd);
                    acc[row*N + ln] = rd;
                end
`endif
        end
    endtask

    // ---- host requantisation, per lane (mirrors tb/dla_engine_chip_gan_tb.sv) ----
    reg signed [63:0] t_acc, pre_q20, tmp_pix, pix_val;
    reg [15:0]        lut_idx;
    reg signed [23:0] tanh_val;

    task automatic requant_tile(input int lyr_i, input int t);
        integer r, gr;
        begin
            for (ln = 0; ln < NB; ln = ln + 1)
                for (r = 0; r < N; r = r + 1) begin
                    gr = t*N + r;
                    if (lyr_i == 0) begin
                        t_acc = acc[r*N + ln] * qc(0, ln) + b0[gr] * qc(1, ln);
                        if (t_acc < 0) t_acc = 64'sd0;
                        t_acc = (t_acc + (64'sd1 <<< (REQ_SHIFT-1))) >>> REQ_SHIFT;
                        if (t_acc > 64'sd127) t_acc = 64'sd127;
                        h0q[ln*L0_OUT + gr] = t_acc[7:0];
                    end else if (lyr_i == 1) begin
                        t_acc = acc[r*N + ln] * qc(2, ln) + b2[gr] * qc(3, ln);
                        if (t_acc < 0) t_acc = 64'sd0;
                        t_acc = (t_acc + (64'sd1 <<< (REQ_SHIFT-1))) >>> REQ_SHIFT;
                        if (t_acc > 64'sd127) t_acc = 64'sd127;
                        h2q[ln*L2_OUT + gr] = t_acc[7:0];
                    end else begin
                        pre_q20 = acc[r*N + ln] * qc(4, ln) + b4[gr] * qc(5, ln);
                        pre_q20 = (pre_q20 + (64'sd1 <<< (REQ_SHIFT_L4-1))) >>> REQ_SHIFT_L4;
                        if (pre_q20 > TANH_MAX_FP)       pre_q20 = TANH_MAX_FP;
                        else if (pre_q20 < -TANH_MAX_FP) pre_q20 = -TANH_MAX_FP;
                        lut_idx  = (pre_q20 + TANH_MAX_FP) >>> LUT_SHIFT;
                        tanh_val = tanh_lut[lut_idx];
                        tmp_pix  = (tanh_val + (64'sd1 <<< FP_SHIFT)) * 64'sd255;
                        pix_val  = (tmp_pix + (64'sd1 <<< FP_SHIFT)) >>> (FP_SHIFT + 1);
                        if (pix_val < 0)        pix_val = 64'sd0;
                        else if (pix_val > 255) pix_val = 64'sd255;
                        pix[ln*L4_OUT + gr] = pix_val[7:0] - 8'sd128;
                    end
                end
        end
    endtask

    task automatic run_layer(input int lyr_i);
        begin
            case (lyr_i)
                0: begin in_dim = L0_IN; ntiles = L0_OUT/N; end
                1: begin in_dim = L2_IN; ntiles = L2_OUT/N; end
                default: begin in_dim = L4_IN; ntiles = L4_OUT/N; end
            endcase
            load_b(lyr_i);
            for (tile = 0; tile < ntiles; tile = tile + 1) begin
                run_tile(lyr_i, tile);
                requant_tile(lyr_i, tile);
                if ((tile % 32) == 0) $display("  [layer %0d] tile %0d / %0d  (t=%0t)", lyr_i, tile, ntiles, $time);
            end
        end
    endtask

    integer fh, mism [0:3], total_mism;
    realtime t0, t1;
    string actual_memh, linkname;

    initial begin
        rst_n = 1'b0; SCLK_IN = 1'b0; MOSI_IN = 1'b0; CS_N_IN = 1'b1;
        MISO_IN = 1'b0; busy_IN = 1'b0; done_IN = 1'b0; wb_done_IN = 1'b0;
        hs_lanes_idle();
        if (!$value$plusargs("ACTUAL_MEMH=%s", actual_memh)) actual_memh = "";
        $readmemh("weights_vh/mnist_gan_mlp/G300_0_weight.memh", w0);
        $readmemh("weights_vh/mnist_gan_mlp/G300_0_bias.memh",   b0);
        $readmemh("weights_vh/mnist_gan_mlp/G300_2_weight.memh", w2);
        $readmemh("weights_vh/mnist_gan_mlp/G300_2_bias.memh",   b2);
        $readmemh("weights_vh/mnist_gan_mlp/G300_4_weight.memh", w4);
        $readmemh("weights_vh/mnist_gan_mlp/G300_4_bias.memh",   b4);
        $readmemh("tb/data/g300_fp/g300_tanh_lut_fp.memh",       tanh_lut);
        $readmemh("tb/data/g300_batch4/zq4.memh",                zq4);
        $readmemh("tb/data/g300_batch4/quant4.memh",             q4);
        $readmemh("tb/data/g300_batch4/expected4.memh",          exp4);

        clk_wait(5); rst_n = 1'b1; clk_wait(5);
`ifdef MODEB
        link_sel = 1'b1;
        wait (dut.u_lvds.EN === 1'b1);
        clk_wait(64 + 8);
        hs_sdly = 3.5 + `LCLK_NS / 2.0;
        hs_lclk_start(`LCLK_NS);
        linkname = $sformatf("Mode B LVDS, LCLK %0d ns (%0d Mb/s per lane)", `LCLK_NS, 2000 / `LCLK_NS);
`else
        linkname = "CMOS 4-wire bridge, SCLK = clk/6";
`endif
        $display("=== MNIST GAN, batch %0d, %s, core clock 25 MHz ===", NB, linkname);

        t0 = $realtime;
        run_layer(0);
        run_layer(1);
        run_layer(2);
        t1 = $realtime;

        total_mism = 0;
        for (ln = 0; ln < NB; ln = ln + 1) begin
            mism[ln] = 0;
            for (i = 0; i < L4_OUT; i = i + 1)
                if (pix[ln*L4_OUT + i] !== exp4[ln*L4_OUT + i]) mism[ln] = mism[ln] + 1;
            $display("image %0d: %0d / %0d pixels match the golden", ln, L4_OUT - mism[ln], L4_OUT);
            total_mism = total_mism + mism[ln];
        end
        if (actual_memh != "") begin
            fh = $fopen(actual_memh, "w");
            for (i = 0; i < NB*L4_OUT; i = i + 1) $fdisplay(fh, "%02h", pix[i][7:0]);
            $fclose(fh);
        end
        $display("batch time: %0.3f us simulated = %0d core clocks; per image %0.3f us (%0.4f s)",
                 (t1 - t0) / 1000.0, $rtoi((t1 - t0) / 40.0), (t1 - t0) / 1000.0 / NB, (t1 - t0) / 1.0e9 / NB);
`ifdef MODEB
        $display("link: %0d frames, %0d payload bits sent, %0d bad responses", hs_frames, hs_tx_bits, link_errors);
`endif
        if (total_mism == 0 && link_errors == 0)
            $display("PASS: %0d image(s), %0d pixels bit-exact (batch %0d, %s)", NB, NB*L4_OUT, NB, linkname);
        else
            $display("FAIL: %0d pixel mismatches, %0d link errors", total_mism, link_errors);
        $finish;
    end
endmodule

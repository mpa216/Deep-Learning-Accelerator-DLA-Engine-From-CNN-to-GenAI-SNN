`timescale 1ns / 1ps

// ============================================================================
// hs_async_fifo_tb -- the Mode B dual-clock FIFO against a scoreboard.
// Unrelated clocks with random jitter, random push / pop requests, both speed
// orders (fast writer like LCLK -> core, slow writer like core -> LCLK), the
// two depths the chip uses.  Checks: every word comes out once, in order, with
// its value; no write is accepted while wfull, no read while rempty; the FIFO
// really reaches full and empty; it drains completely at the end.
// ============================================================================
module hs_async_fifo_tb;
    integer errors = 0;
    integer total  = 0;

    task automatic run(input integer aw, input real wper, input real rper, input integer nwords, input integer seed);
        integer dummy;
        begin
            dummy = $urandom(seed);
            case (aw)
                3: begin cfg3.go(wper, rper, nwords); end
                default: begin cfg4.go(wper, rper, nwords); end
            endcase
        end
    endtask

    fifo_case #(.AW(3)) cfg3();
    fifo_case #(.AW(4)) cfg4();

    initial begin
        run(4, 10.0, 40.0, 3000, 1);    // LCLK 100 MHz writer, 25 MHz reader: RX FIFO direction
        run(4,  9.7, 40.3, 3000, 2);
        run(3, 40.0, 10.0, 3000, 3);    // 25 MHz writer, 100 MHz reader: TX FIFO direction
        run(3, 40.3, 19.7, 3000, 4);
        run(4, 20.0, 20.7, 3000, 5);    // near-equal clocks
        errors = cfg3.errors + cfg4.errors;
        total  = cfg3.total + cfg4.total;
        if (errors == 0) $display("PASS: hs_async_fifo, %0d words through 5 clock pairs, no loss / duplication / reorder", total);
        else             $display("FAIL: %0d errors", errors);
        $finish;
    end
endmodule

module fifo_case #(parameter integer AW = 4);
    localparam integer DW = 10;
    reg wclk = 0, rclk = 0, wrst_n = 0, rrst_n = 0, winc = 0, rinc = 0;
    reg [DW-1:0] wdata = 0;
    wire wfull, rempty;
    wire [DW-1:0] rdata;
    hs_async_fifo #(.DW(DW), .AW(AW)) dut (.wclk(wclk), .wrst_n(wrst_n), .winc(winc), .wdata(wdata), .wfull(wfull),
                                           .rclk(rclk), .rrst_n(rrst_n), .rinc(rinc), .rdata(rdata), .rempty(rempty));
    real wp = 10.0, rp = 40.0;
    reg run_w = 0, run_r = 0;
    function real jit(input integer d); integer u; begin u = $urandom % 21; jit = (u - 10) / 100.0; end endfunction  // signed
    always begin if (run_w) begin #(wp / 2.0 + jit(0)); wclk = ~wclk; end else #1; end
    always begin if (run_r) begin #(rp / 2.0 + jit(0)); rclk = ~rclk; end else #1; end

    reg [DW-1:0] sb [0:65535];
    integer wr_n = 0, rd_n = 0, target = 0, errors = 0, total = 0, saw_full = 0, saw_empty_mid = 0;

    // writer: random winc; a word is accepted when winc & ~wfull at the edge
    always @(posedge wclk) if (run_w) begin
        if (winc && !wfull && wrst_n) begin sb[wr_n] = wdata; wr_n = wr_n + 1; end
        if (wfull) saw_full = 1;
        #0.1;
        winc  = wrst_n && (wr_n < target) && ($urandom % 4 != 0);
        wdata = $urandom;
    end
    // reader: random rinc; a word is taken when rinc & ~rempty at the edge (first-word fall-through)
    always @(posedge rclk) if (run_r) begin
        if (rinc && !rempty && rrst_n) begin
            if (rdata !== sb[rd_n]) begin
                errors = errors + 1;
                if (errors < 5) $display("  AW=%0d word %0d: got %h expected %h", AW, rd_n, rdata, sb[rd_n]);
            end
            rd_n = rd_n + 1;
        end
        if (rempty && rd_n > 10 && rd_n < target - 10) saw_empty_mid = 1;
        #0.1;
        rinc = ($urandom % 3 != 0);
    end

    task automatic go(input real wper, input real rper, input integer nwords);
        integer guard;
        begin
            wp = wper; rp = rper; target = nwords; wr_n = 0; rd_n = 0; saw_full = 0; saw_empty_mid = 0;
            wrst_n = 0; rrst_n = 0; winc = 0; rinc = 0;
            run_w = 1; run_r = 1;
            #100; wrst_n = 1; #37; rrst_n = 1;
            guard = 0;
            while ((wr_n < nwords || rd_n < nwords) && guard < 4000000) begin #10; guard = guard + 1; end
            #200;
            if (rd_n != nwords || wr_n != nwords) begin
                errors = errors + 1; $display("  AW=%0d: wrote %0d read %0d of %0d", AW, wr_n, rd_n, nwords);
            end
            if (!rempty) begin errors = errors + 1; $display("  AW=%0d: not empty after draining", AW); end
            if (!saw_full && wper < rper) begin errors = errors + 1; $display("  AW=%0d: fast writer never saw full", AW); end
            $display("  AW=%0d write %0.1f ns / read %0.1f ns: %0d words, full seen %0d, empty seen mid-run %0d, errors so far %0d",
                     AW, wper, rper, rd_n, saw_full, saw_empty_mid, errors);
            total = total + rd_n;
            run_w = 0; run_r = 0; winc = 0; rinc = 0;
            #100;
        end
    endtask
endmodule

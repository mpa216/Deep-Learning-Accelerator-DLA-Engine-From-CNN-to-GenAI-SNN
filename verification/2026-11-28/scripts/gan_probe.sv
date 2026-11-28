`timescale 1ns / 1ps
// Passive cycle probe for dla_engine_chip_gan_tb (RTL only: it reads the bridge's internal
// start / wr_en / rd_en and the muxed SCLK, which do not survive in the flattened netlist).
// Compiled as a second top-level module; it changes nothing in the testbench or the design.
// At $finish it prints how one full 784-pixel image splits into link traffic and compute.
module gan_probe;
    longint cyc = 0, busy_cyc = 0, starts = 0, writes = 0, reads = 0, sclk_rise = 0;
    longint first_start_cyc = -1, last_busy_cyc = -1;
    reg sclk_q = 1'b0, rd_q = 1'b0, st_q = 1'b0, wr_q = 1'b0;
    always @(posedge dla_engine_chip_gan_tb.clk) begin
        if (dla_engine_chip_gan_tb.rst_n === 1'b1) begin
            cyc = cyc + 1;
            if (dla_engine_chip_gan_tb.busy_OUT === 1'b1) begin
                busy_cyc = busy_cyc + 1;
                last_busy_cyc = cyc;
            end
            if (dla_engine_chip_gan_tb.dut.u_bridge.start === 1'b1 && !st_q) begin
                starts = starts + 1;
                if (first_start_cyc < 0) first_start_cyc = cyc;
            end
            if (dla_engine_chip_gan_tb.dut.u_bridge.wr_en === 1'b1 && !wr_q) writes = writes + 1;
            if (dla_engine_chip_gan_tb.dut.u_bridge.rd_en === 1'b1 && !rd_q) reads = reads + 1;
            if (dla_engine_chip_gan_tb.dut.sclk_src === 1'b1 && !sclk_q) sclk_rise = sclk_rise + 1;
            st_q   = (dla_engine_chip_gan_tb.dut.u_bridge.start === 1'b1);
            wr_q   = (dla_engine_chip_gan_tb.dut.u_bridge.wr_en === 1'b1);
            rd_q   = (dla_engine_chip_gan_tb.dut.u_bridge.rd_en === 1'b1);
            sclk_q = (dla_engine_chip_gan_tb.dut.sclk_src === 1'b1);
        end
    end
    final begin
        $display("PROBE cycles_after_reset=%0d busy_cycles=%0d starts=%0d byte_writes=%0d c_reads=%0d sclk_rising_edges=%0d first_start_cycle=%0d last_busy_cycle=%0d sim_end_ps=%0t",
                 cyc, busy_cyc, starts, writes, reads, sclk_rise, first_start_cyc, last_busy_cyc, $time);
    end
endmodule

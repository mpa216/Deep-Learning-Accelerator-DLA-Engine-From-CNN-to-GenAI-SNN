// ============================================================================
// bridge_host.svh -- behavioural host for the 4-wire CMOS serial bridge
// (LINK_SEL = 0), included INSIDE a testbench module.  Same protocol and timing
// as tb/dla_engine_chip_gan_tb.sv.  The enclosing module must declare
//     reg clk, SCLK_IN, MOSI_IN, CS_N_IN;   wire MISO_OUT;
//     localparam int SCLK_HALF_PERIOD_CLKS (3 = SCLK at clk/6)
// ============================================================================
task automatic clk_wait(input integer n);
    integer i;
    begin
        for (i = 0; i < n; i = i + 1) @(posedge clk);
        #1;   // act 1 ns after the edge, never on it
    end
endtask

task automatic br_sclk_pulse;
    begin
        SCLK_IN = 1'b0;
        clk_wait(SCLK_HALF_PERIOD_CLKS);
        SCLK_IN = 1'b1;
        clk_wait(SCLK_HALF_PERIOD_CLKS);
    end
endtask

task automatic br_shift_out(input integer nbits, input logic [31:0] val);
    integer i;
    begin
        for (i = nbits - 1; i >= 0; i = i - 1) begin
            MOSI_IN = val[i];
            br_sclk_pulse();
        end
    end
endtask

task automatic br_shift_in(input integer nbits, output logic [31:0] result);
    integer i;
    begin
        result = 32'd0;
        for (i = 0; i < nbits; i = i + 1) begin
            result = {result[30:0], MISO_OUT};
            br_sclk_pulse();
        end
    end
endtask

task automatic br_write(input [1:0] cmd, input [9:0] addr, input [7:0] data);
    begin
        CS_N_IN = 1'b0;
        clk_wait(SCLK_HALF_PERIOD_CLKS);
        br_shift_out(2, cmd);
        br_shift_out(10, addr);
        br_shift_out(8, data);
        clk_wait(SCLK_HALF_PERIOD_CLKS);
        CS_N_IN = 1'b1;
        clk_wait(SCLK_HALF_PERIOD_CLKS);
    end
endtask

task automatic br_start;
    begin
        CS_N_IN = 1'b0;
        clk_wait(SCLK_HALF_PERIOD_CLKS);
        br_shift_out(2, 2'b10);
        br_shift_out(10, 10'd0);
        clk_wait(SCLK_HALF_PERIOD_CLKS);
        CS_N_IN = 1'b1;
        clk_wait(SCLK_HALF_PERIOD_CLKS);
    end
endtask

task automatic br_read(input [3:0] addr, output logic signed [23:0] data);
    logic [31:0] raw;
    begin
        CS_N_IN = 1'b0;
        clk_wait(SCLK_HALF_PERIOD_CLKS);
        br_shift_out(2, 2'b11);
        br_shift_out(10, {6'd0, addr});
        clk_wait(2 * SCLK_HALF_PERIOD_CLKS);   // READ_C turnaround
        br_shift_in(24, raw);
        clk_wait(SCLK_HALF_PERIOD_CLKS);
        CS_N_IN = 1'b1;
        clk_wait(SCLK_HALF_PERIOD_CLKS);
        data = raw[23:0];
    end
endtask

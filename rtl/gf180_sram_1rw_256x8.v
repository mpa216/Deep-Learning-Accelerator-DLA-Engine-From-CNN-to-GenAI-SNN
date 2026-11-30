/// sta-blackbox
// ^ Directive for LibreLane's OpenSTA steps (Stage 2 padring flow, where this
//   file is registered under EXTRA_VERILOG_MODELS): OpenSTA's Verilog reader
//   only parses gate-level netlists and errors on the RTL below, so this file
//   is skipped and its modules blackboxed for STA. Timing is unaffected: at
//   chip level the hardened dla_engine_top macro's own .lib provides it (and
//   in the Stage 1 flow the SRAM's .lib is registered via MACROS directly).
//   Every other consumer (Icarus, Verilator, Yosys) sees this as a comment.
`timescale 1ns / 1ps

// Wrapper around GF180MCU 256x8 1RW SRAM macro.
//
// CEN (2026-11-30 fix, review finding DIG-3): CEN used to be tied LOW for good.
// The vendor datasheet (specs/1_pins_desc.csv) says "CEN must be high before 1st
// running cycle", and the vendor model gates every access on a CEN 1 -> 0 edge
// (cen_fell), so a macro whose CEN never rises is "not operational".  Tied low,
// the eight macros also burned their read energy (338.7 pJ per CLK edge each,
// Liberty) on every clock: 135.5 of 146.5 mW at tt.
// Now CEN is LOW only on a cycle that reads or writes:
//     cen = ~(we | re)
// we and re come from flip-flops that reset to 0, so CEN is HIGH through reset
// and whenever the macro is idle; the first access after reset is the required
// 1 -> 0 transition.  Liberty: CLK internal power with CEN high is 0.00015 pJ.
module dla_sram_1rw_256x8 (
    input         clk,
    input         we,       // write this cycle (also enables the macro)
    input         re,       // read this cycle (registered: data on rdata next cycle)
    input  [7:0]  addr,
    input  [7:0]  wdata,
    output [7:0]  rdata
);
    wire       cen;
    wire       gwen;
    wire [7:0] wen;
    wire [7:0] q;

    assign cen  = ~(we | re);      // Active-low chip enable: low only when accessed.
    assign gwen = ~we;             // Active-low global write enable.
    assign wen  = we ? 8'h00 : 8'hFF; // Active-low per-bit write mask.

    // NOTE: the macro's physical VDD/VSS (inout power pins on the
    // blackbox) are intentionally left UNCONNECTED in RTL. Tying an
    // inout to a logic constant (.VDD(1'b1)/.VSS(1'b0)) is an electrical
    // short that Verilator rejects (PORTSHORT/UNSUPPORTED) and aborts
    // lint before synthesis. Power is connected physically during PnR by
    // PDN_MACRO_CONNECTIONS (".*u_sram.* VDD VSS VDD VSS") reading the
    // pins from the macro LEF -- same pattern as sram_rtl_friend.v.
    gf180mcu_ocd_ip_sram__sram256x8m8wm1 u_sram (
        .CLK(clk),
        .CEN(cen),
        .A(addr),
        .GWEN(gwen),
        .WEN(wen),
        .D(wdata),
        .Q(q)
    );

    assign rdata = q;
endmodule

`ifdef SYNTHESIS
// Synthesis sees an empty black box -- LibreLane links the real
// .lef/.gds/.lib at place-and-route. Power pins follow the foundry
// USE_POWER_PINS convention so they are NOT tied to logic constants.
(* blackbox *)
module gf180mcu_ocd_ip_sram__sram256x8m8wm1 (
`ifdef USE_POWER_PINS
    inout        VDD,
    inout        VSS,
`endif
    input        CLK,
    input        CEN,
    input  [7:0] A,
    input        GWEN,
    input  [7:0] WEN,
    input  [7:0] D,
    output [7:0] Q
);
endmodule
`else
// Behavioral model for simulation (Icarus). Not read during synthesis.
// Follows the vendor truth table (specs/2_truth_table.csv):
//   CEN high            standby, Q holds
//   CEN low, GWEN high  read,    Q <= mem[A]
//   CEN low, GWEN low   write (bits with WEN low), Q holds
// and the vendor pin rule "CEN must be high before 1st running cycle": an access
// before CEN has ever been high is refused (no write, Q goes X) and reported, so
// any testbench that reaches the old tied-low wiring fails loudly instead of
// passing on a model the silicon does not follow.
module gf180mcu_ocd_ip_sram__sram256x8m8wm1 (
`ifdef USE_POWER_PINS
    inout        VDD,
    inout        VSS,
`endif
    input        CLK,
    input        CEN,
    input  [7:0] A,
    input        GWEN,
    input  [7:0] WEN,
    input  [7:0] D,
    output [7:0] Q
);
    reg [7:0] mem [0:255];
    reg [7:0] q_reg;
    reg       cen_was_high = 1'b0;   // set once CEN has been high (vendor: cen_fell)
    reg       warned = 1'b0;
    integer i;

    assign Q = q_reg;

    always @(CEN) if (CEN === 1'b1) cen_was_high = 1'b1;

    always @(posedge CLK) begin
        if (CEN === 1'b0) begin
            if (!cen_was_high) begin
                if (!warned) begin
                    $display("ERROR: SRAM %m accessed at %0t with CEN never high (vendor: not operational)", $time);
                    warned = 1'b1;
                end
                q_reg <= 8'bx;
            end else if (!GWEN) begin
                for (i = 0; i < 8; i = i + 1) begin
                    if (!WEN[i]) begin
                        mem[A][i] <= D[i];
                    end
                end
            end else begin
                q_reg <= mem[A];
            end
        end else if (CEN === 1'b1) begin
            cen_was_high = 1'b1;         // standby
        end else begin
            q_reg <= 8'bx;               // CEN = X/Z: undefined access
        end
    end
endmodule
`endif

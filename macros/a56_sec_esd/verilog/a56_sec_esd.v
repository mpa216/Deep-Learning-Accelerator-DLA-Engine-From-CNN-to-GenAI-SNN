/// sta-blackbox
// a56_sec_esd.v -- secondary-ESD hard macro (macros/a56_sec_esd/): the organizers' io_secondary_5p0
// (sscs-chipathon-2026 resources/Analog/secondary_ESD_m2.gds, Apache-2.0) wrapped for placement.
// One instance per LVDS pad, between the pad (ASIG5V) and the receiver input (to_gate): a 90 ohm poly
// resistor in series and 4 x 100 um2 6 V diodes from to_gate to each rail.  0.59 pF per pin at 1.2 V.
// SYNTHESIS: blackbox.  Simulation: the series resistor is a wire for logic purposes (pad -> receiver);
// its analog effect (+80 ps receiver delay at 200 Mb/s, macros/a56_sec_esd/check/rx_impact_asdrawn.log)
// is far below the 5 ns bit time.  Never tie the power pins in RTL (they reach DVDD/DVSS through the PDN).
`timescale 1ns/1ps
`ifdef SYNTHESIS
(* blackbox *)
module a56_sec_esd (
`ifdef USE_POWER_PINS
    inout VDD, inout VSS,
`endif
    inout ASIG5V, inout to_gate);
endmodule
`else
module a56_sec_esd (
`ifdef USE_POWER_PINS
    inout VDD, inout VSS,
`endif
    inout ASIG5V, inout to_gate);
    assign to_gate = ASIG5V;   // pad side drives the receiver side (testbenches drive the pads)
endmodule
`endif

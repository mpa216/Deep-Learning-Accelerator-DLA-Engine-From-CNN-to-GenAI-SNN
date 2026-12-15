# Post-layout timing of the Mode B + secondary-ESD layout with OpenSTA 3.1 (/foss/tools/bin/sta), one corner per call.
# Independent of LibreLane's STAPostPNR (OpenSTA 2.7): same netlist, SPEF and SDC, plus the checks that matter for
# this change.  Environment: NL, SPEF, SDC, CORNER (e.g. nom_ss_125C_3v00), ROOT (worktree in the container).
set ROOT $::env(ROOT)
set c $::env(CORNER)
regexp {^(nom|min|max)_(.*)$} $c -> rc lc
# The standard-cell Liberty comes from the worktree's own 3V3lib/ (2026-12-15): it carries upstream's buff_8, clkbuff_8
# and dlybuff_2 since then, while /foss/pdks still holds the 2026-06-12 snapshot (identical for every other cell).
set P $ROOT/3V3lib/gf180mcu_as_sc_mcu7t3v3-main/pdk/libs.ref/gf180mcu_as_sc_mcu7t3v3/lib
read_liberty $P/gf180mcu_as_sc_mcu7t3v3__$lc.lib
read_liberty $ROOT/gf180mcu_ocd_ip_sram__sram256x8m8wm1/gf180mcu_ocd_ip_sram__sram256x8m8wm1__$lc.lib
read_liberty $ROOT/macros/lvds_rx_x3/lib/lvds_rx_x3__$lc.lib
read_liberty $ROOT/macros/a56_sec_esd/lib/a56_sec_esd__$lc.lib
read_verilog $::env(NL)
link_design dla_engine_chip
read_spef $::env(SPEF)
read_sdc $::env(SDC)
set_cmd_units -time ns -capacitance pF
set sta_report_default_digits 3

proc hdr {t} { puts "\n#### $t" }

hdr "WORST SLACK (corner $c)"
report_worst_slack -max
report_worst_slack -min
report_tns
report_checks -path_delay max -format end -group_path_count 1
report_checks -path_delay min -format end -group_path_count 1

hdr "DDR CAPTURE (input delays on u_rxbuf_data/Y, u_rxbuf_frm/Y; both edges)"
report_checks -from [get_pins {u_rxbuf_data/Y u_rxbuf_frm/Y}] -path_delay max -format end -group_path_count 8 -endpoint_path_count 2
report_checks -from [get_pins {u_rxbuf_data/Y u_rxbuf_frm/Y}] -path_delay min -format end -group_path_count 8 -endpoint_path_count 2
report_checks -from [get_pins u_rxbuf_data/Y] -path_delay max -format full_clock_expanded -fields {slew cap}
report_checks -from [get_pins u_rxbuf_data/Y] -path_delay min -format full_clock_expanded -fields {slew cap}

hdr "RECEIVER OUTPUT BUFFERS: arc delays (SDC bound for data/frame: 0.00 .. 0.40 ns)"
foreach b {u_rxbuf_lclk u_rxbuf_data u_rxbuf_frm} {
    report_dcalc -from [get_pins $b/A] -to [get_pins $b/Y] -digits 3
}

hdr "RECEIVER OUTPUT NETS: load on each RXk_O (Liberty max_capacitance 0.030 pF)"
foreach n {LVDS_RX0_O LVDS_RX1_O LVDS_RX2_O} {
    report_net -digits 4 $n
}

hdr "LCLK TREE: latency to the DDR capture flops and the clock-tree summary"
if {[catch {report_clock_skew -clock lclk} e]} { puts "report_clock_skew: $e" }
if {[catch {report_clock_latency -clock lclk} e]} { puts "report_clock_latency: $e" }

hdr "SRAM CEN HOLD (all eight SRAMs)"
report_checks -to [get_pins */CEN] -path_delay min -format end -group_path_count 8 -endpoint_path_count 1

hdr "CLOCK-DOMAIN CROSSINGS (set_max_delay 10 ns, -ignore_clock_latency)"
report_checks -from [get_clocks lclk] -to [get_clocks clk] -path_delay max -format end -group_path_count 5
report_checks -from [get_clocks clk] -to [get_clocks lclk] -path_delay max -format end -group_path_count 5

hdr "MISO_OUT (clk->clk and lclk->lclk output checks; cross-clock ones are false paths)"
report_checks -to [get_ports MISO_OUT] -path_delay max -format end -group_path_count 4 -endpoint_path_count 4

hdr "UNCONSTRAINED ENDPOINTS"
check_setup -unconstrained_endpoints

hdr "MAX SLEW / MAX CAPACITANCE VIOLATORS"
report_check_types -max_slew -max_capacitance -violators -format end
puts "\nSTA_CORNER_DONE $c"

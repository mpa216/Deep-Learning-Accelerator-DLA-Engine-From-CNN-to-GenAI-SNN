#!/usr/bin/env bash
# Pre-layout feasibility of the Mode B chip RTL (NOT sign-off): Yosys synthesis to the AS 3.3 V cells,
# then OpenSTA with constraints/dla_engine_chip_modeb.sdc at the slow corner (ss, 125 C, 3.0 V).
# Ideal clocks (no clock tree yet) and no wire parasitics: logic depth and constraint coverage only.
#   bash -lc 'bash verification/2026-11-30/scripts/synth_sta.sh'      (inside apic_headless)
set -u
ROOT=/foss/designs/.claude/worktrees/lvds-main-review
cd "$ROOT" || exit 9
source verification/2026-11-30/scripts/rtl_files.sh
V=verification/2026-11-30; W=$V/work/synth
mkdir -p $W $V/logs
LIB=/foss/pdks/gf180mcuD/libs.ref/gf180mcu_as_sc_mcu7t3v3/lib/gf180mcu_as_sc_mcu7t3v3__ss_125C_3v00.lib
SRAMLIB=gf180mcu_ocd_ip_sram__sram256x8m8wm1/gf180mcu_ocd_ip_sram__sram256x8m8wm1__ss_125C_3v00.lib
RXLIB=macros/lvds_rx_x3/lib/lvds_rx_x3__ss_125C_3v00.lib

cat > $W/synth.ys <<EOF
read_liberty -lib $LIB
read_verilog -sv -DSYNTHESIS $CHIP_RTL
hierarchy -top dla_engine_chip
synth -flatten -top dla_engine_chip
dfflibmap -liberty $LIB
abc -liberty $LIB
opt_clean -purge
rename -wire
setundef -zero
stat -liberty $LIB
write_verilog -noattr -noexpr $W/dla_engine_chip.synth.v
EOF
yosys -q -l $W/yosys.log -s $W/synth.ys > /dev/null 2>&1 || { echo "YOSYS FAIL"; tail -30 $W/yosys.log; exit 1; }

cat > $W/sta.tcl <<EOF
read_liberty $LIB
read_liberty $SRAMLIB
read_liberty $RXLIB
read_verilog $W/dla_engine_chip.synth.v
link_design dla_engine_chip
read_sdc constraints/dla_engine_chip_modeb.sdc
puts "==== clocks"
report_clock_properties
puts "==== check_setup (unconstrained / unclocked / loops)"
check_setup -verbose -unconstrained_endpoints -multiple_clock -no_clock -loops -generated_clocks
foreach g {{clk clk} {lclk lclk} {lclk clk} {clk lclk}} {
  set f [lindex \$g 0]; set t [lindex \$g 1]
  puts "==== worst SETUP \$f -> \$t"
  report_checks -path_delay max -from [get_clocks \$f] -to [get_clocks \$t] -format end -group_path_count 1
  puts "==== worst HOLD  \$f -> \$t"
  report_checks -path_delay min -from [get_clocks \$f] -to [get_clocks \$t] -format end -group_path_count 1
}
puts "==== worst lclk paths, full"
report_checks -path_delay max -from [get_clocks lclk] -to [get_clocks lclk] -fields {slew cap fanout}
puts "==== DDR capture from the receiver pins (setup and hold)"
report_checks -path_delay max -through [get_pins u_lvds/RX1_O] -group_path_count 2
report_checks -path_delay min -through [get_pins u_lvds/RX1_O] -group_path_count 2
puts "==== CDC endpoints lclk -> clk"
report_checks -path_delay max -from [get_clocks lclk] -to [get_clocks clk] -group_path_count 200 -endpoint_path_count 1 -unique_paths_to_endpoint -format end
puts "==== CDC endpoints clk -> lclk"
report_checks -path_delay max -from [get_clocks clk] -to [get_clocks lclk] -group_path_count 200 -endpoint_path_count 1 -unique_paths_to_endpoint -format end
puts "==== WNS / TNS"
report_wns
report_tns
report_worst_slack -min
EOF
sta -no_init -exit $W/sta.tcl > $W/sta.txt 2>&1
grep -E "Chip area|Number of cells|dfxtp|dfxtn|dfsrtp" $W/yosys.log | tail -8 > $V/logs/synth_sta.txt
cat $W/sta.txt >> $V/logs/synth_sta.txt
echo "SYNTH_STA_EXIT 0" >> $V/logs/synth_sta.txt

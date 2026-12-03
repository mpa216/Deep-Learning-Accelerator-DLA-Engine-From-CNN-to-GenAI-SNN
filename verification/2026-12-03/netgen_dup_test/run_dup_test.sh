#!/bin/bash
# What does netgen do when the same cell is defined in two of the spice files it reads?
#
# The organizers' LVS (extra_be_checks run_full_lvs) reads the source like this (lvs.script):
#     set source [readnet spice /dev/null]
#     readnet spice <file> $source        # one line per LVS_SPICE_FILES entry, base config's entries included
#     readnet verilog <file> $source
#     lvs "$layout TOP" "$source TOP" <setup> ... -blackbox -json
# and their base config adds $PDK_ROOT/$PDK/libs.ref/$STD_CELL_LIBRARY/spice/*.spice to our list.
# Cases: 1 = the library read once; 2 = read twice, identical copies; 3 = read twice, different copies.
#
#   bash verification/2026-12-03/netgen_dup_test/run_dup_test.sh      (inside apic_headless, login shell)
cd "$(dirname "$0")" || exit 1
SETUP=/foss/pdks/gf180mcuD/libs.tech/netgen/gf180mcuD_setup.tcl
run_case() {
	local name=$1; shift
	{
		echo 'set layout [readnet spice layout.spice]'
		echo 'set source [readnet spice /dev/null]'
		for f in "$@"; do echo "readnet spice $f \$source"; done
		echo 'readnet verilog top.v $source'
		echo "lvs \"\$layout top\" \"\$source top\" $SETUP case_$name.report -blackbox -json"
	} > "case_$name.tcl"
	netgen -batch source "case_$name.tcl" > "case_$name.log" 2>&1
	echo "== case $name: reads $*"
	grep -i -E "duplicate|already|redefin|overwrit|renam|warning|error" "case_$name.log" | sort | uniq -c | head -8
	grep -h -E "Final result|Circuits match|do not match|Property errors|property errors" "case_$name.report" "case_$name.log" 2>/dev/null | sort | uniq -c | head -6
}
run_case 1_once lib_a.spice
run_case 2_twice_identical lib_a.spice lib_b.spice
run_case 3_twice_different lib_a.spice lib_c.spice

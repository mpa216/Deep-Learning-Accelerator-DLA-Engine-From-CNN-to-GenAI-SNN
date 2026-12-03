set layout [readnet spice layout.spice]
set source [readnet spice /dev/null]
readnet spice lib_a.spice $source
readnet spice lib_c.spice $source
readnet verilog top.v $source
lvs "$layout top" "$source top" /foss/pdks/gf180mcuD/libs.tech/netgen/gf180mcuD_setup.tcl case_3_twice_different.report -blackbox -json

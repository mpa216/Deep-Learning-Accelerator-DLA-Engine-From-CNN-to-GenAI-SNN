# A4 (upstream-style, flat): as a4_extract_upstream.tcl (extract unique) but ext2spice writes a flat netlist.
crashbackups stop
drc off
set gds $env(GDS)
set top $env(TOP)
set out $env(OUT)
gds read $gds
load $top
select top cell
extract unique
extract do local
extract no all
extract all
ext2spice lvs
ext2spice hierarchy off
ext2spice -o $out.spice
puts "LANEA: wrote flat $out.spice (upstream-style, extract unique)"
quit -noprompt

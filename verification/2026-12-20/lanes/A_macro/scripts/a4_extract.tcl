# A4: extract the SRAM macro from GDS with Magic for LVS (netlist only, no parasitics).
# Run in an empty work dir:  GDS=<file.gds> TOP=<cell> OUT=<name> magic -dnull -noconsole -rcfile <gf180mcuD.magicrc> a4_extract.tcl
crashbackups stop
drc off
set gds $env(GDS)
set top $env(TOP)
set out $env(OUT)
gds read $gds
load $top
select top cell
puts "LANEA: loaded [cellname list self], bbox [box values]"
extract no all
extract do local
extract all
ext2spice lvs
ext2spice -o $out.spice
puts "LANEA: wrote $out.spice"
quit -noprompt

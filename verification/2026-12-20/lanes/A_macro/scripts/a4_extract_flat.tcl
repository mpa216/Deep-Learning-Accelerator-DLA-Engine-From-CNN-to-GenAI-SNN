# A4 (flat variant): same extraction as a4_extract.tcl, but ext2spice writes a FLAT netlist
# (connectivity resolved across the hierarchy, e.g. N-wells joined in parent cells).
# Run in an empty work dir:  GDS=<file.gds> TOP=<cell> OUT=<name> magic -dnull -noconsole -rcfile <gf180mcuD.magicrc> a4_extract_flat.tcl
crashbackups stop
drc off
set gds $env(GDS)
set top $env(TOP)
set out $env(OUT)
gds read $gds
load $top
select top cell
extract no all
extract do local
extract all
ext2spice lvs
ext2spice hierarchy off
ext2spice -o $out.spice
puts "LANEA: wrote flat $out.spice"
quit -noprompt

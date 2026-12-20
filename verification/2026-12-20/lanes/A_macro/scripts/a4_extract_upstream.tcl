# A4 (upstream-style): the same commands as upstream cells/gf180mcu_ocd_ip_sram__sram256x8m8wm1/magic/run_extract.sh
# (extract unique; extract no all; extract all; ext2spice lvs), but reading the layout from GDS.
# Run in an empty work dir:  GDS=<file.gds> TOP=<cell> OUT=<name> magic -dnull -noconsole -rcfile <gf180mcuD.magicrc> a4_extract_upstream.tcl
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
ext2spice -o $out.spice
puts "LANEA: wrote $out.spice (upstream-style, extract unique)"
quit -noprompt

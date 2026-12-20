# x7_magic_flat.tcl : env GDS, OUT -> flat LVS netlist of the SRAM macro (Magic, gf180mcuD tech)
set gds $::env(GDS)
set out $::env(OUT)
file mkdir $out
cd $out
gds read $gds
load gf180mcu_ocd_ip_sram__sram256x8m8wm1
select top cell
extract no all
extract all
ext2spice lvs
ext2spice hierarchy off
ext2spice -o flat.spice
quit -noprompt

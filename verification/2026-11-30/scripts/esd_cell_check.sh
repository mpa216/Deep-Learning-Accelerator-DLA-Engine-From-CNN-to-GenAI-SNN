#!/usr/bin/env bash
# Organizers' secondary-ESD cells: KLayout gf180mcuD foundry deck (main, deep) on each GDS as delivered, and
# Magic extraction of the Metal2 version compared by Netgen with the io_secondary_5p0 schematic.
#   bash -lc 'bash verification/2026-11-30/scripts/esd_cell_check.sh'      (inside apic_headless)
set -u
ROOT=/foss/designs/.claude/worktrees/lvds-main-review
S=/foss/designs/sscs-chipathon-2026-main
V=$ROOT/verification/2026-11-30; W=$V/work/esd; LOG=$V/logs/esd_cell_check.txt
mkdir -p $W; : > $LOG
cd /foss/pdks/gf180mcuD/libs.tech/klayout/tech/drc || exit 9
for g in "$S/resources/Analog/secondary_ESD_m2.gds:io_secondary_5p0:m2" \
         "$S/resources/Analog/secondary_ESD_m3.gds:io_secondary_5p0\$1\$2:m3"; do
  f=${g%%:*}; rest=${g#*:}; top=${rest%%:*}; tag=${rest##*:}
  python3 run_drc.py --path="$f" --variant=D --topcell="$top" --run_dir="$W/drc_$tag" --run_mode=deep --thr=2 \
      > "$W/drc_$tag.out" 2>&1
  echo "== KLayout main deck, $tag ($top): exit $?" >> $LOG
  python3 - "$W/drc_$tag" >> $LOG 2>&1 <<'PY'
import glob, sys, xml.etree.ElementTree as ET
tot = 0
for f in sorted(glob.glob(sys.argv[1] + "/*.lyrdb")):
    r = ET.parse(f).getroot()
    cats = {}
    for it in r.iter("item"):
        c = it.findtext("category").strip("'")
        cats[c] = cats.get(c, 0) + 1
    n = sum(cats.values()); tot += n
    print("  %s: %d" % (f.split("/")[-1], n), dict(sorted(cats.items())[:12]))
print("  TOTAL", tot)
PY
done

# ---- LVS of the Metal2 version: Magic extract -> Netgen vs the 5p0 schematic ----
cd $W || exit 9
cat > sch_5p0.spice <<'EOF'
* io_secondary_5p0 (examples/pads_simulation/symbols/io_secondary_5p0/io_secondary_5p0.sch)
.subckt io_secondary_5p0 VDD to_gate ASIG5V VSS
XR1 to_gate ASIG5V VDD ppolyf_u r_width=16e-6 r_length=4e-6
D2 VSS to_gate diode_nd2ps_06v0 area=100p pj=40u m=4
D1 to_gate VDD diode_pd2nw_06v0 area=100p pj=40u m=4
.ends
EOF
cat > ext.tcl <<EOF
gds read $S/resources/Analog/secondary_ESD_m2.gds
load io_secondary_5p0
select top cell
extract all
ext2spice lvs
ext2spice -o $W/lay_5p0.spice
quit -noprompt
EOF
magic -dnull -noconsole -rcfile /foss/pdks/gf180mcuD/libs.tech/magic/gf180mcuD.magicrc ext.tcl > magic_ext.out 2>&1
echo "== Magic extraction exit $?; devices:" >> $LOG
grep -E "^[XDRMC]" $W/lay_5p0.spice | awk '{print $1, $NF}' | head -20 >> $LOG
netgen -batch lvs "$W/lay_5p0.spice io_secondary_5p0" "$W/sch_5p0.spice io_secondary_5p0" \
    /foss/pdks/gf180mcuD/libs.tech/netgen/gf180mcuD_setup.tcl $W/lvs_5p0.out > netgen.out 2>&1
echo "== Netgen LVS: $(grep -E 'Circuits match|do not match|Netlists match|mismatch' $W/lvs_5p0.out | head -3 | tr '\n' ' ')" >> $LOG
grep -A3 "Device classes" $W/lvs_5p0.out | head -8 >> $LOG
echo "ESD_CELL_CHECK_EXIT 0" >> $LOG

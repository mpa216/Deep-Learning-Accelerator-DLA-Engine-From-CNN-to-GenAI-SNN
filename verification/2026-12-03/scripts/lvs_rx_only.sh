#!/bin/bash
# Compare ONLY the receiver macro, as the organizers' extraction saw it, against a receiver schematic.
#
#   bash verification/2026-12-03/scripts/lvs_rx_only.sh <extracted chip spice> <schematic spice> <out dir>
#   (inside apic_headless, login shell)
#
# <extracted chip spice>: the organizers' run_full_lvs extraction of the whole chip (ext/<top>.layout.spice),
# which contains the subcircuits lvds_rx_x3, lvds_lane and lvds_bias. Netgen compares lvds_rx_x3 hierarchically,
# with the PDK setup and the same strict reading as the receiver's own LVS (unique match, no property errors).
LAY=$1
SCH=$2
OUT=$3
mkdir -p "$OUT"
SETUP=$PDK_ROOT/$PDK/libs.tech/netgen/${PDK}_setup.tcl
netgen -batch lvs "$LAY lvds_rx_x3" "$SCH lvds_rx_x3" "$SETUP" "$OUT/lvs_rx.out" -json > "$OUT/netgen.log" 2>&1
for c in lvds_lane lvds_bias lvds_rx_x3; do
	r=$(awk -v c="$c" '$0 ~ "^Circuit 1: "c" " {f=1} f && /Netlists (match|do not match)/ {print; f=0}' "$OUT/lvs_rx.out" | tail -1)
	echo "$c: ${r:-no result}"
done
grep -E "^Final result|property errors" "$OUT/lvs_rx.out" | sort | uniq -c

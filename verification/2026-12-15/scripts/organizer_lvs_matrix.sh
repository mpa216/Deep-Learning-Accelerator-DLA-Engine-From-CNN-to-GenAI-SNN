#!/usr/bin/env bash
# The organizers' device-level LVS (d-m-bailey/extra_be_checks run_full_lvs, branch wafer.space-run1 at 781de0c,
# 2026-12-14) on a GDS, in the three ways the standard-cell netlist can reach it.  Inside apic_headless:
#   bash verification/2026-12-15/scripts/organizer_lvs_matrix.sh <prefix> <uprj_root>
#     <uprj_root>: the worktree whose gds/ and verilog/ are checked (container path)
# Cases (the AS library is read by the organizers' base config from $PDK_ROOT, before the files our lvs_config lists;
# netgen keeps the definition read LAST):
#   <prefix>_up_only   PDK slot = upstream library (as the organizers' PDK), our copy NOT listed
#                      -> the upstream definitions alone (this is what their integrated run used)
#   <prefix>_up_cfg    PDK slot = upstream library, our committed lvs_config.json (lists our 3V3lib copy, read last)
#   <prefix>_old_cfg   PDK slot = /foss/pdks (our container's 2026-06-12 snapshot), our committed lvs_config.json
# Needs: /tmp/obc/ebc_781de0c (their scripts), /tmp/obc/pdk_up (make_pdk_up.sh with upstream's spice).
set -u
P=${1:?prefix}; U=${2:?uprj root}
S=/foss/designs/.claude/worktrees/lvs-as-cell-fix/verification/2026-12-15
export LVS_ROOT=/tmp/obc/ebc_781de0c
one_case() {
  local case=$1 CFG PDKR
  case $case in
    up_only) CFG=$S/organizer_lvs/lvs_config_upstream_only.json; PDKR=/tmp/obc/pdk_up;;
    up_cfg)  CFG=$U/lvs_config.json;                             PDKR=/tmp/obc/pdk_up;;
    old_cfg) CFG=$U/lvs_config.json;                             PDKR=/foss/pdks;;
  esac
  {
    echo "######## ${P}_$case  (config $CFG, PDK root $PDKR, layout $U/gds)"
    UPRJ_ROOT=$U bash $S/scripts/run_organizer_lvs.sh "${P}_$case" "$CFG" "$PDKR" 2>&1 | grep -v "^\[INFO\] Final" | tail -14
    R=/tmp/obc/${P}_$case/work/lvs.report
    echo "-- top cell:"; grep -A12 "^Circuit 1: dla_engine_chip " $R | grep -E "Number of (devices|nets)" | head -2
    echo "-- cells that do not match / have property errors (SRAM-internal *_3v256x8m81 cells resolve inside the SRAM):"
    grep -B12 -E "^Netlists do not match|property errors\.$" $R | grep "^Circuit 1: " | sed -E 's/\s+\|.*//' | sort | uniq -c | head -40
  } > /tmp/obc/${P}_$case.summary 2>&1
}
# the three cases run in parallel (each is one single-threaded netgen, about 20-25 min for this design)
for case in up_only up_cfg old_cfg; do one_case $case & done
wait
cat /tmp/obc/${P}_up_only.summary /tmp/obc/${P}_up_cfg.summary /tmp/obc/${P}_old_cfg.summary

#!/bin/bash
# Analog re-verification of the lvds_rx_x3 receiver macro on the merged tree, with today's container.
#   A0  flow/lint.py (spec/decision/hash consistency of the harness)
#   A1  smoke-tier regression: env + every pre-layout gate at the smoke scope (worst5 corners, 30 MC
#       samples) -- the same benches and limits as the delivered full tier, fewer corners and samples
#   A2  post-layout propagation delay (tbl_pd: pre-layout and extracted RC cores, worst5 corners +
#       ff/125C/3.6 V, VIC 0.05/1.2/2.35 V, VID 0.1/0.35 V) -- the spec with the thinnest margin
# The harness writes its records into analog/lvds_rx/results and sim/*/results (tracked files). This script
# copies what it produced to verification/2026-11-28/analog/; the tracked files are compared with git and
# restored on the host afterwards, so the delivered records stay as committed.
# Run inside apic_headless:  JOBS=2 bash verification/2026-11-28/scripts/analog_recheck.sh
set -u
HERE=/foss/designs/.claude/worktrees/lvds-main-review/analog/lvds_rx
CX="bash $HERE/tools/cx"
V=/foss/designs/.claude/worktrees/lvds-main-review/verification/2026-11-28
OUT=$V/analog
mkdir -p $OUT $V/logs
LOG=$V/logs/analog_recheck.txt
: > $LOG
JOBS=${JOBS:-2}
echo "analog re-check start $(date -Is) jobs=$JOBS ngspice: $($CX ngspice -v 2>&1 | grep -o 'ngspice-[0-9]*' | head -1)" >> $LOG

s=$(date +%s)
$CX python3 flow/lint.py > $OUT/A0_lint.txt 2>&1
echo "A0 lint rc=$? wall=$(( $(date +%s) - s ))s | $(tail -1 $OUT/A0_lint.txt)" >> $LOG

s=$(date +%s)
$CX python3 flow/run_all.py --tier smoke --phases env,prelayout --jobs $JOBS > $OUT/A1_smoke_run.txt 2>&1
rc=$?
echo "A1 smoke regression rc=$rc wall=$(( $(date +%s) - s ))s | $(tail -1 $OUT/A1_smoke_run.txt)" >> $LOG
cp $HERE/results/gates.json $OUT/A1_gates_smoke.json 2>/dev/null
cp $HERE/results/REPORT.md $OUT/A1_REPORT_smoke.md 2>/dev/null
$CX python3 tools/audit_hashes.py > $OUT/A1_audit_hashes.txt 2>&1
echo "A1 audit_hashes rc=$? | $(tail -1 $OUT/A1_audit_hashes.txt)" >> $LOG

s=$(date +%s)
$CX python3 sim/tbl/run_tbl.py --jobs $JOBS --only tbl_pd > $OUT/A2_tbl_pd_stdout.txt 2>&1
rc=$?
echo "A2 tbl_pd rc=$rc wall=$(( $(date +%s) - s ))s" >> $LOG
cp $HERE/results/post_layout/run.log $OUT/A2_tbl_run_log.txt 2>/dev/null
mkdir -p $OUT/A2_tbl_pd
cp -r $HERE/sim/tbl_pd/results/. $OUT/A2_tbl_pd/ 2>/dev/null
cp $HERE/results/gates_postlayout.json $OUT/A2_gates_postlayout_after.json 2>/dev/null
echo "analog re-check end $(date -Is)" >> $LOG
echo "ANALOG_EXIT 0" >> $LOG

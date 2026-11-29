#!/bin/bash
# Post-layout TB6 (supply ripple + current spikes) on the extracted lvds_rx_x3, then copy the results out.
#   JOBS=3 bash verification/2026-11-28/scripts/tb6_pex.sh        (inside apic_headless)
# The bench is generated into analog/lvds_rx/sim/tbl_supply/ (a new, untracked folder) and removed afterwards;
# its results are copied to verification/2026-11-28/analog/tb6_pex/.
set -u
HERE=/foss/designs/.claude/worktrees/lvds-main-review/analog/lvds_rx
CX="bash $HERE/tools/cx"
V=/foss/designs/.claude/worktrees/lvds-main-review/verification/2026-11-28
OUT=$V/analog/tb6_pex
mkdir -p $OUT $V/logs
LOG=$V/logs/tb6_pex.txt
: > $LOG
JOBS=${JOBS:-3}
echo "tb6_pex start $(date -Is) jobs=$JOBS" >> $LOG
$CX python3 $V/scripts/make_tbl_supply.py $HERE >> $LOG 2>&1
for var in pre pex; do
  s=$(date +%s)
  $CX python3 sim/harness/cli.py run sim/tbl_supply/tbl_supply_${var}.json --jobs $JOBS > $OUT/${var}_stdout.txt 2>&1
  echo "tbl_supply_${var} rc=$? wall=$(( $(date +%s) - s ))s | $(tail -1 $OUT/${var}_stdout.txt)" >> $LOG
done
cp -r $HERE/sim/tbl_supply/results/. $OUT/ 2>/dev/null
cp $HERE/sim/tbl_supply/*.json $HERE/sim/tbl_supply/*.spice $OUT/ 2>/dev/null
echo "tb6_pex end $(date -Is)" >> $LOG
echo "TB6_PEX_EXIT 0" >> $LOG

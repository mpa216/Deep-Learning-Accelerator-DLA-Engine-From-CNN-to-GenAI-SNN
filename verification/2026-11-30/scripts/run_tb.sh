#!/usr/bin/env bash
# Run one chip-level testbench at RTL:  run_tb.sh <tb file> <top> <tag> [extra iverilog args...]
# Log: verification/2026-11-30/logs/<tag>.txt (filtered) and work/<tag>.out (full).
set -u
ROOT=/foss/designs/.claude/worktrees/lvds-main-review
cd "$ROOT" || exit 9
source verification/2026-11-30/scripts/rtl_files.sh
TB=$1; TOP=$2; TAG=$3; shift 3
V=verification/2026-11-30; W=$V/work/$TAG
mkdir -p $W $V/logs
LOG=$V/logs/$TAG.txt
s=$(date +%s)
if ! iverilog -g2012 -I tb -I rtl -s $TOP -o $W/sim.vvp "$@" $CHIP_RTL $TB > $W/compile.txt 2>&1; then
  { echo "COMPILE FAIL"; tail -30 $W/compile.txt; } > $LOG; exit 1
fi
vvp -n $W/sim.vvp ${PLUSARGS:-} > $W/sim.out 2>&1; rc=$?
grep -v -E "^VCD|readmemh" $W/sim.out | grep -E "^T[0-9]+|ok |FAIL|PASS|ERROR|took|tile|layer|image|link|batch|cycles|PROBE|C\[" > $LOG
echo ">> $TAG rc=$rc wall=$(( $(date +%s) - s ))s" >> $LOG
tail -3 $LOG

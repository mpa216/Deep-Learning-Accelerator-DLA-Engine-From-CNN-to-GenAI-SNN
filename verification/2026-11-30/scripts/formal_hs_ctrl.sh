#!/usr/bin/env bash
# Re-prove hs_ctrl after the CRC refactor (continuous-assignment crc_first / crc_next / tcrc_next, 2026-11-30):
# the regression's F8 (k-induction, 10 properties), F9 (cover) and the two hs_ctrl mutants F11 / F12, which must
# still be killed.  Run inside apic_headless:  bash verification/2026-11-30/scripts/formal_hs_ctrl.sh
set -u
ROOT=/foss/designs/.claude/worktrees/lvds-main-review
cd "$ROOT" || exit 9
V=verification/2026-11-30; W=$V/work/formal_crcfix; LOG=$V/logs/formal_hs_ctrl_crcfix.txt
rm -rf $W; mkdir -p $W/formal $W/rtl; : > $LOG
cp formal/hs_ctrl.sby formal/hs_ctrl_props.sv $W/formal/; cp rtl/hs_ctrl.v $W/rtl/
for task in prove cover; do
  s=$(date +%s)
  ( cd $W/formal && timeout 3600 sby -f hs_ctrl.sby $task > hs_ctrl_$task.sbylog 2>&1 ); rc=$?
  n=$(grep -c 'FLAVOR "assert"' $W/formal/hs_ctrl_$task/model/design.il 2>/dev/null)
  st=$(grep -o -E 'DONE \([A-Z]+, rc=[0-9]+\)' $W/formal/hs_ctrl_$task.sbylog | tail -1)
  echo "F hs_ctrl $task: expected PASS | actual rc=$rc $st asserts=$n ($(( $(date +%s) - s )) s)" >> $LOG
done
mutant() {  # id sed-expr description
  local id=$1 expr=$2 desc=$3 d=$W/mut_$1 rc
  mkdir -p $d/rtl; cp formal/hs_ctrl_props.sv $d/
  sed "$expr" rtl/hs_ctrl.v > $d/rtl/hs_ctrl.v
  if cmp -s $d/rtl/hs_ctrl.v rtl/hs_ctrl.v; then echo "$id mutant ($desc): mutation did not apply -> FAIL" >> $LOG; return; fi
  printf '[options]\nmode bmc\ndepth 24\n[engines]\nsmtbmc yices\n[script]\nread -formal hs_ctrl.v\nread -formal hs_ctrl_props.sv\nprep -top hs_ctrl_props\n[files]\nrtl/hs_ctrl.v\nhs_ctrl_props.sv\n' > $d/m.sby
  ( cd $d && timeout 3600 sby -f m.sby > sby.log 2>&1 ); rc=$?
  if [ $rc -ne 0 ]; then echo "$id mutant ($desc): expected killed | actual killed: $(grep -o -E 'Assert failed in [^:]*: [A-Za-z0-9_.]+' $d/sby.log | head -1)" >> $LOG
  else echo "$id mutant ($desc): expected killed | actual SURVIVED -> FAIL" >> $LOG; fi
}
mutant F11 's|if (busy) st_busy <= 1.b1; *// dropped: core busy|if (1\x27b0) st_busy <= 1\x27b1;|' "controller writes while the core is busy"
mutant F12 's|else if (byte_in != crc) begin|else if (1\x27b0) begin|' "controller ignores a bad CRC"
cat $LOG

#!/usr/bin/env bash
# Digital verification suite on the merged tree (proposed main = LVDS chip):
#   lint, RTL directed suite (core, pad-level CMOS and LVDS, APB, X-prop, full GAN image
#   over both links), unit gate-level simulation on the COMMITTED netlist, formal proofs
#   (with an assertion count, so a vacuous proof is visible) + mutants of dla_link_sel,
#   the pyuvm/cocotb UVM env, and the hand-written SDC against the committed netlist.
# Run inside apic_headless:  bash -lc 'bash verification/2026-11-28/scripts/digital_suite.sh'
# Results: logs/digital_summary.tsv (one row per check: expected / actual / verdict),
#          logs/digital_suite.txt (narrative), work/digital/ (raw outputs, not tracked).
set -u
command -v iverilog >/dev/null 2>&1 || export PATH="/foss/tools/bin:$PATH"
ROOT=/foss/designs/.claude/worktrees/lvds-main-review
cd "$ROOT" || exit 9
V=verification/2026-11-28
W=$V/work/digital
mkdir -p $W $V/logs
SUM=$V/logs/digital_summary.tsv
LOG=$V/logs/digital_suite.txt
: > $LOG
printf 'id\tcheck\tlevel\texpected\tactual\tverdict\twall_s\n' > $SUM
CELLS=3V3lib/gf180mcu_as_sc_mcu7t3v3-main/pdk/libs.ref/gf180mcu_as_sc_mcu7t3v3/verilog/gf180mcu_as_sc_mcu7t3v3.v
NL=verilog/dla_engine_chip.nl.v
RTLV=$(ls rtl/*.v)
CHIP="rtl/dla_engine_top.v rtl/dla_controller.v rtl/dla_pe.v rtl/dla_pe_array.v rtl/dla_a_buffer_bank.v rtl/dla_b_buffer_bank.v rtl/dla_c_buffer_bank.v rtl/gf180_sram_1rw_256x8.v rtl/dla_serial_bridge.v rtl/dla_link_sel.v rtl/lvds_rx_x3.v rtl/dla_engine_chip.sv"

log() { echo "$*" | tee -a $LOG; }
row() { printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\n' "$@" >> $SUM; }

# sim ID TB LEVEL "EXPECTED" "DEFINES" "PLUSARGS" files...
sim() {
  local id=$1 tb=$2 level=$3 exp=$4 defs=$5 plus=$6; shift 6
  log "######## $id $tb ($level)"
  local s; s=$(date +%s)
  if ! iverilog -g2012 $defs -I rtl -s $tb -o $W/$id.vvp "$@" > $W/$id.compile 2>&1; then
    log "COMPILE FAIL"; tail -15 $W/$id.compile | tee -a $LOG
    row "$id" "$tb" "$level" "$exp" "compile failed" FAIL 0; return
  fi
  vvp -n $W/$id.vvp $plus > $W/$id.out 2>&1; local rc=$?
  local w=$(( $(date +%s) - s ))
  grep -v -E '^VCD info|WARNING: .*readmemh' $W/$id.out | grep -E 'PASS|FAIL|got|match|finish|ERROR|rror|row |pixel|phase' | tail -24 | tee -a $LOG
  local fin act
  fin=$(grep -o -E 'finish called at [0-9]+' $W/$id.out | tail -1 | grep -o -E '[0-9]+$')
  act=$(grep -E '^(PASS|FAIL)' $W/$id.out | tail -1 | cut -c1-150)
  [ -z "$act" ] && act="no PASS/FAIL line (rc=$rc)"
  [ -n "$fin" ] && act="$act [finish at $((fin/1000)) ns]"
  local verdict=FAIL
  [ $rc -eq 0 ] && grep -q '^PASS' $W/$id.out && ! grep -q '^FAIL' $W/$id.out && verdict=PASS
  log ">> $id rc=$rc wall=${w}s verdict=$verdict"
  row "$id" "$tb" "$level" "$exp" "$act" "$verdict" "$w"
}

log "digital suite start $(date -Is) on $(git -C $ROOT rev-parse --short HEAD 2>/dev/null || echo '?')"
log "netlist $NL sha256 $(sha256sum $NL | cut -d' ' -f1)"

# ---------------------------------------------------------------- lint
log "######## L1-L4 lint"
s=$(date +%s)
iverilog -g2012 -s dla_engine_chip -o $W/lint_sim.vvp $CHIP > $W/lint_sim.out 2>&1 && v=PASS || v=FAIL
row L1 "iverilog compile dla_engine_chip (simulation branch)" RTL "compiles" "$(wc -l < $W/lint_sim.out) message lines" $v $(( $(date +%s) - s ))
s=$(date +%s)
iverilog -g2012 -DSYNTHESIS -s dla_engine_chip -o $W/lint_syn.vvp $CHIP > $W/lint_syn.out 2>&1 && v=PASS || v=FAIL
row L2 "iverilog compile dla_engine_chip (SYNTHESIS branch, macros black-boxed)" RTL "compiles" "$(wc -l < $W/lint_syn.out) message lines" $v $(( $(date +%s) - s ))
s=$(date +%s)
verilator --lint-only -Wall -Wno-DECLFILENAME -Wno-MULTITOP -DSYNTHESIS --top-module dla_engine_chip $CHIP > $W/verilator.out 2>&1
vrc=$?
nw=$(grep -c '^%Warning' $W/verilator.out)
ne=$(grep '^%Error' $W/verilator.out | grep -c -v 'Exiting due to')   # -Wall makes warnings exit 1
nnew=$(grep -E '^%Warning' $W/verilator.out | grep -c -E 'dla_link_sel\.v|dla_engine_chip\.sv')
log "verilator rc=$vrc warnings=$nw errors=$ne (in new files: $nnew)"
grep -E '^%Warning' $W/verilator.out | sed -E 's/^%Warning-([A-Z0-9_]+): ([^:]+):.*/\1 \2/' | sort | uniq -c | sort -rn | tee -a $LOG
[ $ne -eq 0 ] && [ $nnew -eq 0 ] && v=PASS || v=FAIL
row L3 "Verilator -Wall, whole chip (SYNTHESIS)" RTL "0 errors; 0 warnings in the new files (record: 20 warnings, all in unchanged core/SRAM files and the macro stub)" "$ne errors, $nw warnings, $nnew in new files" $v $(( $(date +%s) - s ))
s=$(date +%s)
verilator --lint-only -Wall --top-module dla_link_sel rtl/dla_link_sel.v > $W/verilator_linksel.out 2>&1 && v=PASS || v=FAIL
row L4 "Verilator -Wall, dla_link_sel alone" RTL "clean" "$(grep -c '^%' $W/verilator_linksel.out) messages" $v $(( $(date +%s) - s ))

# ---------------------------------------------------------------- RTL directed suite
# (Icarus appends .vcd to a dump name without it, so /dev/null cannot be used: dump into work/, delete after)
sim R1 dla_engine_top_d3004_tb RTL "single lane N=1/K=256: -34139" "" "+VCD=$W/R1.vcd +ACTUAL_MEMH=$W/d3004_actual.memh +ACTUAL_TXT=$W/d3004_actual.txt" $RTLV tb/dla_engine_top_d3004_tb.sv
sim R2 dla_engine_top_d3004n4_tb RTL "4x4 tile: -34139 / 59877 / -36996 / -23021" "" "+VCD=$W/R2.vcd" $RTLV tb/dla_engine_top_d3004n4_tb.sv
sim R3 dla_engine_top_g3005_tb RTL "one GAN layer row: -1552" "" "+VCD=$W/R3.vcd +ACTUAL_MEMH=$W/g3005_actual.memh +ACTUAL_TXT=$W/g3005_actual.txt" $RTLV tb/dla_engine_top_g3005_tb.sv
sim R4 g300_pipeline_tb RTL "full 784-px image (parallel port), bit-exact vs Python golden" "" "+VCD=$W/R4.vcd +ACTUAL_MEMH=$W/g300_rtl.memh" $RTLV tb/g300_pipeline_tb.sv
ls -la $W/R?.vcd 2>/dev/null | awk '{print $5, $9}' | tee -a $LOG
rm -f $W/R?.vcd
sim R5 chip_core_dla_tb RTL "4 rows via the serial bridge (Stage-2 chip_core)" "" "" $RTLV rtl/chip_core_dla.sv tb/chip_core_dla_tb.sv
sim R6 dla_engine_chip_tb RTL "pad-level, CMOS link: 4 rows; finish at 1,664,076 ns (cycle-identical to the all-digital chip)" "" "" $CHIP tb/dla_engine_chip_tb.sv
sim R7 dla_engine_chip_lvds_tb RTL "CMOS -> LVDS -> CMOS on one chip: 12/12 rows; EN 2 clk, switch 64 clk" "" "" $CHIP tb/dla_engine_chip_lvds_tb.sv
sim R8 dla_apb_tb RTL "16 C values over APB3, wait states, PSLVERR" "" "" $RTLV tb/dla_apb_tb.sv
sim R9 dla_xprop_tb RTL "uninitialised SRAM -> X reaches C; after init C = 256 exact" "" "" $RTLV tb/dla_xprop_tb.sv

# ---------------------------------------------------------------- unit GLS on the committed netlist
sim G1 dla_engine_chip_tb GLS "pad-level CMOS: 4 rows; finish at 1,664,076 ns (= RTL)" "-DGLS" "" $NL rtl/gf180_sram_1rw_256x8.v rtl/lvds_rx_x3.v $CELLS tb/dla_engine_chip_tb.sv
sim G2 dla_engine_chip_lvds_tb GLS "CMOS -> LVDS -> CMOS: 12/12 rows" "-DGLS" "" $NL rtl/gf180_sram_1rw_256x8.v rtl/lvds_rx_x3.v $CELLS tb/dla_engine_chip_lvds_tb.sv

# ---------------------------------------------------------------- formal
log "######## F formal (sby, yices)"
FW=$W/formal
rm -rf $FW; mkdir -p $FW
cp formal/*.sby formal/*_props.sv $FW/
mkdir -p $W/rtl                      # dla_link_sel.sby lists ../rtl/dla_link_sel.v (relative to the .sby)
cp rtl/dla_link_sel.v $W/rtl/
# note: dla_controller.sby / dla_serial_bridge.sby read /foss/designs/rtl/... (absolute: the MAIN
# checkout); those two files are byte-identical between 9be761d and the merge (checked)
fsby() {  # id job task "expected"
  local id=$1 job=$2 task=$3 exp=$4 s rc wd n verdict
  s=$(date +%s)
  ( cd $FW && sby -f $job.sby $task > $job${task:+_$task}.sbylog 2>&1 ); rc=$?
  wd=$FW/$job${task:+_$task}
  # Yosys 0.64 keeps properties as $check cells with a FLAVOR attribute (not $assert / $cover)
  n=$(grep -c 'FLAVOR "assert"' $wd/model/design.il 2>/dev/null)
  nc=$(grep -c 'FLAVOR "cover"' $wd/model/design.il 2>/dev/null)
  status=$(grep -o -E 'DONE \([A-Z]+, rc=[0-9]+\)' $FW/$job${task:+_$task}.sbylog | tail -1)
  verdict=FAIL; [ $rc -eq 0 ] && verdict=PASS
  [ "$task" != cover ] && [ "${n:-0}" -eq 0 ] && verdict="PASS-VACUOUS"
  log ">> $id $job $task rc=$rc $status asserts=$n covers=$nc"
  row "$id" "formal $job ${task}" formal "$exp" "$status; $n assert cells, $nc cover cells in the proof model" "$verdict" $(( $(date +%s) - s ))
}
fsby F1 dla_controller "" "k-induction proof passes with real assertions (record: 6)"
fsby F2 dla_serial_bridge "" "record (LVDS_INTEGRATION.md s6): proof is VACUOUS, Yosys drops the bind -> 0 assertions"
fsby F3 dla_link_sel prove "k-induction depth 70 passes, non-vacuous (record: 6 asserts + 1 assume)"
fsby F4 dla_link_sel cover "covers reached (record: step 67 LVDS on, 68 off again)"
# mutants of dla_link_sel: each must FAIL the proof
mut() {  # id name sed-expression "description"
  local id=$1 name=$2 expr=$3 desc=$4 d=$FW/mut_$2 s rc
  s=$(date +%s)
  mkdir -p $d
  sed "$expr" rtl/dla_link_sel.v > $d/dla_link_sel.v
  if cmp -s $d/dla_link_sel.v rtl/dla_link_sel.v; then
    row "$id" "formal mutant $name" formal "proof FAILS (mutant killed)" "mutation did not apply" FAIL 0; return
  fi
  cp formal/dla_link_sel_props.sv $d/
  printf '[options]\nmode prove\ndepth 70\n[engines]\nsmtbmc yices\n[script]\nread -sv dla_link_sel.v\nread -sv dla_link_sel_props.sv\nprep -top dla_link_sel_props\n[files]\n%s\n%s\n' \
    "$ROOT/$d/dla_link_sel.v" "$ROOT/$d/dla_link_sel_props.sv" > $d/p.sby
  ( cd $d && sby -f p.sby > sby.log 2>&1 ); rc=$?
  local verdict=FAIL act="proof PASSED (mutant survived)"
  [ $rc -ne 0 ] && { verdict=PASS; act="proof failed: $(grep -o -E 'Assert failed in [^:]*: [A-Za-z0-9_.]+' $d/sby.log | head -1)"; }
  log ">> $id mutant $name rc=$rc"
  row "$id" "formal mutant $name ($desc)" formal "proof FAILS (mutant killed)" "$act" $verdict $(( $(date +%s) - s ))
}
mut F5 early_switch 's|assign lvds_active = awake \& sync\[1\];|assign lvds_active = sync[1] \& (awake \| (wake_cnt == WAKE_LAST));|' "switch one clock early"
mut F6 ungated_select 's|assign lvds_active = awake \& sync\[1\];|assign lvds_active = awake;|' "select not gated by the strap"
mut F7 one_ff_sync 's|assign lvds_en     = sync\[1\];|assign lvds_en     = sync[0];|' "one-flop synchroniser"

# ---------------------------------------------------------------- UVM (pyuvm + cocotb on dla_engine_top)
log "######## U1 UVM"
s=$(date +%s)
rm -rf $W/uvm; mkdir -p $W/uvm
cp tb/uvm/Makefile tb/uvm/dla_uvm.py $W/uvm/
make -C $W/uvm RTL=$ROOT/rtl > $W/uvm.out 2>&1
urc=$?
ures=$(grep -E 'TESTS=[0-9]+ PASS=[0-9]+ FAIL=[0-9]+' $W/uvm.out | tail -1 | sed -E 's/.*(TESTS=[0-9]+ PASS=[0-9]+ FAIL=[0-9]+ SKIP=[0-9]+).*/\1/')
cov=$(grep -i -E 'coverage|covered' $W/uvm.out | tail -3 | tr '\n' ' ' | cut -c1-160)
log ">> U1 rc=$urc $ures $cov"
v=FAIL; echo "$ures" | grep -q 'FAIL=0' && [ $urc -eq 0 ] && v=PASS
row U1 "pyuvm/cocotb UVM env on dla_engine_top" RTL "all tests pass (record: 4/4)" "${ures:-no summary}; $cov" $v $(( $(date +%s) - s ))

# ---------------------------------------------------------------- hand-written SDC vs the committed netlist
log "######## S1 SDC validation (constraints/dla_engine_chip.sdc on the committed netlist, tt)"
s=$(date +%s)
LIB_STD=3V3lib/gf180mcu_as_sc_mcu7t3v3-main/pdk/libs.ref/gf180mcu_as_sc_mcu7t3v3/lib/gf180mcu_as_sc_mcu7t3v3__tt_025C_3v30.lib \
LIB_SRAM=gf180mcu_ocd_ip_sram__sram256x8m8wm1/gf180mcu_ocd_ip_sram__sram256x8m8wm1__tt_025C_3v30.lib \
DESIGN_NL=$NL DESIGN_TOP=dla_engine_chip DESIGN_SDC=constraints/dla_engine_chip.sdc \
  sta -no_init -exit constraints/validate_sdc.tcl > $W/sdc_validate.out 2>&1
src=$?
grep -E 'clock |slack|Error|Warning|not found|unconstrained|LINK_SEL|LVDS|lvds' $W/sdc_validate.out | head -30 | tee -a $LOG
row S1 "hand-written SDC (constraints/) re-checked on the committed LVDS netlist, tt, as committed" STA "real 40 ns clock, no violations, every input/output constrained" "rc=$src; $(grep -c -i 'error' $W/sdc_validate.out) error lines; ports LINK_SEL/LVDS_* in the SDC: $(grep -c -E 'LINK_SEL|LVDS' constraints/dla_engine_chip.sdc)" INFO $(( $(date +%s) - s ))

log "digital suite end $(date -Is)"
fails=$(awk -F'\t' 'NR>1 && $6=="FAIL"' $SUM | wc -l)
log "DIGITAL_SUITE_EXIT $fails"

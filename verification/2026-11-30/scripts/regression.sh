#!/usr/bin/env bash
# Regression for the 2026-11-30 RTL (CEN fix + Mode B link + pad options), RTL level -- the layout is
# not rebuilt yet, so no gate-level runs here (the committed netlist is still the Mode A layout of record).
#   bash -lc 'bash verification/2026-11-30/scripts/regression.sh'      (inside apic_headless)
# Writes logs/regression.txt and data/regression.tsv (id, check, expected, actual, verdict, wall).
set -u
ROOT=/foss/designs/.claude/worktrees/lvds-main-review
cd "$ROOT" || exit 9
source verification/2026-11-30/scripts/rtl_files.sh
V=verification/2026-11-30; W=$V/work/regr
rm -rf $W; mkdir -p $W $V/logs $V/data
LOG=$V/logs/regression.txt; SUM=$V/data/regression.tsv
: > $LOG
printf 'id\tcheck\texpected\tactual\tverdict\twall_s\n' > $SUM
RTLV=$(ls rtl/*.v)
log() { echo "$*" | tee -a $LOG; }
row() { printf '%s\t%s\t%s\t%s\t%s\t%s\n' "$@" >> $SUM; }

sim() {  # id top "expected" "plusargs" files...
  local id=$1 tb=$2 exp=$3 plus=$4; shift 4
  log "######## $id $tb"
  local s; s=$(date +%s)
  if ! iverilog -g2012 -I rtl -I tb -s $tb -o $W/$id.vvp "$@" > $W/$id.compile 2>&1; then
    log "COMPILE FAIL"; tail -15 $W/$id.compile | tee -a $LOG
    row "$id" "$tb" "$exp" "compile failed" FAIL 0; return
  fi
  vvp -n $W/$id.vvp $plus > $W/$id.out 2>&1; local rc=$?
  local w=$(( $(date +%s) - s )) fin act verdict=FAIL
  grep -v -E '^VCD info|readmemh' $W/$id.out | grep -E '^(PASS|FAIL)|ERROR' | tail -4 | tee -a $LOG
  fin=$(grep -o -E 'finish called at [0-9]+' $W/$id.out | tail -1 | grep -o -E '[0-9]+$')
  act=$(grep -E '^(PASS|FAIL)' $W/$id.out | tail -1 | cut -c1-150)
  [ -z "$act" ] && act="no PASS/FAIL line (rc=$rc)"
  [ -n "$fin" ] && act="$act [finish at $((fin/1000)) ns]"
  [ $rc -eq 0 ] && grep -q '^PASS' $W/$id.out && ! grep -q -E '^FAIL|^ERROR' $W/$id.out && verdict=PASS
  log ">> $id rc=$rc wall=${w}s $verdict"
  row "$id" "$tb" "$exp" "$act" "$verdict" "$w"
}

log "regression start $(date -Is)"
# ---------------------------------------------------------------- lint
s=$(date +%s)
iverilog -g2012 -s dla_engine_chip -o $W/l1.vvp $CHIP_RTL > $W/l1.out 2>&1 && v=PASS || v=FAIL
row L1 "iverilog compile, chip (simulation branch)" "compiles" "$(wc -l < $W/l1.out) message lines" $v $(( $(date +%s) - s ))
iverilog -g2012 -DSYNTHESIS -s dla_engine_chip -o $W/l2.vvp $AS_CELLS $CHIP_RTL > $W/l2.out 2>&1 && v=PASS || v=FAIL
row L2 "iverilog compile, chip (SYNTHESIS branch)" "compiles" "$(wc -l < $W/l2.out) message lines" $v $(( $(date +%s) - s ))
verilator --lint-only -Wall -Wno-DECLFILENAME -Wno-MULTITOP -DSYNTHESIS --top-module dla_engine_chip $AS_CELLS $CHIP_RTL > $W/verilator.out 2>&1
nw=$(grep -c '^%Warning' $W/verilator.out); ne=$(grep '^%Error' $W/verilator.out | grep -c -v 'Exiting due to')
nnew=$(grep -E '^%Warning' $W/verilator.out | grep -c -E 'hs_[a-z_]+\.v|a56_sec_esd\.v|dla_engine_chip\.sv|dla_link_sel\.v')
nlib=$(grep -E '^%Warning' $W/verilator.out | grep -c 'gf180mcu_as_sc_mcu7t3v3\.v')
log "L3 verilator: $ne errors, $nw warnings ($nnew in new/changed link files, $nlib in the AS cell library model)"
[ $ne -eq 0 ] && [ $nnew -eq 0 ] && v=PASS || v=FAIL
row L3 "Verilator -Wall, chip (SYNTHESIS)" "0 errors, 0 warnings in hs_*.v / a56_sec_esd.v / dla_engine_chip.sv (record: 20 old warnings, core + stubs; the AS cell library model adds its own)" "$ne errors, $nw warnings, $nnew in link files, $nlib in the cell library" $v 0

# ---------------------------------------------------------------- core-level directed tests (unchanged TBs)
sim R1 dla_engine_top_d3004_tb "single lane: -34139" "+VCD=$W/R1.vcd +ACTUAL_MEMH=$W/d3004_actual.memh +ACTUAL_TXT=$W/d3004_actual.txt" $RTLV tb/dla_engine_top_d3004_tb.sv
sim R2 dla_engine_top_d3004n4_tb "4x4 tile: -34139 / 59877 / -36996 / -23021" "+VCD=$W/R2.vcd" $RTLV tb/dla_engine_top_d3004n4_tb.sv
sim R3 dla_engine_top_g3005_tb "one GAN layer row: -1552" "+VCD=$W/R3.vcd +ACTUAL_MEMH=$W/g3005_actual.memh +ACTUAL_TXT=$W/g3005_actual.txt" $RTLV tb/dla_engine_top_g3005_tb.sv
sim R4 g300_pipeline_tb "full 784-px image (parallel port) bit-exact" "+VCD=$W/R4.vcd +ACTUAL_MEMH=$W/g300_rtl.memh" $RTLV tb/g300_pipeline_tb.sv
rm -f $W/R?.vcd
sim R5 chip_core_dla_tb "4 rows via the serial bridge (Stage-2 chip_core)" "" $RTLV rtl/chip_core_dla.sv tb/chip_core_dla_tb.sv
sim R6 dla_engine_chip_tb "pad-level CMOS: 4 rows; finish at 1,664,076 ns as before" "" $CHIP_RTL tb/dla_engine_chip_tb.sv
sim R8 dla_apb_tb "16 C values over APB3" "" $RTLV tb/dla_apb_tb.sv
sim R9 dla_xprop_tb "uninitialised SRAM -> X reaches C; after init C = 256" "" $RTLV tb/dla_xprop_tb.sv
# ---------------------------------------------------------------- new tests
sim M1 dla_engine_chip_modeb_tb "Mode B T1-T10, 29 checks" "" $CHIP_RTL tb/dla_engine_chip_modeb_tb.sv
sim M2 hs_async_fifo_tb "15000 words, 5 clock pairs, scoreboard" "" rtl/hs_async_fifo.v tb/hs_async_fifo_tb.sv

# ---------------------------------------------------------------- formal
FW=$W/formal; mkdir -p $FW $W/rtl
cp formal/*.sby formal/*_props.sv $FW/; cp rtl/dla_link_sel.v rtl/hs_async_fifo.v rtl/hs_ctrl.v $W/rtl/   # the .sby files list ../rtl/
fsby() {  # id job task "expected"
  local id=$1 job=$2 task=$3 exp=$4 s rc n status verdict
  s=$(date +%s)
  ( cd $FW && timeout 3600 sby -f $job.sby $task > $job${task:+_$task}.sbylog 2>&1 ); rc=$?
  n=$(grep -c 'FLAVOR "assert"' $FW/$job${task:+_$task}/model/design.il 2>/dev/null)
  status=$(grep -o -E 'DONE \([A-Z]+, rc=[0-9]+\)' $FW/$job${task:+_$task}.sbylog | tail -1)
  verdict=FAIL; [ $rc -eq 0 ] && verdict=PASS
  [ "$task" != cover ] && [ "${n:-0}" -eq 0 ] && verdict="PASS-VACUOUS"
  log ">> $id $job $task rc=$rc $status asserts=$n"
  row "$id" "formal $job $task" "$exp" "$status; $n assert cells" "$verdict" $(( $(date +%s) - s ))
}
fsby F1 dla_controller "" "k-induction passes (unchanged)"
fsby F3 dla_link_sel prove "k-induction depth 70 passes (unchanged)"
fsby F8 hs_ctrl prove "k-induction: 10 properties incl. START only after a matching CRC"
fsby F9 hs_ctrl cover "write / START / C read / response byte reachable"
fsby F10 hs_async_fifo prove "unbounded (PDR): occupancy, flags, data integrity, any clock interleaving"

# mutants: each must make its proof FAIL
mutant() {  # id job file sed-expr "description" engine-override
  local id=$1 job=$2 file=$3 expr=$4 desc=$5 d=$FW/mut_$1 s rc
  s=$(date +%s); mkdir -p $d/rtl
  cp formal/${job}_props.sv $d/
  sed "$expr" rtl/$file > $d/rtl/$file
  if cmp -s $d/rtl/$file rtl/$file; then row "$id" "mutant: $desc" "proof FAILS" "mutation did not apply" FAIL 0; return; fi
  printf '[options]\nmode bmc\ndepth 24\n%s\n[engines]\nsmtbmc yices\n[script]\nread -formal %s\nread -formal %s_props.sv\nprep -top %s_props\n[files]\nrtl/%s\n%s_props.sv\n' \
    "$( [ $job = hs_async_fifo ] && echo 'multiclock on')" "$file" "$job" "$job" "$file" "$job" > $d/m.sby
  ( cd $d && timeout 3600 sby -f m.sby > sby.log 2>&1 ); rc=$?
  local verdict=FAIL act="proof PASSED (mutant survived)"
  [ $rc -ne 0 ] && { verdict=PASS; act="killed: $(grep -o -E 'Assert failed in [^:]*: [A-Za-z0-9_.]+' $d/sby.log | head -1)"; }
  log ">> $id mutant ($desc) rc=$rc $act"
  row "$id" "mutant: $desc" "proof FAILS (mutant killed)" "$act" $verdict $(( $(date +%s) - s ))
}
mutant F11 hs_ctrl hs_ctrl.v 's|if (busy) st_busy <= 1.b1; *// dropped: core busy|if (1\x27b0) st_busy <= 1\x27b1;|' "controller writes while the core is busy"
mutant F12 hs_ctrl hs_ctrl.v 's|else if (byte_in != crc) begin|else if (1\x27b0) begin|' "controller ignores a bad CRC"
mutant F13 hs_async_fifo hs_async_fifo.v 's|rempty   <= (rgry_n == rq2_wptr);|rempty   <= 1\x27b0;|' "FIFO never reports empty"

# ---------------------------------------------------------------- UVM
log "######## U1 UVM"
s=$(date +%s)
mkdir -p $W/uvm; cp tb/uvm/Makefile tb/uvm/dla_uvm.py $W/uvm/
make -C $W/uvm RTL=$ROOT/rtl > $W/uvm.out 2>&1; urc=$?
ures=$(grep -E 'TESTS=[0-9]+ PASS=[0-9]+ FAIL=[0-9]+' $W/uvm.out | tail -1 | sed -E 's/.*(TESTS=[0-9]+ PASS=[0-9]+ FAIL=[0-9]+ SKIP=[0-9]+).*/\1/')
v=FAIL; echo "$ures" | grep -q 'FAIL=0' && [ $urc -eq 0 ] && v=PASS
log ">> U1 rc=$urc $ures"
ntr=$(grep -c "PASS: 16/16 C values match" $W/uvm.out)
row U1 "pyuvm/cocotb UVM on dla_engine_top" "1 test passes (record 2026-11-28: 1 test, 23 transactions)" "${ures:-no summary}; $ntr transactions, each 16/16 C values" $v $(( $(date +%s) - s ))

log "regression end $(date -Is)"
fails=$(awk -F'\t' 'NR>1 && $5!="PASS"' $SUM | wc -l)
log "REGRESSION_EXIT $fails"

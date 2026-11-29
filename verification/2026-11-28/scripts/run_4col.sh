#!/usr/bin/env bash
# All four B columns and all 16 C words, through the pads, over CMOS -> LVDS -> CMOS: RTL, then gate level on the
# COMMITTED netlist. Testbench and vectors from scripts/make_4col_tb.py.
#   bash -lc 'bash verification/2026-11-28/scripts/run_4col.sh'      (inside apic_headless)
set -u
command -v iverilog >/dev/null 2>&1 || export PATH="/foss/tools/bin:$PATH"
ROOT=/foss/designs/.claude/worktrees/lvds-main-review
cd "$ROOT" || exit 9
V=verification/2026-11-28
W=$V/work/chip4col
mkdir -p $W $V/logs
LOG=$V/logs/chip_4col.txt
: > $LOG
TB=$V/tb/dla_engine_chip_4col_tb.sv
CELLS=3V3lib/gf180mcu_as_sc_mcu7t3v3-main/pdk/libs.ref/gf180mcu_as_sc_mcu7t3v3/verilog/gf180mcu_as_sc_mcu7t3v3.v
CHIP="rtl/dla_engine_top.v rtl/dla_controller.v rtl/dla_pe.v rtl/dla_pe_array.v rtl/dla_a_buffer_bank.v rtl/dla_b_buffer_bank.v rtl/dla_c_buffer_bank.v rtl/gf180_sram_1rw_256x8.v rtl/dla_serial_bridge.v rtl/dla_link_sel.v rtl/lvds_rx_x3.v rtl/dla_engine_chip.sv"
run() {  # tag defines files...
  local tag=$1 defs=$2; shift 2
  local s; s=$(date +%s)
  echo "######## $tag" >> $LOG
  if ! iverilog -g2012 $defs -s dla_engine_chip_4col_tb -o $W/$tag.vvp "$@" $TB > $W/$tag.compile 2>&1; then
    echo "COMPILE FAIL"; tail -20 $W/$tag.compile >> $LOG; return
  fi
  vvp -n $W/$tag.vvp > $W/$tag.out 2>&1; local rc=$?
  grep -v -E '^VCD|WARNING: .*readmemh' $W/$tag.out | grep -E 'C\[|PASS|FAIL|ERROR|finish' >> $LOG
  echo ">> $tag rc=$rc wall=$(( $(date +%s) - s ))s" >> $LOG
}
run rtl "" $CHIP
run gls "-DGLS" verilog/dla_engine_chip.nl.v rtl/gf180_sram_1rw_256x8.v rtl/lvds_rx_x3.v $CELLS
echo "CHIP4COL_EXIT 0" >> $LOG

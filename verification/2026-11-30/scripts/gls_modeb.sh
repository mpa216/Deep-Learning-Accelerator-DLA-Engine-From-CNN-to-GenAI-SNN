#!/usr/bin/env bash
# Gate-level simulation of the Mode B + secondary-ESD layout (2026-11-30).  One test per call:
#   gls_modeb.sh G1   Mode B chip testbench T1-T10 (tb/dla_engine_chip_modeb_tb.sv)           expected: PASS, all checks
#   gls_modeb.sh G2   four-image GAN batch over Mode B at 200 Mb/s (tb/dla_engine_chip_gan_b4_tb.sv,
#                     MODEB, LCLK 10 ns)                                                       expected: 3136 pixels bit-exact
#   gls_modeb.sh G3   pad-level CMOS testbench (tb/dla_engine_chip_tb.sv)                      expected: PASS, finish 1,664,076 ns as RTL
# Netlist: $NL (default: the fill-insertion netlist of run $TAG, the one the sign-off tail and EXPORT=1 use).
# Models: AS 3.3 V cells (zero-delay: the library has no specify blocks), the behavioural branches (no -DSYNTHESIS)
# of rtl/gf180_sram_1rw_256x8.v (vendor-faithful CEN check), rtl/lvds_rx_x3.v (3.5 ns) and rtl/a56_sec_esd.v (wire);
# no other rtl/*.v (they would collide with the flattened netlist).
# Run inside apic_headless:  TAG=acv_mb_esd3 bash verification/2026-11-30/scripts/gls_modeb.sh G1
set -u
command -v iverilog >/dev/null 2>&1 || export PATH="/foss/tools/bin:$PATH"
id=${1:?G1, G2 or G3}
ROOT=${ROOT:-/foss/designs/.claude/worktrees/lvds-main-review}
cd "$ROOT" || exit 9
TAG=${TAG:-acv_mb_esd3}
NL=${NL:-$(ls librelane/runs/$TAG/*-openroad-fillinsertion/dla_engine_chip.nl.v | tail -1)}
CELLS=3V3lib/gf180mcu_as_sc_mcu7t3v3-main/pdk/libs.ref/gf180mcu_as_sc_mcu7t3v3/verilog/gf180mcu_as_sc_mcu7t3v3.v
MODELS="rtl/gf180_sram_1rw_256x8.v rtl/lvds_rx_x3.v rtl/a56_sec_esd.v"
V=${V:-verification/2026-11-30}; W=$V/work/gls_$id; mkdir -p $W $V/logs
LOG=$V/logs/gls_${id}.txt
case $id in
  G1) TB=tb/dla_engine_chip_modeb_tb.sv; TOP=dla_engine_chip_modeb_tb; DEFS="-DGLS"; PASSRE="PASS: Mode B link"
      EXP="PASS: Mode B link, all checks (T1-T10)";;
  G2) TB=tb/dla_engine_chip_gan_b4_tb.sv; TOP=$(grep -m1 -oE "^module [a-z0-9_]+" $TB | cut -d' ' -f2)
      DEFS="-DGLS -DMODEB -DLCLK_NS=10"; PASSRE="PASS: 4 image"
      EXP="PASS: 4 image(s), 3136 pixels bit-exact (Mode B, 200 Mb/s)";;
  G3) TB=tb/dla_engine_chip_tb.sv; TOP=dla_engine_chip_tb; DEFS="-DGLS"; PASSRE="PASS"
      EXP="PASS; simulation ends at 1,664,076 ns as at RTL";;
  *) echo "unknown test $id"; exit 2;;
esac
{
  echo "test      : $id $TB ($DEFS)"
  echo "expected  : $EXP"
  echo "netlist   : $NL sha256 $(sha256sum $NL | cut -d' ' -f1)"
  echo "cells     : $(grep -c -E '^ *gf180mcu_as_sc_mcu7t3v3__' $NL) standard-cell instances; macros: $(grep -c -E '^ *(gf180mcu_ocd_ip_sram__sram256x8m8wm1|lvds_rx_x3|a56_sec_esd) ' $NL)"
  echo "iverilog  : $(iverilog -V 2>&1 | head -1)"
  echo "start     : $(date -Is)"
  if ! iverilog -g2012 $DEFS -I tb -I rtl -s $TOP -o $W/sim.vvp "$NL" $MODELS $CELLS $TB > $W/compile.out 2>&1; then
    echo "COMPILE FAIL"; tail -30 $W/compile.out; echo "GLS_${id}_EXIT 2"; exit 2
  fi
  echo "compile   : OK ($(grep -c -i warning $W/compile.out) warning lines)"
  s=$(date +%s)
  vvp -n $W/sim.vvp ${PLUSARGS:-} > $W/sim.out 2>&1; rc=$?
  echo "---- simulator output (filtered tail) ----"
  grep -v -E '^VCD|WARNING: .*readmemh' $W/sim.out | grep -E '^T[0-9]+|ok |FAIL|PASS|ERROR|took|image|batch|link|finish|cycles|time' | tail -45
  echo "------------------------------------------"
  echo "SRAM CEN check lines: $(grep -c 'CEN never high' $W/sim.out) (expected 0)"
  echo "vvp rc    : $rc"
  echo "wall      : $(( $(date +%s) - s )) s"
  echo "end       : $(date -Is)"
  verdict=1
  [ $rc -eq 0 ] && grep -q "$PASSRE" $W/sim.out && ! grep -q -E "^FAIL|^ERROR|MISMATCH" $W/sim.out \
      && [ "$(grep -c 'CEN never high' $W/sim.out)" -eq 0 ] && verdict=0
  echo "GLS_${id}_EXIT $verdict"
} > $LOG 2>&1
tail -4 $LOG

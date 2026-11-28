#!/usr/bin/env bash
# Full MNIST-GAN image (784 pixels) through the chip's host link, on the COMMITTED
# gate-level netlist verilog/dla_engine_chip.nl.v (layout of record acv_lvds7b).
#   $1 = cmos  (LINK_SEL low: the CMOS serial pins; LVDS lanes floating)
#        lvds  (+define+LVDS_LINK: LINK_SEL high after reset, frames over the three
#               LVDS lanes while the CMOS serial pins carry random garbage)
# Models: AS 3.3 V cells (zero-delay; the library has no specify blocks), the
# behavioural branches of rtl/gf180_sram_1rw_256x8.v and rtl/lvds_rx_x3.v (no
# -DSYNTHESIS), no other rtl/*.v (they would collide with the flattened netlist).
# Run inside apic_headless:  bash verification/2026-11-28/scripts/gls_gan.sh lvds
set -u
command -v iverilog >/dev/null 2>&1 || export PATH="/foss/tools/bin:$PATH"   # non-login docker exec
mode=${1:?cmos or lvds}
ROOT=/foss/designs/.claude/worktrees/lvds-main-review
cd "$ROOT" || exit 9
V=verification/2026-11-28
mkdir -p $V/work $V/logs
NL=verilog/dla_engine_chip.nl.v
CELLS=3V3lib/gf180mcu_as_sc_mcu7t3v3-main/pdk/libs.ref/gf180mcu_as_sc_mcu7t3v3/verilog/gf180mcu_as_sc_mcu7t3v3.v
DEF=""
[ "$mode" = lvds ] && DEF="-DLVDS_LINK"
LOG=$V/logs/gls_gan_$mode.txt
{
  echo "test      : full GAN image, gate level, link=$mode"
  echo "netlist   : $NL sha256 $(sha256sum $NL | cut -d' ' -f1)"
  echo "expected  : tb/data/g300_int8/g300_int8_expected.memh sha256 $(sha256sum tb/data/g300_int8/g300_int8_expected.memh | cut -d' ' -f1)"
  echo "iverilog  : $(iverilog -V 2>&1 | head -1)"
  echo "start     : $(date -Is)"
  if ! iverilog -g2012 -DGLS $DEF -I rtl -s dla_engine_chip_gan_tb -o $V/work/gls_gan_$mode.vvp \
        "$NL" rtl/gf180_sram_1rw_256x8.v rtl/lvds_rx_x3.v $CELLS tb/dla_engine_chip_gan_tb.sv \
        > $V/work/gls_gan_${mode}_compile.out 2>&1; then
    echo "COMPILE FAIL"; tail -30 $V/work/gls_gan_${mode}_compile.out
    echo "GLS_GAN_${mode}_EXIT 2"; exit 2
  fi
  echo "compile   : OK ($(grep -c -i warning $V/work/gls_gan_${mode}_compile.out) warning lines)"
  s=$(date +%s)
  vvp -n $V/work/gls_gan_$mode.vvp +ACTUAL_MEMH=$V/work/gls_gan_${mode}_pixels.memh \
      > $V/work/gls_gan_${mode}_vvp.out 2>&1
  rc=$?
  echo "---- simulator output (tail) ----"
  grep -v -E '^VCD|WARNING: .*readmemh' $V/work/gls_gan_${mode}_vvp.out | tail -40
  echo "---------------------------------"
  echo "vvp rc    : $rc"
  echo "wall      : $(( $(date +%s) - s )) s"
  echo "end       : $(date -Is)"
  if [ -f $V/work/gls_gan_${mode}_pixels.memh ]; then
    echo "pixels    : $(grep -c -v '^\s*$' $V/work/gls_gan_${mode}_pixels.memh) lines, sha256 $(sha256sum $V/work/gls_gan_${mode}_pixels.memh | cut -d' ' -f1)"
  fi
  verdict=1
  [ $rc -eq 0 ] && grep -q "PASS" $V/work/gls_gan_${mode}_vvp.out && verdict=0
  echo "GLS_GAN_${mode}_EXIT $verdict"
} > $LOG 2>&1

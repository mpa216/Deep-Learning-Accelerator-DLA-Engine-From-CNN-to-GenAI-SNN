#!/usr/bin/env bash
# Time to generate ONE image: cycle-exact RTL runs of the full 784-pixel GAN through the chip's
# host link, with a passive probe (gan_probe.sv) that counts cycles, compute (busy) cycles,
# START commands, byte writes, C reads and SCLK edges.
#   cmos6 : CMOS link, SCLK = clk/6 (the testbench as committed: each SCLK level held 3 clk)
#   lvds6 : LVDS link, SCLK = clk/6
#   cmos8 : CMOS link, SCLK = clk/8 (each level held 4 clk: the timing LVDS_INTEGRATION.md s6
#           recommends for a real host, so READ_C keeps one clock of margin)
# The silicon time follows from the cycle count at the chip's 25 MHz clock (40 ns); the
# testbench's own clock is 100 MHz, which only changes the simulated ns, not the cycles.
set -u
command -v iverilog >/dev/null 2>&1 || export PATH="/foss/tools/bin:$PATH"
ROOT=/foss/designs/.claude/worktrees/lvds-main-review
cd "$ROOT" || exit 9
V=verification/2026-11-28
W=$V/work/image_time
mkdir -p $W $V/logs
LOG=$V/logs/image_time.txt
: > $LOG
CHIP="rtl/dla_engine_top.v rtl/dla_controller.v rtl/dla_pe.v rtl/dla_pe_array.v rtl/dla_a_buffer_bank.v rtl/dla_b_buffer_bank.v rtl/dla_c_buffer_bank.v rtl/gf180_sram_1rw_256x8.v rtl/dla_serial_bridge.v rtl/dla_link_sel.v rtl/lvds_rx_x3.v rtl/dla_engine_chip.sv"
sed 's/localparam int SCLK_HALF_PERIOD_CLKS = 3;/localparam int SCLK_HALF_PERIOD_CLKS = 4;/' \
    tb/dla_engine_chip_gan_tb.sv > $W/dla_engine_chip_gan_tb_clk8.sv
grep -q 'SCLK_HALF_PERIOD_CLKS = 4;' $W/dla_engine_chip_gan_tb_clk8.sv || { echo "clk/8 edit did not apply" | tee -a $LOG; }
run() {  # tag defines tbfile
  local tag=$1 defs=$2 tbf=$3 s rc
  echo "######## $tag" | tee -a $LOG
  s=$(date +%s)
  if ! iverilog -g2012 $defs -I rtl -s dla_engine_chip_gan_tb -s gan_probe -o $W/$tag.vvp \
        $CHIP $tbf $V/scripts/gan_probe.sv > $W/$tag.compile 2>&1; then
    echo "COMPILE FAIL"; tail -20 $W/$tag.compile | tee -a $LOG; return
  fi
  vvp -n $W/$tag.vvp +ACTUAL_MEMH=$W/${tag}_pixels.memh > $W/$tag.out 2>&1; rc=$?
  grep -E '^(PASS|FAIL)|layer [0-9] done|PROBE|link:|finish' $W/$tag.out | tee -a $LOG
  echo ">> $tag rc=$rc wall=$(( $(date +%s) - s ))s pixels_sha256=$(sha256sum $W/${tag}_pixels.memh 2>/dev/null | cut -c1-16)" | tee -a $LOG
}
run cmos6 "" tb/dla_engine_chip_gan_tb.sv
run lvds6 "-DLVDS_LINK" tb/dla_engine_chip_gan_tb.sv
run cmos8 "" $W/dla_engine_chip_gan_tb_clk8.sv
echo "IMAGE_TIME_EXIT 0" | tee -a $LOG

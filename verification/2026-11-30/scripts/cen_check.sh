#!/usr/bin/env bash
# CEN fix check (review finding DIG-3), RTL only:
#   1. the chip tests pass with the gated CEN and the stricter SRAM model (refuses access before CEN was high);
#   2. NEGATIVE control: the same tests with the OLD wrapper (CEN tied low) must FAIL on that model;
#   3. the same chip test on the VENDOR model (gf180mcu_ocd_ip_sram__sram256x8m8wm1.v), with a 1 ns
#      input-delay shim so its 100 ps clk_dly sampling sees the values launched at the clock edge.
#   bash -lc 'bash verification/2026-11-30/scripts/cen_check.sh'      (inside apic_headless)
set -u
command -v iverilog >/dev/null 2>&1 || export PATH="/foss/tools/bin:$PATH"
ROOT=/foss/designs/.claude/worktrees/lvds-main-review
cd "$ROOT" || exit 9
V=verification/2026-11-30
W=$V/work/cen
mkdir -p $W $V/logs
LOG=$V/logs/cen_check.txt
: > $LOG
CORE="rtl/dla_engine_top.v rtl/dla_controller.v rtl/dla_pe.v rtl/dla_pe_array.v rtl/dla_a_buffer_bank.v rtl/dla_b_buffer_bank.v rtl/dla_c_buffer_bank.v"
REST="rtl/dla_serial_bridge.v rtl/dla_link_sel.v rtl/lvds_rx_x3.v rtl/a56_sec_esd.v rtl/hs_async_fifo.v rtl/hs_ddr_rx.v rtl/hs_tx.v rtl/hs_ctrl.v rtl/hs_link.v ${EXTRA_RTL:-} rtl/dla_engine_chip.sv"
TB=${TB:-tb/dla_engine_chip_tb.sv}
TOP=${TOP:-dla_engine_chip_tb}

run() {  # tag sram-files...
  local tag=$1; shift
  echo "######## $tag" >> $LOG
  if ! iverilog -g2012 -s $TOP -o $W/$tag.vvp $CORE "$@" $REST $TB > $W/$tag.compile 2>&1; then
    echo "COMPILE FAIL" >> $LOG; tail -20 $W/$tag.compile >> $LOG; return
  fi
  timeout 1800 vvp -n $W/$tag.vvp > $W/$tag.out 2>&1; local rc=$?
  grep -E "PASS|FAIL|ERROR|MISMATCH|not operational|operational|row [0-9]|C\[" $W/$tag.out | sort | uniq -c | sort -rn | head -12 >> $LOG
  echo ">> $tag rc=$rc" >> $LOG
}

# 1. new wrapper + stricter behavioural model
run new rtl/gf180_sram_1rw_256x8.v

# 2. negative control: old wrapper (CEN tied low), same stricter model
sed -e 's/assign cen  = ~(we | re);.*/assign cen  = 1'"'"'b0;   \/\/ OLD wiring (negative control)/' rtl/gf180_sram_1rw_256x8.v > $W/sram_old_cen.v
grep -q "OLD wiring" $W/sram_old_cen.v || { echo "negative-control patch failed" >> $LOG; exit 1; }
run old_cen_tied_low $W/sram_old_cen.v

# 3. vendor model behind a 1 ns delay shim (wrapper only from rtl/, macro from the vendor file)
awk '/^`ifdef SYNTHESIS/{exit} {print}' rtl/gf180_sram_1rw_256x8.v \
  | sed -e 's/gf180mcu_ocd_ip_sram__sram256x8m8wm1 u_sram (/sram_vendor_shim u_sram (/' > $W/sram_wrapper_only.v
cat > $W/sram_vendor_shim.v <<'EOS'
`timescale 1ns/1ps
// 1 ns transport delay on every input: models clock-to-Q + wire delay (> the vendor model's 100 ps clk_dly)
module sram_vendor_shim (input CLK, input CEN, input [7:0] A, input GWEN, input [7:0] WEN, input [7:0] D, output [7:0] Q);
    wire       cen_d  ; assign #1 cen_d  = CEN;
    wire [7:0] a_d    ; assign #1 a_d    = A;
    wire       gwen_d ; assign #1 gwen_d = GWEN;
    wire [7:0] wen_d  ; assign #1 wen_d  = WEN;
    wire [7:0] d_d    ; assign #1 d_d    = D;
    gf180mcu_ocd_ip_sram__sram256x8m8wm1 u_v (.CLK(CLK), .CEN(cen_d), .GWEN(gwen_d), .WEN(wen_d), .A(a_d), .D(d_d), .Q(Q));
endmodule
EOS
run vendor_new $W/sram_wrapper_only.v $W/sram_vendor_shim.v gf180mcu_ocd_ip_sram__sram256x8m8wm1/gf180mcu_ocd_ip_sram__sram256x8m8wm1.v
sed -e 's/assign cen  = ~(we | re);.*/assign cen  = 1'"'"'b0;/' $W/sram_wrapper_only.v > $W/sram_wrapper_old.v
run vendor_old_cen_tied_low $W/sram_wrapper_old.v $W/sram_vendor_shim.v gf180mcu_ocd_ip_sram__sram256x8m8wm1/gf180mcu_ocd_ip_sram__sram256x8m8wm1.v
echo "CEN_CHECK_EXIT 0" >> $LOG

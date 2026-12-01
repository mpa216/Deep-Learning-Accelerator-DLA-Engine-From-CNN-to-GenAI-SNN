# Source me: the chip RTL file list (2026-11-30: CEN fix + Mode B link + secondary ESD a56_sec_esd), same order as librelane/config_acv_lvds.yaml.
CHIP_RTL="rtl/dla_engine_top.v rtl/dla_controller.v rtl/dla_pe.v rtl/dla_pe_array.v rtl/dla_a_buffer_bank.v rtl/dla_b_buffer_bank.v rtl/dla_c_buffer_bank.v rtl/gf180_sram_1rw_256x8.v rtl/dla_serial_bridge.v rtl/dla_link_sel.v rtl/lvds_rx_x3.v rtl/a56_sec_esd.v rtl/hs_async_fifo.v rtl/hs_ddr_rx.v rtl/hs_tx.v rtl/hs_ctrl.v rtl/hs_link.v rtl/dla_engine_chip.sv"
AS_CELLS=3V3lib/gf180mcu_as_sc_mcu7t3v3-main/pdk/libs.ref/gf180mcu_as_sc_mcu7t3v3/verilog/gf180mcu_as_sc_mcu7t3v3.v
command -v iverilog >/dev/null 2>&1 || export PATH="/foss/tools/bin:$PATH"

# verification/2026-11-28/scripts: the Mode A record (frozen)

These scripts produced the 2026-11-28 review of the **Mode A** LVDS chip (layout of record `acv_lvds7b`,
LVDS lanes feeding the CMOS serial bridge). Keep them as the record of that review. Don't use them on the
Mode B and secondary-ESD design (branch `lvds-mode-b`, 2026-11-30 onward). They break there for two reasons:

- **Hard-coded file lists.** Their RTL and netlist file lists have no `rtl/hs_*.v` (the Mode B link) and no
  `rtl/a56_sec_esd.v` (the secondary-ESD model). Gate-level runs also lack the AS cell models that
  `rtl/dla_engine_chip.sv` now instantiates under `SYNTHESIS`. They fail at compile time, loudly.
- **Removed protocol.** `dla_engine_chip_lvds_tb`, `run_4col.sh` and `gls_gan.sh lvds` test the Mode A protocol,
  which no longer exists. In Mode B the lanes carry framed, CRC-checked bursts on a forwarded clock.

For the current design use `verification/2026-11-30/scripts/`:

| Script | What it runs |
|---|---|
| `rtl_files.sh` | the chip file list |
| `regression.sh` | the full regression |
| `run_tb.sh` | one RTL test |
| `gls_modeb.sh` | gate-level tests on the new netlist |
| `formal_hs_ctrl.sh` | the `hs_ctrl` proofs |

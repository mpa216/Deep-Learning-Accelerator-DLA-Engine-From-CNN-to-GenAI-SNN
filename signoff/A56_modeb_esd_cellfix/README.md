# A56 / ACV, Mode B LVDS + secondary ESD, corrected standard cells: sign-off reports (`dla_engine_chip`)

This folder holds the sign-off reports for the layout rebuilt on 2026-12-15 after the organizers' integrated LVS
(chip `SSCS_2026_09`, layout v8-4) failed on A56. The cause and the method are in
[`verification/2026-12-15/README.md`](../../verification/2026-12-15/README.md). In short:

- three cells of our 2026-06-12 snapshot of `gf180mcu_as_sc_mcu7t3v3` differed from the upstream library the
  organizers' PDK carries: `buff_8`, `clkbuff_8` (upstream hotfix of 2026-07-14: one output finger was a
  diode-connected nfet/pfet pair, ~0.3–0.4 mA static per cell) and `dlybuff_2` (two transistors resized);
- `3V3lib/` now has upstream's version of the three cells (`3V3lib/gf180mcu_as_sc_mcu7t3v3-main/LOCAL_CHANGES.md`);
- the layout of record `acv_mb_esd5e` was re-routed with them from the same placement, and one more antenna ECO diode
  was added at `max_length201/A`. Placement, floorplan, macros, CTS and global routes are unchanged.

- **Run of record:** `acv_mb_esd5ca`, built by
  `ECO_DIODES=max_length201/A bash verification/2026-12-15/scripts/eco_cells_run.sh acv_mb_esd5ca` (inside
  `apic_headless`): the masters of the three cells replaced in the pre-route database `acv_mb_esd5e` routed, the
  antenna diode inserted (LibreLane `Odb.InsertECODiodes`), then detailed routing, fill, power weld and the sign-off
  tail of `librelane/lvds/build_acv_lvds_connected.sh`, every step reading the corrected library from `3V3lib/`.
- **GDS:** `gds/dla_engine_chip.gds`, 26,617,760 bytes, SHA-256 `ad394f2e…83db` (`exported_sha256.txt`).
  - **2026-12-20:** the GDS on `main` is now this export plus the OCD SRAM N-well latch-up fix: upstream pull request
    #6, two N-well rectangles inside the SRAM's `ypredec1_3v256x8m81`. It is 26,617,888 bytes, SHA-256 `f2af101d…30c1`.
  - Nothing the flow reads changed (the SRAM's LEF, Liberty and SPICE), so the reports below still hold. On the new
    file the open KLayout deck again gives 0 in all 660 categories.
  - Record: [`verification/2026-12-20/README.md`](../../verification/2026-12-20/README.md).
    `exported_sha256.txt` keeps the run's own export.
- **Netlists:** `verilog/dla_engine_chip.nl.v` (`2237d661…`) and `verilog/dla_engine_chip.pnl.v` (`90e7a566…`).
  Against `acv_mb_esd5e` they differ by the ECO diode (`eco_diode_2` on `net202`) and the filler beside it.

## Results: expected against actual

| Check | Tool | Expected | Actual | File |
|---|---|---|---|---|
| **LVS, the organizers' flow** | `extra_be_checks run_full_lvs` (`wafer.space-run1`, `781de0c`, 2026-12-14), every transistor compared, upstream standard cells | match | **"Circuits match uniquely"**, 31,166 = 31,166 devices, 16,410 = 16,410 nets, 0 property errors — also with our `lvs_config.json` and either library copy in the PDK slot | `verification/2026-12-15/organizer_lvs/` |
| Layout rules | Magic DRC | 0 | 0 | `magic_drc.rpt` |
| Foundry deck, main rules | KLayout gf180mcuD variant D, deep | 0 | 0 in all 660 categories | `klayout_drc/` |
| Foundry deck, antenna | KLayout | 0 | 0 | `klayout_drc/` |
| Via arrays (rule Vn.2b) | `scripts/check_via_arrays.py` | 0 | 0 on Via1–Via4 | `klayout_drc/via_array_Vn2b.txt` |
| Metal density (whole block) | KLayout | ≥ 30 % per layer | the same 6 findings as every earlier layout (M1–M5, MT below 30 %); no fill in the block, the organizers add it at chip level | `klayout_drc/` |
| Antenna after routing | OpenROAD | 0 | 0 nets / 0 pins | `antenna_summary.rpt` |
| Layout vs schematic | Netgen (LibreLane) | match | "Circuits match uniquely" | `netgen_lvs.rpt` |
| Magic vs KLayout stream-out | KLayout XOR | 0 | 0 | `xor.xml` |
| Timing, 9 corners, SPEF | LibreLane STA (OpenSTA 2.7) | setup ≥ 0, hold ≥ 0 | setup +0.630 ns (an I/O path; register to register +0.920), hold +0.115 ns, 0 violations | `sta_9corner_summary.rpt` |
| Timing, 9 corners, independent | OpenSTA 3.1 (`verification/2026-11-30/scripts/sta_modeb_post.sh`) | every timing check ≥ 0 | setup +0.652 ns, hold +0.116 ns; DDR capture at 200 Mb/s ≥ +0.917 / +0.171 ns; SRAM CEN hold, CDC bounds, receiver-output loads and buffer delays pass at all corners | `sta_opensta31/summary.txt` |
| Max slew / max capacitance | both | as before | max capacitance 0. Slew, slowest corner only: the known net `_13864_` (1.624 ns, was 1.647) and one more, `_21999_` (`nand3_2`, 17 loads) at 1.516 ns against 1.5 ns. Its wiring changed in the re-route; the cell did not | `sta_opensta31/summary.txt` |
| IR drop (connected design) | OpenROAD PSM | ≤ 5 % | DVDD 25.4 mV (0.77 %), DVSS 29.8 mV (0.90 %); every shape connected | `irdrop_irdrop.rpt` |
| Power | OpenSTA | ≈ 39 mW | 39.1 mW | `metrics.json` |
| Power-pin weld | `librelane/connect_power.py` | every finger welded | 12 fingers, 90 via stacks, 0 failures | `power_weld.txt` |
| Integration (receiver, ESD, pins, routes, footprint) | `librelane/lvds/check_integration.py` | 14 checks pass | 14/14 PASS | `integration_checks.json` |
| Gate level: Mode B chip test | Icarus, routed netlist | PASS, same end time as RTL | PASS T1–T10, `$finish` at 7,421,711 ns (= RTL) | `gls_G1.txt` |
| Gate level: four images over Mode B, 200 Mb/s | Icarus | 3,136 pixels bit-exact | PASS 3,136/3,136, 19,048,807 ns | `gls_G2.txt` |
| Gate level: CMOS pad test | Icarus | PASS, same end time as RTL | PASS, `$finish` at 1,664,076 ns (= RTL) | `gls_G3.txt` |

## What changed physically

`verification/2026-12-15/scripts/gds_xor.py` against `acv_mb_esd5e`: on the device layers (COMP, Poly2, Contact) every
difference lies inside the 497 swapped cells (166 `buff_8`, 272 `clkbuff_8`, 59 `dlybuff_2`), the new diode and the
filler beside it. Metal1–Metal5 differ across the block: detailed routing re-ran from the unchanged global routes
(the 2026-12-02 antenna ECO did the same).

## Known open items (none blocks the layout)

The items of [`../A56_modeb_esd/README.md`](../A56_modeb_esd/README.md) (density, slow-corner slew, pad-drop width,
receiver cell names) still apply. In addition:

- **Container PDK copy.** `/foss/pdks` in `apic_headless` still holds the 2026-06-12 snapshot of the three cells;
  re-merge `3V3lib/` into it (root) or keep using the overrides of `eco_cells_run.sh` for any new LibreLane run.

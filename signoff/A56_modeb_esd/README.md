# A56 / ACV, Mode B LVDS + secondary ESD: sign-off reports (`dla_engine_chip`, branch `lvds-mode-b`)

> **Superseded on 2026-12-15** by [`../A56_modeb_esd_cellfix/`](../A56_modeb_esd_cellfix/) (run `acv_mb_esd5ca`): this
> layout's `buff_8`, `clkbuff_8` and `dlybuff_2` are the outdated 2026-06-12 versions, which fail the organizers'
> integrated LVS (`verification/2026-12-15/README.md`). The reports below stay as the record of `acv_mb_esd5e`.

This folder holds the sign-off reports for the layout rebuilt on 2026-12-01/02. The owner approved the rebuild on
2026-11-30: "go ahead with the layout rebuild, add the organizer ESD cells". It contains:

- the **Mode B LVDS link** (`rtl/hs_*.v`: forwarded clock up to 100 MHz, DDR data up to 200 Mb/s), batch-4
  host support and the **SRAM CEN fix**, all verified at RTL on 2026-11-30;
- **six secondary-ESD cells**, one per LVDS pad, between the pad and the receiver. Each is
  `macros/a56_sec_esd/`, the organizers' `io_secondary_5p0`: a 90 Ω poly resistor plus 6 V clamp diodes;
- three matched output buffers, one directly under each receiver output pin.

The layout sits on the organizers' official 18-pin template, 1620 × 1110 µm. It is the layout of record on this
branch: `gds/` and `verilog/` hold it (`exported_sha256.txt`).

- **Run of record:** `acv_mb_esd5e`, built in two steps:
  1. `cd librelane && bash lvds/build_acv_lvds_connected.sh acv_mb_esd5` runs the committed
     `config_acv_lvds.yaml`. That run is DRC- and LVS-clean but leaves two antenna nets, at 1.08× and 1.05× the
     limit.
  2. `bash verification/2026-11-30/scripts/eco_antenna_esd5.sh` adds one antenna diode right next to each of
     those two pins (LibreLane's `Odb.InsertECODiodes`, 2.2 µm away). It then routes, welds and signs off again
     as `acv_mb_esd5e`. The rest of the placement is unchanged.
- **GDS:** `gds/dla_engine_chip.gds`, 26,611,512 bytes, SHA-256 `bb3274b8…478b`.
- **Netlists:** `verilog/dla_engine_chip.nl.v` (SHA-256 `57443d5b…`) for gate-level simulation, and
  `verilog/dla_engine_chip.pnl.v` (SHA-256 `a32e0f9d…`), the powered netlist that LVS matched and
  `lvs_config.json` names.

## Results: expected against actual

| Check | Tool | Expected | Actual | File |
|---|---|---|---|---|
| Layout rules | Magic DRC | 0 | 0 | `magic_drc.rpt` |
| Foundry deck, main rules | KLayout gf180mcuD variant D, deep | 0 | 0 in all 660 categories (the ESD cells included) | `klayout_drc/` |
| Foundry deck, antenna | KLayout | 0 | **0** (`acv_mb_esd5`, before the ECO: 4 items on 2 nets) | `klayout_drc/` |
| Via arrays (rule Vn.2b) | `scripts/check_via_arrays.py` | 0 | 0 | `klayout_drc/via_array_Vn2b.txt` |
| Metal density (whole block) | KLayout | ≥ 30 % per layer | 6 findings (M1–M5, MT below 30 %), the same as every earlier layout; no fill in the block (an open question for the organizers) | `klayout_drc/` |
| Antenna after routing | OpenROAD | 0 | 0 | `antenna_summary.rpt` |
| Layout vs schematic | Netgen | match | "Circuits match uniquely", 31,163 devices, 0 property errors | `netgen_lvs.rpt` |
| Layout vs schematic, the organizers' flow (2026-12-03) | `extra_be_checks run_full_lvs` (branch `wafer.space-run1`), every transistor compared | match | "Circuits match uniquely", 31,165 = 31,165 devices, 0 property errors; 78 "Duplicate cell" warnings (standard cells also read from the PDK). Needed two `lvs_config.json` fixes: SRAM flatten patterns, and the receiver netlist with its dummy devices | `verification/2026-12-03/organizer_lvs/` |
| Magic vs KLayout stream-out | KLayout XOR | 0 | 0 | `xor.xml` |
| Timing, 9 corners, SPEF | LibreLane STA (OpenSTA 2.7) | setup ≥ 0, hold ≥ 0 | setup +0.665 ns (an I/O path; register to register +0.918), hold +0.117 ns, 0 violations | `sta_9corner_summary.rpt` |
| Timing, 9 corners, independent | OpenSTA 3.1 (`scripts/sta_modeb_post.sh`) | as above, plus the checks below | setup +0.687 ns, hold +0.117 ns | `sta_opensta31/summary.txt` |
| DDR capture at 200 Mb/s | OpenSTA 3.1 | setup ≥ 0, hold ≥ 0 | setup ≥ +0.915 ns, hold ≥ +0.175 ns (ss; counts the data buffer as 0 ns, its real delay ≥ 0.11 ns) | `sta_opensta31/summary.txt` |
| Receiver-output buffer delays | OpenSTA 3.1 | inside the SDC bound 0–0.40 ns | 0.111–0.298 ns | `sta_opensta31/summary.txt` |
| Load on each receiver output | OpenSTA 3.1 | ≤ 0.030 pF (macro Liberty) | 0.007 pF (run `acv_mb_esd2`: 65 fF, before the buffers) | `sta_opensta31/summary.txt` |
| SRAM CEN hold (the CEN fix) | OpenSTA 3.1 | ≥ 0 | +0.52 to +1.04 ns | `sta_opensta31/summary.txt` |
| Clock-domain crossings (10 ns bound) | OpenSTA 3.1 | ≥ 0 | +3.0 to +6.1 ns | `sta_opensta31/summary.txt` |
| Unconstrained endpoints | OpenSTA 3.1 | 9 (6 LVDS pads + 3 synchronizer inputs) | 9 at every corner | `sta_opensta31/summary.txt` |
| Max slew / max capacitance | both | 0 | max capacitance 0; slew: 2 nets 0.08–0.15 ns over the 1.5 ns limit at the slow corner only (run `acv_mb_esd4`: 639 flags, before the 400 µm wire-length repair) | `sta_opensta31/summary.txt` |
| IR drop (connected design) | OpenROAD PSM | ≤ 5 % | DVDD 25.4 mV (0.77 %), DVSS 29.8 mV (0.90 %); every shape connected | `irdrop_irdrop.rpt` |
| Power | OpenSTA | below the old 125–146 mW | 39.2 mW (SRAMs clocked only when used) | `metrics.json` |
| Power-pin weld | `librelane/connect_power.py` | every finger welded | 12 fingers, 90 via stacks, 0 failures | `power_weld.txt` |
| Integration (receiver, ESD, pins, routes, footprint) | `librelane/lvds/check_integration.py` | 14 checks pass | 14/14 PASS: pad → ESD drop 40.3 µm straight Metal2; ESD → receiver 1.1–1.4 µm | `integration_checks.json` |
| Gate level: Mode B chip test | Icarus, routed netlist | all checks pass, same end time as RTL | PASS T1–T10, $finish at 7,421,711 ns (= RTL), 0 SRAM CEN errors | `gls_G1.txt` |
| Gate level: four images over Mode B, 200 Mb/s | Icarus | 3,136 pixels bit-exact | PASS 3,136/3,136; 19.05 ms simulated = 4.76 ms per image (= RTL) | `gls_G2.txt` |
| Gate level: CMOS pad test | Icarus | PASS, same end time as RTL | PASS, $finish at 1,664,076 ns (= RTL) | `gls_G3.txt` |
| RTL regression (lint, 11 simulations, 5 proofs, 3 mutants, UVM) | `verification/2026-11-30/scripts/regression.sh` | all pass | 22/22 | `verification/2026-11-30/data/regression.tsv` |

## How the floorplan changed

Coordinates are in µm.

- **ESD row.** Six 89.495 × 75.65 µm cells sit at the top of the core, y 994.35–1070, at x 123.505 + 100·k.
  Each `ASIG5V` bar is exactly its pad's finger span, and each `to_gate` stub covers the receiver RX pin below it.
- **Receiver.** It moved down 75.65 µm, to y 800.15; x is unchanged, so every input still sits under its pad.
  It abuts the ESD row.
- **SRAM grid.** The SRAMs moved down: A row y 203.49, B row y 514.78. This leaves an 86.4 µm channel between
  the rows.
- **Core.** The core margins are 20 µm on the south and east, and 40 µm on the west (power weld) and north (pad
  drops).
- **Halos and repair settings.** Macro halos are 5 µm, the target density is 57 %, and the wire-length repair
  splits wires at 400 µm.
- **Receiver-output buffers.** Each receiver output has its own `clkbuff_4` placed directly under the pin. The
  SDC's DDR input delays sit on those buffers' outputs. The flow's OpenSTA 2.7 ignores delays on the receiver's
  own pins, because they have no Liberty arcs.

## Problems found and fixed on the way

| Run | What happened | Fix |
|---|---|---|
| `acv_mb_esd1` | Detailed placement failed: the SRAM mid channel was 77 % full and 24 antenna diodes did not fit | more room (margins, wider channel) |
| `acv_mb_esd2` | The receiver's clock output drove the clock-tree root 773 µm away (65 fF on a 30 fF output); Magic stream-out rejected the ESD GDS's 5 nm units | output buffers under the pins; ESD GDS written in 1 nm units |
| `acv_mb_esd3` | Killed by a host restart | — |
| `acv_mb_esd4` | LVS: the six ESD-to-receiver wires were never routed. OpenDB treated the touching Metal2/Metal3 pins as connected by abutment, so global routing skipped them | the ESD LEF pin starts 0.5 µm above the cell edge (GDS unchanged) |
| `acv_mb_esd5` | Two antenna nets, whose diodes had been legalized 126–173 µm from their pins | ECO diodes at the pins → `acv_mb_esd5e` |

## Known open items (none blocks the layout)

- **Density.** Metal density is below 30 % on M1–M5 and MT, the same as every earlier layout. Who adds fill is
  still an open question for the organizers.
- **Slow-corner slew.** Two nets exceed the 1.5 ns slew limit by up to 0.15 ns at the slow corner. Timing is met
  everywhere.
- **Pad drop width.** Each pad-to-ESD drop is one default-width (0.28 µm) Metal2 wire. The 90 Ω resistor limits
  the current in it during an ESD zap, which leaves a 5–25× margin to fusing (the review's estimate).
- **Receiver cell names.** The receiver's internal GDS cell names (`lvds_lane`, `lvds_bias`) are not prefixed. If
  the organizers' merge does not make names unique, they could collide with another team's cells.

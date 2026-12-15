# 2026-12-15: A56 fails the organizers' integrated LVS (chip SSCS_2026_09 v8-4) — cause and fix

The organizers ran their device-level LVS on the integrated chip `SSCS_2026_09` (layout `v8-4`) and reported that
our block still fails. Their report is `Integration/SSCS_2026_09.lvs.report.gz` in the main checkout (untracked, with
the chip GDS `SSCS_2026_09.v8-4.gds.xz`; not committed: it covers the other projects' blocks too).

## What failed, and why

`Final result: Netlists do not match`. Three projects fail: `A02_A`, `A13_adc_top` and ours, `A56_dla_engine_chip`.
A56's failure has a single cause: **three standard cells of our `gf180mcu_as_sc_mcu7t3v3` snapshot (taken
2026-06-12) differ from the current upstream library, and the organizers compare our layout against upstream's
netlists.**

| Cell (instances) | Organizers' report | Our layout (snapshot of 2026-06-12) | Upstream (organizers' source) |
|---|---|---|---|
| `buff_8` (166) | do not match: 6 vs 4 devices after merging (nfet/pfet 11→3 vs 11→2) | 3 input fingers, 7 output fingers, **1 diode-connected nfet/pfet pair** on the internal node | 3 input + 8 output fingers (hotfix `fa158eb`, 2026-07-14, "EMERGENCY HOTFIX") |
| `clkbuff_8` (272) | same | same defect | same fix |
| `dlybuff_2` (59) | property errors: nfet W 0.375 vs 0.36 µm, pfet W 0.605 vs 0.585 µm | 0.375 / 0.605 µm | 0.36 / 0.585 µm (`d767783`, 2026-06-21) |
| `dla_engine_chip` | 33,355 vs 32,479 devices; nfet/pfet 1,314 vs 876 | = 438 × (one extra nfet + one extra pfet) | — |

Everything else in A56 matches in their run: the LVDS receiver (`lvds_rx_x3`, lanes, bias), all six secondary-ESD
cells, the SRAM (a black box there) and the other 54 standard-cell types we use (all identical to upstream).
The unmatched nets are only the 438 buffers' internal nodes plus DVDD/DVSS, which those extra transistors touch.

**It is a silicon bug, not only an LVS mismatch.** In the old `buff_8` / `clkbuff_8` one output finger has its
drain on the cell's own internal node (gate = drain), i.e. a diode-connected nfet from the internal node to VSS and
a pfet from VDD. ngspice on the extracted cell netlists (`sim/`, gf180mcuD models, 3.3 V, static):

| | old `buff_8` | fixed `buff_8` | old `clkbuff_8` | fixed `clkbuff_8` |
|---|---|---|---|---|
| supply current, A = 0 / A = 1 (typical) | **0.40 / 0.31 mA** | 39 / 42 pA | **0.31 / 0.30 mA** | 39 / 41 pA |
| supply current, A = 0 / A = 1 (ff) | **0.47 / 0.36 mA** | 78 / 138 pA | **0.37 / 0.35 mA** | 72 / 123 pA |
| internal node, A = 0 / A = 1 (typical) | 2.78 / 0.18 V | 3.30 / 0.00 V | 2.91 / 0.24 V | 3.30 / 0.00 V |

Over 166 + 272 cells that is **~140 mA (typical) to ~170 mA (ff) of static crowbar current at 3.3 V, ≈ 0.5 W**,
against 39.2 mW for the whole design. Our STA / power numbers never showed it: the library's Liberty has no leakage
data for these cells.

**Why our own sign-off passed.** LibreLane's Netgen LVS extracts the standard cells as abstracts, so it never
compares their transistors. Our rehearsal of the organizers' LVS on 2026-12-03 compared them, but read the
library from our container's PDK, which is a copy of the same 2026-06-12 snapshot, so layout and netlists agreed.
The organizers' PDK carries the current upstream library. Their source net names (`a_28_68#` inside `buff_8`) are
upstream's; ours are `a_172_68#`.

**Reproduced here** with the organizers' current scripts (`extra_be_checks` branch `wafer.space-run1`, `781de0c`,
2026-12-14) and a PDK root whose `gf180mcu_as_sc_mcu7t3v3` SPICE is upstream's (`scripts/make_pdk_up.sh`):
`dla_engine_chip` 33,355 vs 32,479 devices, nfet/pfet 4818→1314 vs 4818→876, `dlybuff_2` property errors —
the organizers' numbers exactly (`organizer_lvs/repro_old_up_only.lvs.report.gz`).

The A56 inside `v8-4` is our current layout (receiver + six ESD cells, 1620 × 1110 µm, 73 pins; 738 of 742 cells
geometrically identical to `gds/dla_engine_chip.gds` of `acv_mb_esd5e`, the other four are SRAM array cells whose
instance lists differ only in naming). So a corrected GDS from us is what their LVS needs.

## The fix

1. **Library** (`3V3lib/gf180mcu_as_sc_mcu7t3v3-main/pdk/libs.ref/gf180mcu_as_sc_mcu7t3v3/`): `buff_8`, `clkbuff_8`
   and `dlybuff_2` replaced by upstream's (`AvalonSemiconductors/gf180mcu_as_sc_mcu7t3v3`, `4f50a39`, 2026-12-09;
   these three cells are unchanged there since 2026-07-14) in every view: LEF macro, per-cell and merged GDS,
   Liberty (3 corners), SPICE, CDL, `.mag`. Verilog models are identical. Every other cell and our earlier library
   fixes are untouched. All 57 cell types we use are now identical to upstream (`scripts/update_as_cells.py`,
   `scripts/update_as_gds.py`).
2. **Layout.** A GDS-only cell swap is not possible: the hotfix flipped the cells' column parity, so the new
   VDD/VSS stubs sit exactly where the old `Y` strips were, and the router's `Y` vias (~470) would short every
   buffer output to a supply (`scripts/pin_access_check.py`; `dlybuff_2` alone would have been safe). So the layout
   was re-routed: in the database the run of record routed (`acv_mb_esd5` step 46 + the two antenna ECO diodes) the
   three masters were replaced by the corrected abstracts — same footprint, all 497 instances keep their place and
   connections (`scripts/eco_update_masters.py`) — then detailed routing, fill, power weld and the whole sign-off
   tail ran again with every step reading the corrected library (`scripts/eco_cells_run.sh`): run
   **`acv_mb_esd5c`**, then, with one more antenna ECO diode, the layout of record **`acv_mb_esd5ca`** (below).
   Placement, CTS and global routes are unchanged.
3. **LVS config.** `lvs_config.json` is unchanged: it lists our `3V3lib` copy, which now equals upstream for every
   cell we use, so the result no longer depends on which copy netgen reads last.

## Results (expected vs actual)

Run **`acv_mb_esd5c`** (corrected cells, re-routed) closed everything except one marginal antenna net after detailed
routing (`net202` → `max_length201/A`, Metal4, 401.08 / 400 = 1.003×). As on 2026-12-02, one antenna diode was put at
that pin (`Odb.InsertECODiodes`, 1.12 µm away; only that net re-routed globally) and the flow re-ran from detailed
routing: run **`acv_mb_esd5ca`**, the new layout of record. Its netlist differs from `acv_mb_esd5e`'s by exactly
that diode and the filler beside it (`fillcap_4` → `fill_2`); `acv_mb_esd5c`'s netlists were byte-identical to it.

| Check | Expected | `acv_mb_esd5e` (before) | `acv_mb_esd5ca` (after) |
|---|---|---|---|
| **Organizers' LVS, upstream cells only** (`781de0c`, as their integration) | match | **fails**: 33,355 vs 32,479 devices, `dlybuff_2` property errors (= their report) | **"Circuits match uniquely"**: 31,166 = 31,166 devices, 16,410 = 16,410 nets, 0 property errors |
| Organizers' LVS, upstream in PDK + our `lvs_config.json` | match | — | **match**, same counts, 0 property errors |
| Organizers' LVS, old snapshot in PDK + our `lvs_config.json` | match | — | **match**, same counts, 0 property errors |
| Router pin landings on the 497 swapped cells (`pin_access_check.py`) | 0 short / 0 open / 0 spacing | swap without re-route: 846 / 435 / 45 | 0 / 0 / 0 (`acv_mb_esd5c`) |
| Detailed routing | 0 violations | 0 | 0 |
| Antenna after routing (OpenROAD) | 0 | 0 | **0 nets / 0 pins** |
| Magic DRC | 0 | 0 | **0** |
| Magic vs KLayout stream-out XOR | 0 | 0 | **0** |
| Netgen LVS (LibreLane, standard cells as black boxes) | match | match | **"Circuits match uniquely"** |
| KLayout foundry deck (gf180mcuD variant D: main, antenna, via arrays) | 0 | 0 / 0 / 0 | **0 / 0 / 0** (660 categories; density: the same 6 whole-block findings, no fill in the block) |
| Timing, 9 corners, SPEF (LibreLane, OpenSTA 2.7) | setup ≥ 0, hold ≥ 0 | +0.665 / +0.117 ns | **+0.630 / +0.115 ns** (reg→reg +0.920), 0 violations |
| Timing, 9 corners, independent (OpenSTA 3.1) | every check ≥ 0 | setup +0.687 / hold +0.117 ns; DDR +0.915 / +0.175 ns | **setup +0.652 / hold +0.116 ns; DDR +0.917 / +0.171 ns**; SRAM CEN hold, CDC, receiver-output loads all pass |
| Max slew / max cap flags | unchanged | LibreLane 30 / 0; OpenSTA 3.1 at max_ss: 30 pins (one net, 1.647 ns vs 1.5) | LibreLane 30 / 0; OpenSTA 3.1 at max_ss: 64 pins: the same net (now 1.624 ns) plus one more, `_21999_` (`nand3_2`, 17 loads) at **1.516 ns** (16 ps over, worst corner only; its wiring changed in the re-route, the cell did not) |
| Power weld | every finger | 12 fingers, 90 via stacks | 12 fingers, 90 via stacks, 0 failures |
| Integration checks (receiver, ESD, pins, routes, footprint) | 14 PASS | 14/14 | **14/14 PASS** |
| Gate level G1: Mode B chip test T1–T10 | PASS, ends as RTL | PASS, 7,421,711 ns | **PASS, 7,421,711 ns** |
| Gate level G2: four images over Mode B, 200 Mb/s | 3,136 pixels bit-exact | PASS | **PASS, 3,136/3,136**, 19,048,807 ns |
| Gate level G3: CMOS pad test | PASS, ends as RTL | PASS, 1,664,076 ns | **PASS, 1,664,076 ns** |
| GDS change vs `acv_mb_esd5e` (`scripts/gds_xor.py`) | device layers only inside the changed cells | — | COMP / Poly2 / Contact differ only inside the 497 swapped cells, the diode and its filler; Metal1–Metal5 re-routed (detailed routing re-ran from the unchanged global routes, as in the 2026-12-02 antenna ECO) |

## The organizers' advice of 2026-12-04 (io_secondary_5p0, ppolyf_u, cap_nmos_03v3_b)

Mitch Bailey's note: xschem exports the secondary-ESD resistor as `R1 to_gate ASIG5V VSS ppolyf_u W= L=` while
Magic extracts `X0 to_gate ASIG5V VDD ppolyf_u r_width= r_length=` (different device type and substrate pin), and
similarly for `cap_nmos_03v3_b`. **Already handled for A56:** `macros/a56_sec_esd/spice/a56_sec_esd.spice` writes
the resistor the way Magic extracts it (`XR1 to_gate ASIG5V VDD ppolyf_u r_width=40e-6 r_length=10e-6`, body on
VDD), and the organizers' report shows `A56__a56_sec_esd`: "Netlists match uniquely" (all six). A56 has no
`cap_nmos_03v3_b`.

## Not ours

- **A13** (`adc_top`): MIM capacitor model differs (`cap_mim_2f0_m4m5_noshield` in layout, `cap_mim_2f0fF` in
  source) and `nand2` W/L property errors.
- **A02**: its source is an empty black box, so it is not compared; the chip's top-level pin table mismatches
  involve A02's address pins.

## Files

- `organizer_lvs/`: our runs of their LVS. `repro_old_up_only.*` is the old layout with upstream's cells (their failure,
  reproduced); `esd5c_up_only.*` is run `acv_mb_esd5c`; `esd5ca_{up_only,up_cfg,old_cfg}.*` and `matrix_esd5ca.txt` are
  the layout of record in the three library cases; `lvs_config_upstream_only.json` is the config without our copy.
- `sim/`: the ngspice benches behind the static-current table (`ngspice -b tb_buff_8.spice` inside `apic_headless`).
- `logs/`: gate-level simulation of the layout of record (G1–G3).
- `organizer_rules_check.json`: `verification/2026-12-03/scripts/check_organizer_rules.py` on the new submission files
  (10 PASS, 5 INFO).
- `scripts/`: `update_as_cells.py`, `update_as_gds.py` (library), `eco_update_masters.py`, `eco_antenna_cells.py`,
  `eco_cells_run.sh` (layout), `make_pdk_up.sh`, `run_organizer_lvs.sh`, `organizer_lvs_matrix.sh` (organizers' LVS),
  `pin_access_check.py`, `gds_xor.py`, `cmp_cells.py`, `lvs_summary.py` (analysis).

Replay, inside `apic_headless` from the worktree root (the organizers' scripts fetched to `/tmp/obc/ebc_781de0c`, a
PDK root with upstream's SPICE from `scripts/make_pdk_up.sh /tmp/obc/pdk_up <upstream spice>`):

```
ECO_DIODES=max_length201/A bash verification/2026-12-15/scripts/eco_cells_run.sh acv_mb_esd5ca   # layout, ~1.5 h
bash verification/2026-12-15/scripts/organizer_lvs_matrix.sh esd5ca <worktree>                      # their LVS, ~30 min
bash librelane/lvds/kdrc.sh gds/dla_engine_chip.gds verification/2026-11-30/work/kdrc_esd5ca          # foundry deck
ROOT=<worktree> TAG=acv_mb_esd5ca bash verification/2026-11-30/scripts/sta_modeb_post.sh               # OpenSTA 3.1
ROOT=<worktree> TAG=acv_mb_esd5ca V=verification/2026-12-15 bash verification/2026-11-30/scripts/gls_modeb.sh G1
```

## Next steps (owner)

1. **Publish:** the organizers pull GitHub `main`; this work is on branch `worktree-lvs-as-cell-fix`, a fast-forward of
   `main`. Merge it into `main` and push.
2. **Tell the organizers** (A56 issue), e.g.: "A56 failed integrated LVS in SSCS_2026_09 v8-4 because our layout used
   an outdated snapshot of gf180mcu_as_sc_mcu7t3v3 for buff_8, clkbuff_8 and dlybuff_2 (upstream fixed them on
   2026-06-21 and 2026-07-14). We rebuilt A56 with upstream's cells, same footprint, pins and placement: GDS sha256
   ad394f2e…83db on main. With your extra_be_checks (781de0c) and the upstream library our block gives 'Circuits
   match uniquely' (31,166 devices). Please re-pull A56."
3. **Optional:** re-merge `3V3lib/` into the container's `/foss/pdks` (`3V3lib/gf180mcu_as_sc_mcu7t3v3-main/LOCAL_CHANGES.md`);
   prune run `acv_mb_esd5c` (intermediate, ~1.6 GB; `acv_mb_esd5ca` is the layout of record).

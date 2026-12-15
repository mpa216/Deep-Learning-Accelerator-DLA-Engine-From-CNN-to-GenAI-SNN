# Organizer rules of 2026-12-01, and how A56 meets them

The organizers posted these notes on the chipathon Discord on 2026-12-01. They come on top of the earlier notes in
`layout_info.txt`. The check results below are for the layout of record, run `acv_mb_esd5e`
(`gds/dla_engine_chip.gds`, branch `lvds-mode-b`). They were checked on 2026-12-03.

## The rules, as posted

1. Final configuration forms go out for the 8 Fraunhofer chips. **The type of devices used on a chip cannot be
   changed after that.**
2. If a file is too big for GitHub, compress it with gzip.
3. A design has **one PR_bndry layer, exactly the size of the DEF template**.
4. Layouts must be **hierarchical**. Do not submit flattened designs.
5. The netlists referenced in `lvs_config.json` must **not have duplicate cell definitions**.
6. The top-level block names must **match by case**.
7. `TOP_SOURCE` and `TOP_LAYOUT` in `lvs_config.json` must be **the same** (top layout name = top schematic name).

## Results (expected vs actual)

Checker: `verification/2026-12-03/scripts/check_organizer_rules.py`, run inside `apic_headless`.
Output: `verification/2026-12-03/organizer_rules_check.log` and `.json`.

| Rule | Expected | Actual | Status |
|---|---|---|---|
| 1. Device types | the device set stays as built | 3.3 V MOS everywhere; 6 V diodes only in the organizers' ESD cell; two poly-resistor types (table below) | recorded: check them against the configuration form |
| 2. File size | every file < 100 MB | largest is `gds/dla_engine_chip.gds`, 25.4 MB; nothing needs gzip | PASS |
| 3. PR_bndry | one 0/0 shape in the top cell = template DIEAREA | exactly one box, 0,0 – 1620,1110 µm; template 1620 × 1110 µm; organizers' slot 1620 × 1110 µm | PASS |
| 3. Nothing outside | all shapes inside the die | drawn extent 0.000, 8.760 – 1610.820, 1110.000 µm | PASS |
| 4. Hierarchy | not flattened | one top cell, 742 cells, 250,465 instances (standard cells and macros remain cells) | PASS |
| 5. Duplicate cells | 0 in the files we list | 119 definitions in 5 files, 0 duplicates, no `.include` | PASS (see the standard-cell note below) |
| 6. Names by case | all equal | `TOP_SOURCE`, `TOP_LAYOUT`, GDS top cell, GDS file name, Verilog top: all `dla_engine_chip` | PASS |
| 7. TOP_SOURCE = TOP_LAYOUT | literally the same string | both `"dla_engine_chip"` (was `"$TOP_SOURCE"`; changed 2026-12-03) | PASS |
| earlier note: pins | `info.yaml` pins = top-level labels | 18 `info.yaml` pins = the organizers' 18 user pins; 73/73 template pins labelled, no extra labels | PASS |
| the organizers' own LVS (`run_full_lvs`) | "Circuits match uniquely", no property errors | match uniquely: 31,165 devices and 16,410 nets on both sides, 0 property errors, exit 0; 78 "Duplicate cell" warnings (see the standard-cell note) | PASS, after two fixes to `lvs_config.json` (next section) |

Sub-cells keep their own PR_bndry shapes: 71, inside the SRAM IP and the organizers' ESD cell. They are
hierarchical, and only the top cell's boundary sets the block size.

## The organizers' own LVS on our submission (2026-12-03)

We ran their scripts (`d-m-bailey/extra_be_checks`, branch `wafer.space-run1`, updated 2026-11-30) on our
`lvs_config.json`, using `verification/2026-12-03/scripts/run_organizer_lvs.sh`. The first runs exposed two
problems in our submission files:

| Run | Expected | Actual | Fix |
|---|---|---|---|
| 1 | LVS runs | `klayout` / `magic` not found: a plain `bash` in the container has no tool path | run script re-launches itself in a login shell |
| 2 | extraction completes | Magic exits: "Could not flatten nmos_1p2_01_R270_3v256x8m81 because it contains 1 subcells". Their base `EXTRACT_FLATGLOB` (`*nmos_*_*[A-Z]*`) catches eight SRAM cells (the `R270`/`R90` in their names) but not the transistor cells inside them | `lvs_config.json` `EXTRACT_FLATGLOB`: `*nmos_*_3v256x8m81`, `*pmos_*_3v256x8m81` (SRAM cells only). `scripts/flatglob_check.py`: 190 matched cells, 0 that cannot flatten. The SRAM netlist has no nmos/pmos sub-circuits, so flattening them matches its structure |
| 3 | the receiver matches | `lvds_lane` and `lvds_bias` "do not match": the layout has 72 devices per lane (after netgen merges parallel fingers), the netlist 47. We listed the receiver's frozen reference **without** its dummy devices (46 per lane, 22 in the bias block) | `lvs_config.json` now lists `macros/lvds_rx_x3/spice/lvds_rx_x3_lvs.spice`, an exact copy of `analog/lvds_rx/layout/macro/results/lvds_rx_x3.spice`, the with-dummies schematic the layout matched in T11 / AUDIT_2. Receiver alone vs this file: "Circuits match uniquely"; vs the old file: fails (`organizer_lvs/rx_only_*.out`) |
| 4 | "Circuits match uniquely" | **"Circuits match uniquely"**, 31,165 = 31,165 devices, 16,410 = 16,410 nets, SRAM and ESD cells match, 0 property errors, exit 0 | — |

The evidence is in `verification/2026-12-03/organizer_lvs/`:
- the netgen report and log (gzipped);
- the order in which the files were read;
- the tail of the console output.

Our sign-off LVS in LibreLane does not show these problems, because it treats the macros and standard cells as black
boxes. The organizers' flow compares every transistor.

## Device types in A56 (rule 1)

| Block | Devices (from the LVS netlists) | Marker layers in the GDS |
|---|---|---|
| standard cells (`gf180mcu_as_sc_mcu7t3v3`) | `nfet_03v3`, `pfet_03v3`, `diode_pd2nw_03v3`, `diode_nd2ps_03v3` | LVPWELL, DIODE_MK |
| SRAM (`gf180mcu_ocd_ip_sram__sram256x8m8wm1`) | `nfet_03v3`, `pfet_03v3` | LVPWELL, SramCore |
| LVDS receiver (`lvds_rx_x3`) | `nfet_03v3`, `pfet_03v3`, **`ppolyf_u_1k`** (high-resistance poly), `ppolyf_u`, 3.3 V diodes | SAB, **Resistor (62/0)**, RES_MK, DIODE_MK |
| secondary ESD (`a56_sec_esd`, organizers' cell) | `ppolyf_u`, **`diode_pd2nw_06v0`**, **`diode_nd2ps_06v0`** | **Dualgate (55/0)**, SAB, RES_MK, DIODE_MK |

A56 has no MIM capacitors, BJTs, native or deep-n-well devices, fuses, Schottky or Zener diodes.

If the configuration form lists device types, it must include:
- **3.3 V devices**;
- **6 V devices** (Dualgate; the pad cells use them as well);
- the **high-resistance poly resistor** `ppolyf_u_1k`, which needs the Resistor layer 62/0;
- the **unsalicided poly resistor** `ppolyf_u`.

## The new template (A56.def.tgz of 2026-12-02)

It is unpacked in `A56.def_2026-12-02/`.

- **Block template.** `A56_ACV.def` is **byte-identical** to the first official release of 2026-11-26
  (sha256 `e81cd44d…`): 1620 × 1110 µm, 73 pins. Layout `acv_mb_esd5e` was built on exactly this template.
- **Padring.** Only the padring files changed. The spare pads (N08–N22, S, E) now have their own ground
  `FLOAT_DVSS_1`, which adds one padring pin. Our 18 pads (W12–W22, N01–N07) are wired as before: VDD/DVDD on
  W21, VSS/DVSS on W22.
- **Flow template.** `librelane/lvds/make_template.py` re-derived all 73 pins from the new padring files:
  EXACT MATCH. The regenerated `librelane/A56_ACV_lvds.def` differs from the old one only in two comment lines.
- **Integration checks.** `check_integration.py` against the new template passes 14/14, including the pin and
  footprint checks (`verification/2026-12-03/integration_checks_template_2026-12-02.json`).
- **Why the organizers saw a bigger block.** Their `A56_selected_variants.json` was made from the GDS on GitHub
  `main`. That GDS is the old all-digital layout:
  - PR boundary 0,0 – 1675,1110 µm, 55 µm wider than the slot;
  - 11 CMOS pins, while the `info.yaml` next to it lists 18.

  The new layout fits the slot exactly, so publishing it fixes this. No re-harden is needed.

Removed as stale on 2026-12-03 (still in git history):
- **`A56.def/`:** the September 11-pin frame, 1675 µm wide.
- **`A56.def_2026-11-26/`:** same block DEF as 2026-12-02, older padring.

## Standard-cell netlist: a question for the organizers (rule 5)

> **Answered by their integrated LVS of 2026-12-15** (chip `SSCS_2026_09` v8-4): their PDK carries the current
> upstream library and their run compared our layout against it, so `buff_8`, `clkbuff_8` (upstream hotfix of
> 2026-07-14) and `dlybuff_2` failed. Fixed the other way round: `3V3lib/` now has upstream's version of those cells
> and the layout was re-routed with them (run `acv_mb_esd5ca`). Our copy is identical to upstream for every cell the
> design uses, so the read order below no longer matters (`verification/2026-12-15/README.md`). The question need
> not be sent.

The organizers' LVS (`d-m-bailey/extra_be_checks`, `tech/gf180mcuD/lvs_config.base.json`, branches `main`,
`chipathon2025` and `wafer.space-run1`) works like this:

- Its base config always adds `$PDK_ROOT/$PDK/libs.ref/$STD_CELL_LIBRARY/spice/*.spice`.
- `set_lvs_env.py` reads that entry before ours.
- Repeated paths are dropped only when the strings are equal.

Our `lvs_config.json` also lists our own copy of `gf180mcu_as_sc_mcu7t3v3` (78 cells, `3V3lib/…`). If their PDK
carries that library, netgen reads the 78 cells twice. Their run with that library in the PDK printed exactly 78
"Duplicate cell" warnings and still matched uniquely: the PDK copy is read first, ours second.

- **What netgen does with a duplicate** (`verification/2026-12-03/netgen_dup_test/`, same read sequence as their
  script):
  - It prints `Duplicate cell X` and `Renaming original cell to X[[0]]`, and the copy read last wins.
  - Identical copies: "Circuits match uniquely".
  - Different copies: **"Netlists match uniquely with property errors"**. Their script fails that with exit 6.
- **Why we keep our copy for now.** Upstream `gf180mcu_as_sc_mcu7t3v3` has changed since our snapshot: 109 cells
  against our 78, and **`dlybuff_2`/`dlybuff_4` have one transistor of 0.36 µm instead of 0.375 µm**. Our chip has
  59 `dlybuff_2` cells, and their drawn gates match our copy (`verification/2026-12-03/scripts/gate_widths.py`:
  nfet 0.36 ×3, 0.375, 1.0 ×2; pfet 0.59 ×3, 0.605, 1.38 ×2).
  - **Dropping our copy:** if their PDK carries the newer library, LVS would report property errors.
  - **Keeping it:** it is read last and wins, so LVS matches, at the cost of 78 "Duplicate cell" warnings.

**Question to send:** "Our lvs_config.json lists our snapshot of gf180mcu_as_sc_mcu7t3v3, which matches our
layout. Its dlybuff_2/4 differ from the current upstream library. Does your PDK carry gf180mcu_as_sc_mcu7t3v3, and
which version? Should we keep our copy (78 duplicate-cell warnings, LVS matches) or drop it (no duplicates, but
dlybuff property errors if your version is newer)?"

## Re-running the checks

```
docker exec -w /foss/designs/.claude/worktrees/lvds-main-review apic_headless \
    python3 verification/2026-12-03/scripts/check_organizer_rules.py --json verification/2026-12-03/organizer_rules_check.json
docker exec -w /foss/designs/.claude/worktrees/lvds-main-review apic_headless \
    /foss/tools/openroad-librelane/bin/openroad -no_init -exit -python librelane/lvds/check_integration.py \
    librelane/runs/acv_mb_esd5e/_connected.odb
docker exec apic_headless bash -lc 'bash /foss/designs/.claude/worktrees/lvds-main-review/verification/2026-12-03/netgen_dup_test/run_dup_test.sh'
```

`verification/2026-12-03/scripts/run_organizer_lvs.sh` runs the organizers' own `run_full_lvs` on the submission.
It needs their scripts (branch `wafer.space-run1`) unpacked in `/tmp/obc/extra_be_checks` inside the container, and
takes about 7 minutes:

```
docker exec apic_headless bash /foss/designs/.claude/worktrees/lvds-main-review/verification/2026-12-03/scripts/run_organizer_lvs.sh \
    KA /foss/designs/.claude/worktrees/lvds-main-review/lvs_config.json /foss/pdks
```

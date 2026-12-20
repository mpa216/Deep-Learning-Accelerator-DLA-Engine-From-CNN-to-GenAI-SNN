# 2026-12-19: the organizers' common-IP LVS config and "do not flatten" rule — A56 compliance

## What the organizers said (2026-12-16)

1. **d-m-bailey on the A56 GitHub issue:** "I'm using this `lvs_config.json` file. Common ip needs a common location."
   His file is saved here verbatim as `lvs_config_organizers_2026-12-16.json`.
2. **Mitch Bailey on Discord (12/16, 10:17):** "DO NOT flatten digital layouts. We are integrating multiple projects
   and need to use a common system. All standard cells/ip needs to come from a common area and not individual repos
   or spice files."

(His earlier note of 12/04, on how `io_secondary_5p0`'s resistor and `cap_nmos_03v3_b` are netlisted, was already
handled for A56 on 2026-12-15: `verification/2026-12-15/README.md`.) Screenshots: `Integration/` in the main checkout
(untracked).

## What changes in `lvs_config.json`

The new file is exactly his. Our file on `main` (`250a7f6`) differed in four keys:

| Key | Ours (until 2026-12-19) | Organizers' (now ours) |
|---|---|---|
| `SRAM_MACRO` | — | `gf180mcu_ocd_ip_sram__sram256x8m8wm1` |
| `INCLUDE_CONFIGS` | `lvs_config.base.json` | `lvs_config.sram.json`, then `lvs_config.base.json` |
| `EXTRACT_FLATGLOB` | `*nmos_*_3v256x8m81`, `*pmos_*_3v256x8m81` (our 2026-12-03 fix) | empty: their `lvs_config.sram.json` brings ~50 SRAM patterns (`nmos_*`, `pmos_*`, `din_*`, `mux821_*`, …) that cover ours |
| `LVS_SPICE_FILES` | standard cells from `$UPRJ_ROOT/3V3lib/…`, SRAM from `$UPRJ_ROOT/gf180mcu_ocd_ip_sram__sram256x8m8wm1/…` | `$IP_ROOT/gf180mcu_ocd_ip_sram/cells/$SRAM_MACRO/$SRAM_MACRO.spice`, `$IP_ROOT/$STD_CELL_LIBRARY/pdk/libs.ref/$STD_CELL_LIBRARY/spice/$STD_CELL_LIBRARY.spice`; our two macros unchanged |

`TOP_SOURCE`, `TOP_LAYOUT`, the Verilog netlist, our macros' SPICE and `LAYOUT_FILE` are unchanged.

**The key order matters.** Their `set_lvs_env.py` (extra_be_checks) reads the keys in file order; included configs
are read where `INCLUDE_CONFIGS` stands; scalars are overwritten, lists accumulate; an undefined `$VARIABLE` is fatal
(exit 4). So `SRAM_MACRO` must come before `INCLUDE_CONFIGS` (`lvs_config.sram.json` uses it), and our
`TOP_SOURCE` / `TOP_LAYOUT` / `LAYOUT_FILE` must come after it (`lvs_config.sram.json` sets all three to the SRAM's
own). His file has that order; adding the include to our old file without it would not have worked.
`lvs_config.sram.json` also adds `$PDK_ROOT/$PDK/libs.ref/gf180mcu_fd_ip_sram/spice/gf180mcu_ocd_ip_sram__sram256x8m8wm1.spice`.
That file does not exist (that PDK directory holds only the 5 V `gf180mcu_fd_ip_sram__*` macros). `run_full_lvs`
lists the files with `ls` and has no `set -e`, so this prints one "No such file" line in their log and is skipped.
Expected, harmless.

`$IP_ROOT` is not defined in their scripts: it is the organizers' common area on their integration machine. By its
paths it holds the upstream repositories of the two shared libraries:
`AvalonSemiconductors/gf180mcu_as_sc_mcu7t3v3` and `RTimothyEdwards/gf180mcu_ocd_ip_sram`.

## Checks (expected vs actual)

GDS `gds/dla_engine_chip.gds` (sha256 `ad394f2e…`, run `acv_mb_esd5ca`, unchanged). Upstream heads on 2026-12-19:
standard cells `4f50a39` (2026-12-09), SRAM `d41c744` (2026-10-30), the organizers' scripts `22e8ccf` (2026-12-16).

| Check | Expected | Actual |
|---|---|---|
| R4: layout hierarchical, not flattened | 1 top cell; standard cells and macros placed as cell instances | **PASS**: 1 top cell (`dla_engine_chip`), 250,415 instances of 145 child cells, 742 cells (647 shared IP, 95 own) |
| R10: shared-IP netlists from the common area | every standard-cell and SRAM netlist under `$IP_ROOT`; only our macros and netlist under `$UPRJ_ROOT` | before: **FAIL** (both from our repo); after: **PASS** |
| R10: `lvs_config.json` = the organizers' file | same keys, values and key order | before: **FAIL** (differs in `EXTRACT_FLATGLOB`, `INCLUDE_CONFIGS`, `LVS_SPICE_FILES`, `SRAM_MACRO`); after: **PASS**, identical, same order |
| R2, R3, R5–R9 (rules of 2026-12-01) | unchanged | 10 PASS / 5 INFO before and after; R5 still finds the same 119 definitions in 5 files, 0 duplicates |
| Rule check with `--ip-root` = the real upstream files (not our mirrors) | same result | **12 PASS / 5 INFO** (`logs/organizer_rules_check_upstream_ip_root.log`) |
| Standard-cell SPICE: our mirror vs upstream `4f50a39`, every cell type in `pnl.v` | identical | **57 / 57 identical** (`logs/spice_std_cells_vs_upstream.txt`) |
| Standard-cell GDS inside our chip vs upstream's library GDS, per cell, per layer, plus labels | identical | **55 / 57 identical**. `fill_1` and `fill_2` (no devices) differ only in the VNW/VPW well labels and their marker shapes on 21/10 and 204/10 (label x = 300 nm vs upstream 292 / 287 nm; 1–2 polygons of 0.013–0.018 µm²). No transistor, metal or pin geometry differs. (`logs/gds_std_cells_vs_upstream.txt`) |
| SRAM files: ours vs upstream `cells/gf180mcu_ocd_ip_sram__sram256x8m8wm1/` | identical | **byte-identical**: SPICE, GDS, LEF, CDL, Verilog, Liberty. Upstream's only change to this macro since May is xschem symbols (10-30) |
| SRAM inside our chip GDS vs upstream's GDS | identical | **identical**: every drawn layer XOR-clean, 589 sub-cells each, all labels equal (`logs/gds_sram_vs_upstream.txt`) |
| Our own netlists contain no shared-IP definitions | only our cells | `lvds_rx_x3_lvs.spice`: `lvds_rx_x3`, `lvds_lane`, `lvds_bias`; `a56_sec_esd.spice`: `a56_sec_esd`; `pnl.v`: only `dla_engine_chip`. No library names, no `.include` |
| The organizers' script changes since our last PASS of their LVS (`781de0c` → `22e8ccf`) | nothing that touches A56 | 3 files: dummy-nmos subcircuit renamed `dummy_nmos_3v3` (no such cell in A56); known-abstract filter + `fill_16/32/64`, `ppolyf_s`; base flatglob + `*__chipathon_logo__nfet*`, and the dummy SPICE file name fixed. `lvs_config.sram.json` already existed at `781de0c` |
| **The organizers' LVS (`22e8ccf`) with this config on this GDS** | "Circuits match uniquely", exit 0 | **PASS: "Circuits match uniquely"**: 31,166 = 31,166 devices, 16,410 = 16,410 nets, 0 property errors, 0 unmatched cells, `run_full_lvs` exit 0, 31 min. On 2026-12-15 seven SRAM sub-cells first mismatched and resolved only by flattening; their SRAM flatten list now matches them directly. Run on GitHub `main` `3c88b45` after the owner approved it (auto mode had blocked it before) (`organizer_lvs/dmb_cfg_22e8ccf.*`) |

**Conclusion.** The layout already obeys both rules: it is hierarchical, and every shared cell in it (standard cells,
SRAM) matches the common-area version. The only change needed was `lvs_config.json`. With it, the reference netlists
come from the common area, and they are identical to the ones our 2026-12-15 PASS of their LVS used (31,166 devices
matched, 0 property errors). The one new element is their `lvs_config.sram.json` flatten list replacing our two
patterns. Their own LVS with this config, run on GitHub `main` (`3c88b45`) on 2026-12-19, confirms it: "Circuits
match uniquely", exit 0. The log's two "No such file" lines are expected (`organizer_lvs/dmb_cfg_22e8ccf.txt`). So are
the 4 disconnected top-level pins: `MISO_IN`, `busy_IN`, `done_IN`, `wb_done_IN`, the input terminals of our four
output pads, unused by the core, the same in layout and source.

## Not changed

- `3V3lib/` and `gf180mcu_ocd_ip_sram__sram256x8m8wm1/` stay. Our LibreLane flow reads them (LVS no longer does), and
  they equal upstream for everything A56 uses.
- `macros/lvds_rx_x3/` and `macros/a56_sec_esd/`: our own macros. The organizers' config takes them from our repo.
- GDS, `nl.v`, `pnl.v`, `info.yaml`: untouched.
- `fill_1` / `fill_2` label offsets: cosmetic. Syncing them would need a GDS patch and a new DRC/LVS/XOR pass, for
  no electrical change. Only worth doing if the organizers ask.

## Checker update (`verification/2026-12-03/scripts/check_organizer_rules.py`)

- New **R10** (both rows above).
- `$IP_ROOT` resolves to `--ip-root` or the `IP_ROOT` environment variable. Without either, it maps onto our local
  mirrors (`IP_MIRRORS`: `3V3lib/gf180mcu_as_sc_mcu7t3v3-main/`, and `<macro>/` at the repo root for
  `gf180mcu_ocd_ip_sram/cells/<macro>/`).
- Scalar keys are expanded in file order, as their `set_lvs_env.py` does (`SRAM_MACRO`, `STD_CELL_LIBRARY`, …).
- R2 (GitHub file sizes) counts only files we submit; common-area files are checked by R10.

## Files

- `lvs_config_organizers_2026-12-16.json`: d-m-bailey's file, verbatim (R10's reference).
- `organizer_rules_check_before.json` / `organizer_rules_check.json` with `logs/organizer_rules_check{_before,}.log`:
  the rule check on the old and new `lvs_config.json`.
- `logs/organizer_rules_check_upstream_ip_root.log`: the same, with `$IP_ROOT` = the upstream files.
- `logs/spice_std_cells_vs_upstream.txt`, `logs/gds_std_cells_vs_upstream.txt`, `logs/gds_sram_vs_upstream.txt`,
  `logs/used_cells.txt`: the library comparisons.
- `organizer_lvs/dmb_cfg_22e8ccf.lvs.report.gz` and `.txt`: their LVS with this config (netgen report; spice files
  read in order, result, the expected messages explained).
- `scripts/cmp_spice.py` (host Python), `scripts/compare_cells.py` (KLayout Python),
  `scripts/run_dmb_lvs.sh` (the organizers' LVS with this config, below).

## Replay

```
# host: the three upstream repositories, read as data (scratch dir of your choice, $S)
git clone --depth 1 https://github.com/AvalonSemiconductors/gf180mcu_as_sc_mcu7t3v3 $S/as
git clone --depth 1 https://github.com/RTimothyEdwards/gf180mcu_ocd_ip_sram $S/sram
git clone --depth 1 -b wafer.space-run1 https://github.com/d-m-bailey/extra_be_checks $S/ebc
python3 -I verification/2026-12-19/scripts/cmp_spice.py \
  3V3lib/gf180mcu_as_sc_mcu7t3v3-main/pdk/libs.ref/gf180mcu_as_sc_mcu7t3v3/spice/gf180mcu_as_sc_mcu7t3v3.spice \
  $S/as/pdk/libs.ref/gf180mcu_as_sc_mcu7t3v3/spice/gf180mcu_as_sc_mcu7t3v3.spice verilog/dla_engine_chip.pnl.v
# apic_headless (copy $S/as/.../gds/gf180mcu_as_sc_mcu7t3v3.gds and the SRAM .gds in first):
python3 verification/2026-12-19/scripts/compare_cells.py gds/dla_engine_chip.gds <upstream lib gds> <cell list>
python3 verification/2026-12-03/scripts/check_organizer_rules.py [--ip-root <dir>] [--json OUT]
```

The organizers' LVS. It needs the owner's approval; it runs their downloaded scripts. Staged inside `apic_headless` on
2026-12-19: `/tmp/a56chk/ebc_22e8ccf` (their scripts), `/tmp/a56chk/ip_root/` (the two upstream SPICE files at the
paths his config names), `/tmp/a56chk/uprj/` (`git archive` of `main`'s GDS, `pnl.v`, macro SPICE, plus this
`lvs_config.json`), PDK root `/tmp/obc/pdk_up` (upstream standard-cell SPICE, as on 2026-12-15):

```
docker exec apic_headless bash /tmp/a56chk/run_dmb_lvs.sh      # 31 min on 2026-12-19; work and report in /tmp/a56chk/run/
```

Result on 2026-12-19: PASS (`organizer_lvs/dmb_cfg_22e8ccf.txt`).

## Later the same day: the organizers' Calibre DRC of v8-8

d-m-bailey's Calibre run on `SSCS_2026_09.v8-8.gds` lists 14 `LU.4c_LV` (latch-up, N-well tap distance) markers
for A56. All 14 are inside the common-area OCD SRAM macro, not in A56's own layout, and nothing in A56 needs to
change: `drc_v8-8/README.md`.

**Update 2026-12-20:** the SRAM fix now exists upstream (pull request #6), and A56's GDS and SRAM copy carry it. The
GDS sha256 is now `f2af101d…`: [`../2026-12-20/README.md`](../2026-12-20/README.md).

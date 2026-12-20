# 2026-12-20: the OCD SRAM N-well latch-up fix (upstream PR #6) is in A56's GDS

On 2026-12-19 the organizers' Calibre DRC of chip `SSCS_2026_09` v8-8 gave A56 14 × `LU.4c_LV`. All 14 sit inside the
common SRAM macro `gf180mcu_ocd_ip_sram__sram256x8m8wm1`, in its column predecoder `ypredec1_3v256x8m81`
([`../2026-12-19/drc_v8-8/README.md`](../2026-12-19/drc_v8-8/README.md)). There, the PMOS sit in N-well fingers that a
1.3 µm gap separates from the finger holding the N-tap strip. The fingers join only about 23 µm to the left, so the path
from PMOS to tap through the well is about 25 µm, and the rule allows 15 µm.

The SRAM's author has since confirmed that this is a bug in the IP. Another team fixed it, and the fix is now upstream
pull request [RTimothyEdwards/gf180mcu_ocd_ip_sram#6](https://github.com/RTimothyEdwards/gf180mcu_ocd_ip_sram/pull/6).
This commit puts exactly that fix into A56:

- **`gds/dla_engine_chip.gds`**: `ad394f2e…83db` (26,617,760 B) becomes `f2af101d…30c1` (26,617,888 B). We copied the
  two NWELL (21/0) rectangles that PR #6 adds, byte for byte, into our structure `ypredec1_3v256x8m81`. They are two
  128-byte BOUNDARY records, inserted just before that structure's ENDSTR at byte 1,918,918. Every other byte is
  unchanged. The 8 SRAM instances share that one cell, so all 8 now carry the fix.
- **The SRAM macro files that the flow reads**: `gf180mcu_ocd_ip_sram__sram256x8m8wm1/gf180mcu_ocd_ip_sram__sram256x8m8wm1.gds`
  and `…/magic/ypredec1_3v256x8m81.mag` are now upstream's fixed files. GDS sha256: `2cb69608…` (upstream `d41c744`)
  becomes `76a9cf37…` (git blob `fd035c5d`). The `.mag` gains 2 `rect` lines in `<< nwell >>` (blob `7913080` becomes
  `c51fd2c`). Both are byte-identical to fix commit `d112027` and to PR #6's head `1f9101d`. Without this, a future
  re-harden or re-stream would silently bring the error back.
- **Unchanged**:
  - the SRAM's LEF, SPICE, CDL, Liberty and Verilog;
  - `lvs_config.json`, the netlists and `info.yaml`;
  - `SRAM_MACRO/`, which holds only the 64×8 size, used by older configs and not by the submission.

  We did not take upstream `main`'s newer behavioural model (PR #4, "initialize SRAM contents to x"). It is unrelated
  to the fix.

**No re-harden is needed.** Placement and routing use only the SRAM's LEF (outline, pins, blockages). Timing uses its
Liberty files, and LVS uses its SPICE. The fix changes none of these. The two rectangles lie inside the macro, under
field oxide, with no diffusion under them. The patched file is what the flow's stream-out would produce with the fixed
macro.

## The discussion (public GitHub threads; times UTC)

| When | Where | What |
|---|---|---|
| 12-16 18:26 | [sscs-chipathon-2026#213](https://github.com/sscs-ose/sscs-chipathon-2026/issues/213) (chip 08) | The organizers post the fab's DRC of chip 08 v8-6: team A12 has `LU.4c_LV` |
| 12-17 18:50 | [chipathon-2026-grouper#59](https://github.com/Sheffield-Chip-Design-Team/chipathon-2026-grouper/issues/59) | A12 opens an issue. They use the 1024×8 size of the same SRAM, and the 14 edges sit in its `ypredec1_3v1024x8m81` |
| 12-18 17:53 / 18:11 | #213 | Mitch Bailey first writes that the LU errors are waivable, strikes that out, then: "Changed my mind. Can you fill the gap with nwell?" |
| 12-18 18:07 | #59 | Mitch Bailey: "There's a gap in the nwell between the tap and the pmos is why it's ineffective. You could add nwell - there's nothing there." |
| 12-18 19:48 | #213 | R. Timothy Edwards (SRAM author): no latch-up error on several test chips with the full KLayout deck. Mitch Bailey: "This is from the foundry calibre rule deck." |
| 12-18 20:02 | #59 | R. Timothy Edwards: "The `nwell` is continuous in the original layout and the nwell shape overlaying the whole area got deleted accidentally when porting to the 3.3V version, and this was not noticed because it isn't flagged by klayout. It can be fixed by placing nwell over the area to join the nwell under the transistors to the nwell with the tap." |
| 12-18 21:21 | #59 | Timothy Newman: fixed in a fork ([TimothyJNewman/gf180mcu_ocd_ip_sram](https://github.com/TimothyJNewman/gf180mcu_ocd_ip_sram/tree/fix/nwell-tap-gap-upstream), commit `d112027`), all four SRAM sizes |
| 12-19 03:28 | [sscs-chipathon-2026#214](https://github.com/sscs-ose/sscs-chipathon-2026/issues/214) (chip 09, ours) | The organizers post the Calibre DRC of chip 09 v8-8: A56 has 14 × `LU.4c_LV` |
| 12-19 12:44 | #214 | We report that the 14 edges are inside the common SRAM, and ask whether to waive, fix the IP, or patch on our side |
| 12-19 17:30 | #59 | A12 switches its SRAM submodule to the fixed fork and closes the issue |
| 12-19 21:25 | #214 | Mitch Bailey to A56: "See https://github.com/Sheffield-Chip-Design-Team/chipathon-2026-grouper/issues/59" |
| 12-20 01:22 | [gf180mcu_ocd_ip_sram#6](https://github.com/RTimothyEdwards/gf180mcu_ocd_ip_sram/pull/6) | At the author's request, the fix is opened as an upstream pull request. It is open and not yet merged when this record was written |

The 12-19 record ([`../2026-12-19/drc_v8-8/README.md`](../2026-12-19/drc_v8-8/README.md)) said "patch on our side
only if the organizers ask". They have now asked twice, once in #213 to every team using the SRAM and once in #214 to A56.

## Where the two rectangles are

| Frame | Rectangle 1 (lower gap, 1.385 µm) | Rectangle 2 (upper gap, 1.335 µm) |
|---|---|---|
| `ypredec1_3v256x8m81` (cell) | (20.2, 19.605) – (43.245, 20.99) | (20.2, 22.585) – (43.245, 23.92) |
| SRAM macro (`ypredec1` at (101.825, 17.42), R0, under `control_3v256x8_3v256x8m81`) | (122.025, 37.025) – (145.07, 38.41) | (122.025, 40.005) – (145.07, 41.34) |
| A56 (SRAM at x 189.90 / 546.20 / 902.50 / 1258.80, y 203.49 / 514.78) | x0 = 311.925 / 668.225 / 1024.525 / 1380.825, y0 = 240.515 / 551.805 | the same x, 2.98 µm higher |

On 12-19 we had proposed bridges from x = 121.5. PR #6 starts at 122.025, exactly where the fingers' joint begins.
Both give 0. The record quotes PR #6's rectangles.

## Checks: expected against actual

Four agents ran these checks independently: three verification lanes and one adversarial reviewer. Each check's
scripts and logs are in `lanes/`, and the full list is `lanes/all_checks_expected_vs_actual.txt`. Inputs (sha256):

- upstream SRAM before the fix: `2cb69608…`, after: `76a9cf37…`;
- A56 `main`: `ad394f2e…`, patched: `f2af101d…`.

| # | Check | Expected | Actual | Evidence |
|---|---|---|---|---|
| 1 | Upstream fix, GDS record diff | only `ypredec1_3v256x8m81` differs | +2 NWELL boundaries there; 589 other structures identical; nothing removed | `logs/gds_records_upstream_orig_vs_pr6.txt` |
| 2 | Patched block vs `main`, record diff and bytes | only `ypredec1`, +2 NWELL boundaries | exactly that: 128 B inserted at byte 1,918,918, every other byte identical; the 128 B equal PR #6's own insertion | `logs/gds_records_a56_main_vs_patched.txt`, `lanes/C_block/logs/c0_bytes_main_vs_patched.txt`, `lanes/review/logs/x5_bytes.txt` |
| 3 | Flat XOR, macro before vs after, 17 layers | only 21/0 | only 21/0, +62.568 µm², nothing removed | `lanes/A_macro/logs/a1_xor.txt` |
| 4 | Flat XOR, block `main` vs patched, 28 layers | only 21/0: 16 pieces, 2 in each SRAM | exactly that; equal at dbu level to the 16 PR #6 rectangles minus the well already there (a 5 nm overlap) | `lanes/C_block/logs/c1_xor_analysis.txt` |
| 5 | Cell by cell: the 590 SRAM cells, patched vs upstream fix and `main` vs upstream original | 590/590 identical, both pairs | 590/590 both. Crossed controls show only `ypredec1` (+2 rectangles), and 741 of 742 cells are identical between `main` and patched | `lanes/C_block/logs/c2_*.txt` |
| 6 | Device layers under the new well | none | no COMP, NPLUS, PPLUS, DNWELL, DUALGATE or LVPWELL. The upper gap holds 8 poly gate extensions and 16 poly contacts over field | `lanes/A_macro/logs/a2_under.txt` |
| 7 | Wells merged | none | 95 islands before and after. One island grows 402.209 → 464.777 µm² (+ exactly the added area) and contains exactly one old island | `lanes/A_macro/logs/a3_wells.txt` |
| 8 | Extracted netlist (Magic from GDS, netgen) | unchanged | before vs after: "Circuits match uniquely". Flat netlists byte-identical: 18,305 devices (11,107 nfet + 7,198 pfet), every pfet bulk on VDD. Fixed vs the macro's reference SPICE: 9,412 = 9,412 devices and 3,642 = 3,642 nets, the numbers in upstream's own LVS record | `lanes/A_macro/logs/a4_lvs_summary.txt`, `lanes/A_macro/logs/netgen/` |
| 9 | `LU.4c` emulation (`lucheck2.py`), bare macro | before 14, after 0 | 14 / 0; also 14 / 0 with 0.1 µm steps and a 32-gon | `logs/lu_in_well_macro_orig_vs_pr6.txt`, `lanes/A_macro/logs/lucheck2*` |
| 10 | The same on the whole A56 block, no clipping | `main` 112 (14 in each SRAM), nothing outside the SRAMs; patched 0 | `main` 112, 14 in each of the 8 SRAMs, the same set as the bare macro, 0 in the standard cells, receiver and ESD cells; patched 0 | `lanes/C_block/logs/c4_*` |
| 11 | In-well tap distance after the fix | far below 15 µm | the formerly flagged PMOS: ≤ 4.975 µm (was 24.7 / 19.1 µm), margin ≥ 10 µm. Worst PMOS in the whole macro: 9.778 µm in `din_3v256x8m81`, margin 5.2 µm | `lanes/A_macro/logs/a5_exact_*.txt` |
| 12 | Does Calibre count the horizontal N+ strip as a tap? (The fix works only if it does) | yes | yes. Counting the strip reproduces Calibre's 14 edges: 10 identical, 4 starting 0.12–0.24 µm further west. Ignoring it predicts 22, 8 of which Calibre never reported | `lanes/review/logs/x1_geodesic.txt` |
| 13 | Calibre's growth method bracketed, all N-wells | 0 after the fix under any metric | L1 diamond steps (strictest) / L∞ square steps (Calibre `SIZE` default). Macro: 20 / 14, then 0 / 0 (the L∞ set before the fix is exactly Calibre's 14 edges). Block: 160 / 112, then 0 / 0 | `lanes/review/logs/x10_*.txt` |
| 14 | Open PDK KLayout deck (main, variant D, deep), macro | no new item | 0 items in all 660 categories before and after; N-well polygons 6,589 → 6,591 | `lanes/B_drc/logs/B1_macro_drc.txt` |
| 15 | Negative control: rectangles 0.3 µm short | N-well spacing errors in the gaps | 18 × `NW.2a_LV`, all in the two gaps and nothing else, so the deck does look there | `lanes/B_drc/logs/NC_negative_control.txt` |
| 16 | Open PDK deck, whole block | 0, as signed off | `main` 0 and patched 0 in all 660 categories (17:51 / 16:53); N-well polygons 140,803 → 140,819 (+16 = 8 × 2) | `lanes/B_drc/logs/B2_block_drc.txt` |
| 17 | N-well rules checked by hand (NW.1a/1b, NW.2a/2b, NW.3–6, LPW.12, DV.9, DF.16/17, DF.4c/4d, DF.13/14, NP/PP well-edge bands, grid) | none at risk | none. Both ends flush with existing well; nearest other N-well 2.77 µm (NW.2b: 1.4); PMOS enclosure was 0.43 µm at the gap edges and now only grows | `lanes/B_drc/logs/B3_nwell_rules.txt` |
| 18 | Substrate-side latch-up rules (P-tap to NCOMP, measured outside N-well) | unchanged | 0 of 205,783 raster cells changed. The filled gaps were dead-end pockets with no diffusion, and no COMP moves between rule bands | `lanes/review/logs/x3_psub_and_xor.txt` |
| 19 | Submission invariants | unchanged | top cell, 742 cells, the SRAM one cell placed 8 times (R0, hierarchy kept), PR boundary (0,0;1620,1110), 83 top-cell labels, 250,415 top-cell instances, DBU, library name | `lanes/C_block/logs/c3_invariants.txt` |
| 20 | Organizer rules (`verification/2026-12-03/scripts/check_organizer_rules.py`) | 12 PASS / 5 INFO, as on 12-19 | 12 PASS / 5 INFO | `logs/organizer_rules_check.txt`, `organizer_rules_check.json` |

**Not run here:**
- The organizers' own LVS: it runs their downloaded scripts, so it needs the owner's approval. Checks 7, 8 and 19 show
  the netlist cannot change.
- The organizers' Calibre DRC: only they have the deck. Their re-run is the final word on `LU.4c_LV`; checks 9–13 are
  our emulations of it.
- The antenna and density decks: the fix adds no metal, poly or diffusion.

**Side effects and oddities:**
- The 8 PMOS rows lose their gap-side N-well edge, which sat at the 0.43 µm minimum enclosure. Their well-proximity
  threshold shift moves slightly towards nominal. This restores the continuous well the original design had; LVS and
  Liberty do not model it.
- Two oddities are identical before and after, so the fix did not cause them: Magic warns about duplicate instances in
  5 SRAM cells, and 128 bit-cell NMOS have their bulk on local substrate nodes in a flat Magic extraction. Upstream's
  hierarchical LVS ("extract unique") still matches.

**Open points:**
- PR #6 is not merged yet. If upstream changes the fix before merging it, update both SRAM files and re-run
  `patch_nwell.py`.
- The organizers' LVS reads the SRAM SPICE from their common area (`$IP_ROOT`). The fix leaves that SPICE unchanged,
  so their config needs nothing.
- The chip takes the SRAM *layout* from our GDS (in v8-8 it appears as `A56__gf180mcu_ocd_ip_sram__sram256x8m8wm1`),
  so our GDS must carry the fix.

## Replay

```bash
# upstream SRAM repository, read as data, in a scratch directory $S
git clone --filter=blob:none --no-checkout https://github.com/RTimothyEdwards/gf180mcu_ocd_ip_sram $S/sram
git -C $S/sram fetch origin pull/6/head:pr6
C=cells/gf180mcu_ocd_ip_sram__sram256x8m8wm1
git -C $S/sram show d41c744:$C/gf180mcu_ocd_ip_sram__sram256x8m8wm1.gds > $S/unfixed.gds   # = e3d42c7:gf180mcu_ocd_ip_sram__sram256x8m8wm1/…gds
git -C $S/sram show d112027:$C/gf180mcu_ocd_ip_sram__sram256x8m8wm1.gds > $S/fixed.gds     # = PR #6 head, = this commit's copy
git show e3d42c7:gds/dla_engine_chip.gds > $S/old_block.gds
python3 -I verification/2026-12-20/scripts/patch_nwell.py $S/unfixed.gds $S/fixed.gds $S/old_block.gds $S/new_block.gds
sha256sum $S/new_block.gds gds/dla_engine_chip.gds                                         # both f2af101d…30c1
python3 -I verification/2026-12-20/scripts/gdsrec.py $S/old_block.gds $S/new_block.gds     # only ypredec1: +2 NWELL boundaries
# inside apic_headless (the repo is mounted at /foss/designs):
python3 verification/2026-12-19/drc_v8-8/scripts/lucheck2.py gds/dla_engine_chip.gds dla_engine_chip   # 0 edges (main had 112)
python3 verification/2026-12-03/scripts/check_organizer_rules.py --json /tmp/rules.json   # 12 PASS / 5 INFO
```

The lane scripts in `lanes/*/scripts` ran inside `apic_headless`, with the four input GDS files in `/tmp/a56fix/`. The
paths in them are those scratch paths. Lane B's DRC used KLayout 0.30.8 and PDK `ciel 7b70722e`; the Python
geometry scripts used `klayout.db` 0.30.6.

## Files

- `scripts/patch_nwell.py`: copies, byte for byte, the BOUNDARY elements that the fixed upstream GDS has in
  `ypredec1_3v256x8m81` and the unfixed one lacks, into a target GDS. It refuses to run unless exactly 2 NWELL elements
  are new, the units match and the target lacks them.
- `scripts/gdsrec.py`: a GDSII record reader (no KLayout). It compares two files structure by structure.
- `logs/`: the record diffs, the bare-macro `LU.4c` emulation, the organizer-rule check.
- `lanes/A_macro`: what the fix does inside the macro (checks 3, 6–9, 11).
- `lanes/B_drc`: the open PDK deck (checks 14–17), with the `.lyrdb` reports gzipped under `logs/evidence/`.
- `lanes/C_block`: the patched block against `main` and upstream (checks 2, 4, 5, 10, 19).
- `lanes/review`: the adversarial review (checks 12, 13, 18, plus its own re-runs of 2, 7, 8, 14).
- `lanes/all_checks_expected_vs_actual.txt`: every check of the four agents, expected next to actual.

# Organizers' Calibre DRC of SSCS_2026_09 v8-8 (2026-12-19): A56's 14 `LU.4c_LV` markers

> **Update 2026-12-20.** Option 2 below happened upstream:
> - The SRAM's author confirmed the N-well over the two gaps "got deleted accidentally when porting to the 3.3V
>   version".
> - The organizers asked teams to fill the gaps.
> - The fix is [RTimothyEdwards/gf180mcu_ocd_ip_sram#6](https://github.com/RTimothyEdwards/gf180mcu_ocd_ip_sram/pull/6):
>   two N-well rectangles in `ypredec1_3v256x8m81`, at SRAM coordinates (122.025, 37.025)–(145.07, 38.41) and
>   (122.025, 40.005)–(145.07, 41.34). The rectangles proposed below start at 121.5.
>
> A56's GDS and its SRAM copy now carry that fix; see [`../../2026-12-20/README.md`](../../2026-12-20/README.md).
> The text below is the 12-19 analysis as written. Its "Not done" and "no upstream issue" describe 12-19.

**Source.** d-m-bailey's comment on the A56 issue, 2026-12-19: "Calibre DRC results for
SSCS_2026_09.v8-8.gds. Note that these rules may differ from the fabs rules." His tally:

| Project | Rule | Count |
|---|---|---|
| A13 | `ANT.16_i_ANT.6T` / `IO.1a1_xbutt_xRing` / `IO.1a2` | 1 / 1 / 1 |
| **A56** | **`LU.4c_LV`** | **14** |

The marker file `SSCS_2026_09.v8-8.gf.lyrdb.gz` and the full chip `SSCS_2026_09.v8-8.gds.xz` are
in the owner's untracked `Integration/` folder. They are not committed, because the chip holds
other teams' designs.

**The rule**, from the category text in the lyrdb:

> Max. Nwell tap outside DNWELL space to any point in the boundary of Pcomp inside Nwell = 15 (LV).
> For Nwell to Ncomp space outside DNWELL < 1.0um.

This is a latch-up rule. Each PMOS (P-diffusion in an N-well) sits next to an NMOS (N-diffusion
in the substrate), and together they form a parasitic thyristor. If the well's resistance
between a PMOS and the well's tap is too high, a current spike can turn that thyristor on and
short VDD to ground. Taps (N+ diffusion in the well, tied to VDD) hold the well down, so the
rule caps the distance from any PMOS to a tap at 15 µm.

The open KLayout deck behind our own sign-off (`libs.tech/klayout/tech/drc/rule_decks`) has
no `LU.*` rules. Our DRC therefore could not have flagged this; its 0 result stands for the
rules it does check.

## Conclusion

**Nothing in A56's own layout needs to change.**

- **Where:** all 14 markers are inside the common-area SRAM macro
  `gf180mcu_ocd_ip_sram__sram256x8m8wm1`, the one the 2026-12-16 rule requires from `$IP_ROOT`.
  They sit in its column predecoder, cells `ypredec1` / `ypredec1_xa`.
- **All 8 instances:** the violation is part of the SRAM cell itself. It reproduces on the
  bare upstream GDS, `RTimothyEdwards/gf180mcu_ocd_ip_sram` @ `d41c744`. So all 8 of A56's
  SRAM instances (A×4, B×4) carry it. Calibre listed it once, on B-buffer column 0.
- **Fix:** it belongs in the IP. Two N-well rectangles across the 1.3 µm gaps clear it
  (tested: 0 violations).
- **Upstream:** no issue reports it yet. On 2026-12-19 the repository had 2 issues and 3 pull
  requests, none about latch-up.

![LU.4c spot inside the SRAM](lu4c_sram.png)

## Why it fails although a tap is 2.3 µm away

The column predecoder draws three separate N-well **fingers** that point east from a common
N-well block:

- the **middle** finger holds an N+ tap strip (x 122–145, y 38.9–39.5 in SRAM coordinates);
- the **upper** and **lower** fingers hold PMOS rows;
- the fingers are 1.34 µm and 1.38 µm apart, and the gaps have no N-well;
- they join only at their west end, x ≈ 122.

Calibre measures the tap distance **inside the N-well** (its usual `SIZE … INSIDE OF NWELL`
growth). From the tap strip, the path goes west to x ≈ 122, then east along the PMOS finger.
For the far PMOS corner (144.64, 44.46) that path is 1.86 + 22.83 ≈ **24.7 µm**, against the
15 µm limit. In a straight line the tap is only 2.3 µm away, so a straight-line check passes.
The markers begin where the in-well path passes 15 µm, at x ≈ 134.9–135.2.

## Checks (expected vs actual)

Each row lists the script that ran it and its log in `logs/`.

1. **Where the markers are.** `locate.py` → `locate_markers.txt`.
   - Expected (if A56's own layout were at fault): on our standard cells, LVDS receiver or ESD
     cells.
   - Actual: all 14 inside SRAM `u_dla.u_b_buffer.GEN_SRAM.GEN_B_COLS[0].u_sram.u_sram`
     (origin (189.90, 514.78), N), at block-local x 324.75–334.54, y 548.74–559.24.
   - In SRAM coordinates that is x 134.85–144.64, y 33.955–44.46, under
     `control_3v256x8 → ypredec1 → ypredec1_xa`.
   - A56 sits in the chip at (350, 1460), mirrored in y (`m0`).
2. **Same SRAM layout everywhere.** `probe.py` → `probe_*.txt`.
   - Expected: identical well, tap and P-diffusion shapes at the spot in the upstream SRAM,
     the chip's `A56__` copy and main's GDS.
   - Actual: the three logs are byte-identical.
3. **Anything from outside the SRAM near the spot.** `window.py` → `window_non_sram_shapes.txt`.
   - Expected (for a cause inside the macro): no well, diffusion or implant shapes from our
     top level or the organizers' fill.
   - Actual: none. The only other shapes are our Metal4/Metal5 routing (13) and the
     organizers' Metal1/Metal5 fill (13).
4. **Straight-line tap distance, bare upstream SRAM.** `lucheck.py` →
   `lu_straight_line_upstream_sram.txt`.
   - Expected (if Calibre measured straight lines): 14.
   - Actual: **0**. The tap strip is 2.29–2.33 µm from the flagged PMOS.
5. **In-well tap distance, bare upstream SRAM.** `lucheck2.py` → `lu_in_well_upstream_sram.txt`
   and `compare_markers.py` → `compare_calibre_vs_in_well_check.txt`.
   - Expected: Calibre's 14 edges.
   - Actual: **14 edges, on the same four P-diffusions.** 10 are identical; the other 4 start
     0.12–0.28 µm further west, because our 16-sided growth is slightly stricter.
   - No other location in the macro is flagged.
6. **Fix test**, two N-well bridges (`--bridge`). `lucheck2.py` →
   `lu_in_well_upstream_sram_with_bridges.txt`.
   - Expected: 0.
   - Actual: **0**.
7. **Can a bridge be drawn legally.** `strip.py` → `nwell_gap_contents.txt`.
   - Expected: no diffusion or implant in the gaps.
   - Actual: the lower gap has no well, diffusion, implant, poly or contact shapes. The upper
     gap has only PMOS gate poly (40) and poly contacts (16) over field, which may sit on
     N-well.
8. **Upstream reports** (GitHub issues and pull requests).
   - Expected: unknown.
   - Actual: none. Issues #3 and #5 and pull requests #1, #2 and #4 are about LEF, antenna or
     simulation.

## Options (the organizers' call: this is their common IP)

1. **Waive.** d-m-bailey notes that this deck may differ from the fab's rules.
2. **Fix the common IP.** Draw N-well over the two gaps, at SRAM coordinates
   (121.5, 37.03)–(145.07, 38.41) and (121.5, 40.005)–(145.07, 41.34), in the column predecoder
   of `gf180mcu_ocd_ip_sram__sram256x8m8wm1`. This fixes every project that uses the macro.
3. **An A56-side overlay, only if the organizers ask for it.** Put the same two rectangles over
   each of the 8 SRAM instances in A56's top cell (16 rectangles; block coordinates = SRAM
   coordinates + the instance origin from `librelane/config_acv_lvds.yaml`).
   - The SRAM cell itself stays untouched.
   - But the merged layout would no longer match the common IP, and A56 would need DRC and
     LVS re-runs.
   - **Not done.**

## Chip-level facts seen in v8-8

- `SSCS_2026_09` is 2935 × 2935 µm. Its child `SSCS_2026_09_lvs` holds the four project blocks:
  - A02 at (350, 1475);
  - A10 at (2585, 1475), `m90`;
  - A13 at (2585, 1460), `r180`;
  - A56 at (350, 1460), `m0`.
- The organizers add the dummy fill themselves, in chip-level cells `COMP_FILL`, `POLY2_FILL`
  and `METAL1_FILL` … `METAL5_FILL`.
- Our cells are renamed with an `A56__` prefix. The SRAM is kept as a hierarchical cell
  (`A56__gf180mcu_ocd_ip_sram__sram256x8m8wm1`) and is not flattened.

## Replay

Run inside `apic_headless` with KLayout 0.30.6. Copy the chip GDS, the lyrdb and the upstream
SRAM GDS into the container first. The upstream SRAM GDS is
`gf180mcu_ocd_ip_sram__sram256x8m8wm1/gf180mcu_ocd_ip_sram__sram256x8m8wm1.gds` in this repo,
byte-identical to upstream `d41c744`.

```bash
xz -dc Integration/SSCS_2026_09.v8-8.gds.xz > v8-8.gds
zcat  Integration/SSCS_2026_09.v8-8.gf.lyrdb.gz > v8-8.lyrdb
S=gf180mcu_ocd_ip_sram__sram256x8m8wm1
python3 scripts/locate.py   v8-8.gds v8-8.lyrdb                 # markers -> A56 / SRAM coordinates
python3 scripts/probe.py    $S.gds $S 139.7 39.2 7              # wells, taps, PMOS at the spot
python3 scripts/lucheck.py  $S.gds $S                           # straight-line distance: 0
python3 scripts/lucheck2.py $S.gds $S                           # in-well distance: 14
python3 scripts/lucheck2.py $S.gds $S --bridge 121.5,37.03,145.07,38.41 --bridge 121.5,40.005,145.07,41.34   # 0
python3 -I scripts/compare_markers.py v8-8.lyrdb logs/lu_in_well_upstream_sram.txt
python3 scripts/figure.py   $S.gds v8-8.lyrdb lu4c_sram.png
```

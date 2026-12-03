# 2026-12-04: A56 inside the organizers' chip SSCS_2026_09, version 8

The owner downloaded the chip-level layout `SSCS_2026_09.v8.gds.xz` (from the layout folder linked in
sscs-chipathon-2026 issue #214) into the main checkout. The GDS header shows it was created on 2026-12-02 05:21,
before GitHub `main` became the LVDS chip (2026-12-03, `07a648e`). The file itself is not committed (100 MB
unpacked); the checks run on a copy unpacked in the container (`/tmp/obc/sscs09/`).

Scripts (inside `apic_headless`):
- `scripts/check_chip_gds.py <chip.gds>`: the full check; output in `SSCS_2026_09_v8_check.txt`.
- `scripts/chip_blocks.py <chip.gds>`: lists the blocks and how their cells are named.

| Check | Expected | Actual (v8) |
|---|---|---|
| Chip | — | top `SSCS_2026_09`, 2935 × 2935 µm; design in `SSCS_2026_09_lvs` |
| Blocks | — | A02 top-left, A10 top-right, A13 `adc_top` bottom-right (x 1980–2585), **A56 bottom-left**, mirrored top-to-bottom at (350, 1460) |
| A56 is our current layout | receiver + 6 ESD cells, outline 1620 × 1110 | **no**. Outline 1620 × 1110 and our 73 template pins, but **no receiver or ESD macros**, and Metal4/Metal5 out to x = 1645.54 |
| A56 overlaps a neighbour | no | **overlaps A13 by 15.54 µm** (x 1980–1995.54), which is why the organizers asked for "the smaller size" |
| Our current outline in that slot | clear | x 350–1970: **10 µm clear of A13**, 15 µm from A02 / A10 |
| Cell names | no clash with other teams | the organizers rename every cell: our top `A56_dla_engine_chip`, sub-cells `A56__<name>` (also A02, A10, A13) |
| Metal fill | who adds it? | **the organizers**: chip-level `METAL1..5_FILL`, `COMP_FILL`, `POLY2_FILL` cells |
| Same-named cells, ours vs v8 | identical for the current layout | 45 differ. The standard cells differ only in label layers (21/10, 34/10, 204/10: we write pin labels with a box, v8's copy has text only); the rest is the old layout |
| Layers we use that the chip lacks | none | **62/0 Resistor (high-resistance poly)**: the receiver's `ppolyf_u_1k` resistors need it, and no block in v8 has it |

**Action.** Ask the organizers in issue #214 to confirm that SSCS_2026_09's configuration includes the
high-resistance poly resistor (`ppolyf_u_1k`, layer 62/0). Device types are frozen once the configuration forms
go out, and v8 had no such layer.

The other chip-level layers in v8 are all present without A56: Dualgate, MIM (CAP_MK / FuseTop), MOS caps,
SAB / RES_MK, diodes, ESD, SRAM.

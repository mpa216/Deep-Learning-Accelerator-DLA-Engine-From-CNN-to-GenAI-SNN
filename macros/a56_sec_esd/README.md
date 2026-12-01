# a56_sec_esd: secondary ESD cell for the LVDS inputs

The chip has one of these cells on each of its six LVDS pads.

## What it does

An ESD zap (electrostatic discharge, a static spark from a hand or a tool) on a pad can put thousands of volts on
the chip for a few nanoseconds. The pad cell's own large diodes (the *primary* ESD) take most of that current.
This cell is the *secondary* stage. It sits between the pad and the receiver's delicate input transistors:

| Part | Role |
|---|---|
| a 90 Ω poly resistor in series | limits how much of the spark's current can reach the receiver |
| four 10 × 10 µm diodes from the receiver side to VDD | clamp the receiver input when it is pushed above the supply |
| four 10 × 10 µm diodes from VSS to the receiver side | clamp the receiver input when it is pushed below ground |

In normal operation the resistor and diodes barely matter. They add 0.59 pF to each input, which delays the
receiver by about 80 ps at 200 Mb/s, against a 5 ns bit time.

## Where it comes from

The layout is the organizers' cell `io_secondary_5p0`, from the sscs-chipathon-2026 repository at
`resources/Analog/secondary_ESD_m2.gds` (Apache-2.0). That file is vendored unchanged in `src/`, with SHA-256
`2a84dd2e…7ca9`, together with the organizers' schematic and symbol.

`make_a56_sec_esd.py` builds the macro from it. The organizers' shapes are not edited. The script only:

1. **Renames cells.** Every cell gets the prefix `a56_`, so the merged chip GDS cannot clash with another team's
   copy, or edit, of the same cell names.
2. **Mirrors the cell about the x axis.** `ASIG5V` (pad side) faces up towards its pad and `to_gate` (receiver
   side) faces down towards the receiver.
3. **Adds margins and an origin.** It adds 5 µm side margins and a place-and-route boundary (layer 0/0), with the
   origin at the lower-left corner.
4. **Adds power bars.** It adds two full-width Metal3 bars (VSS lower, VDD higher), joined by Via2 arrays to the
   cell's own Metal2 supply strips. The chip's vertical Metal4 power stripes, every 75 µm, cross both bars and drop
   vias onto them.
5. **Writes 1 nm database units.** The organizers' file uses 5 nm units, and Magic's stream-out rejects mixed
   units.

## Pins

All pins are in macro coordinates; the macro is 89.495 × 75.65 µm.

| Pin | Layer | Rectangle (µm) | Connects to |
|---|---|---|---|
| ASIG5V | Metal2 | 21.835, 70.40 – 66.155, 75.65 (top edge) | the LVDS pad, a straight drop from the template pin |
| to_gate | Metal2 | 27.635, 0.5 – 56.235, 6.25 (the drawn stub reaches the bottom edge) | the receiver RX pin directly below |
| VDD | Metal3 | 0.5, 36 – 88.995, 41 | DVDD, through the PDN |
| VSS | Metal3 | 0.5, 8 – 88.995, 13 | DVSS, through the PDN |

**Why the `to_gate` pin starts 0.5 µm up.** The cell abuts the receiver, so a pin reaching the very edge touches
the receiver's RX pin. OpenDB's `isConnectedByAbutment()` compares the two pins' rectangles without regard to layer
(Metal2 here, Metal3 there). It then reports the net as already connected, and global routing skips it. That left all
six connections unrouted in run `acv_mb_esd4`. With the pin lifted, the router joins each one with a 1.1–1.4 µm Metal3
hop and one Via2.

**In the chip** (`librelane/config_acv_lvds.yaml`, run `acv_mb_esd5e`):

- **Position.** There are six instances `u_esd_{sclk,mosi,csn}_{p,n}`, at x = 123.505 + 100·k and y = 994.35.
- **Alignment.** Each `ASIG5V` bar spans exactly its pad pin's x range (pads N02–N07). Each `to_gate` stub covers
  the RX pin of the receiver, which abuts the row from below.
- **Power.** The VDD and VSS bars reach DVDD and DVSS through 4–8 PDN vias each (`check_integration.py`,
  checks `esd_*`).

## Views

| View | Path |
|---|---|
| layout | `gds/a56_sec_esd.gds` |
| abstract | `lef/a56_sec_esd.lef` (pins + obstructions on Metal1-3) |
| timing | `lib/*.lib` (blackbox: pin capacitance, no timing arcs) |
| netlist for LVS | `spice/a56_sec_esd.spice` (as drawn: the resistor is 40 × 10 µm) |
| Verilog | `verilog/a56_sec_esd.v` = `rtl/a56_sec_esd.v` (blackbox for synthesis; a wire in simulation) |
| coordinates | `geometry.json` (every coordinate the LEF uses) |

## Checks

Run `bash macros/a56_sec_esd/check/check_a56_sec_esd.sh` inside apic_headless. Results are in `check/check.log`.

| Check | Expected | Actual |
|---|---|---|
| KLayout gf180mcuD foundry deck (main, deep) | 0 | 0 |
| Magic DRC | 0 | 0 |
| LVS: extracted layout vs `spice/a56_sec_esd.spice` | match, no property errors | match, no property errors |
| LVS: extracted layout vs the organizers' schematic | match; resistor size differs | match; drawn 40 × 10 µm vs schematic 16 × 4 µm (same ratio, same ≈90 Ω) |
| Pin capacitance at the 1.2 V LVDS common mode | — | 0.590 pF on each pin |
| LEF vs GDS (size, pins, labels, obstructions) | consistent | PASS |
| Receiver delay with this cell in front, 200 Mb/s (`check/rx_impact_asdrawn.log`) | ≤ 0.1 ns added | +79 ps rising, +80 ps falling; duty cycle unchanged |

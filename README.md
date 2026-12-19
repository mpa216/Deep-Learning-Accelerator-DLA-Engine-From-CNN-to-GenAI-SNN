# An Open-Source Deep Learning Accelerator for GANs on GF180MCU

**APIC_A** — a tapeout-oriented Deep Learning Accelerator (DLA) that runs a quantized
MNIST GAN generator on a structural INT8 matrix engine, backed by physical GlobalFoundries
180nm (GF180MCU) SRAM macros. The submission is the **bridge-wrapped chip `dla_engine_chip`**,
hardened into the Chipathon 2026 **A56 / ACV project block** (1620 × 1110 µm in the organizers' 18-pin
template; the earlier all-digital chip, kept at commit `9be761d`, was built for the 1675 × 1110 µm block): the eight-macro DLA
core (A×4 + B×4 SRAM, with the 24-bit result buffer moved out of SRAM into flip-flops) plus a 4-wire
serial host bridge.

> **This is the LVDS version, the submission on `main`** (merged from `lvds-integration`). It adds an
> **optional LVDS host link**: a three-lane LVDS receiver hard macro (`lvds_rx_x3`, designed in this
> repo under `analog/lvds_rx/`) on six analog pads, selected by a new `LINK_SEL` strap, for **18 pad
> terminals** (the 11 below + 7). With `LINK_SEL` low or unconnected (pad pull-down) the chip is
> exactly the all-digital chip, so the LVDS link is an extra, never a dependency. Layout (run
> `acv_lvds7b`, on the organizers' official 18-pin template, 1620 × 1110 µm): Magic DRC 0, KLayout
> foundry deck 0, **antenna 0**, Netgen LVS "Circuits match uniquely", XOR 0, 9-corner timing
> +14.43 / +0.114 ns at 40 ns, gate-level simulation bit-exact over both links. Reports in
> [`signoff/A56_lvds_phase3/`](signoff/A56_lvds_phase3/), record in
> [`analog/lvds_rx/LVDS_INTEGRATION.md`](analog/lvds_rx/LVDS_INTEGRATION.md), details in section VIII.

> **Revision 2026-12-15: standard-cell fix after the organizers' integrated LVS.** The organizers' LVS of the
> chip `SSCS_2026_09` (layout v8-4) failed on A56 because three cells of our 2026-06-12 snapshot of
> `gf180mcu_as_sc_mcu7t3v3` differ from the current upstream library their PDK carries: `buff_8` and `clkbuff_8`
> (upstream's 2026-07-14 hotfix: one output finger was a diode-connected pair, ~0.3–0.4 mA static per cell, ≈ 0.5 W
> over the 438 instances) and `dlybuff_2` (two transistors resized). `3V3lib/` now has upstream's version of the
> three cells, and the layout was re-routed from the same placement with them (run **`acv_mb_esd5ca`**; one more
> antenna ECO diode). The organizers' own LVS now gives "Circuits match uniquely" in every case
> (31,166 devices). `gds/` and `verilog/` on this branch are this layout. Record: [`verification/2026-12-15/`](verification/2026-12-15/README.md);
> reports: [`signoff/A56_modeb_esd_cellfix/`](signoff/A56_modeb_esd_cellfix/). Everything below about
> `acv_mb_esd5e` (floorplan, Mode B, ESD) still holds, except that its GDS is superseded.

> **Revision 2026-11-30 / 12-02 (branch `lvds-mode-b`): Mode B, batch 4, CEN fix, secondary ESD. Layout
> rebuilt and signed off** (run `acv_mb_esd5e`; reports in [`signoff/A56_modeb_esd/`](signoff/A56_modeb_esd/)).
> Until 2026-12-15 `gds/` and `verilog/` on this branch were this layout:
> - **Layout checks:** Magic DRC 0, KLayout foundry deck 0, antenna 0 (both checkers), LVS "Circuits match uniquely",
>   XOR 0, IR drop ≤ 0.9 %, 39 mW.
> - **Timing, 9 corners:** setup +0.665 ns and hold +0.117 ns; the 200 Mb/s DDR capture has ≥ +0.915 / +0.175 ns.
> - **Gate-level simulation:** four images over Mode B, 3,136/3,136 pixels bit-exact.
> - **Secondary ESD:** six cells, `macros/a56_sec_esd/`, the organizers' `io_secondary_5p0`, one between each LVDS
>   pad and the receiver. In the floorplan, the receiver moved down under them and the SRAM grid moved down.
> - **Mode B LVDS link** replaces Mode A on the same seven pins: lane 0 carries the host's forwarded
>   clock (50–100 MHz), lane 1 DDR data (100–200 Mb/s), lane 2 a frame marker; burst writes, START and
>   burst C reads (on MISO at the LCLK rate) through two dual-clock FIFOs (`rtl/hs_*.v`). Record:
>   [`analog/lvds_rx/MODE_B_LINK.md`](analog/lvds_rx/MODE_B_LINK.md).
> - **Batch 4**: B's four columns now hold four images, so each weight tile serves four images
>   (`tb/dla_engine_chip_gan_b4_tb.sv`, goldens `scripts/gen_g300_batch4_assets.py`). The chip always had
>   the four columns; until now every host program used column 0 only. (The four-image batching in
>   `Papers/APIC_Paper_GAN` belongs to the separate 13-macro chip on `experimental/gan-full-flow`,
>   which does not fit the ACV block.)
> - **Time per image** (simulated, 25 MHz core): 1.733 s today → 0.445 s (batch 4, CMOS link) →
>   18.4 ms (Mode B 200 Mb/s, batch 1) → **4.76 ms (Mode B 200 Mb/s, batch 4), 364× faster**.
> - **SRAM CEN fix** (review DIG-3): CEN was tied low; the vendor model then reports "memory is not
>   operational" and computes wrong results, which the old wiring reproduces. CEN now goes low only on
>   cycles that read or write; it passes on the vendor model and on a stricter project model, and
>   removes the always-on SRAM power (135 of 146 mW).
> - Pad options: `CS_N` pull-up, `rst_n` pull-down, Schmitt SCLK/MOSI/CS_N, slow slew on the status pins.
> - Evidence: [`verification/2026-11-30/`](verification/2026-11-30/) (logs, data, scripts) and
>   [`signoff/A56_modeb_esd/`](signoff/A56_modeb_esd/) (layout).
> - The Mode A layout of record (`acv_lvds7b`, described just above) stays on branch `main-lvds`.

The **all-digital version** (11 pad terminals; commit `9be761d`, the submission on `main` until the LVDS merge) is **signed off** — Magic DRC = 0,
the PDK's KLayout foundry deck = 0 (598 rules, plus antenna), Netgen LVS "Circuits match uniquely",
XOR = 0, **antenna = 0**, and 9-corner timing closure at 25 MHz on a single 3.3 V supply (setup
+14.98 ns / hold +0.117 ns @ 40 ns, SPEF), ≈ 125 mW. The padframe's Metal2 DVDD/DVSS power pins are
welded to the block's PDN core ring by an in-flow connector (`librelane/connect_power.py`, which works
on any pad edge/slot). Predecessor lineages — the nine-macro *tiny* chip (C folded into a
single 64×8 macro) and the eleven-macro chip with its full Stage-2 padring (`chip_top`, chip-level
LVS 0 over 71,668 devices) — are preserved for reference.

---

## Abstract

This project presents the hardware–software co-design of a Deep Learning Accelerator (DLA)
for Generative Adversarial Networks (GANs), targeting the GF180MCU process node. A
software-defined 3-layer multi-layer perceptron (MLP) GAN generator (`64 → 256 → 256 → 784`,
ReLU/ReLU/Tanh) is mapped onto a structural, synthesizable `N×N` Processing-Element (PE)
array. The flow covers **8-bit (INT8) model quantization**, Verilog memory generation,
**physical SRAM-macro integration** (`gf180mcu_ocd_ip_sram`, 256×8 and 64×8 1RW macros),
bit-true RTL verification against Python golden references, **post-layout gate-level
simulation**, and a complete **RTL→GDS physical flow (LibreLane)**. The result buffer moved
**out of SRAM into flip-flops** — eight SRAM macros (A×4 + B×4), the operand-bandwidth floor — and
the accelerator, wrapped behind a 4-wire serial host bridge, is hardened and signed off as the
Chipathon A56 / ACV project block `dla_engine_chip`. The original scalar, simulation-only MLP
(`g300_pipeline_top`) was re-architected so its dense layers execute as **INT8 matrix-vector
tiles on the DLA**, demonstrating an end-to-end "checkpoint → quantized weights → accelerator
→ generated image" pipeline all the way to a signed-off GDS.

**Keywords:** Deep Learning Accelerator, GF180, SRAM Macro, INT8 Quantization, GAN, ASIC, LibreLane.

---

## I. Introduction

GANs require specialized hardware to reach high throughput and energy efficiency. Behavioral
simulation and FPGAs allow rapid prototyping of matrix-vector math, but moving to an ASIC
exposes real physical-design constraints.

The network was first modeled as a **scalar behavioral processor** (`g300_pipeline_top`) that
computed the 3-layer MLP with sequential `for` loops over flip-flop arrays loaded by
simulation-only `$readmemh`. That model is functionally correct but **unsynthesizable** —
the flip-flop count and routing congestion are impractical.

To reach tapeout on GF180MCU, the compute was moved into a structural accelerator
(`dla_engine_top.v`). The behavioral pipeline now serves as a **verification orchestrator**:
it streams INT8 weight/activation tiles into the DLA's public read/write ports and applies
bias, requantization, and activations around it — proving the accelerator reproduces the GAN
output bit-for-bit.

---

## II. Hardware Architecture

The synthesizable core is `dla_engine_top`, a GEMM engine computing
`C[N×N] = A[N×K] × B[K×N]` (hardened at `N=4, K=256`), with INT8 operands and a 24-bit
accumulator.

**A. PE Array (`dla_pe_array.v`, `dla_pe.v`)**
An `N×N` grid of Processing Elements in an **output-stationary broadcast** organization:
every PE in row *i* receives the same `A` byte and every PE in column *j* the same `B` byte
each cycle, and each PE MACs into its private 24-bit accumulator (sign-extended from the
16-bit product) over `K` cycles. There are no PE-to-PE connections — the grid shares the
systolic array's topology and output-stationary schedule, but uses row/column broadcast
rather than wave pipelining, the right trade-off at `N=4`. `K` is a *temporal* accumulation
depth: the same 16 PEs sweep 256 MAC terms, matching the GAN's 256-wide layers.

**B. Controller FSM (`dla_controller.v`)**
A 4-state machine sequencing one matrix-multiply transaction:

```
IDLE ──(start)──► CLEAR ──► COMPUTE ──(K cycles)──► DONE ──(start=0)──► IDLE
                  clear_pe   en_pe, k_idx++          done
```

- **IDLE** — wait for `start`.
- **CLEAR** — one cycle, zero the PE accumulators.
- **COMPUTE** — assert `en_pe`, sweep `k_idx = 0…K-1` (one MAC term per cycle).
- **DONE** — assert `done`; on `start=0`, re-arm. `busy` is high during CLEAR/COMPUTE.

**C. SRAM-Backed Buffers (`dla_{a,b,c}_buffer_bank.v`)**
To avoid unsynthesizable standard-cell `reg` memories, the A/B/C buffers instantiate physical
1RW foundry SRAM macros via thin wrappers (`gf180_sram_1rw_256x8.v`, `gf180_sram_1rw_64x8.v`)
that abstract the active-low macro signals (`CEN`, `GWEN`, `WEN`) into a simple active-high
synchronous port. **8 macros total**: A uses one 256×8 macro per row (4) and B one per column (4).
The C result buffer holds only `N×N = 16` accumulators of 24 bits (48 bytes) — too little to justify
a macro — so it lives in **flip-flops** (`dla_c_buffer_bank` with `USE_SRAM(0)`), which also keeps
writeback at 16 cycles and the C read latency at 1. (Two predecessors sized C differently: the
eleven-macro chip spent three 256×8 macros as **byte planes** of the 24-bit word, and the nine-macro
*tiny* chip folded those planes onto one 64×8 macro.) A/B stay SRAM because they each need four
parallel 8-bit lanes. SRAM reads are registered (1-cycle latency), so the top level uses
`SRAM_LATENCY=1` to align PE enable/status.

The wrapper switches model by `` `ifdef SYNTHESIS ``: a behavioral model for simulation, and a
`(* blackbox *)` stub for synthesis (real `.lef`/`.gds`/`.lib` linked at place-and-route).

**D. Serial Host Bridge (`dla_serial_bridge.v`, `dla_engine_chip.sv`)**
The DLA's parallel interface is 53 signal bits, but the A56 / ACV project block exposes only nine
digital pad terminals. A 4-wire synchronous serial link (`SCLK`/`MOSI`/`MISO`/`CS_N`,
double-flop synchronized — SCLK is edge-detected data, not a clock domain) carries framed
commands: `WRITE_A`/`WRITE_B` (2-bit cmd + 10-bit addr + 8-bit data), `START`, and `READ_C`
(24-bit result shifted out on MISO). `busy`/`done`/`wb_done` are additionally wired straight
to pads for scope-visible bring-up.

**E. Optional LVDS Host Link (`lvds_rx_x3`, `dla_link_sel.v`)**
The three host→chip wires (`SCLK`, `MOSI`, `CS_N`) can also arrive as LVDS pairs (pads N02–N07),
each through one lane of the `lvds_rx_x3` receiver macro (650 × 194 µm, Metal1–Metal3 only;
100–450 mV differential at a common mode of 0.05–2.35 V, ≤ 5 ns delay). A strap pin, `LINK_SEL`
(N01, pad pull-down on), picks the link: low or unconnected = the original CMOS pins and the
receiver switched off; high = the receiver switched on (through a 2-flop synchroniser), and 64
clocks later, once it has woken up, the bridge reads the LVDS lanes through a 3-input mux; back to
low = the CMOS pins again on the next clock. The bridge and the core are unchanged, and `MISO` and
the status outputs stay on their CMOS pads in both modes. It runs at the CMOS link's speed (a
de-risking step); a faster burst link can reuse the same pads and macro later.

---

## III. Software-to-Hardware Co-Design

**A. INT8 Quantization (`scripts/ckpt_to_vh.py`)**
PyTorch FP32 checkpoints (`weights/mnist_gan_mlp/{G,D}--300.ckpt`) are quantized to signed
8-bit, with per-tensor scale factors recorded in `weights_vh/mnist_gan_mlp/weights_manifest.json`.

**B. Memory Headers**
Quantized tensors are exported as `.memh` (hex) and `.vh` (Verilog header) so exact bit-level
parameters load into RTL testbenches and, ultimately, the physical SRAMs.

**C. Verification Vectors**
`gen_d3004_vectors.py`, `gen_d3004n4_vectors.py`, and `gen_g3005_vectors.py` produce INT8
inputs and compute the expected 24-bit accumulators in Python — the "golden" answers the RTL
testbenches check against.

---

## IV. The GAN Pipeline on the DLA

`g300_pipeline_top.v` orchestrates the full generator by tiling each dense layer onto the
native **4×4** DLA (`N=4, K=256`):

- **Tiling** — each `start` computes 4 output neurons (their weight rows in the A buffer, the
  shared input vector in B column 0, results read from `C[i][0]`). Tiles per layer: 64 / 64 / 196.
- **Requantization** — the DLA returns an INT8 dot product; the orchestrator rescales it
  (per-layer constants in `rtl/g300_quant_params.vh`), adds bias, and applies ReLU (L0/L2) or a
  Q20 fixed-point **tanh LUT** + pixel mapping (L4).
- **Assets** — `scripts/gen_g300_int8_assets.py` calibrates the requant constants and emits a
  bit-exact golden image, so the RTL output matches the Python reference exactly (784/784 pixels).

Because the GAN is **unconditional** (64-D noise input, no class label), the generated digit is
chosen by selecting a latent vector (`--seed N`), not by requesting a class.

The on-chip SRAM holds one tile at a time (A 1 KiB + B 1 KiB = 2 KiB; C lives in flip-flops); the
GAN's ~280 KB of INT8 weights stream through these tiles from the host.

---

## V. Repository Structure

```
APIC_A/
├── rtl/                            # Synthesizable DLA + sim-only orchestrator
│   ├── dla_engine_top.v            #   GEMM engine core (N=4, K=256) — wrapped by dla_engine_chip
│   ├── dla_controller.v            #   4-state controller FSM
│   ├── dla_pe.v / dla_pe_array.v   #   PE and N×N grid
│   ├── dla_{a,b,c}_buffer_bank.v   #   A/B SRAM-backed (8 macros: A4/B4); C in flip-flops
│   ├── gf180_sram_1rw_{256,64}x8.v #   SRAM macro wrappers (behavioral/blackbox)
│   ├── dla_serial_bridge.v         #   4-wire serial host link
│   ├── dla_link_sel.v, lvds_rx_x3.v#   LVDS link select + the receiver macro's Verilog view
│   ├── dla_engine_chip.sv          #   ◄── ACV SUBMISSION TOP: serial bridge + DLA core (+ LVDS link)
│   ├── g300_pipeline_top.v         #   GAN orchestrator (sim-only verification harness)
│   └── g300_quant_params.vh        #   GENERATED requant constants
├── librelane/                      # Physical flow: config_acv.yaml → run acv_ring6 (all-digital);
│                                   #   config_acv_lvds.yaml + lvds/ → run acv_lvds7b (LVDS version);
│                                   #   connect_power.py (power-pin connector) · A56_ACV{,_lvds}.def templates
├── macros/lvds_rx_x3/              # LVDS receiver hard macro (GDS/LEF/LIB/SPICE/Verilog)
├── analog/lvds_rx/                 # Its design: gm/ID sizing, simulations, layout, records
├── 3V3lib/                         # Third-party 3.3 V std-cell lib (AS 7t3v3) + fixes
├── gf180mcu_ocd_ip_sram__sram256x8m8wm1/   # Hardened 256×8 SRAM IP (GDS/LEF/LIB/SPICE)
├── SRAM_MACRO/                     # OCD SRAM IP family (incl. the folded-C 64×8 macro)
├── gds/ , verilog/                 # dla_engine_chip GDS + netlist (ACV submission; LVDS version here)
├── signoff/                        # Curated reports: A56 (all-digital), A56_lvds_phase2 (LVDS)
├── info.yaml , lvs_config.json     # Chipathon submission (LVS targets dla_engine_chip)
├── Papers/                         # APSIPA 2026 papers (tiny / longtin / GAN variants)
├── weights/mnist_gan_mlp/          # Original PyTorch checkpoints
├── weights_vh/mnist_gan_mlp/       # INT8 .memh/.vh + weights_manifest.json
├── scripts/                        # Quantization, vector gen, image render, LEF patch
│   ├── ckpt_to_vh.py               #   FP32 ckpt → INT8 memh/vh
│   ├── gen_g300_int8_assets.py     #   GAN requant constants + golden image
│   ├── gen_{d3004,d3004n4,g3005}_vectors.py  # DLA unit-test vectors
│   ├── fix_stage2_macro_lef.py     #   Stage-2 macro LEF PIN→OBS patch
│   └── memh_to_jpeg.ps1            #   Render a .memh as a JPEG
├── tb/                             # Testbenches + golden data
│   ├── dla_engine_top_d3004_tb.sv  #   DLA matrix-multiply test (N=1/K=256 sub-config)
│   ├── dla_engine_top_d3004n4_tb.sv#   Same at N=4/K=256 — the real hardened config
│   ├── dla_engine_top_g3005_tb.sv  #   DLA single GAN-layer-row test
│   ├── g300_pipeline_tb.sv         #   Full GAN-on-DLA image test
│   ├── chip_core_dla_tb.sv         #   Serial bridge → DLA, driven pad-level
│   ├── dla_engine_chip_tb.sv       #   ACV chip at the pad terminals (directed, bit-exact)
│   ├── dla_engine_chip_lvds_tb.sv  #   CMOS → LVDS → CMOS on one chip (RTL + gate level)
│   ├── uvm/dla_uvm.py              #   pyuvm/cocotb UVM env for the DLA core
│   └── dla_engine_top_gls_tb.sv    #   Post-layout gate-level sim of the routed netlist
└── sim/run_iverilog.ps1            # Compile + run all testbenches (Icarus Verilog)
```

---

## VI. Getting Started

**Prerequisites:** Icarus Verilog (`iverilog`/`vvp`) and Python 3. Optional: `gtkwave` (waveforms),
PyTorch (only for re-running `ckpt_to_vh.py`). The physical flow additionally uses the
chipathon Docker image (`hpretl/iic-osic-tools:chipathon26`) for LibreLane.

### Run all testbenches
```powershell
powershell -ExecutionPolicy Bypass -File .\sim\run_iverilog.ps1
```
Or compile any single testbench directly (Linux/macOS/Windows alike):
```bash
iverilog -g2012 -I rtl -s <tb_top> -o sim/results/<tb>.vvp rtl/*.v tb/<tb>.sv
vvp sim/results/<tb>.vvp    # run from the repo root ($readmemh paths are relative)
```

### Generate a specific digit through the DLA
The GAN is unconditional — pick a seed whose saved latent yields the digit you want:

| Digit | 0 | 1 | 2 | 3 | 6 | 7 | 9 |
|-------|---|---|---|---|---|---|---|
| Seed  | 4 | 5 | 8 | 6 | 7 | 0 | 1 |

```powershell
python scripts/gen_g300_int8_assets.py --seed 8        # e.g. digit "2"
iverilog -g2012 -I rtl -s g300_pipeline_tb -o sim/results/g300_pipeline_tb.vvp rtl/*.v tb/g300_pipeline_tb.sv
vvp sim/results/g300_pipeline_tb.vvp
powershell -ExecutionPolicy Bypass -File scripts/memh_to_jpeg.ps1 `
  -InputPath "tb/data/g300_int8/g300_int8_rtl.memh" `
  -OutputPath "tb/data/g300_int8/digit.jpg" -Width 28 -Height 28 -Scale 10
```

### Use a custom latent
Create a text file of **64 numbers** (≈ normal(0,1), one per line) and pass it:
```powershell
python -c "import random; open('my_latent.txt','w').write('\n'.join(f'{random.gauss(0,1):.6f}' for _ in range(64)))"
python scripts/gen_g300_int8_assets.py --latent-txt my_latent.txt
```
Then recompile and run as above. **The output is deterministic** — the same latent always
produces the same image; only changing the latent changes the digit.

> **Note:** `vvp` must be run from the repo root (the `$readmemh` paths are relative), and
> recompile after each latent change (the requant constants in `g300_quant_params.vh` are
> calibrated per latent and baked in at compile time).

---

## VII. Verification

All simulations are **test-vector** sims: a Python script computes a golden result, the
testbench drives the DUT with the saved input and asserts equality. Verification spans three
levels — RTL, pad-level (through the serial bridge), and post-layout gate-level.

| Testbench | Level | Checks |
|-----------|-------|--------|
| `dla_engine_top_d3004_tb` | RTL | One DLA matrix-multiply vs golden (N=1/K=256 sub-config) |
| `dla_engine_top_d3004n4_tb` | RTL | Same at N=4/K=256 — all 4 SRAM lanes in parallel, the hardened config |
| `dla_engine_top_g3005_tb` | RTL | One INT8 GAN layer-row vs golden |
| `g300_pipeline_tb` | RTL | Full 784-pixel GAN image vs golden, bit-exact |
| `chip_core_dla_tb` | Pad-level | Serial bridge → DLA, driven exactly like an external host |
| `dla_engine_top_gls_tb` | **Gate-level** | The routed Stage-1 netlist (`.nl.v`) vs the d3004n4 goldens |
| `dla_engine_chip_gan_tb` | Pad-level + **Gate-level** | **Full 784-px GAN image driven through the serial bridge** — bit-exact at RTL *and* on the hardened netlist |
| `dla_engine_chip_lvds_tb` | Pad-level + **Gate-level** | **Mode A** (superseded 2026-11-30; runs on the Mode A RTL and the committed Mode A netlist only): d3004n4 over CMOS, then LVDS, then CMOS on one chip — 12/12 bit-exact at RTL and on the routed netlist |
| `dla_engine_chip_modeb_tb` | Pad-level (RTL) | **Mode B**: CMOS fallback, ID/training word, all 16 C words at 200 and 100 Mb/s with jitter, STRIDE4, bad CRC, write while busy, gated LCLK, FIFO overflow detector, switch back — 29/29 checks |
| `dla_engine_chip_gan_b4_tb` | Pad-level (RTL) | **Four GAN images per batch** over Mode B (200 / 100 Mb/s) or the CMOS bridge, 3,136/3,136 pixels bit-exact; `+define+BATCH1` for one image; prints the time per image |
| `hs_async_fifo_tb` + `formal/hs_*.sby` | RTL + formal | Mode B FIFO against a scoreboard (5 clock pairs); FIFO safety proven for every clock interleaving (PDR); controller interlocks and "START only after a good CRC" proven (k-induction) |

The full-GAN pipeline test also runs at gate level (`-DGLS`), rendering the complete MNIST
digit through the routed netlist bit-exactly (~11 min) — closing the gap between "RTL matches
golden" and "what was taped out matches golden". (Timing signoff is 9-corner STA; the GLS is
functional/zero-delay, as the cell models carry no `specify` blocks.)

On the LVDS version the full-GAN test also runs over the LVDS link (`+define+LVDS_LINK`, 784/784 at
RTL, with garbage on the CMOS serial pins), `formal/dla_link_sel.sby` proves the link select
(k-induction, non-vacuous), and the receiver itself is verified over 45 corners and Monte Carlo,
before and after layout (`analog/lvds_rx/LVDS_RX_DESIGN_RECORD.md`).

Beyond these directed vectors, the DLA core is exercised by a **pyuvm / cocotb UVM** environment
(`tb/uvm/`) — constrained-random matmul transactions checked by a golden scoreboard — and the ACV
submission chip is driven at its pad terminals by `tb/dla_engine_chip_tb.sv`, both bit-exact against
the same goldens. (The UVM env verifies the core `dla_engine_top`, which sits unchanged inside
`dla_engine_chip`; the bridge-wrapped chip itself is covered by the directed pad-level test.)

**Chip-level GLS** — run the directed pad-level test against the *hardened* ACV netlist (the actual
taped-out `dla_engine_chip`, not the RTL), driven through the serial bridge:

```bash
AS=3V3lib/gf180mcu_as_sc_mcu7t3v3-main/pdk/libs.ref/gf180mcu_as_sc_mcu7t3v3/verilog/gf180mcu_as_sc_mcu7t3v3.v
iverilog -g2012 -s dla_engine_chip_tb -o sim/results/dla_engine_chip_gls.vvp \
  verilog/dla_engine_chip.nl.v rtl/gf180_sram_1rw_256x8.v "$AS" tb/dla_engine_chip_tb.sv
vvp sim/results/dla_engine_chip_gls.vvp   # -> PASS: all 4 rows match expected via dla_engine_chip (SRAM+Core+Bridge)
```

Rules (same as the Stage-1 GLS): **no `-DSYNTHESIS`** — the netlist's SRAM instances must resolve to
the *behavioral* branch of `gf180_sram_1rw_256x8.v`; and **do not add `rtl/*.v`** — `dla_engine_chip`
must come from the hardened `.nl.v`, not the RTL (same-name collision otherwise). This proves the
whole taped-out chain — pads → serial bridge → 8 SRAM macros + PE array + flip-flop C — reproduces
the `d3004n4` goldens bit-exactly on the post-P&R netlist (functional/zero-delay; timing is the STA).

**Full GAN image through the serial bridge, gate level** — the combined end-to-end demo:
`tb/dla_engine_chip_gan_tb.sv` drives the *entire* 64→256→256→784 generator over the 4-wire link
(WRITE_B/WRITE_A/START/READ_C frames + host-side bias/requant/ReLU/Q20-tanh), with the accelerator
reachable only through the pads. It passes bit-exact at RTL and on the hardened netlist:

```bash
AS=3V3lib/gf180mcu_as_sc_mcu7t3v3-main/pdk/libs.ref/gf180mcu_as_sc_mcu7t3v3/verilog/gf180mcu_as_sc_mcu7t3v3.v
iverilog -g2012 -I rtl -s dla_engine_chip_gan_tb -o sim/results/gan_serial_gls.vvp \
  verilog/dla_engine_chip.nl.v rtl/gf180_sram_1rw_256x8.v "$AS" tb/dla_engine_chip_gan_tb.sv
vvp sim/results/gan_serial_gls.vvp ACTUAL_MEMH=tb/data/g300_int8/g300_int8_serial_gls.memh
# -> PASS: all 784 pixels match expected -- full GAN image generated through the serial bridge
```

Render the digit with `python scripts/render_serial_digit.py`; a gate-level waveform of one tile
(START → busy → wb_done → READ_C ×4, the 24-bit accumulators shifting out on MISO) is captured by
`tb/dla_engine_chip_wave_tb.sv` and drawn by `scripts/render_waveform.py`. The gate-level full run is
~6 h wall (the serial framing evaluates the ~90k-gate netlist across ~43M mostly-idle shift clocks);
RTL is ~13 min. Figures in `learning_notes.md` §12.4.

---

## VIII. Physical Implementation

Single-supply **3.3 V** **LibreLane** flow on GF180MCU (`gf180mcuD`): logic in the third-party
`gf180mcu_as_sc_mcu7t3v3` standard cells, SRAM already a 3.3 V IP, and the foundry I/O pads at their
3.3 V-characterized corner.

Chipathon 2026 moved to **per-project blocks**: the auditor generates the padframe and hands back a
DEF template (`librelane/A56_ACV.def`), and the participant hardens their design *into* that block.
The all-digital chip (the submission on `main` until the LVDS merge; commit `9be761d`) is the bridge-wrapped **`dla_engine_chip`** (serial bridge + eight-macro DLA core),
hardened against the A56 / ACV template (1675 × 1110 µm) via `librelane/config_acv.yaml`, run
**`acv_ring6`** — **signed off** (curated reports in [`signoff/A56/`](signoff/A56/)):

| Metric | Value |
|---|---|
| Magic DRC | 0 |
| KLayout foundry deck (gf180mcuD variant D, run on the submitted GDS) | 0 — 598 rules incl. connectivity & off-grid; antenna 0; via-array Vn.2b 0 ([report](signoff/A56/klayout_drc/)) |
| KLayout density (whole-die) | metal coverage 14.5–28 % < 30 % — no dummy fill in the block (see open questions) |
| Netgen LVS / GDS XOR | 0 / 0 — "Circuits match uniquely" (25,342 devices) |
| Antenna | 0 nets / 0 pins |
| Setup / hold ws (worst of 9 corners, 40 ns, SPEF) | +14.98 ns / +0.117 ns |
| Power (tt, SPEF) | ≈ 125 mW |
| Block IR-drop (PSM, connected design) | DVDD 54.8 mV / DVSS 70.6 mV (≤3.8% of 3.3 V) |
| SRAM macros · die | 8 · 1675 × 1110 µm (1.859 mm²) |

**The LVDS version (the submission on `main`).** `dla_engine_chip` with the `lvds_rx_x3` receiver, hardened via
`librelane/config_acv_lvds.yaml` (= `config_acv.yaml` + the LVDS deltas) on
`librelane/A56_ACV_lvds.def`, the organizers' **official 18-pin template** (1620 × 1110 µm, 55 µm
narrower than the 11-pin block, so the SRAM grid sits 55 µm further west), written by
`librelane/lvds/make_template.py` (which first re-derives all 73 official pins exactly), run
**`acv_lvds7b`** (reports in [`signoff/A56_lvds_phase3/`](signoff/A56_lvds_phase3/); the phase-2 layout,
on a provisional template, is in [`signoff/A56_lvds_phase2/`](signoff/A56_lvds_phase2/)).
The receiver sits in a strip of the core that held only standard cells (8.0 % of the core), each input
directly under its pad, so each pad-to-receiver wire is a straight ~40 µm drop:

| Metric | Value |
|---|---|
| Magic DRC | 0 |
| KLayout foundry deck (variant D) | 0 (660 categories); via-array Vn.2b 0; density: the same whole-die findings as the all-digital chip (no fill) |
| Netgen LVS / GDS XOR | 0 / 0 — "Circuits match uniquely" (26,757 devices; the receiver is a black box like the SRAMs, its own transistor-level LVS matched standalone) |
| Antenna | 0 nets / 0 pins (OpenROAD; KLayout antenna deck 0) |
| Setup / hold ws (worst of 9 corners, 40 ns, SPEF) | +14.43 ns / +0.114 ns |
| Power (tt, SPEF) | ≈ 125 mW, + ≈ 8 mW while the LVDS receiver is on |
| Gate-level simulation (routed netlist) | bit-exact over CMOS, LVDS and CMOS again; the original pad test passes at the same instant as at RTL |
| Footprint | inside the official 1620 × 1110 µm block (GDS top cell 1620.000 × 1110.000 µm) |

**The Mode B + secondary-ESD version (branch `lvds-mode-b`, 2026-12-02).** This version contains:

- the same chip with the Mode B link (`rtl/hs_*.v`) and the SRAM CEN fix;
- six secondary-ESD cells (`macros/a56_sec_esd/`, the organizers' `io_secondary_5p0`) at the top of the core,
  each directly under its pad;
- the receiver, moved down 75.65 µm to abut those cells;
- one output buffer under each receiver output;
- the SRAM rows, moved down (the A row by 94.08 µm and the B row by 62.72 µm, so the channel between them widened
  from 55 to 86.4 µm).

Run `acv_mb_esd5e` is `config_acv_lvds.yaml` plus two antenna ECO diodes
(`verification/2026-11-30/scripts/eco_antenna_esd5.sh`). Reports are in
[`signoff/A56_modeb_esd/`](signoff/A56_modeb_esd/).

| Metric | Value |
|---|---|
| Magic DRC | 0 |
| KLayout foundry deck (variant D) | 0 (660 categories); antenna 0; via-array Vn.2b 0; density: the same whole-die findings (no fill) |
| Netgen LVS / GDS XOR | 0 / 0 — "Circuits match uniquely" (31,163 devices) |
| Antenna (OpenROAD) | 0 nets |
| Setup / hold ws (worst of 9 corners, SPEF) | +0.665 ns / +0.117 ns; the core clock alone has many ns of setup slack, the worst paths are the 100 MHz LVDS clock's |
| DDR capture at 200 Mb/s (OpenSTA 3.1, 9 corners) | setup ≥ +0.915 ns, hold ≥ +0.175 ns |
| Power (tt) · IR drop | 39.2 mW · DVDD 25.4 mV / DVSS 29.8 mV (≤ 0.9 %) |
| Gate-level simulation (routed netlist) | Mode B chip test, CMOS pad test, and four GAN images over Mode B at 200 Mb/s: all bit-exact, same end times as RTL |
| Footprint | inside the official 1620 × 1110 µm block |

Five things the LVDS version needed (details in `analog/lvds_rx/LVDS_INTEGRATION.md`): each analog
pin is **one rectangle** spanning its pad's eight ASIG5V fingers — LibreLane turns every template
rectangle into its own pin, and the detailed router rejects a signal pin made of several (`DRT-0302`);
the official template gives the eight fingers and the flow merges them; a routing obstruction keeps the
new N01 pin's wire out of the power-weld zone; routing obstructions on Metal1–3 over the receiver's top
margin keep digital wires away from its inputs; the power-pin connector creates its own via masters
when the PDN generated none (the narrower floorplan's PDN did not); and **antenna repair margin 82** —
every routing change re-rolls antenna (on the final route 75 and 80 each left two nets, 85 crashed the
global router, 82 closes all; never 100: it switches the repair off).

**Power-pin connector — the fix that closed sign-off.** The gf180 I/O cells deliver a block's power
as **Metal2 pins in the die margin** (the ACV template puts DVDD and DVSS on the west edge), but
LibreLane's PDN delivers it on a **Metal4/Metal5 core ring ~33 µm inland** — so a straight harden
leaves the power pins electrically islanded (chip LVS fails). The connector welds each template pin
to its own-net ring with a short in-margin Metal2 reach + a via column, landing in the clean gaps
between the existing PDN vias — symmetric across both nets, so it is also current-robust. It runs
between detailed-route and streamout (`librelane/build_acv_connected.sh`). The signed-off GDS was
welded by `connect_power_v4.py` (west edge only, coordinates hard-coded); it is superseded by the
general **`librelane/connect_power.py`**, which reads the pin edge and ring from the database (any
edge, any slot), bridges pad fingers that overhang the ring end, refuses to draw within 0.3 µm of
foreign metal, and verifies every via lands on the ring before writing. On this layout it reproduces
v4 exactly minus one redundant via stack whose top pad overhung the ring (see `learning_notes.md`
Part 17).

**Antenna — a config knob, not a re-roll.** The new pin template re-rolled routing to 5 antenna nets;
raising `GRT_ANTENNA_REPAIR_MARGIN` **25 → 50 → 75** (more aggressive pre-route diode insertion) drove
them **5 → 3 → 0**, clearing even the one structurally-long buffer→output net a density sweep could
not. Because the pin positions are auditor-fixed, the diode-margin knob was more targeted than moving
cells.

**Metal2 corner keep-out (2026-09-01 padframe revision).** The auditor re-issued the template with a
Metal2 keep-out in the NE die corner (1610–1675 µm × 1108–1110 µm) to remove an integration shorting
risk. The block already clears it — Metal2 tops out at **y = 1078.6 µm**, 29.4 µm below — and the
re-harden (`acv_ring6`) also enforces it during routing via
`ROUTING_OBSTRUCTIONS: [["Metal2", 1610, 1108, 1675, 1110]]` (added before routing, stripped before
streamout so it is never painted as metal). Note: the template's blockage is delivered with a
non-standard `+ RECT` spelling that OpenROAD's DEF reader rejects, so the keep-out is enforced as a
routing obstruction rather than via the template blockage. The official 18-pin template (the LVDS
version) has no keep-out: its block ends at 1620 µm, before pad N17.

**Open questions for the organizers (raised on the A56 GitHub issue; nothing flagged by the audit).**
The submission uses the auditor's DEF exactly as issued (2026-08-31) — pin order `clk, rst_n, SCLK,
MOSI, CS_N, MISO, busy, done, wb_done, DVDD, DVSS` on slots W12…W22 — and we are not changing it
unilaterally. Two items were noted here as concerns; the first is now answered:

1. **First pin / "ground first".** Pin 1 lands on **W12**, the first pad of the NW quadrant — and in
   our layout that is **`clk`**. The history:
   - *2026-08-20/21* — the padframe generator made the first pin of each quadrant a fixed, down-bonded
     ground ("Each quadrant has one down bonded ground — the first pin"); our first DEF had an
     organizer-owned `dvss` on W12 and `clk` on W13. The same day the `info.yaml` template gained
     *"the first pin must be a ground connection"*.
   - *2026-08-23* — "Remove fixed down bonded vss connections": W12 became an ordinary project slot,
     and because slots are filled in `info.yaml` order our `clk` moved onto W12 (the re-harden that
     became `acv_ring4`/`acv_ring6`).
   - *2026-09-11 (Week-37 slides)* — "The first pad should be a ground pad" is **struck through**;
     the slide now says user grounds are shorted through the pad ring and substrate and each extra
     power/ground pin breaks the pad-ring VDD rails.
   - *2026-09-21 (latest `info.yaml` template)* — still says *"the first pin must be a ground
     connection"*.

   The generator does not enforce ground-first for ACV and the audit (names/counts) passes. The
   only risk was packaging: if W12 were still down-bonded to the package ground, `clk` would be tied
   to ground.

   **Answered (2026-11-30, organizer reply on the A56 thread):** *"I don't think Chipathon 2025 had
   ACV blocks, or from any of the bonding diagrams I saw, any down-bonded pins (I may be wrong,
   though). As for the 2026 chips, there is no down-bonding planned."* So W12 is an ordinary signal
   pad on this shuttle and `clk` stays on W12; no pin-order change and no re-harden for this item.
   (Had the answer been the other way, the fix would have been the order `[DVSS, clk, …, wb_done,
   DVDD]` and one re-harden.)
2. **Dummy fill / density.** The block carries no dummy metal, so whole-die metal-coverage rules
   (M1.4–M5.4, MT.3: > 30 %) read 14.5–28 % on the block alone. We assume fill is inserted at chip
   integration; to be confirmed.

**Post-layout timing** is signed off by **SPEF-backed 9-corner STA**, not SDF simulation: the 3.3 V AS
cell library carries no `specify` timing blocks, so SDF-annotated dynamic gate-level sim is not
possible in this open toolset — a library, not a toolset, limitation. Functional equivalence of the
routed netlist is covered by zero-delay GLS instead.

The **submission** files (`info.yaml`, `lvs_config.json`, `gds/dla_engine_chip.gds`,
`verilog/dla_engine_chip.nl.v`, `verilog/dla_engine_chip.pnl.v`) are the LVDS version: 18 pins in
`info.yaml`; `lvs_config.json` names the **powered** netlist `dla_engine_chip.pnl.v` — the one Netgen
LVS matched, with every cell and both macros wired to DVDD/DVSS (until 2026-11-30 it named the
unpowered `nl.v`, which suits simulation only) — and lists our two macros' SPICE
(`macros/lvds_rx_x3/spice/lvds_rx_x3_lvs.spice`, the receiver netlist with its layout's dummy devices, and
`macros/a56_sec_esd/spice/a56_sec_esd.spice`). Since 2026-12-19 `lvs_config.json` is the file the organizers run
(posted by d-m-bailey on the A56 issue, 2026-12-16): the standard-cell and SRAM netlists come from their common
IP area (`$IP_ROOT`), not from our repo (`verification/2026-12-19/README.md`).
`EXPORT=1 bash lvds/build_acv_lvds_connected.sh <tag>` copies the GDS, `nl.v` and `pnl.v` of one run together. The signed-off all-digital chip's files are at commit `9be761d`. Predecessors are
preserved for reference: the nine-macro *tiny* chip (`config_tiny1.yaml` → `c9_tiny1`) and the
eleven-macro chip with its full Stage-2 padring (`chip_top`, chip-level LVS 0 over 71,668 devices, on
the `main-eleven-macro` branch).

Key flow techniques (documented in-repo): `-DSYNTHESIS` SRAM blackboxing with PDN-only power hookup,
explicit `MACROS` placement, Metal3 PDN macro connects, pre-route heuristic diode insertion for
antenna repair, `FP_DEF_TEMPLATE` floorplan matching against the auditor's padframe, and the
in-margin ODB power-pin connector (`connect_power.py`).

**Post-silicon bring-up** targets a 3.3 V MCU (ESP32 / Pi Pico) bit-banging the 4-wire serial
protocol: power-on current check → status pins after reset → zero-fill + null START → replay
the d3004n4 golden vectors → stream the full GAN schedule and render a digit. The optional LVDS
link is tested only after that, with an LVDS driver and 100 Ω terminations on the board
(`TEST_PLAN.md`, T14–T18); `LINK_SEL` left unconnected keeps the all-digital chip.

---

## IX. References
- Pretrained checkpoints: https://github.com/csinva/gan-vae-pretrained-pytorch
- GF180 SRAM macros: https://github.com/RTimothyEdwards/gf180mcu_ocd_ip_sram
- GF180MCU PDK / LibreLane: open-source GlobalFoundries MPW shuttle programs.

## Acknowledgment
The authors acknowledge the open-source EDA community and the GlobalFoundries open MPW/shuttle
programs for the PDKs that make this work possible.

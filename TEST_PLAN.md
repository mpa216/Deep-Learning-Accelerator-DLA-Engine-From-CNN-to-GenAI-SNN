# Test Plan — A56 / ACV `dla_engine_chip`

Chipathon 2026 · team FindingSRAM · GF180MCU · single-supply 3.3 V

This is the plan for testing the manufactured `dla_engine_chip` (the eight-SRAM INT8 accelerator
behind a 4-wire serial bridge, in the ACV block: 11 pads, plus 7 for the optional LVDS host link of
the LVDS version, §1 and T14–T18). It covers the equipment, the
step-by-step bring-up, pass/fail criteria, and how the results are recorded. The same frame
sequences have already been checked pre-silicon on the taped-out gate-level netlist (§7), so
every silicon result has a known bit-exact expected value.

---

## 1. Device under test

| Pad (slot) | Signal | Direction | Pad cell | Notes |
|---|---|---|---|---|
| W12 | `clk` | in | `in_s` (Schmitt) | System clock, DC to 25 MHz (STA closed at 40 ns, 9 corners) |
| W13 | `rst_n` | in | `in_c` | Active-low asynchronous reset |
| W14 | `SCLK` | in | `bi_24t`, IE=1 / OE=0 | Serial clock, **sampled as data** by `clk` |
| W15 | `MOSI` | in | `bi_24t`, IE=1 / OE=0 | Command / address / data, MSB first |
| W16 | `CS_N` | in | `bi_24t`, IE=1 / OE=0 | Frame select, active low |
| W17 | `MISO` | out | `bi_24t`, OE=1 | READ_C result, MSB first |
| W18 | `busy` | out | `bi_24t`, OE=1 | High while computing or writing back |
| W19 | `done` | out | `bi_24t`, OE=1 | Compute finished |
| W20 | `wb_done` | out | `bi_24t`, OE=1 | Write-back finished; stays high until the next START |
| W21 | `DVDD` | power | `dvdd` | 3.3 V |
| W22 | `DVSS` | ground | `dvss` | 0 V |
| N01 | `LINK_SEL` | in | `in_c`, pull-down **on** | 0 or unconnected = the CMOS serial bridge (W14–W17); 1 = the Mode B LVDS link |
| N02 / N03 | `LVDS_SCLK_P` / `_N` | in, differential | `asig_5p0` | Mode B **LCLK**: forwarded clock, 50–100 MHz → receiver lane 0 |
| N04 / N05 | `LVDS_MOSI_P` / `_N` | in, differential | `asig_5p0` | Mode B **DATA**: DDR, 100–200 Mb/s → lane 1 |
| N06 / N07 | `LVDS_CSN_P` / `_N` | in, differential | `asig_5p0` | Mode B **FRAME_N**: low for every bit of a frame → lane 2 |

Pad options (tied in `rtl/dla_engine_chip.sv`, revision 2026-11-30): pull-down **on** for `LINK_SEL`
(unconnected = the CMOS link, the chip behaves exactly like the all-digital one) and for `rst_n`
(an undriven reset holds the chip in reset); pull-up **on** for `CS_N` (an undriven chip-select reads
"deselected"); Schmitt inputs on `SCLK`/`MOSI`/`CS_N`; slow slew on `busy`/`done`/`wb_done`, fast slew on
`MISO` (Mode B sends 50–100 Mb/s on it). The pulls are weak: the host still drives every input it uses,
and never leaves `clk` floating. Outputs are 24 mA push-pull at 3.3 V CMOS levels.

Expected power: the signed-off Mode A layout reported about 146 mW at 25 MHz (tt), 135 mW of it the
eight SRAMs, because their chip enable (CEN) was tied low and every macro read on every clock. With the
2026-11-30 CEN fix a macro is enabled only on cycles that use it (Liberty: about 677 pJ per enabled
clock per macro, essentially 0 when disabled), so expect roughly 11 mW for the logic at 25 MHz plus
about 135 mW only during each 256-cycle compute burst: an average of roughly 12 mW over a CMOS-link
image and 30–35 mW at the full Mode B rate (estimates from the Liberty energies). The rebuilt layout
(run `acv_mb_esd5e`, 2026-12-02) reports 39.2 mW at 25 MHz (tt, the flow's default switching activity), with IR drop
at most 0.9 % (`signoff/A56_modeb_esd/`). At a 1 MHz bring-up clock expect only a few mA. The LVDS receiver adds about
2.4 mA (typical; at most 3.5 mA) while `LINK_SEL` = 1, and about 0.1 µA while it is off.

## 2. Equipment

| Item | Purpose |
|---|---|
| Bench supply, 3.3 V, adjustable current limit | DVDD/DVSS. Bring-up limit 20 mA, raised to 100 mA for 25 MHz runs |
| 3.3 V MCU devkit (Raspberry Pi Pico / RP2040, or ESP32) | Bit-bangs the serial protocol and generates `clk` from a PWM/PIO pin. Linked to the PC over USB-serial |
| PC running Python 3 | Holds weights and golden vectors, orchestrates tests, logs results |
| Oscilloscope (≥ 100 MHz, 4 ch) or logic analyser | Check `clk`, the frame timing, and `busy`/`done`/`wb_done` |
| DMM | Supply current and pad voltages |
| Test board | Socket or breakout for the delivered package; 100 nF decoupling at each DVDD pad plus 10 µF bulk; series resistors (~33 Ω) on the MCU→chip lines |
| ESD mat and wrist strap | Handling |
| LVDS driver (a 3-channel LVDS transmitter IC, or an FPGA's LVDS outputs) and a 100 Ω differential termination at the chip end of each pair | LVDS link tests T14–T18 only: 100–450 mV differential, common mode 0.05–2.35 V. The chip has no on-die termination |

Use GPIO bit-banging rather than a hardware SPI peripheral: frames are not byte multiples, and
READ_C needs a turnaround.

## 3. Host protocol (from `rtl/dla_serial_bridge.v`)

MOSI is shifted MSB first, one bit per **rising** edge of SCLK, while `CS_N` is low:

| Frame | Bits on MOSI | Then |
|---|---|---|
| WRITE_A | `00` + addr[9:0] + data[7:0] (20 edges) | raise `CS_N` |
| WRITE_B | `01` + addr[9:0] + data[7:0] (20 edges) | raise `CS_N` |
| START | `10` + 10 don't-care bits (12 edges) | raise `CS_N` |
| READ_C | `11` + addr[9:0] (12 edges) | 24 × {sample MISO, then pulse SCLK}, raise `CS_N` |

Rules:
- SCLK is synchronised with a double flop and edge-detected inside the `clk` domain. Hold each
  SCLK level for at least 3 `clk` cycles, i.e. **f_SCLK ≤ f_clk / 8**.
- READ_C: the MSB is already on MISO when shifting starts. Sample *before* each rising edge.
- Raising `CS_N` at any point aborts the frame and resets the bridge. Extra edges after a
  complete frame are ignored.
- Results are 24-bit two's complement, so sign-extend on the host (e.g. −34139 arrives as `0xFF7AA5`).
- Address maps: **A: `addr = row*256 + k`**, **B: `addr = k*4 + col`**, READ_C:
  `addr[3:0] = row*4 + col` (N = 4, K = 256).

**Over the LVDS link** (`LINK_SEL` = 1) the same frames go out on the three LVDS pairs (P carries the
signal, N its complement); MISO still comes back on W17. The receiver adds at most 5 ns (8 ns at
100 mV), which the SCLK ≤ clk/8 rule already covers. Change `LINK_SEL` only between frames (CS_N
high on both links), and after raising it wait at least 67 `clk` cycles (3 for the synchroniser +
64 of receiver wake time; 2.7 µs at 25 MHz) before the first LVDS frame. The receiver has no
failsafe: while `LINK_SEL` = 1, the host must drive all three pairs.

The host driver is a direct port of the pad-level testbench `tb/dla_engine_chip_tb.sv`. That
testbench drives the pads exactly as the MCU will, so its frame sequences are the reference
implementation.

### 3b. Mode B host (`LINK_SEL` = 1)

Full specification: `analog/lvds_rx/MODE_B_LINK.md`; reference host: `tb/hs_host.svh` (used by
`tb/dla_engine_chip_modeb_tb.sv` and `tb/dla_engine_chip_gan_b4_tb.sv`). The host must be able to
forward a clock and send centre-aligned DDR data (an FPGA with ODDR outputs and an LVDS transmitter).
- Raise `LINK_SEL` only while both links are idle; wait 64 clk (receiver wake), then send ≥ 8 idle LCLK
  periods (FRAME_N high) before the first frame.
- Frames: `[CMD|STRIDE4|ADDR9:8] [ADDR7:0] [LEN-1 hi] [LEN-1 lo] payload… CRC-8`, MSB first, byte aligned,
  FRAME_N low for exactly the frame, then ≥ 4 idle LCLK periods.
- After START, wait for `wb_done` to fall and rise again before the next write (writes and START while
  busy are dropped and flagged).
- Read-back on MISO: start bit + 8 bits per byte, one bit per LCLK period, then a CRC-8 byte. Train the
  MISO sample delay once (T16).
- At 200 Mb/s the core clock must be ≥ 25 MHz.
- Batch 4: one WR_B burst of 1024 bytes holds four images' inputs (`addr = k*4 + image`); each tile is
  one WR_A burst, START, and one RD_C of 16 words (`C[neuron][image]`).

## 4. Test sequence

Run the steps in order. Stop at the first failure and debug before going on.

| # | Test | Procedure | Pass criterion |
|---|---|---|---|
| T0 | Visual / continuity | Inspect the package. Measure DVDD–DVSS resistance unpowered | No short (≫ 1 kΩ) |
| T1 | Power-on | All inputs driven low, `rst_n` = 0. Ramp DVDD to 3.3 V with a 20 mA limit | No current limiting. Static I_DD recorded (expected ≪ 1 mA with the clock stopped) |
| T2 | Reset & idle | Apply `clk` = 1 MHz, release `rst_n` | `busy` = `done` = `wb_done` = 0. MISO stable. I_DD recorded |
| T3 | Clock / dynamic current | Sweep `clk` 1 → 5 → 10 → 25 MHz while idle | I_DD rises roughly linearly with frequency. No latch-up |
| T4 | Serial link: write/read path | Zero-fill all 1024 A and 1024 B addresses (SRAMs power up random), START, wait for `wb_done`, then READ_C all 16 | `busy` pulses high and then `wb_done` rises. All 16 results = 0 |
| T5 | Single-row MAC (d3004) | Load the `d3004` vectors (row 0), START, read C[0] | C[0] = **−34139** |
| T6 | Full 4×4 tile (d3004n4) | Load `tb/data` d3004n4 vectors (all 4 A rows / 4 B columns, K = 256), START, read rows 0–3 | **−34139, 59877, −36996, −23021**, bit-exact |
| T7 | SRAM march | For each A and B macro: write pattern (0x00/0xFF/0x55/0xAA/address-as-data), compute with an identity-style partner operand, read back through C | Every address returns the expected product. Reports stuck-at, coupling and address-decode faults per macro |
| T8 | Layer-row (g3005) | Run the `g3005` INT8 GAN layer-row vectors | Matches the Python golden (−1552 reference value) |
| T9 | Full GAN image | Stream the whole 64→256→256→784 generator from the PC (host port of `g300_pipeline_top`'s tiling and requant/tanh), seed 4 | 784/784 pixels bit-exact with `scripts/gen_g300_int8_assets.py` output. Renders a "0". Expected duration at clk = 25 MHz, SCLK = clk/6: **1.73 s** (43.3 M clk); with four images per batch (`scripts/gen_g300_batch4_assets.py`, seeds 4/0/6/8): **0.445 s per image** |
| T10 | Other digits | Repeat T9 for seeds 5/8/6/7/0/1 (digits 1/2/3/6/7/9) | Bit-exact |
| T11 | Frequency shmoo | Repeat T6 at clk = 1, 5, 10, 15, 20, 25, 30, 35 MHz (SCLK = clk/8) | Pass up to at least 25 MHz (signed-off speed). Record the first failing frequency |
| T12 | Voltage shmoo | Repeat T6 at 25 MHz with DVDD = 3.0, 3.15, 3.3, 3.45, 3.6 V | Pass over 3.0–3.6 V (the STA corner range) |
| T13 | Robustness | 10⁴ back-to-back T6 iterations with random A/B data checked against a Python model; abort a frame mid-stream with `CS_N` and confirm the next frame is correct | 0 mismatches |
| T14 | LVDS version: default link | `LINK_SEL` unconnected; repeat T6 over the CMOS pins with the LVDS pairs idle or unconnected | Bit-exact; I_DD as in T6 (receiver off) |
| T15 | Receiver wake | Lanes idle (LCLK stopped, FRAME_N high, DATA low), set `LINK_SEL` = 1 | I_DD rises by about 2.4 mA |
| T16 | Mode B status and MISO training | After 64 clk, run LCLK at 25 MHz (50 Mb/s); send RD_ST while sweeping the host's MISO sample delay | ID `A56B01`, training word `55AA0F`, CRC good over a contiguous window of delays; use its centre from here on |
| T17 | 16 C words over Mode B | WR_B (1024 bytes, `tb/data/d3004n4x4_b.memh` interleaved), WR_A (1024 bytes, d3004n4 weights), START, wait `wb_done`, RD_C 16, RD_ST | The 16 words of `tb/data/d3004n4x4_expected.memh` bit-exact; status: no flags, 0 CRC errors |
| T18 | Mode B margins | Repeat T17 at LCLK 25 / 50 / 75 / 100 MHz (50–200 Mb/s), VID 350 / 200 / 100 mV, common mode 0.2 / 1.2 / 2.2 V | Pass with 0 CRC errors at ≤ 100 Mb/s everywhere; record the CRC-error count and the first failing point at 200 Mb/s |
| T19 | Full GAN, batch 4, Mode B | Four images (seeds 4/0/6/8) as in `tb/dla_engine_chip_gan_b4_tb.sv` | 3,136/3,136 pixels bit-exact; **about 4.8 ms per image at 200 Mb/s, 8.5 ms at 100 Mb/s** |
| T20 | Switch back | Stop LCLK after ≥ 4 idle periods, set `LINK_SEL` = 0, read the 16 C words over CMOS, then T6 | Bit-exact; I_DD back to the T6 value |

T4–T6 are the "does the die compute" gate. T9 is the end-to-end demonstration. T14–T20 run only
after T6 passes: the LVDS link is optional, and a failure there does not affect the CMOS link.

## 5. Samples and records

- Test **at least 2 dies** (ideally all that are returned), with the same sequence on each.
- For each die, log to CSV: die ID, test #, clk, DVDD, I_DD, pass/fail, and any mismatching
  address with expected vs. observed value. Keep scope captures of T2, T4 and T6, and the
  rendered T9 image.
- Results will be committed to this repository under `silicon_results/`.

## 6. Failure triage

| Symptom | First suspects |
|---|---|
| High current at T1 | Package/bond short, latch-up. Power off and check continuity |
| Outputs stuck | Reset not released, no clock (check `clk` at the pad with the scope), DVDD/DVSS connector |
| Reads all 0 or all 1 | Wrong SCLK edge / MISO sample point, SCLK faster than clk/8 |
| Wrong values with a power-of-two pattern | Frame misalignment (bit count) or the wrong A/B address map (see §3) |
| T6 passes but T7 fails at specific addresses | SRAM macro defect. Map it to macro (A row / B column) and address |
| Passes at 1 MHz, fails at speed | Measure the shmoo edge and compare with the STA margin (+14.98 ns setup @ 40 ns) |
| CMOS passes, LVDS fails | `LINK_SEL` really high (it has a pull-down), wake time (≥ 67 clk), missing 100 Ω terminations, P/N swapped, differential or common mode outside 100–450 mV / 0.05–2.35 V |

## 7. Pre-silicon evidence (what the expected values rest on)

All on `main`, all bit-exact against Python goldens:
- RTL directed suite: `d3004`, `d3004n4`, `g3005`, full 784-px `g300_pipeline`.
- **Full GAN image through the serial bridge on the taped-out netlist (gate level), 784/784**:
  `tb/dla_engine_chip_gan_tb.sv`.
- Unit and full-image GLS on the hardened core. pyuvm/cocotb UVM env (`tb/uvm/`). Formal
  k-induction on the controller (`formal/`). X-propagation testbench.
- Physical sign-off (`signoff/A56/`): Magic DRC 0, KLayout foundry DRC 0, LVS match, antenna 0,
  STA setup +14.98 ns / hold +0.117 ns over 9 corners at 40 ns.
- LVDS version (the submission): CMOS → LVDS → CMOS on one chip, 12/12 bit-exact at RTL
  and on the routed netlist (`tb/dla_engine_chip_lvds_tb.sv`); full GAN 784/784 over the LVDS link at
  RTL (`tb/dla_engine_chip_gan_tb.sv`, `+define+LVDS_LINK`); formal proof of the link select
  (`formal/dla_link_sel.sby`); the receiver's own verification over 45 corners and Monte Carlo, before
  and after layout (`analog/lvds_rx/LVDS_RX_DESIGN_RECORD.md`); layout reports of the Mode A layout
  (run `acv_lvds7b`) in `signoff/A56_lvds_phase3/`.
- Standard-cell fix (run `acv_mb_esd5ca`, 2026-12-15; `verification/2026-12-15/`): the organizers' device-level LVS
  (their scripts, upstream standard cells) "Circuits match uniquely"; DRC, antenna, LVS, XOR, 9-corner timing and the
  three gate-level tests (Mode B chip test, four images over Mode B, CMOS pad test) pass again on the re-routed
  layout (`signoff/A56_modeb_esd_cellfix/`).
- Mode B + secondary-ESD layout (branch `lvds-mode-b`, run `acv_mb_esd5e`, 2026-12-02): DRC, foundry deck,
  antenna, LVS and XOR clean; 9-corner timing met, including the 200 Mb/s DDR capture. On the routed netlist, the
  Mode B chip test, the four-image GAN over Mode B (3,136/3,136 pixels) and the CMOS pad test all pass
  (`signoff/A56_modeb_esd/`).

## 8. Open dependencies

- LVDS version: the organizers' regenerated 18-pin template, and an LVDS driver plus terminations
  on the board (§2).
- Package and board: depends on what the shuttle returns. The board in §2 is designed once the
  package and pinout are known.
- Host firmware/scripts (`host/`): to be written before the chips return, ported 1:1 from
  `tb/dla_engine_chip_tb.sv` and `tb/dla_engine_chip_gan_tb.sv`. They will be validated first
  against the RTL simulation (same frames, same goldens) so that any silicon mismatch points at
  the die, not the host.

#!/usr/bin/env python3
"""TEST_PLAN.md for the 2026-11-30 revision (Mode B link, CEN fix, pad options, batch 4).  Exact substitutions."""
fn = "TEST_PLAN.md"
s = open(fn, encoding="utf8").read()


def rep(old, new, n=1):
    global s
    c = s.count(old)
    assert c == n, (c, old[:90])
    s = s.replace(old, new)


rep("| N01 | `LINK_SEL` | in | `in_c`, pull-down **on** | LVDS version: 0 or unconnected = the CMOS serial pins W14–W16; 1 = the LVDS lanes |",
    "| N01 | `LINK_SEL` | in | `in_c`, pull-down **on** | 0 or unconnected = the CMOS serial bridge (W14–W17); 1 = the Mode B LVDS link |")
rep("| N02 / N03 | `LVDS_SCLK_P` / `_N` | in, differential | `asig_5p0` | SCLK as an LVDS pair → receiver lane 0 |",
    "| N02 / N03 | `LVDS_SCLK_P` / `_N` | in, differential | `asig_5p0` | Mode B **LCLK**: forwarded clock, 50–100 MHz → receiver lane 0 |")
rep("| N04 / N05 | `LVDS_MOSI_P` / `_N` | in, differential | `asig_5p0` | MOSI as an LVDS pair → lane 1 |",
    "| N04 / N05 | `LVDS_MOSI_P` / `_N` | in, differential | `asig_5p0` | Mode B **DATA**: DDR, 100–200 Mb/s → lane 1 |")
rep("| N06 / N07 | `LVDS_CSN_P` / `_N` | in, differential | `asig_5p0` | CS_N as an LVDS pair → lane 2 |",
    "| N06 / N07 | `LVDS_CSN_P` / `_N` | in, differential | `asig_5p0` | Mode B **FRAME_N**: low for every bit of a frame → lane 2 |")
rep("""All pad pull-ups and pull-downs are **disabled** (tied low in `rtl/dla_engine_chip.sv`), except the
pull-down of `LINK_SEL`, which is on, so an unconnected `LINK_SEL` selects the CMOS link and the chip
behaves exactly like the all-digital one. Otherwise the host must actively drive every input. Never leave `clk`, `rst_n`, `SCLK`, `MOSI` or `CS_N`
floating. Outputs are 24 mA push-pull at 3.3 V CMOS levels.""",
    """Pad options (tied in `rtl/dla_engine_chip.sv`, revision 2026-11-30): pull-down **on** for `LINK_SEL`
(unconnected = the CMOS link, the chip behaves exactly like the all-digital one) and for `rst_n`
(an undriven reset holds the chip in reset); pull-up **on** for `CS_N` (an undriven chip-select reads
"deselected"); Schmitt inputs on `SCLK`/`MOSI`/`CS_N`; slow slew on `busy`/`done`/`wb_done`, fast slew on
`MISO` (Mode B sends 50–100 Mb/s on it). The pulls are weak: the host still drives every input it uses,
and never leaves `clk` floating. Outputs are 24 mA push-pull at 3.3 V CMOS levels.""")
rep("""Expected power from sign-off: about 125 mW at 25 MHz (typical corner, SPEF-annotated). The design
is dynamic-dominated, so at a 1 MHz bring-up clock expect only a few mA.""",
    """Expected power: the signed-off Mode A layout reported about 146 mW at 25 MHz (tt), 135 mW of it the
eight SRAMs, because their chip enable (CEN) was tied low and every macro read on every clock. With the
2026-11-30 CEN fix a macro is enabled only on cycles that use it (Liberty: about 677 pJ per enabled
clock per macro, essentially 0 when disabled), so expect roughly 11 mW for the logic at 25 MHz plus
about 135 mW only during each 256-cycle compute burst: an average of roughly 12 mW over a CMOS-link
image and 30–35 mW at the full Mode B rate (estimates from the Liberty energies; re-measure after the
re-harden). At a 1 MHz bring-up clock expect only a few mA.""")
rep("""The host driver is a direct port of the pad-level testbench `tb/dla_engine_chip_tb.sv`. That
testbench drives the pads exactly as the MCU will, so its frame sequences are the reference
implementation.""",
    """The host driver is a direct port of the pad-level testbench `tb/dla_engine_chip_tb.sv`. That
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
  one WR_A burst, START, and one RD_C of 16 words (`C[neuron][image]`).""")
rep("""| T9 | Full GAN image | Stream the whole 64→256→256→784 generator from the PC (host port of `g300_pipeline_top`'s tiling and requant/tanh), seed 4 | 784/784 pixels bit-exact with `scripts/gen_g300_int8_assets.py` output. Renders a "0" |""",
    """| T9 | Full GAN image | Stream the whole 64→256→256→784 generator from the PC (host port of `g300_pipeline_top`'s tiling and requant/tanh), seed 4 | 784/784 pixels bit-exact with `scripts/gen_g300_int8_assets.py` output. Renders a "0". Expected duration at clk = 25 MHz, SCLK = clk/6: **1.73 s** (43.3 M clk); with four images per batch (`scripts/gen_g300_batch4_assets.py`, seeds 4/0/6/8): **0.445 s per image** |""")
start = s.index("| T14 | LVDS version: default link |")
end = s.index("| T18 | LVDS margins |")
end = s.index("\n", end) + 1
s = s[:start] + """| T14 | LVDS version: default link | `LINK_SEL` unconnected; repeat T6 over the CMOS pins with the LVDS pairs idle or unconnected | Bit-exact; I_DD as in T6 (receiver off) |
| T15 | Receiver wake | Lanes idle (LCLK stopped, FRAME_N high, DATA low), set `LINK_SEL` = 1 | I_DD rises by about 2.4 mA |
| T16 | Mode B status and MISO training | After 64 clk, run LCLK at 25 MHz (50 Mb/s); send RD_ST while sweeping the host's MISO sample delay | ID `A56B01`, training word `55AA0F`, CRC good over a contiguous window of delays; use its centre from here on |
| T17 | 16 C words over Mode B | WR_B (1024 bytes, `tb/data/d3004n4x4_b.memh` interleaved), WR_A (1024 bytes, d3004n4 weights), START, wait `wb_done`, RD_C 16, RD_ST | The 16 words of `tb/data/d3004n4x4_expected.memh` bit-exact; status: no flags, 0 CRC errors |
| T18 | Mode B margins | Repeat T17 at LCLK 25 / 50 / 75 / 100 MHz (50–200 Mb/s), VID 350 / 200 / 100 mV, common mode 0.2 / 1.2 / 2.2 V | Pass with 0 CRC errors at ≤ 100 Mb/s everywhere; record the CRC-error count and the first failing point at 200 Mb/s |
| T19 | Full GAN, batch 4, Mode B | Four images (seeds 4/0/6/8) as in `tb/dla_engine_chip_gan_b4_tb.sv` | 3,136/3,136 pixels bit-exact; **about 4.8 ms per image at 200 Mb/s, 8.5 ms at 100 Mb/s** |
| T20 | Switch back | Stop LCLK after ≥ 4 idle periods, set `LINK_SEL` = 0, read the 16 C words over CMOS, then T6 | Bit-exact; I_DD back to the T6 value |
""" + s[end:]
rep("T4–T6 are the \"does the die compute\" gate. T9 is the end-to-end demonstration. T14–T18 run only\nafter T6 passes: the LVDS link is optional, and a failure there does not affect the CMOS link.",
    "T4–T6 are the \"does the die compute\" gate. T9 is the end-to-end demonstration. T14–T20 run only\nafter T6 passes: the LVDS link is optional, and a failure there does not affect the CMOS link.")
open(fn, "w", encoding="utf8").write(s)
print("updated", fn)

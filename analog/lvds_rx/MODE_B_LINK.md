# Mode B LVDS link — design record (2026-11-30, branch `lvds-mode-b`)

Mode B replaces Mode A. In Mode A the three LVDS lanes only stood in for the CMOS SCLK/MOSI/CS_N
pins in front of the unchanged serial bridge, so one image still took **1.73 s** — the bridge's
protocol, not the pads, was the limit. Mode B is a real high-speed link: the host forwards its own
clock on one LVDS lane and the chip samples the data lane with **that** clock, on both edges, at
**100–200 Mb/s**. The core clock (25 MHz) never has to keep up with individual bits; whole bytes
cross into its domain through a small dual-clock FIFO.

Plain-language picture: Mode A was a courier who had to stop at every house (each bit was oversampled
by the slow core clock). Mode B is a conveyor belt that brings its own timing (the forwarded clock)
and drops finished parcels (bytes) into a buffer the core empties at its own pace.

## 1. Pins (names unchanged — the organizers' template pins them by name)

| Pad | Name | Mode B use |
|---|---|---|
| N01 | `LINK_SEL` | 0 or unbonded = the CMOS 4-wire bridge (unchanged, the all-digital behaviour); 1 = Mode B |
| N02/N03 | `LVDS_SCLK_P/N` | lane 0 = **LCLK**, the forwarded clock, 50–100 MHz |
| N04/N05 | `LVDS_MOSI_P/N` | lane 1 = **DATA**, DDR (a bit on each LCLK edge) = 100–200 Mb/s |
| N06/N07 | `LVDS_CSN_P/N` | lane 2 = **FRAME_N**, LOW for every bit of a frame |
| W17 | `MISO` | read-back, one bit per LCLK period (50–100 Mb/s), launched on LCLK rising edges |
| W18–W20 | `busy`, `done`, `wb_done` | unchanged; the host waits for `wb_done` after START |

In Mode B the CMOS `SCLK`/`MOSI`/`CS_N` pins are ignored (the bridge sees CS_N high).

Why DDR with a 50–100 MHz clock: the receiver is specified for 100 Mb/s with a 200 Mb/s margin eye
(`spec/spec.yaml`). A forwarded clock at 100 MHz toggles like a 200 Mb/s `1010` pattern, i.e. it stays
inside the receiver's verified range; a 200 MHz SDR clock would not.

Why one data lane: one byte per 25 MHz core clock is **200 Mb/s**, the most the core's single 8-bit
write port can absorb. One data lane at 200 Mb/s already meets it, and the third lane gives the frame
marker a lane of its own, so framing needs no synchroniser and no start bits.

## 2. Timing on the wire (host side)

- The host sends DATA and FRAME_N **centre-aligned**: each bit changes a quarter LCLK period after an
  LCLK edge (e.g. an FPGA ODDR with a 90° shifted clock). Bit 2i is sampled on rising edge i, bit 2i+1
  on the falling edge after it. FRAME_N is sampled on rising edges.
- A frame starts on a rising-edge bit, is a whole number of bytes, MSB first.
- After every frame keep LCLK running for **≥ 4 periods** with FRAME_N high (the chip sees the end of a
  frame only on LCLK edges). Before the first frame after `LINK_SEL` = 1 and the 64-clock wake, send
  **≥ 8 idle LCLK periods** (the link's LCLK-domain reset is released by two LCLK edges).
- LCLK may stop between frames once those idle periods are sent (tested: T7).
- Rate rule: at 200 Mb/s the core clock must be ≥ 25 MHz (the FIFO drains one byte per clk); a slower
  core clock overflows the 16-entry RX FIFO on long bursts — flagged, tested in T9.

## 3. Frames

```
B0  CMD[7:4] | STRIDE4[3] | 0[2] | ADDR[9:8]
B1  ADDR[7:0]
B2  LEN_M1[15:8]
B3  LEN_M1[7:0]
payload        WR_A / WR_B only: LEN_M1 + 1 bytes
CRC            CRC-8 (polynomial 0x07, init 0x00, MSB first) over B0 .. last payload byte
```

| CMD | Name | Action |
|---|---|---|
| 0x1 | WR_A | write A bytes from ADDR (`row*256 + k`), address +1 (or +4 with STRIDE4) |
| 0x2 | WR_B | write B bytes from ADDR (`k*4 + col`): one 1024-byte burst fills all four columns (batch 4); STRIDE4 writes column 0 only (batch 1) |
| 0x3 | START | start one tile; refused (and flagged) while the core is busy |
| 0x4 | RD_C | read LEN_M1[3:0]+1 C words from ADDR[3:0] (address +1, mod 16) |
| 0x5 | RD_ST | read 4 status words: `A56B01` (ID), {good frames[15:0], CRC errors[7:0]}, flags, `55AA0F` (training) |
| 0x6 | CLR | clear the counters and sticky flags |

Flags (status word 2): bit 0 CRC error, bit 1 format error (truncated / too long / not whole bytes /
unknown command), bit 2 write or START while busy (dropped), bit 3 RX FIFO overflow (sticky until the
link is reset by `LINK_SEL`).

Writes are applied as their bytes arrive (a bad CRC is counted; the host re-sends the frame). START,
RD_C, RD_ST and CLR act only after their CRC byte matches (proven, `formal/hs_ctrl.sby`).

**Responses** (RD_C, RD_ST) come back on MISO: 3 bytes per 24-bit word MSB first, then a CRC-8 byte.
Every byte = 1 start bit (HIGH) + 8 data bits MSB first; MISO is LOW when idle. The host samples MISO a
fixed delay after its own LCLK rising edge; train that delay once per board by sweeping it and reading
RD_ST (the training word must come back right, CRC good) — take the centre of the passing window.

## 4. Architecture (`rtl/hs_link.v`)

```
 LVDS lane 0 (LCLK) ──┬────────────────────────────────────────────────┐ LCLK domain
 LVDS lane 1 (DATA) ──┼─► hs_ddr_rx: rising + falling samples, bytes ──►│ RX FIFO 16 x {tag, byte}
 LVDS lane 2 (FRAME_N)┘   tags: first byte / byte / end of frame        │ (Gray pointers)
                                                                        ▼ clk domain (25 MHz)
                                         hs_ctrl: frames, CRC-8, write port, START, C reads,
                                                  status; refuses writes/START while busy
 MISO ◄── hs_tx: start bit + 8 bits ◄── TX FIFO 8 x byte ◄──────────────┘
```

- Two clock domains, crossing only through the two FIFOs (`rtl/hs_async_fifo.v`, Cummings style) and
  one 2-flip-flop synchroniser for the overflow flag. The SDC bounds every crossing with
  `set_max_delay` instead of cutting it (`constraints/dla_engine_chip_modeb.sdc`).
- Resets: the clk-domain part follows `lvds_active` (Mode B on and the receiver awake); the LCLK-domain
  part is asserted with it and released by two LCLK edges.
- The core (`dla_engine_top`) and the CMOS bridge are unchanged; a mux selects whose write/read port
  reaches the core.
- Area (Yosys, pre-layout): the whole chip's standard cells 387k µm² (1,399 flip-flops).

## 5. Performance (simulated, core clock 25 MHz)

| Link | Batch | Time per image | vs today |
|---|---|---|---|
| CMOS bridge (today, SCLK = clk/6) | 1 | 1.733 s | 1× |
| CMOS bridge | 4 | 0.445 s | 3.9× |
| Mode B, 200 Mb/s | 1 | 18.4 ms | 94× |
| Mode B, 100 Mb/s | 4 | 8.47 ms | 205× |
| **Mode B, 200 Mb/s** | **4** | **4.76 ms** | **364×** |

Per tile at 200 Mb/s (all four columns): two 1024-byte bursts + START + compute + 16-word read
= 99.6 µs (`logs/modeb_rtl.txt`, T3). Weights still dominate: 1024 bytes of A per tile at 25 MB/s is
41 µs, the compute 11 µs.

## 6. Verification (RTL; `verification/2026-11-30/`)

| Check | Result |
|---|---|
| `tb/dla_engine_chip_modeb_tb.sv` T1–T10, 29 checks: CMOS fallback, ID/training word, 16 C words at 200 and 100 Mb/s (±0.3 ns jitter), STRIDE4, bad CRC, write while busy, LCLK gated, FIFO overflow detector, back to CMOS | PASS |
| Full GAN, batch 4, Mode B 200 / 100 Mb/s and CMOS; batch 1 Mode B | 3,136/3,136 and 784/784 pixels bit-exact |
| `tb/hs_async_fifo_tb.sv`: 15,000 words, 5 clock pairs, scoreboard | PASS |
| `formal/hs_async_fifo.sby`: occupancy, flags, data integrity, any clock interleaving | proven (unbounded, PDR); covers reach full and a full lap |
| `formal/hs_ctrl.sby`: no write/START while busy, no TX overflow, START only after a matching CRC, … | proven (k-induction) |
| Synthesis + OpenSTA, ss 125 °C 3.0 V, ideal clocks | core +13.65 ns; LCLK domain +0.59 ns at 100 MHz (the DDR input budget itself); every crossing lands on a FIFO synchroniser, FIFO data or the flag synchroniser |

## 7. Layout (rebuilt 2026-12-01/02, run `acv_mb_esd5e`; reports in `signoff/A56_modeb_esd/`)

Each item below was an open question before the rebuild.

- **Clock tree.** CTS builds a separate tree for `lclk` (237 flip-flops).
- **Receiver-output buffers.** Each receiver output leaves through one `clkbuff_4` placed directly under its pin
  (`u_rxbuf_lclk`, `u_rxbuf_data`, `u_rxbuf_frm`):
  - **Load.** Each RXk_O drives 7 fF against its 30 fF limit. Without the buffers, run `acv_mb_esd2` made RX0_O
    drive the clock-tree root 773 µm away, about 65 fF.
  - **Lane matching.** The forwarded clock and the data lanes pass through the same cell.
- **DDR timing in the flow.** The SDC's DDR input delays sit on the data and frame buffers' outputs. LibreLane's
  OpenSTA 2.7 ignores input delays on the receiver's own pins, because the macro has no Liberty arcs. So before
  this change the capture flip-flops were never timed or repaired in the flow. The data buffer's own delay is
  added as a bound (0 to 0.40 ns); the routed delays, 0.111–0.298 ns, fall inside it.
- **DDR capture at 200 Mb/s, 9 corners (OpenSTA 3.1, routed SPEF).**
  - **Setup** is ≥ +0.915 ns.
  - **Hold** is ≥ +0.175 ns at the slow corner. That figure conservatively counts the data buffer as 0 ns; the
    real margin is about 0.11 ns larger.
  - **Rate.** 200 Mb/s holds at every corner, so it is the guaranteed rate.
- **Clock-domain crossings** meet their 10 ns bound by ≥ 3.0 ns.
- **Gate-level simulation** passes on the routed netlist:
  - the Mode B chip test, T1–T10;
  - the four-image GAN over Mode B at 200 Mb/s, 3,136/3,136 pixels;
  - the CMOS pad test.

  All three end at the same simulated time as RTL.
- **Secondary ESD.** One cell sits between each pad and the receiver (`macros/a56_sec_esd/`). It adds 0.59 pF and
  about 80 ps of receiver delay at 200 Mb/s (`macros/a56_sec_esd/check/rx_impact_asdrawn.log`).

Still open:

- MISO in Mode B is a CMOS output at 50–100 Mb/s. Board signal integrity and the host's sampling-phase training
  are bring-up tasks (TEST_PLAN T16).

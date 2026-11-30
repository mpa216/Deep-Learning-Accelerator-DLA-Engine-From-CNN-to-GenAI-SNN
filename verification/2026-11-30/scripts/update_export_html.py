#!/usr/bin/env python3
"""Export-control answer key (Export_control/A56_export_control_answers.html), Mode B revision 2026-11-30.
Exact, counted substitutions; adds a revision banner.  Run from the worktree root."""
fn = "Export_control/A56_export_control_answers.html"
s = open(fn, encoding="utf8").read()


def rep(old, new, n=1):
    global s
    c = s.count(old)
    assert c == n, (c, old[:90])
    s = s.replace(old, new)


rep('<span class="pill">1675 × 1110 µm · GF180MCU</span>',
    '<span class="pill">1620 × 1110 µm · GF180MCU</span>')
rep('<span class="pill">single-supply 3.3 V · ≤25 MHz</span>',
    '<span class="pill">single-supply 3.3 V · core ≤25 MHz · LVDS ≤200 Mb/s</span>')
rep("""    <p>A benign, open-source (Apache-2.0) <b>180 nm fixed-function digital ASIC</b> — a 16-MAC INT8
    inference accelerator (~0.8 GOP/s) with <b>no</b> RF/mmWave, encryption, floating-point, ≥32-bit
    ALU, processor core, quantum content, or military design intent. Self-classified
    <span class="eccn">EAR99</span>.</p>""",
    """    <p>A benign, open-source (Apache-2.0) <b>180 nm fixed-function digital ASIC</b> — a 16-MAC INT8
    inference accelerator (~0.8 GOP/s) with <b>no</b> RF/mmWave, encryption, floating-point, ≥32-bit
    ALU, processor core, quantum content, or military design intent. Self-classified
    <span class="eccn">EAR99</span>.</p>
    <p><b>Revision 2026-11-30 (Mode B).</b> The chip now has a 3-lane LVDS host link (TIA/EIA-644-style
    line receivers; forwarded clock ≤100 MHz, data ≤200 Mb/s per lane) next to the CMOS serial link, the
    block is 1.620 × 1.110 mm, and the SRAMs are clock-enabled only when used (power below ~150 mW).
    The classification does not change: an LVDS line receiver is baseband digital signalling, not an
    ADC, DAC, RF or telecommunications item. Answers 1a, 1b-i, 1b-ii, 1b-iv, 1c, 7, 13, 14 and 17 below
    are updated; the updated form is <span class="mono">Export_Control_GF_Rev8.2_ModeB_UNSIGNED.docx</span>
    and must be <b>reviewed and re-signed</b> (the 2026-11-03 signed form describes the all-digital chip).</p>""")
rep("""is a GlobalFoundries GF180MCU (180 nm) fixed-function digital ASIC: a 16-element (4×4) output-stationary INT8 multiply-accumulate inference accelerator with eight 256×8 on-chip SRAM operand buffers, accessed over a 4-wire synchronous serial host interface (SCLK/MOSI/CS_N/MISO). It is a single-supply 3.3 V, fully static device (DC to ~25 MHz, ~125 mW, ~0.4 GMAC/s INT8) with no processor core, no floating-point unit, no ≥32-bit ALU, no RF/wireless, and no cryptography.""",
    """is a GlobalFoundries GF180MCU (180 nm) fixed-function digital ASIC with one small mixed-signal input block: a 16-element (4×4) output-stationary INT8 multiply-accumulate inference accelerator with eight 256×8 on-chip SRAM operand buffers, accessed either over a 4-wire synchronous serial host interface (SCLK/MOSI/CS_N/MISO, 3.3 V CMOS) or over a 3-lane LVDS host link (TIA/EIA-644-style differential line receivers built from standard 3.3 V transistors: one forwarded-clock lane up to 100 MHz and two lanes of data and framing at up to 200 Mb/s; baseband digital signalling, no RF). It is a single-supply 3.3 V, fully static device (core DC to ~25 MHz, below ~150 mW, ~0.4 GMAC/s INT8) with no processor core, no floating-point unit, no ≥32-bit ALU, no ADC or DAC, no RF/wireless, and no cryptography.""")
rep("""<p class="why">Baseband digital ASIC — no RF/amplifier output stage. (DC power ~125 mW, but there is no saturated RF output power.)</p>""",
    """<p class="why">Baseband digital ASIC with an LVDS line receiver — no RF/amplifier output stage and no transmitter of any kind. Enter <span class="mono">N/A - baseband digital ASIC with an LVDS line receiver; no RF output stage and no transmitter of any kind</span>.</p>""")
rep("""<p class="why">This field targets an RF operating frequency. The device has only a static digital clock (DC to ~25 MHz); enter <span class="mono">N/A (digital clock ≤25 MHz)</span>.</p>""",
    """<p class="why">This field targets an RF operating frequency. The device has a static digital core clock (DC to ~25 MHz) and a baseband LVDS link (forwarded clock ≤100 MHz, data ≤200 Mb/s per lane); enter <span class="mono">N/A - no RF; core clock DC to 25 MHz; LVDS host link: forwarded clock up to 100 MHz, data up to 200 Mb/s per lane (baseband digital signalling)</span>.</p>""")
rep("for reference only, the block outline is 1.675 × 1.110 mm.", "for reference only, the block outline is 1.620 × 1.110 mm.")
rep("No RF, mmWave, radio, antenna or phase shifter of any kind — it is a DC-to-25 MHz digital accelerator.",
    "No RF, mmWave, radio, antenna or phase shifter of any kind — it is a digital accelerator (core clock ≤25 MHz) with a baseband LVDS host link (≤200 Mb/s per lane).")
rep("""Fixed-function INT8 multiply-accumulate inference accelerator ASIC (hardwired 4×4 MAC datapath, no programmable core). It is a standalone""",
    """Fixed-function INT8 multiply-accumulate inference accelerator ASIC (hardwired 4×4 MAC datapath, no programmable core) with a CMOS serial and an LVDS host interface. It is a standalone""")
rep("all integer, with no floating point and no high-bandwidth interconnect",
    "all integer, with no floating point and no high-bandwidth interconnect (the LVDS host link carries at most 25 MB/s)")
open(fn, "w", encoding="utf8").write(s)
print("updated", fn)

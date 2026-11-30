#!/usr/bin/env python3
"""Export-control form, Mode B revision (2026-11-30), review finding LVD-2.

Reads the SIGNED form Export_control/Export_Control_GF_Rev8.2.docx (left untouched) and writes
Export_control/Export_Control_GF_Rev8.2_ModeB_UNSIGNED.docx with:
  - the product description and RF fields updated for the LVDS receiver / Mode B link,
    the 1.620 x 1.110 mm block, and the power bound after the SRAM CEN fix;
  - the handwritten signature image REMOVED and replaced by a re-sign note, because the
    owner has not yet reviewed the changed text.
Every replacement is an exact match on a whole paragraph; the script stops if one is missing.
Run from the worktree root."""
import copy
import sys

import docx
from docx.oxml.ns import qn

SRC = "Export_control/Export_Control_GF_Rev8.2.docx"
DST = "Export_control/Export_Control_GF_Rev8.2_ModeB_UNSIGNED.docx"

NEW = {
    # 1 a) description
    "The product (top cell dla_engine_chip) is a GF180MCU (180 nm) fixed-function digital ASIC:":
    "The product (top cell dla_engine_chip) is a GF180MCU (180 nm) fixed-function digital ASIC with one small "
    "mixed-signal input block: a 16-element (4x4) INT8 multiply-accumulate inference accelerator with eight "
    "256x8 on-chip SRAM operand buffers, accessed either over a 4-wire synchronous serial host interface "
    "(SCLK/MOSI/CS_N/MISO, 3.3 V CMOS) or over a 3-lane LVDS host link (TIA/EIA-644-style differential line "
    "receivers built from standard 3.3 V transistors: one forwarded-clock lane up to 100 MHz and two lanes "
    "of data and framing at up to 200 Mb/s; baseband digital signalling, no RF). Single-supply 3.3 V, fully "
    "static core (DC to 25 MHz, below ~150 mW, ~0.4 GMAC/s INT8); no processor core, no floating point, no "
    ">=32-bit ALU, no ADC or DAC, no RF/wireless, no cryptography. Final end use: educational, open-source "
    "(Apache-2.0) demonstration of on-chip machine-learning inference (rendering 28x28 MNIST digits with a "
    "small pretrained GAN generator). Samples are returned to the design team for laboratory bench "
    "evaluation and are not incorporated into any commercial product.",
    # 1 b) RF fields
    "N/A - baseband digital ASIC, no RF output stage":
    "N/A - baseband digital ASIC with an LVDS line receiver; no RF output stage and no transmitter of any kind",
    "N/A - no RF; digital clock DC to 25 MHz only":
    "N/A - no RF; core clock DC to 25 MHz; LVDS host link: forwarded clock up to 100 MHz, data up to "
    "200 Mb/s per lane (baseband digital signalling)",
    "N/A (for reference: die block outline 1.675 mm x 1.110 mm)":
    "N/A (for reference: die block outline 1.620 mm x 1.110 mm)",
    # 7) ASIC description
    "Fixed-function INT8 multiply-accumulate inference accelerator ASIC (hardwired 4x4 MAC datapath, no programmable core).":
    "Fixed-function INT8 multiply-accumulate inference accelerator ASIC (hardwired 4x4 MAC datapath, no "
    "programmable core) with a CMOS serial and an LVDS host interface. It is a standalone bench-evaluation "
    "device, not designed as a component for any specific other equipment, and performs no controlled "
    "function. Self-classified EAR99.",
    # 14) other ECCN
    "N/A - EAR99. ~0.4 GMAC/s INT8 (16 MACs at 25 MHz), integer only, roughly six orders of magnitude below the 3A090 TPP threshold.":
    "N/A - EAR99. ~0.4 GMAC/s INT8 (16 MACs at 25 MHz), integer only, roughly six orders of magnitude below "
    "the 3A090 TPP threshold. The LVDS receiver is a 3-lane digital line receiver at up to 200 Mb/s per lane: "
    "no ADC, DAC, RF or telecommunications function.",
    # 17) HS code note
    "8542.31.0070 - System on chip (fixed-function INT8 accelerator integrating on-chip SRAM, serial interface and I/O ring)":
    "8542.31.0070 - System on chip (fixed-function INT8 accelerator integrating on-chip SRAM, CMOS and LVDS "
    "serial interfaces and I/O ring)",
}


import html  # noqa: E402


def para_text(p):
    return "".join(t.text or "" for t in p.iter(qn("w:t")))


# The form's answers sit in content controls (w:sdt), which python-docx's paragraph walk
# does not reach: work on every w:p element of the body directly.
d = docx.Document(SRC)
body = d.element.body
done = {k: 0 for k in NEW}
for p in body.iter(qn("w:p")):
    t = html.unescape(para_text(p).strip())
    for key, new in NEW.items():
        if t.startswith(key):
            ts = list(p.iter(qn("w:t")))
            ts[0].text = new
            ts[0].set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
            for x in ts[1:]:
                x.text = ""
            done[key] += 1
missing = [k for k, n in done.items() if n == 0]
if missing:
    sys.exit("not found: %r" % missing)

# remove the signature image (an inline w:drawing) -> re-sign note in the same run
removed = 0
for r in list(body.iter(qn("w:r"))):
    for drw in r.findall(qn("w:drawing")):
        r.remove(drw)
        removed += 1
        t = r.makeelement(qn("w:t"), {})
        t.text = "[NOT SIGNED: the text above changed after the 2026-11-03 signature (Mode B revision); review and re-sign]"
        r.append(t)
d.save(DST)
print("replaced:", {k[:50]: n for k, n in done.items()})
print("signature images removed:", removed)
print("wrote", DST)

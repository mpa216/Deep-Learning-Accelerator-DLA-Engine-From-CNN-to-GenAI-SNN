#!/usr/bin/env python3
"""Checkpoint report for the 2026-11-30 revision (Mode B link, batch 4, CEN fix, paperwork, ESD).
Reads data/regression.tsv; every other number is quoted from the logs named beside it.
    python3 verification/2026-11-30/scripts/make_report.py   (from the worktree root)
Writes verification/2026-11-30/report/index.html"""
import csv
import html
import os

V = "verification/2026-11-30"
os.makedirs(f"{V}/report", exist_ok=True)
E = html.escape

rows = list(csv.DictReader(open(f"{V}/data/regression.tsv"), delimiter="\t"))
npass = sum(r["verdict"] == "PASS" for r in rows)
nall = len(rows)
reg_rows = "".join(
    f"<tr><td>{E(r['id'])}</td><td>{E(r['check'])}</td><td>{E(r['expected'])}</td><td>{E(r['actual'])}</td>"
    f"<td class='{'ok' if r['verdict'] == 'PASS' else 'bad'}'>{E(r['verdict'])}</td></tr>" for r in rows)

# time per image: (label, seconds, note); bar length = speed-up against today
T = [("CMOS bridge, 1 image (today)", 1.7325, "43.3 M clocks, SCLK = clk/6", False),
     ("CMOS bridge, batch 4", 0.44508, "44.5 M clocks per 4 images", False),
     ("Mode B 200 Mb/s, 1 image", 0.018370, "459 k clocks", False),
     ("Mode B 100 Mb/s, batch 4", 0.0084696, "847 k clocks per 4 images", False),
     ("Mode B 200 Mb/s, batch 4", 0.0047613, "476 k clocks per 4 images", True)]
base = T[0][1]
mx = base / T[-1][1]


def fmt(s):
    return f"{s:.3f} s" if s >= 0.1 else f"{s * 1000:.2f} ms"


bars = "".join(
    f"<div class='brow'><div class='blab'>{E(l)}<small>{E(n)}</small></div>"
    f"<div class='btrack' title='{E(l)}: {fmt(s)} per image, {base / s:.0f}x today'>"
    f"<div class='bar{' hi' if h else ''}' style='width:{max(0.6, 100 * (base / s) / mx):.2f}%'></div></div>"
    f"<div class='bval'><b>{fmt(s)}</b><span>{base / s:.0f}&times;</span></div></div>" for l, s, n, h in T)

page = f"""<title>Mode B Revision</title>
<meta name="claude:viewport-fit-sides" content="cover">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Libre+Caslon+Text:wght@400;700&family=Inter:wght@400;500;600&display=swap" rel="stylesheet">
<style>
/* VOICE work: a design-revision checkpoint for the chip's owner
   IDEA an engineering change notice: what changed, the evidence, what is still to sign
   PICTURE time per image as speed-up bars, today -> Mode B with batching
   COLOUR white / near-black ink / one deep teal; night #0d1416
   TYPE Libre Caslon Text for titles + Inter for text
   LAYOUT title across the top, figures row, chart full width; then ruled sections */
:root{{color-scheme:light dark;--bg:light-dark(#ffffff,#0d1416);--ink:light-dark(#14161a,#e4ecee);--mute:light-dark(#55606a,#9aa9ad);--rule:light-dark(#dde3e5,#24363a);--acc:light-dark(#00899c,#22a9b2);--quiet:light-dark(#a9c9ce,#2f6a6f);--panel:light-dark(#f4f8f8,#122025);--bad:light-dark(#b3261e,#ff8a80);--okc:light-dark(#0b6e3b,#7fd8a4)}}
:root[data-theme=light]{{color-scheme:light}}:root[data-theme=dark]{{color-scheme:dark}}
*{{box-sizing:border-box;min-width:0}}
body{{background:var(--bg);color:var(--ink);font:16px/1.55 Inter,system-ui,sans-serif;margin:0;overflow-x:clip}}
.band{{padding-block:clamp(24px,3.5vw,52px);padding-left:max(5vw,16px,env(safe-area-inset-left,0px));padding-right:max(5vw,16px,env(safe-area-inset-right,0px))}}
.wrap{{max-width:1240px;margin:0 auto}}
h1,h2{{font-family:"Libre Caslon Text",Georgia,serif;font-weight:400;letter-spacing:-.02em;line-height:1.08;margin:0 0 .4em}}
h1{{font-size:clamp(30px,4.2vw,48px);max-width:24em}}
h2{{font-size:clamp(23px,2.6vw,30px)}}
h3{{font-size:17px;margin:1.2em 0 .3em}}
p{{max-width:72ch;margin:.4em 0 .8em}}
.lede{{font-size:17px;color:var(--mute);max-width:70ch}}
.figs{{display:grid;grid-template-columns:repeat(auto-fit,minmax(11em,1fr));gap:12px;margin:22px 0}}
.fig1{{border-top:2px solid var(--ink);padding-top:8px}}
.fig1 b{{display:block;font-size:clamp(26px,3vw,34px);font-weight:600;letter-spacing:-.02em;white-space:nowrap}}
.fig1 span{{color:var(--mute);font-size:14px}}
.chart{{border-top:1px solid var(--rule);padding-top:14px}}
.chart h3{{margin-top:0}}
.brow{{display:grid;grid-template-columns:minmax(9em,15em) minmax(0,1fr) 7.5em;gap:12px;align-items:center;padding:7px 0;border-bottom:1px solid var(--rule)}}
.blab{{font-size:14px;line-height:1.3}}
.blab small{{display:block;color:var(--mute);font-size:13px}}
.btrack{{height:22px;position:relative}}
.bar{{height:100%;background:var(--quiet);border-radius:0 4px 4px 0;min-width:3px}}
.bar.hi{{background:var(--acc)}}
.bval{{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}}
.bval span{{display:block;color:var(--mute);font-size:13px}}
.note{{color:var(--mute);font-size:14px}}
section+section{{border-top:1px solid var(--rule)}}
.scroll{{overflow-x:auto;margin:10px 0 6px}}
table{{border-collapse:collapse;width:100%;font-size:14px}}
th,td{{text-align:left;vertical-align:top;padding:8px 10px;border-bottom:1px solid var(--rule)}}
th{{font-weight:600;border-bottom:2px solid var(--ink)}}
td.ok{{color:var(--okc);font-weight:600}}td.bad{{color:var(--bad);font-weight:600}}
.st{{font-weight:600;white-space:nowrap}}.st.done{{color:var(--okc)}}.st.you{{color:var(--bad)}}.st.next{{color:var(--acc)}}
.cols{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,30em),1fr));gap:28px}}
.flow{{display:grid;grid-template-columns:repeat(auto-fit,minmax(9.5em,1fr));gap:8px;margin:12px 0}}
.flow div{{background:var(--panel);border:1px solid var(--rule);border-radius:6px;padding:9px 10px;font-size:14px;line-height:1.35}}
.flow div b{{display:block;font-size:14px}}
.flow .l{{border-left:4px solid var(--acc)}}.flow .c{{border-left:4px solid var(--ink)}}
code{{font-size:13px;overflow-wrap:anywhere}}
dl{{display:grid;grid-template-columns:minmax(7em,12em) minmax(0,1fr);gap:6px 16px;margin:8px 0}}
dt{{font-weight:600}}dd{{margin:0;color:var(--mute)}}
@media(max-width:600px){{.brow{{grid-template-columns:minmax(0,1fr) 6.5em}}.btrack{{grid-column:1/-1;grid-row:2}}table{{font-size:13px}}th,td{{padding:6px 4px}}dl{{grid-template-columns:1fr}}}}
</style>

<section class="band"><div class="wrap">
<h1>Mode B and batching cut one image from 1.73&nbsp;s to 4.76&nbsp;ms, verified at RTL</h1>
<p class="lede">Branch <code>lvds-mode-b</code>, 2026-11-30. All seven of your items are handled in RTL, scripts and documents.
The layout is <b>not</b> rebuilt yet: per the project's checkpoint rule the re-harden waits for your go-ahead, and the export form needs your signature.</p>
<div class="figs">
<div class="fig1"><b>4.76 ms</b><span>per image: Mode B 200 Mb/s, batch 4 (364&times; today)</span></div>
<div class="fig1"><b>3,136 / 3,136</b><span>pixels bit-exact, four GAN images at once</span></div>
<div class="fig1"><b>operational</b><span>SRAMs on the vendor model after the CEN fix (old wiring: "not operational")</span></div>
<div class="fig1"><b>{npass} / {nall}</b><span>regression checks pass at RTL, formal included</span></div>
</div>
<div class="chart">
<h3>Time to generate one image (simulated, 25 MHz core clock); bar length = speed-up over today</h3>
{bars}
<p class="note">Sources: <code>logs/gan_b4_*.txt</code>, <code>logs/gan_b1_modeb200.txt</code>; today's figure from the 2026-11-28 measurement (cycle-identical re-run: <code>logs/gan_b1_cmos_regress.txt</code>).</p>
</div>
</div></section>

<section class="band"><div class="wrap">
<h2>Where each of your requests stands</h2>
<div class="scroll"><table>
<tr><th>Request</th><th>What was done</th><th>Status</th></tr>
<tr><td>Mode B LVDS link</td><td>Forwarded-clock DDR link on the same seven pins: <code>rtl/hs_*.v</code>, two-clock SDC, flow config; 29/29 chip checks, full GAN over it, formal proofs</td><td class="st next">RTL done; re-harden waits for you</td></tr>
<tr><td>Batch 4 images</td><td>Host schedule using all four B columns; goldens for four latents; no RTL change was needed</td><td class="st done">done</td></tr>
<tr><td>Fix CEN</td><td>CEN low only on cycles that read or write; vendor model operational</td><td class="st next">RTL done; in the re-harden</td></tr>
<tr><td>Export control</td><td>Updated form <code>Export_Control_GF_Rev8.2_ModeB_UNSIGNED.docx</code> and answer key; classification unchanged (EAR99)</td><td class="st you">you review and re-sign</td></tr>
<tr><td>W12 answer</td><td>Recorded in README and <code>info.yaml</code>: no down-bonding in 2026, clk stays on W12</td><td class="st done">closed</td></tr>
<tr><td>Netlist</td><td><code>lvs_config.json</code> now names the powered netlist that LVS matched; build script exports GDS + both netlists from one run</td><td class="st done">done</td></tr>
<tr><td>Secondary ESD</td><td>Organizers' cell found, checked (DRC 0, LVS match) and simulated in front of the receiver</td><td class="st you">your decision: add it in the re-harden?</td></tr>
</table></div>
</div></section>

<section class="band"><div class="wrap">
<h2>Mode B: the host's clock times the data, the core only sees whole bytes</h2>
<div class="cols"><div>
<p>Mode A kept the bridge, which samples every bit with the 25&nbsp;MHz core clock, so the LVDS pads changed nothing: 1.73&nbsp;s per image either way. In Mode B the host sends its own clock on lane&nbsp;0, and flip-flops clocked by it catch a data bit on <b>each</b> edge of lane&nbsp;1 (DDR). Lane&nbsp;2 marks the frame. Bytes cross to the core clock through a small dual-clock FIFO, and replies go back on MISO at the LCLK rate.</p>
<div class="flow">
<div class="l"><b>3 LVDS lanes</b>LCLK 50&ndash;100&nbsp;MHz, DATA 100&ndash;200&nbsp;Mb/s, FRAME_N</div>
<div class="l"><b>DDR capture</b>rising + falling samples, bytes tagged first / next / end</div>
<div class="l"><b>RX FIFO</b>16 entries, Gray-code pointers</div>
<div class="c"><b>Frame controller</b>CRC-8, burst writes, START, C reads, status; refuses work while busy</div>
<div class="c"><b>Core (unchanged)</b>8 SRAMs + 4&times;4 MAC array, 25&nbsp;MHz</div>
<div class="l"><b>TX FIFO &rarr; MISO</b>start bit + 8 bits per byte, CRC</div>
</div>
<p class="note">Teal edge: LVDS-clock domain. Black edge: core-clock domain. Spec: <code>analog/lvds_rx/MODE_B_LINK.md</code>.</p>
</div><div>
<h3>Why these choices</h3>
<dl>
<dt>DDR, clock 50&ndash;100 MHz</dt><dd>A 100&nbsp;MHz clock toggles like a 200&nbsp;Mb/s 1010 pattern: inside the receiver's verified range (100&nbsp;Mb/s spec, 200&nbsp;Mb/s margin eye).</dd>
<dt>One data lane</dt><dd>The core writes one byte per clock: 25&nbsp;MB/s = 200&nbsp;Mb/s. One lane already reaches it; the third lane carries the frame marker, so no start bits or synchroniser.</dd>
<dt>Same pin names</dt><dd>The organizers' template pins them by name: no new template.</dd>
<dt>CMOS fallback</dt><dd>LINK_SEL low or unbonded gives the old bridge, unchanged.</dd>
</dl>
</div></div>
<h3>Checks: expected against actual</h3>
<div class="scroll"><table>
<tr><th>Check</th><th>Expected</th><th>Actual</th></tr>
<tr><td>Chip test, 10 scenarios (<code>tb/dla_engine_chip_modeb_tb.sv</code>)</td><td>all 16 C words bit-exact at 200 and 100&nbsp;Mb/s (&plusmn;0.3&nbsp;ns jitter); errors detected and flagged</td><td>29/29 checks pass; bad CRC, write-while-busy and FIFO overflow each flagged</td></tr>
<tr><td>Full GAN over Mode B</td><td>bit-exact against the Python goldens</td><td>3,136/3,136 (batch 4) and 784/784 (batch 1), 0 bad responses</td></tr>
<tr><td>FIFO, random clocks</td><td>no loss, duplication or reorder</td><td>15,000 words through 5 clock pairs</td></tr>
<tr><td>FIFO, formal</td><td>safe for every ordering of two unrelated clocks</td><td>proven (unbounded, PDR); full and a whole pointer lap reachable</td></tr>
<tr><td>Controller, formal</td><td>no write/START while busy; START only after a matching CRC</td><td>proven (k-induction); three deliberate bugs each caught</td></tr>
<tr><td>Pre-layout timing, ss 125&deg;C 3.0&nbsp;V</td><td>positive slack, crossings only through the FIFOs</td><td>core +13.65&nbsp;ns; LCLK domain +0.59&nbsp;ns at 100&nbsp;MHz; crossings land only on FIFO pointers, FIFO data and one flag synchroniser</td></tr>
</table></div>
<p class="note">The +0.59&nbsp;ns is the DDR input budget itself (half a bit minus 1&nbsp;ns skew, 0.5&nbsp;ns jitter, setup). After the clock tree is built, hold fixing should keep it; if it ends up thin, 100&nbsp;Mb/s (+2.5&nbsp;ns more) is the guaranteed rate.</p>
</div></section>

<section class="band"><div class="wrap cols">
<div>
<h2>Batch 4: what happened</h2>
<p>The 4&times;4 array always had four B columns, so it could always compute four images at once. But every host program written for this chip, including the full-GAN test behind the 1.73&nbsp;s figure, loaded column&nbsp;0 only: one image, 12 of 16 multipliers idle.</p>
<p>The four-image batching you remember is real, but it lives on the separate <b>13-macro GAN chip</b> (branch <code>experimental/gan-full-flow</code>, paper <code>Papers/APIC_Paper_GAN</code>). That chip is too big for the ACV block, so the 8-macro chip was submitted instead, with a batch-1 host.</p>
<p>Batching needed no hardware change. Each image keeps its own scaling constants, so all four images are bit-identical to computing each alone. Lane 0 reproduces the committed seed-4 image exactly.</p>
</div>
<div>
<h2>CEN: the old wiring would not have computed</h2>
<div class="scroll"><table>
<tr><th>SRAM wiring</th><th>Project model (now strict)</th><th>Vendor model</th></tr>
<tr><td>Old: CEN tied low</td><td class="bad">FAIL, refuses access</td><td class="bad">"CEN is not reset, memory is not operational" &times;8, wrong results</td></tr>
<tr><td>New: CEN low only when used</td><td class="ok">PASS, 4 goldens</td><td class="ok">"memory is operational" &times;8, 4 goldens</td></tr>
</table></div>
<p>The datasheet says CEN must be high before the first cycle; the vendor model enforces it. Side effect: the eight SRAMs no longer burn their read energy on every clock (135 of 146&nbsp;mW). The SRAM CEN pins now need about 2&nbsp;ns of hold repair, which the flow already does for the address pins.</p>
</div>
</div></section>

<section class="band"><div class="wrap cols">
<div>
<h2>Secondary ESD: the organizers' cell is clean and costs 81&nbsp;ps</h2>
<p>Found in the chipathon repo: <code>resources/Analog/secondary_ESD_m2.gds</code> (and <code>_m3</code>), schematics <code>io_secondary_3p3/5p0</code> and test benches in <code>examples/pads_simulation</code>. The GDS cell is <code>io_secondary_5p0</code>: a 90.6&nbsp;&Omega; poly resistor plus 400&nbsp;&micro;m&sup2; diodes to each rail (6&nbsp;V devices), 79.5 &times; 75.7&nbsp;&micro;m.</p>
<div class="scroll"><table>
<tr><th>Check</th><th>Result</th></tr>
<tr><td>KLayout foundry deck on the Metal2 cell</td><td class="ok">0 violations</td></tr>
<tr><td>Extraction vs its schematic</td><td>matches; resistor drawn 40&times;10&nbsp;&micro;m (schematic 16&times;4, same 0.25 squares)</td></tr>
<tr><td>In front of the receiver, 200&nbsp;Mb/s, tt</td><td>delay +81&nbsp;ps on both edges, no duty-cycle change</td></tr>
<tr><td>&plusmn;10&nbsp;V through 1&nbsp;k&Omega; (their own test)</td><td>receiver's small diodes carry 0.27&nbsp;mA instead of 5.0&nbsp;mA</td></tr>
<tr><td>Leakage, 125&deg;C, 3.6&nbsp;V</td><td>0.25&nbsp;nA (limit 20&nbsp;&micro;A)</td></tr>
</table></div>
</div>
<div>
<h3>Recommendation</h3>
<p>Add six instances (one per LVDS pad, about 36k&nbsp;&micro;m&sup2;) between the pads and the receiver during the re-harden; keep the receiver's own stage as the inner one. The receiver macro stays untouched. The organizers asked teams to add this cell.</p>
<p class="note">The cell includes its own 90&nbsp;&Omega; resistor: that is part of their ESD structure, not a new resistor in the receiver. Use the Metal2 GDS: the Metal3 one has no pin labels and a top-cell name with <code>$</code> characters that breaks the DRC script.</p>
<h3>Paperwork</h3>
<p><b>Export control:</b> seven answers updated (LVDS link, 1.620&nbsp;mm block, power bound). Your signature image is removed from the new copy, because the text changed after you signed; the signed original is untouched. <b>W12:</b> closed. <b>Netlist:</b> powered netlist matched by LVS, hash <code>7786fe89&hellip;</code>.</p>
</div>
</div></section>

<section class="band"><div class="wrap">
<h2>Regression: {npass} of {nall} checks pass</h2>
<div class="scroll"><table>
<tr><th>Id</th><th>Check</th><th>Expected</th><th>Actual</th><th>Verdict</th></tr>
{reg_rows}
</table></div>
<p class="note">RTL only: the committed netlist is still the Mode A layout, so gate-level runs wait for the re-harden. Script: <code>scripts/regression.sh</code>; table: <code>data/regression.tsv</code>.</p>
</div></section>

<section class="band"><div class="wrap cols">
<div>
<h2>Next: the re-harden, on your go-ahead</h2>
<p>The flow configuration already lists the new RTL and the two-clock constraints. The run would:</p>
<p>1. Harden with LibreLane and check that a clock tree is built from the receiver's LCLK pin.<br>2. Repair hold on the SRAM CEN pins and the DDR inputs; read slack at 100&nbsp;MHz LCLK.<br>3. Optionally add the six ESD cells.<br>4. Sign off DRC, LVS, antenna and STA, then gate-level simulate the Mode B and batch-4 tests.<br>5. Export the GDS and both netlists from the same run.</p>
</div>
<div>
<h3>Decisions for you</h3>
<p>1. Go ahead with the re-harden?<br>2. Add the organizers' ESD cells?<br>3. Review and re-sign the export form.<br>4. Push: <code>main-lvds</code> (Mode A, now with the netlist and paperwork fixes) stays the fallback until Mode B is signed off.</p>
<h3>Plain-language terms</h3>
<dl>
<dt>Forwarded clock</dt><dd>The host sends its clock beside the data, so both arrive with the same delay.</dd>
<dt>DDR</dt><dd>Double data rate: a bit on the rising and on the falling edge.</dd>
<dt>FIFO</dt><dd>A small queue between two clocks; Gray code makes its counters safe to read across.</dd>
<dt>CEN</dt><dd>The SRAM's enable pin, active low.</dd>
<dt>CRC-8</dt><dd>A check byte that reveals corrupted frames.</dd>
<dt>Secondary ESD</dt><dd>A resistor and diodes next to the receiver input that clip static discharge the pad's own diodes let through.</dd>
<dt>k-induction, PDR</dt><dd>Two ways a formal tool proves a property for every possible input sequence.</dd>
</dl>
</div>
</div></section>
"""
open(f"{V}/report/index.html", "w").write(page)
print("wrote", f"{V}/report/index.html", f"({npass}/{nall} regression rows pass)")

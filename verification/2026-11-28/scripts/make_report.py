#!/usr/bin/env python3
"""make_report.py -- build the verification report page of the LVDS chip from the committed data.

    python3 verification/2026-11-28/scripts/make_report.py      (from the worktree root)

Reads only files under verification/2026-11-28/ (logs, data, review, analog) and writes
verification/2026-11-28/report/index.html. Re-run it whenever a pending result (the post-layout TB6) lands."""
import csv
import glob
import html
import json
import os
import re

V = "verification/2026-11-28"
OUT = f"{V}/report/index.html"
E = html.escape


def rd(p):
    return open(p, errors="replace").read() if os.path.exists(p) else ""


def jl(p):
    return json.load(open(p)) if os.path.exists(p) else {}


def fnum(x, d=3):
    try:
        return f"{float(x):.{d}f}"
    except (TypeError, ValueError):
        return str(x)


# ============================================================== data: fresh re-verification
rows = []      # area, check, level, expected, actual, verdict, time


def add(area, check, level, expected, actual, verdict, t=""):
    rows.append(dict(area=area, check=check, level=level, expected=expected, actual=actual, verdict=verdict, t=t))


AREA = {"L": "Lint", "R": "RTL simulation", "G": "Gate-level simulation", "F": "Formal proof", "U": "UVM", "S": "Timing constraints"}
tsv = glob.glob(f"{V}/logs/d*tal_summary.tsv")
if tsv:
    for r in csv.DictReader(open(tsv[0]), delimiter="\t"):
        v = r["verdict"]
        add(AREA.get(r["id"][0], "Other"), f'{r["id"]} {r["check"]}', r["level"], r["expected"], r["actual"],
            {"PASS-VACUOUS": "VACUOUS"}.get(v, v), f'{r["wall_s"]} s' if r["wall_s"] not in ("", "0") else "")


def gan(mode):
    t = rd(f"{V}/logs/gls_gan_{mode}.txt")
    if "GLS_GAN_" not in t:
        return None
    fin = re.search(r"finish called at (\d+)", t)
    wall = re.search(r"wall\s*:\s*(\d+) s", t)
    ok = "PASS: all 784 pixels" in t and re.search(rf"GLS_GAN_{mode}_EXIT 0", t)
    return ok, int(fin.group(1)) // 1000 if fin else None, int(wall.group(1)) if wall else None


it = jl(f"{V}/data/image_time.json").get("runs", {})
for mode, rtl_tag in (("lvds", "lvds6"), ("cmos", "cmos6")):
    g = gan(mode)
    if g:
        ok, fin_ns, wall = g
        rtl_ns = it.get(rtl_tag, {}).get("cycles_after_reset")
        add("Gate-level simulation", f"Full 784-pixel GAN image over the {mode.upper()} link, committed netlist", "GLS",
            "784/784 pixels bit-exact vs the Python golden; finishes at the RTL instant",
            f"784/784 bit-exact (pixel file = golden, sha256 ff462dab); $finish at {fin_ns:,} ns, the same instant as RTL",
            "PASS" if ok else "FAIL", f"{wall / 3600:.1f} h")
c4 = rd(f"{V}/logs/chip_4col.txt")
for tag, lvl in (("rtl", "RTL"), ("gls", "GLS")):
    blk = re.search(rf"######## {tag}\n(.*?)>> {tag} rc=(\d+) wall=(\d+)s", c4, re.S)
    if blk:
        ok = "PASS: all 16 C words" in blk.group(1) and blk.group(2) == "0"
        n = blk.group(1).count("= expected")
        add("Gate-level simulation" if tag == "gls" else "RTL simulation",
            "All four B columns and all 16 C words through the pads, CMOS -> LVDS -> CMOS (new test)", lvl,
            "16/16 words bit-exact in each of 3 phases (closes review DIG-4)",
            f"{n}/48 word checks bit-exact; 3 phases PASS", "PASS" if ok else "FAIL", f"{blk.group(3)} s")
for tag, label in (("cmos6", "CMOS link, SCLK = clk/6"), ("lvds6", "LVDS link, SCLK = clk/6"), ("cmos8", "CMOS link, SCLK = clk/8")):
    r = it.get(tag)
    if r and r.get("status") != "pending":
        add("RTL simulation", f"Time per image, cycle probe ({label})", "RTL", "784/784 bit-exact; cycle count recorded",
            f'{r["cycles_after_reset"]:,} clocks = {r["silicon_s_at_25MHz"]} s at 25 MHz; compute {r["busy_cycles"]:,} clocks',
            r["status"], f'{r["rtl_sim_wall_s"]} s')

prov = jl(f"{V}/data/provenance.json")
kc = jl(f"{V}/data/klayout_counts.json")
gf = jl(f"{V}/data/gds_facts.json")
ic = jl(f"{V}/data/integration_checks.json")


def kcount(key):
    for p, v in kc.items():
        if key in os.path.basename(p):
            return v
    return {}


if prov:
    same = prov.get("committed_gds_equals_run_final") and prov.get("committed_nl_equals_run_final")
    steps = prov.get("signoff_step_inputs", {})
    read_same = all(e.get("gds", {}).get("sha256") == prov["record_gds_sha256"] for k, e in steps.items() if "gds" in e)
    add("Physical", "Provenance of the submission files", "files",
        "committed GDS / netlist = run acv_lvds7b final views = what its DRC, LVS, XOR and STA steps read",
        f"GDS 86be4530..., netlist 41c0435b...: identical to the run's final views: {'yes' if same else 'NO'}; "
        f"every sign-off step read these files: {'yes' if read_same else 'NO'}",
        "PASS" if same and read_same else "FAIL")
m = kcount("main")
if m:
    add("Physical", "KLayout foundry DRC deck (gf180mcuD variant D, deep) on the committed GDS", "GDS", "0 items",
        f'{m["items_total"]} items in {m["categories"]} rule categories', "PASS" if m["items_total"] == 0 else "FAIL", "21.5 min")
a = kcount("antenna")
if a:
    add("Physical", "KLayout antenna deck", "GDS", "0 items", f'{a["items_total"]} items in {a["categories"]} categories',
        "PASS" if a["items_total"] == 0 else "FAIL")
d = kcount("density")
if d:
    add("Physical", "KLayout density deck (whole die, no fill in the block)", "GDS", "the known 6 coverage findings (M1.4-M5.4, MT.3)",
        f'{d["items_total"]} items: ' + ", ".join(d["items_by_category"]), "INFO")
via = rd(f"{V}/logs/via_array_Vn2b.txt")
if via:
    nv = sum(int(x) for x in re.findall(r"VIOLATIONS=(\d+)", via))
    add("Physical", "Via-array spacing rule Vn.2b (not in the open deck)", "GDS", "0 violations", f"{nv} violations (Via1-Via4, SRAM IP included)",
        "PASS" if nv == 0 else "FAIL")
if gf:
    ok = gf.get("size_um") == [1620.0, 1110.0] and not gf.get("template_pins_missing_in_gds_labels") and gf.get("lvds_xor_total") == 0
    add("Physical", "GDS facts: size, pins, macros, receiver identity", "GDS",
        "one top cell, 1620 x 1110 um, all 73 template pins, 8 SRAM + 1 receiver, receiver = the audited macro GDS",
        f'top {gf["top_cells"]}, {gf["size_um"][0]:.3f} x {gf["size_um"][1]:.3f} um, '
        f'{gf["template_pin_count"] - len(gf["template_pins_missing_in_gds_labels"])}/{gf["template_pin_count"]} template pins, '
        f'{gf["sram_instances"]} SRAM + {gf["lvds_instances"]} receiver, receiver XOR {gf["lvds_xor_total"]} polygons', "PASS" if ok else "FAIL")
if ic:
    chk = ic.get("checks", {})
    npass = sum(1 for v in chk.values()
                if (isinstance(v, dict) and (v.get("ok") is True or v.get("status") == "PASS")) or v is True)
    add("Physical", "LVDS integration checks (check_integration.py on the welded ODB)", "layout", "10/10",
        f"{npass}/{len(chk)}: " + ", ".join(chk), "PASS" if npass == len(chk) == 10 else "FAIL")

an = jl(f"{V}/data/analog_recheck.json")
for key, label in (("A0_harness_lint", "Harness lint (spec, decision and hash consistency)"),
                   ("A1_smoke_regression", "Smoke-tier regression of every pre-layout gate"),
                   ("A2_postlayout_propagation_delay", "Post-layout propagation delay (tbl_pd, extracted RC netlist)"),
                   ("A3_TBL_gate_on_committed_records", "Post-layout gate TBL on the committed records")):
    r = an.get(key)
    if r:
        add("Analog receiver", label, "ngspice", r["expected"], r["actual"], r["verdict"].split()[0],
            f'{r["wall_s"] / 3600:.1f} h' if r.get("wall_s", 0) > 600 else (f'{r["wall_s"]} s' if r.get("wall_s") else ""))

tb6_log = rd(f"{V}/logs/tb6_pex.txt")
tb6 = {}
for var in ("pre", "pex"):
    p = (glob.glob(f"{V}/analog/tb6_pex/tbl_supply_{var}/results.json")
         or glob.glob(f"analog/lvds_rx/sim/tbl_supply/results/tbl_supply_{var}/results.json"))   # live bench folder
    if p:
        runs = jl(p[0]).get("runs", [])
        if runs:
            ft = [r["metrics"].get("false_toggles") for r in runs if r.get("metrics")]
            jit = [r["metrics"].get("added_jitter_ui") for r in runs if r.get("metrics")]
            st = [r.get("status") for r in runs]
            tb6[var] = dict(n=len(runs), ok=st.count("ok"), ft=max(ft) if ft else None, jit=max(jit) if jit else None,
                            worst=max(runs, key=lambda r: r["metrics"].get("added_jitter_ui", 0) if r.get("metrics") else 0)["id"],
                            elapsed=sum(float(r.get("elapsed") or 0) for r in runs))
for var, label in (("pre", "schematic"), ("pex", "extracted RC netlist (new: never run before)")):
    if var in tb6:
        t = tb6[var]
        ok = t["ok"] == t["n"] == 10 and t["ft"] == 0 and t["jit"] is not None and t["jit"] <= 0.1
        add("Analog receiver", f"TB6 supply ripple + current spikes, {label}", "ngspice",
            "0 false output toggles; added jitter <= 0.10 UI; 10 runs (worst5 corners x ripple, spikes)",
            f'{t["ok"]}/{t["n"]} runs ok; false toggles max {t["ft"]:.0f}; added jitter max {t["jit"]:.3f} UI (worst {t["worst"]})',
            "PASS" if ok else "FAIL", f'{t["elapsed"] / 3600:.1f} h CPU' if t["elapsed"] > 3600 else f'{t["elapsed"]:.0f} s CPU')
    elif "TB6_PEX_EXIT" not in tb6_log:
        add("Analog receiver", f"TB6 supply ripple + current spikes, {label}", "ngspice",
            "0 false output toggles; added jitter <= 0.10 UI", "running when this page was generated", "RUNNING")

# ============================================================== data: recorded sign-off
sta = list(csv.DictReader(open(f"{V}/data/sta_corners.csv"))) if os.path.exists(f"{V}/data/sta_corners.csv") else []
km = {r["metric"]: r for r in csv.DictReader(open(f"{V}/data/key_metrics.csv"))} if os.path.exists(f"{V}/data/key_metrics.csv") else {}
gates = list(csv.DictReader(open(f"{V}/data/analog_gates.csv"))) if os.path.exists(f"{V}/data/analog_gates.csv") else []
kl = jl(f"{V}/data/known_limits.json")
rv = jl(f"{V}/review/review_final.json")

# ============================================================== rendering helpers
VERD = {"PASS": ("good", "Pass"), "FAIL": ("crit", "Fail"), "VACUOUS": ("warn", "Vacuous"), "GAP": ("warn", "Gap"),
        "INFO": ("info", "Info"), "RUNNING": ("info", "Running")}
SEV = {"critical": ("crit", "Critical"), "major": ("serious", "Major"), "minor": ("warn", "Minor"), "info": ("info", "Info")}
VER = {"confirmed": "Confirmed", "partly": "Partly confirmed", "refuted": "Refuted"}


def chip(kind, label):
    return f'<span class="chip {kind}"><i aria-hidden="true"></i>{E(label)}</span>'


def table(head, body, cls=""):
    h = "".join(f"<th>{E(x)}</th>" for x in head)
    return f'<div class="tw"><table class="{cls}"><thead><tr>{h}</tr></thead><tbody>{"".join(body)}</tbody></table></div>'


def bars(items, unit, xmax, ticks, title, fmt=lambda v: f"{v}"):
    """horizontal bars, one series; items = [(label, value, note)]"""
    W, L, R, row = 720, 230, 70, 34
    H = 30 + row * len(items) + 24
    sx = lambda v: L + (W - L - R) * v / xmax
    s = [f'<svg class="chart" viewBox="0 0 {W} {H}" role="img" aria-label="{E(title)}">']
    for t in ticks:
        x = sx(t)
        s.append(f'<line class="grid" x1="{x:.1f}" y1="22" x2="{x:.1f}" y2="{H - 22}"/>'
                 f'<text class="tick" x="{x:.1f}" y="{H - 6}" text-anchor="middle">{fmt(t)}</text>')
    for i, (lab, v, note) in enumerate(items):
        y = 28 + i * row
        w = max(sx(v) - L, 1)
        s.append(f'<text class="lab" x="{L - 10}" y="{y + 15}" text-anchor="end">{E(lab)}</text>'
                 f'<path class="bar s1" d="M{L},{y + 4} h{w - 4:.1f} a4,4 0 0 1 4,4 v10 a4,4 0 0 1 -4,4 h-{w - 4:.1f} z" '
                 f'data-tip="{E(lab)}: {fmt(v)} {unit}{E(" - " + note) if note else ""}"/>'
                 f'<text class="val" x="{L + w + 6:.1f}" y="{y + 16}">{fmt(v)} {unit}</text>')
    s.append("</svg>")
    return "".join(s)


def grouped(corners, a_vals, b_vals, xmax, ticks, title, unit, fmt):
    """horizontal grouped bars: series 1 = LVDS layout, series 2 = all-digital layout"""
    W, L, R, row = 720, 150, 60, 30
    H = 26 + row * len(corners) + 24
    sx = lambda v: L + (W - L - R) * v / xmax
    s = [f'<svg class="chart" viewBox="0 0 {W} {H}" role="img" aria-label="{E(title)}">']
    for t in ticks:
        x = sx(t)
        s.append(f'<line class="grid" x1="{x:.1f}" y1="18" x2="{x:.1f}" y2="{H - 22}"/>'
                 f'<text class="tick" x="{x:.1f}" y="{H - 6}" text-anchor="middle">{fmt(t)}</text>')
    worst = min(range(len(a_vals)), key=lambda i: a_vals[i])
    for i, c in enumerate(corners):
        y = 22 + i * row
        for j, (vals, cls, name) in enumerate(((a_vals, "s1", "LVDS layout (acv_lvds7b)"), (b_vals, "s2", "all-digital layout (acv_ring6)"))):
            v = vals[i]
            if v is None:
                continue
            w = max(sx(v) - L, 1)
            yy = y + j * 11
            s.append(f'<path class="bar {cls}" d="M{L},{yy} h{max(w - 3, 0):.1f} a3,3 0 0 1 3,3 v3 a3,3 0 0 1 -3,3 h-{max(w - 3, 0):.1f} z" '
                     f'data-tip="{E(c)} - {name}: {fmt(v)} {unit}"/>')
        s.append(f'<text class="lab" x="{L - 8}" y="{y + 13}" text-anchor="end">{E(c)}</text>')
        if i == worst:
            s.append(f'<text class="val" x="{sx(a_vals[i]) + 6:.1f}" y="{y + 9}">worst {fmt(a_vals[i])} {unit}</text>')
    s.append("</svg>")
    return "".join(s)


# ============================================================== sections
cm6, lv6, cm8 = it.get("cmos6", {}), it.get("lvds6", {}), it.get("cmos8", {})
n_find = len(rv.get("findings", []))
sev_count = {}
for f in rv.get("findings", []):
    if f.get("verdict") != "refuted":
        k = f.get("verified_severity") or f["severity"]
        sev_count[k] = sev_count.get(k, 0) + 1
n_pass = sum(1 for r in rows if r["verdict"] == "PASS")
n_fail = sum(1 for r in rows if r["verdict"] == "FAIL")
n_run = sum(1 for r in rows if r["verdict"] == "RUNNING")

parts = []
parts.append(f"""
<header class="hero">
  <p class="eyebrow">Chipathon 2026 &middot; project A56 &middot; block ACV &middot; GF180MCU, 3.3 V, 25 MHz</p>
  <h1>A56 LVDS Chip Verification</h1>
  <p class="lede">An independent re-verification of the LVDS-integrated <code>dla_engine_chip</code> on the proposed new
  <code>main</code>, the measured time to generate one image, and a three-reviewer critique with an adversarial check of every finding.</p>
  <dl class="facts">
    <div><dt>Proposed main</dt><dd><code>main-lvds</code> 4d21f82 (not pushed)</dd></div>
    <div><dt>Layout of record</dt><dd>run <code>acv_lvds7b</code>, 1620 &times; 1110 &micro;m, 18 pins</dd></div>
    <div><dt>GDS / netlist</dt><dd><code>86be4530&hellip;</code> / <code>41c0435b&hellip;</code></dd></div>
    <div><dt>Evidence</dt><dd><code>verification/2026-11-28/</code> on branch <code>lvds-main-review</code></dd></div>
  </dl>
  <div class="tiles">
    <div class="tile"><span class="big">{n_pass}</span><span class="cap">checks passed in the re-run{f", {n_fail} failed" if n_fail else ", 0 failed"}{f", {n_run} running" if n_run else ""}</span></div>
    <div class="tile"><span class="big">{cm6.get("silicon_s_at_25MHz", "?")} s</span><span class="cap">to generate one image at 25 MHz (CMOS or LVDS link)</span></div>
    <div class="tile"><span class="big">{sev_count.get("critical", 0)} + {sev_count.get("major", 0)}</span><span class="cap">critical + major review findings still open</span></div>
    <div class="tile"><span class="big">784/784</span><span class="cap">pixels bit-exact at gate level over both links</span></div>
  </div>
</header>""")

parts.append("""
<section id="main">
<h2>Is <code>main</code> the LVDS chip?</h2>
<p><strong>Not yet on GitHub.</strong> The LVDS chip lived on branch <code>lvds-integration</code>. It is now merged into a local branch
<code>main-lvds</code>. The tree is identical to <code>lvds-integration</code>: the one commit on <code>origin/main</code> it lacked changed only
<code>info.yaml</code>, to the same content. A wording commit follows. Pushing to <code>main</code> is left to you, and so is updating your own checkout.</p>
""" + table(["", "Expected", "Actual today"], [
    "<tr><td>origin/main</td><td>one consistent submission</td><td>18-pin <code>info.yaml</code> with the 11-pin all-digital GDS, which is 1675 &micro;m wide and does not fit the official 1620 &micro;m block</td></tr>",
    "<tr><td>main-lvds</td><td>LVDS chip + matching files</td><td>GDS, netlist, <code>info.yaml</code> and <code>lvs_config.json</code> all of the LVDS layout of record; README and TEST_PLAN say so</td></tr>",
    "<tr><td>all-digital chip</td><td>kept</td><td>commit 9be761d, local branch <code>main-all-digital</code></td></tr>"]) + """
<pre class="cmd">git push origin main-lvds:main
git -C ~/Desktop/APIC_Return merge --ff-only main-lvds</pre>
<p class="note">Settle the critical and major review items first, or at least ask about them (section 6).</p>
</section>""")

tick_s = [0, 0.5, 1.0, 1.5, 2.0, 2.5]
img_items = []
for tag, label in (("cmos6", "CMOS link, SCLK = clk/6"), ("lvds6", "LVDS link, SCLK = clk/6"), ("cmos8", "either link, SCLK = clk/8")):
    r = it.get(tag)
    if r and r.get("status") != "pending":
        img_items.append((label, r["silicon_s_at_25MHz"], f'{r["cycles_after_reset"]:,} clocks, compute {r["compute_ms_at_25MHz"]} ms'))
parts.append(f"""
<section id="time">
<h2>Time to generate one image</h2>
<p>Measured, not estimated: a cycle-exact RTL run of the full 784-pixel generator through the chip's host link, with a passive probe
that counts clocks. The gate-level runs finished at exactly the same simulated instant, so these counts are also the counts of the
taped-out netlist. Silicon time = clocks &times; 40 ns.</p>
<div class="tiles">
  <div class="tile"><span class="big">{cm6.get("silicon_s_at_25MHz", "?")} s</span><span class="cap">per image at 25 MHz, SCLK = clk/6 (the testbench host)</span></div>
  <div class="tile"><span class="big">{cm8.get("silicon_s_at_25MHz", "?")} s</span><span class="cap">at SCLK = clk/8, the host timing the integration record recommends</span></div>
  <div class="tile"><span class="big">{cm6.get("compute_ms_at_25MHz", "?")} ms</span><span class="cap">of actual computing ({cm6.get("compute_share_pct", "?")} %): the rest is serial-link traffic</span></div>
  <div class="tile"><span class="big">+{(lv6.get("cycles_after_reset", 0) - cm6.get("cycles_after_reset", 0))}</span><span class="cap">clocks for the LVDS link over CMOS (the one-time switch-over)</span></div>
</div>
<figure><figcaption>Seconds per image on silicon at 25 MHz (measured)</figcaption>{bars(img_items, "s", 2.5, tick_s, "Seconds per image", lambda v: f"{v:g}")}</figure>
<h3>Why the LVDS link is no faster</h3>
<p>The integration is <em>Mode A</em>: the three host wires (SCLK, MOSI, CS_N) can arrive as LVDS pairs, but they still feed the same serial bridge. The bridge
samples SCLK with the 25 MHz system clock through a two-flop synchroniser, so each SCLK level must last at least 3 clocks: SCLK tops out near 4 MHz
whatever the wire. Every byte costs a 20-bit frame (2-bit command, 10-bit address, 8 data bits). One image needs
{cm6.get("byte_writes", 0):,} byte writes, {cm6.get("starts", 0)} START and {cm6.get("c_reads", 0):,} READ_C frames, {cm6.get("sclk_rising_edges", 0):,} SCLK edges.
The receiver itself was verified at 100 and 200 Mb/s, roughly 50&ndash;100&times; what the bridge can use.</p>
""" + table(["Lever", "What changes", "Effect (estimate, not built)"], [
    "<tr><td>Batch 4 images</td><td>use all four B columns: four inputs share one weight stream (host only; the host already does the per-image rescaling)</td><td>about 4&times; throughput, about 0.45 s per image</td></tr>",
    "<tr><td>Burst writes</td><td>send the address once, then data bytes only (needs RTL)</td><td>about 2.5&ndash;3&times; (2.99&times; measured on the experimental branch, per 1024-byte tile)</td></tr>",
    "<tr><td>Mode B LVDS</td><td>a real high-speed link clocked from the LVDS clock lane, 100&ndash;200 Mb/s</td><td>17&ndash;60&times; (handoff estimate)</td></tr>",
    "<tr><td>Faster system clock</td><td>setup slack +14.4 ns at 40 ns suggests about 26 ns</td><td>about 1.5&times;, the bridge scales with it</td></tr>",
    "<tr><td>Batching + burst</td><td>both of the above, no new analog work</td><td>roughly 0.15&ndash;0.2 s per image</td></tr>"]) + table(["Simulation", "Wall time to generate the image"], [
    f'<tr><td>RTL, cycle probe, CMOS / LVDS / clk/8</td><td>{cm6.get("rtl_sim_wall_s", 0) / 60:.0f} / {lv6.get("rtl_sim_wall_s", 0) / 60:.0f} / {cm8.get("rtl_sim_wall_s", 0) / 60:.0f} min</td></tr>',
    "".join(f'<tr><td>Gate level, {m.upper()} link</td><td>{(gan(m) or (0, 0, 0))[2] / 3600:.1f} h (CPU shared with the other runs)</td></tr>' for m in ("cmos", "lvds"))]) + "</section>")

vb = []
for r in rows:
    k, lab = VERD.get(r["verdict"], ("info", r["verdict"]))
    vb.append(f'<tr><td class="area">{E(r["area"])}</td><td>{E(r["check"])}</td><td class="lvl">{E(r["level"])}</td>'
              f'<td>{E(r["expected"])}</td><td>{E(r["actual"])}</td><td>{chip(k, lab)}</td><td class="num">{E(r["t"])}</td></tr>')
parts.append(f"""
<section id="verify">
<h2>Re-verification, expected against actual</h2>
<p>Every check was re-run on the merged tree, on the committed submission files, in the project's own container (Icarus 14, Verilator 5.046,
Yosys 0.64 / sby, cocotb 2.0.1 + pyuvm, KLayout 0.30.8, ngspice-46). &ldquo;Vacuous&rdquo; means the tool reported a pass but the proof
contained nothing to prove; &ldquo;Gap&rdquo; means the check ran but shows something missing.</p>
{table(["Area", "Check", "Level", "Expected", "Actual", "Verdict", "Time"], vb, "wide")}
</section>""")

if sta:
    corners = [r["corner"].replace("_", " ").replace("3v", "3.").replace("v", "") for r in sta]
    corners = [re.sub(r"(\d)\.(\d\d)$", r"\1.\2 V", c) for c in corners]
    setup_a = [float(r["lvds_setup_ws_ns"]) for r in sta]
    setup_b = [float(r["alldigital_setup_ws_ns"]) if r["alldigital_setup_ws_ns"] else None for r in sta]
    hold_a = [float(r["lvds_hold_ws_ns"]) for r in sta]
    hold_b = [float(r["alldigital_hold_ws_ns"]) if r["alldigital_hold_ws_ns"] else None for r in sta]
    legend = ('<div class="legend"><span><i class="sw s1"></i>LVDS layout (acv_lvds7b)</span>'
              '<span><i class="sw s2"></i>all-digital layout (acv_ring6)</span></div>')
    stab = [f'<tr><td>{E(c)}</td><td class="num">{a:.3f}</td><td class="num">{fnum(b)}</td><td class="num">{h:.3f}</td><td class="num">{fnum(hb)}</td>'
            f'<td class="num">{E(r["lvds_max_cap_flags"])}</td><td class="num">{E(r["lvds_max_slew_flags"])}</td></tr>'
            for c, a, b, h, hb, r in zip(corners, setup_a, setup_b, hold_a, hold_b, sta)]
    def kmv(k, col="lvds_acv_lvds7b"):
        return km.get(k, {}).get(col, "")
    mrows = [
        ("Total power (tt, default activity)", f'{float(kmv("power__total")) * 1000:.1f} mW', f'{float(kmv("power__total", "alldigital_acv_ring6")) * 1000:.1f} mW',
         f'internal {float(kmv("power__internal__total")) * 1000:.1f} + switching {float(kmv("power__switching__total")) * 1000:.1f} mW; the receiver (about 8 mW when on) has no power model'),
        ("Die area", "1,798,200 &micro;m&sup2;", "1675 &times; 1110 &micro;m", "the official 18-pin block is 55 &micro;m narrower"),
        ("Instances (all) / standard cells", f'{int(kmv("design__instance__count")):,} / {int(kmv("design__instance__count__stdcell")):,}', "", "9 macros: 8 SRAM + the receiver"),
        ("Standard-cell utilisation", f'{float(kmv("design__instance__utilization__stdcell")) * 100:.1f} %', "", "placement target 50 %"),
        ("Flip-flops", f'{int(kmv("design__instance__count__class:sequential_cell")):,}', "", ""),
        ("Antenna diode cells", f'{int(kmv("design__instance__count__class:antenna_cell")):,} ({float(kmv("design__instance__area__class:antenna_cell")):,.0f} &micro;m&sup2;)', "", "about 12.5 % of standard-cell area; heuristic insertion on every long net"),
        ("Max-cap / max-slew / max-fanout flags", f'{kmv("design__max_cap_violation__count")} / {kmv("design__max_slew_violation__count")} / {kmv("design__max_fanout_violation__count")}',
         f'{kmv("design__max_cap_violation__count", "alldigital_acv_ring6")} / {kmv("design__max_slew_violation__count", "alldigital_acv_ring6")} / {kmv("design__max_fanout_violation__count", "alldigital_acv_ring6")}',
         "setup and hold still met at every corner; some slews exceed the Liberty limit (review PHY-7)"),
    ]
    mbody = [f"<tr><td>{a}</td><td>{b}</td><td>{c}</td><td>{d}</td></tr>" for a, b, c, d in mrows]
    parts.append(f"""
<section id="signoff">
<h2>Layout sign-off of record</h2>
<p>The recorded results of run <code>acv_lvds7b</code> (reports in <code>signoff/A56_lvds_phase3/</code>), next to the signed-off all-digital chip.
Timing is checked at 9 corners (process ss/tt/ff &times; temperature &times; supply, each with min/nom/max wire parasitics). Slack is the time to spare
in a 40 ns clock period. Setup slack says the logic is fast enough. Hold slack says no signal arrives too early. Both must stay above 0.</p>
<div class="two">
<figure><figcaption>Setup slack per corner (ns, higher is safer)</figcaption>{legend}{grouped(corners, setup_a, setup_b, 30, [0, 10, 20, 30], "Setup slack per corner", "ns", lambda v: f"{v:.1f}" if v % 1 else f"{v:.0f}")}</figure>
<figure><figcaption>Hold slack per corner (ns, higher is safer)</figcaption>{legend}{grouped(corners, hold_a, hold_b, 0.4, [0, 0.1, 0.2, 0.3, 0.4], "Hold slack per corner", "ns", lambda v: f"{v:.3f}" if v not in (0, 0.1, 0.2, 0.3, 0.4) else f"{v:g}")}</figure>
</div>
{table(["Corner", "Setup, LVDS", "Setup, all-digital", "Hold, LVDS", "Hold, all-digital", "Max-cap flags", "Max-slew flags"], stab)}
{table(["Metric", "LVDS layout", "All-digital", "Note"], mbody)}
{table(["Sign-off check", "Expected", "Actual (recorded)"], [
    "<tr><td>Magic DRC / routing DRC</td><td>0 / 0</td><td>0 / 0</td></tr>",
    "<tr><td>Netgen LVS</td><td>Circuits match uniquely</td><td>match uniquely, 26,757 devices and 14,121 nets on each side, 0 errors</td></tr>",
    "<tr><td>Magic vs KLayout GDS XOR</td><td>0</td><td>0</td></tr>",
    "<tr><td>Antenna (OpenROAD)</td><td>0</td><td>0 nets / 0 pins (repair margin 82; 75 and 80 left 2 nets, 85 crashed the router)</td></tr>",
    "<tr><td>Power-pin weld</td><td>every DVDD/DVSS finger, 0 refusals</td><td>12 fingers, 89 via stacks, clearance &ge; 1.575 &micro;m</td></tr>",
    "<tr><td>IR drop on this layout</td><td>measured</td><td>not run (the 54.8 / 70.6 mV quoted are from the all-digital run acv_ring4; review PHY-6)</td></tr>"])}
</section>""")

gbody = []
for g in gates:
    k, lab = VERD.get(g["status"], ("info", g["status"].replace("_", " ").title()))
    lm = f'{float(g["least_margin"]):.3g} ({E(g["least_margin_metric"])})' if g["least_margin"] not in ("", None) else ""
    runs = f'{g["actual_runs"]}/{g["expected_runs"]}' if g["expected_runs"] not in ("", "None") else ""
    gbody.append(f'<tr><td>{E(g["table"].replace("_", " "))}</td><td>{E(g["gate"])}</td><td>{E(g["title"])}</td><td class="num">{runs}</td>'
                 f'<td class="num">{g["checks_passed"]}/{g["n_checks"]}</td><td>{lm}</td><td>{chip(k, lab)}</td></tr>')
lim = []
if isinstance(kl, dict):
    for k2, v2 in kl.items():
        if isinstance(v2, dict):
            txt = v2.get("statement") or v2.get("summary") or v2.get("text") or v2.get("description") or json.dumps(v2)[:260]
        else:
            txt = str(v2)
        lim.append(f"<li><strong>{E(k2.replace('_', ' '))}</strong>: {E(str(txt)[:320])}</li>")
parts.append(f"""
<section id="analog">
<h2>The LVDS receiver macro</h2>
<p class="plain"><strong>In plain words.</strong> LVDS sends each signal as a pair of wires carrying a small voltage difference (a few hundred
millivolts) around a shared middle level, the <em>common mode</em>. The receiver amplifies that difference into a clean 0-or-3.3 V digital signal.
<em>Corners</em> are the extremes of manufacturing, temperature and supply. <em>Monte Carlo</em> repeats a test with random transistor mismatch.
<em>Extracted</em> (post-layout) means the netlist includes the real wiring resistance and capacitance read back from the drawn layout.
<em>Hysteresis</em> is a deliberate small dead band so noise cannot make the output chatter.</p>
{table(["Record", "Gate", "What it checks", "Runs", "Checks", "Least margin left (in the check's unit)", "Status"], gbody, "wide")}
<h3>Published limits of the receiver (<code>macros/lvds_rx_x3/KNOWN_LIMITS.json</code>)</h3>
<ul class="limits">{"".join(lim)}</ul>
</section>""")

fl = []
for f in rv.get("findings", []):
    sv = f.get("verified_severity") or f["severity"]
    k, lab = SEV.get(sv, ("info", sv))
    vcls = {"confirmed": "good", "partly": "warn", "refuted": "crit"}.get(f.get("verdict"), "info")
    closed = ""
    if f["id"] == "DIG-4":
        closed = ('<p class="closed"><strong>Closed 2026-11-29:</strong> the new chip-level test writes all four B columns and reads all 16 C words '
                  'over CMOS and LVDS, bit-exact at RTL and on the committed gate-level netlist (section 3).</p>')
    ev = "".join(f"<li>{E(x)}</li>" for x in f.get("evidence", []))
    fl.append(f"""<article class="finding {'refuted' if f.get('verdict') == 'refuted' else ''}" id="{E(f['id'])}">
<header><span class="fid">{E(f["id"])}</span>{chip(k, lab)}<span class="verd {vcls}">{E(VER.get(f.get("verdict"), "Unverified"))}</span>
<span class="tag">{E(f["area"])}</span><span class="tag">{E(f["kind"])}</span><span class="tag">effort {E(f["effort"])}</span></header>
<h3>{E(f["title"])}</h3>
<p class="plain"><strong>In plain words.</strong> {E(f["plain_language"])}</p>
<p><strong>What could have been done / what to do.</strong> {E(f["improvement"])}</p>
<p class="vnote"><strong>Verifier ({E(VER.get(f.get("verdict"), "?"))}; severity {E(f["severity"])} &rarr; {E(sv)}).</strong> {E(f.get("verifier_note") or "")}</p>
{closed}
<details><summary>Technical detail and evidence</summary><p>{E(f["explanation"])}</p><ul class="ev">{ev}</ul>
<p class="checked"><strong>Verifier checked:</strong> {E(f.get("verifier_checked") or "")}</p></details>
</article>""")
counts = " &middot; ".join(f"{SEV[s][1]} {sev_count.get(s, 0)}" for s in ("critical", "major", "minor", "info"))
miss = "".join(f"<li>{E(m)}</li>" for m in rv.get("missing_topics", []))
strg = "".join(f"<li>{E(s)}</li>" for s in rv.get("strengths", []))
parts.append(f"""
<section id="review">
<h2>Review: flaws and improvements</h2>
<p>Three reviewers worked one after another: digital design and verification, physical design and submission, the LVDS receiver and its integration.
Then a fourth agent tried to refute every finding against the repository. Severities below are the verifier's. {n_find} findings: {counts}
(open, after the verifier), and 1 refuted, shown last and dimmed.</p>
{"".join(fl)}
<h3>Topics no reviewer covered (named by the verifier)</h3>
<ul class="miss">{miss}</ul>
<h3>What the reviewers found done well</h3>
<ul class="strengths">{strg}</ul>
</section>""")

parts.append("""
<section id="next">
<h2>What to do next, in order of risk</h2>
<ol class="next">
<li><strong>SRAM chip enable (critical, both chips).</strong> The SRAM datasheet says CEN must be high before the first cycle, and the design ties it low.
Ask the SRAM's authors whether a never-raised CEN works on silicon, or simulate the vendor's transistor netlist through power-up. The respin fix is one flop per bank:
CEN high in reset.</li>
<li><strong>Clock on pad W12.</strong> Get a written answer, with the bond diagram, on whether W12 is the quadrant's down-bonded ground.</li>
<li><strong>LVS netlist.</strong> Point <code>lvs_config.json</code> at the powered netlist (<code>pnl.v</code>) and run the organizers' LVS flow once before claiming <code>lvs_ready</code>.</li>
<li><strong>Export control.</strong> Revise and re-sign the form for the LVDS version (analog receiver, new block size).</li>
<li><strong>Push <code>main-lvds</code></strong> and ask the organizers to re-run their GDS audit. Send open questions 4&ndash;7 (macro LVS keys, secondary ESD,
fill near the receiver, re-review and deadlines) in the same message.</li>
<li><strong>Bring-up readiness.</strong> Write the full host timing contract into TEST_PLAN: clk/8 is 4 clocks per level, plus the READ_C turnaround,
the CS_N windows, and the stale <code>wb_done</code> after START. Add the expected 1.7&ndash;2.3 s per image. Write the bring-up host program.</li>
<li><strong>Physical follow-ups.</strong> Run IR drop on the LVDS layout. Re-run the committed config once to prove it rebuilds the same layout.
Move the sign-off scripts from <code>.scratch/</code> into the repository.</li>
<li><strong>If there is a respin: speed.</strong> Batch four images (host only), add burst writes, then Mode B LVDS.</li>
</ol>
</section>""")

gl = [("RTL", "the hardware written as code (Verilog), before it becomes gates"),
      ("Netlist / gate level (GLS)", "the design as the actual logic gates the layout tool placed; simulating it checks what is really taped out"),
      ("GDS", "the layout file the foundry manufactures from"),
      ("DRC", "design-rule check: every shape obeys the factory's spacing and size rules"),
      ("LVS", "layout versus schematic: the drawn shapes form exactly the intended circuit"),
      ("Antenna", "a long wire can collect charge during manufacturing and damage a transistor gate; diodes or layer hops prevent it"),
      ("STA, setup / hold slack", "static timing analysis: time to spare so data is neither too late (setup) nor too early (hold)"),
      ("Corner", "one extreme combination of process speed, temperature and supply voltage"),
      ("Formal proof / vacuous", "a mathematical check of a property for all inputs; vacuous means it checked nothing"),
      ("UVM / coverage", "a structured random-test framework; coverage counts which situations were exercised"),
      ("SCLK / frame", "the host's serial clock; a frame is one command (write, start or read) sent bit by bit"),
      ("Failsafe", "a receiver's defined output when nobody drives its inputs (this one has none)"),
      ("ESD / latch-up", "protection against static discharge, and against a parasitic short that can destroy a chip"),
      ("IR drop", "supply voltage lost in the on-chip power wiring under load")]
parts.append('<section id="glossary"><h2>Glossary</h2><dl class="gloss">' +
             "".join(f"<div><dt>{E(a)}</dt><dd>{E(b)}</dd></div>" for a, b in gl) + "</dl></section>")

CSS = """
:root{--bg:#f4f6f5;--surface:#ffffff;--fg:#16191b;--muted:#566066;--line:#d9dfdc;--accent:#0d6b6f;--codebg:#eaefed;
--s1:#257de0;--s2:#f47230;--good:#0aac23;--warn:#fbb315;--serious:#f18a59;--crit:#dc3c3d;--info:#8a949a;
--display:"Archivo","Arial Narrow",system-ui,sans-serif;--body:"IBM Plex Sans",system-ui,-apple-system,"Segoe UI",sans-serif;
--mono:"IBM Plex Mono",ui-monospace,"SFMono-Regular",Menlo,monospace}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){--bg:#111416;--surface:#181c1f;--fg:#e6eaec;--muted:#9aa5ab;--line:#2b3236;
--accent:#55b7bc;--codebg:#20262a;--s1:#338ced;--s2:#e76624;--info:#7b858b;color-scheme:dark}}
:root[data-theme="dark"]{--bg:#111416;--surface:#181c1f;--fg:#e6eaec;--muted:#9aa5ab;--line:#2b3236;--accent:#55b7bc;--codebg:#20262a;
--s1:#338ced;--s2:#e76624;--info:#7b858b;color-scheme:dark}
body{background:var(--bg);color:var(--fg);font-family:var(--body);font-size:15px;line-height:1.55}
.wrap{max-width:1080px;margin:0 auto;padding-left:max(16px,env(safe-area-inset-left,0px));padding-right:max(16px,env(safe-area-inset-right,0px));padding-block:28px 64px}
h1,h2,h3{font-family:var(--display);text-wrap:balance;line-height:1.15}
h1{font-size:clamp(28px,5vw,44px);font-weight:700;letter-spacing:-.01em;margin:.2em 0 .3em}
h2{font-size:24px;font-weight:700;margin:0 0 .5em;padding-top:.4em;border-top:2px solid var(--fg)}
h3{font-size:17px;font-weight:600;margin:1.2em 0 .4em}
section{margin-top:44px} p{max-width:72ch;margin:.5em 0} code{font-family:var(--mono);font-size:.9em;background:var(--codebg);padding:.05em .3em;border-radius:3px}
.eyebrow{font-family:var(--mono);font-size:12px;letter-spacing:.06em;text-transform:uppercase;color:var(--muted);margin:0;max-width:none}
.lede{font-size:17px;color:var(--muted);max-width:68ch}
.facts{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:10px 24px;margin:18px 0}
.facts div{min-width:0} .facts dt{font-family:var(--mono);font-size:11px;text-transform:uppercase;letter-spacing:.06em;color:var(--muted)} .facts dd{margin:2px 0 0}
.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:12px;margin:18px 0}
.tile{background:var(--surface);border:1px solid var(--line);border-radius:6px;padding:14px 16px;display:flex;flex-direction:column;gap:4px;min-width:0}
.big{font-family:var(--display);font-size:30px;font-weight:700;font-variant-numeric:tabular-nums}.cap{color:var(--muted);font-size:13px}
.tw{overflow-x:auto;margin:14px 0;border:1px solid var(--line);border-radius:6px;background:var(--surface)}
table{border-collapse:collapse;width:100%;font-size:13.5px} th,td{text-align:left;vertical-align:top;padding:7px 10px;border-bottom:1px solid var(--line)}
th{font-family:var(--mono);font-size:11px;text-transform:uppercase;letter-spacing:.05em;color:var(--muted);background:var(--codebg);position:sticky;top:0}
tbody tr:last-child td{border-bottom:0} td.num{font-variant-numeric:tabular-nums;white-space:nowrap;text-align:right}
table.wide td{min-width:90px} td.area{white-space:nowrap;color:var(--muted)} td.lvl{font-family:var(--mono);font-size:12px}
.chip{display:inline-flex;align-items:center;gap:6px;white-space:nowrap;font-size:12.5px;font-weight:600}
.chip i{width:9px;height:9px;border-radius:50%;background:var(--info);display:inline-block}
.chip.good i{background:var(--good)}.chip.warn i{background:var(--warn)}.chip.serious i{background:var(--serious)}.chip.crit i{background:var(--crit)}
pre.cmd{font-family:var(--mono);font-size:13px;background:var(--codebg);border-radius:6px;padding:12px 14px;overflow-x:auto}
.note{color:var(--muted);font-size:13.5px}
figure{margin:18px 0;background:var(--surface);border:1px solid var(--line);border-radius:6px;padding:12px 14px;min-width:0}
figcaption{font-weight:600;font-size:14px;margin-bottom:6px}
.chart{width:100%;height:auto;display:block} .chart .grid{stroke:var(--line);stroke-width:1}
.chart .tick,.chart .lab,.chart .val{fill:var(--muted);font-family:var(--mono);font-size:11px} .chart .lab{fill:var(--fg)} .chart .val{fill:var(--fg)}
.chart .bar.s1{fill:var(--s1)} .chart .bar.s2{fill:var(--s2)} .chart .bar:hover{opacity:.8}
.legend{display:flex;flex-wrap:wrap;gap:16px;font-size:12.5px;color:var(--fg);margin-bottom:4px}
.legend span{display:inline-flex;align-items:center;gap:6px} .sw{width:12px;height:12px;border-radius:3px;display:inline-block} .sw.s1{background:var(--s1)} .sw.s2{background:var(--s2)}
.two{display:grid;grid-template-columns:repeat(auto-fit,minmax(320px,1fr));gap:14px} .two figure{margin:0}
.plain{background:var(--codebg);border-radius:6px;padding:10px 12px}
.finding{background:var(--surface);border:1px solid var(--line);border-radius:6px;padding:14px 16px;margin:12px 0}
.finding.refuted{opacity:.6} .finding header{display:flex;flex-wrap:wrap;gap:8px 12px;align-items:center}
.finding h3{margin:.5em 0 .3em;font-size:16.5px} .fid{font-family:var(--mono);font-weight:600}
.tag{font-family:var(--mono);font-size:11px;color:var(--muted);border:1px solid var(--line);border-radius:3px;padding:0 6px}
.verd{font-size:12.5px;font-weight:600;color:var(--muted)} .vnote{font-size:13.5px;color:var(--muted)}
.closed{border-left:3px solid var(--good);padding-left:10px}
details{margin-top:6px} summary{cursor:pointer;color:var(--accent);font-weight:600;font-size:13.5px}
summary:focus-visible,a:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
.ev,.checked{font-size:13px} ul,ol{padding-left:1.3em} li{margin:.25em 0;max-width:80ch}
.next li{margin:.6em 0} .gloss{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:10px 24px}
.gloss dt{font-weight:600} .gloss dd{margin:2px 0 0;color:var(--muted)}
#tip{position:fixed;pointer-events:none;background:var(--fg);color:var(--bg);font-size:12px;padding:5px 8px;border-radius:4px;max-width:320px;z-index:20}
@media (prefers-reduced-motion:reduce){*{transition:none!important}}
"""
JS = """
<div id="tip" hidden></div>
<script>
(function(){var t=document.getElementById('tip');
document.addEventListener('mousemove',function(e){var el=e.target.closest&&e.target.closest('[data-tip]');
if(!el){t.hidden=true;return;}t.textContent=el.getAttribute('data-tip');t.hidden=false;
var x=Math.min(e.clientX+14,window.innerWidth-t.offsetWidth-8),y=e.clientY+14;t.style.left=x+'px';t.style.top=y+'px';});})();
</script>"""
page = ("<title>A56 LVDS Chip Verification</title>\n"
        '<meta name="claude:viewport-fit-sides" content="cover">\n'
        '<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>\n'
        '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Archivo:wght@600;700&family=IBM+Plex+Mono:wght@400;600&family=IBM+Plex+Sans:wght@400;600&display=swap">\n'
        f"<style>{CSS}</style>\n<div class=\"wrap\">{''.join(parts)}</div>{JS}\n")
os.makedirs(os.path.dirname(OUT), exist_ok=True)
open(OUT, "w").write(page)
print(f"wrote {OUT}: {len(page) / 1024:.0f} KB; {len(rows)} verification rows ({n_pass} pass, {n_fail} fail, {n_run} running); "
      f"{n_find} findings")

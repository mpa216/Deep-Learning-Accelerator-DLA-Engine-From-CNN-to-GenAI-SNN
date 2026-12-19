"""Figure: the LU.4c_LV spot inside gf180mcu_ocd_ip_sram__sram256x8m8wm1 (SRAM-local um).
Usage: figure.py SRAM_GDS LYRDB OUT.png
Draws N-well, N+ taps in N-well, P-diffusion in N-well, poly, Calibre's 14 markers
(mapped from chip to SRAM coordinates: A56 at chip (350,1460) m0, SRAM at block
(189.9,514.78) N) and the two proposed N-well bridges."""
import sys, re, math
import xml.etree.ElementTree as ET
import klayout.db as kdb
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon as MPoly, Rectangle, FancyArrowPatch
from matplotlib.lines import Line2D

gds, lyrdb, out = sys.argv[1:4]
ly = kdb.Layout(); ly.read(gds)
cell = ly.cell("gf180mcu_ocd_ip_sram__sram256x8m8wm1")
X0, Y0, X1, Y1 = 111.0, 30.5, 148.5, 47.5
um = lambda v: int(round(v / ly.dbu))
W = kdb.Region(kdb.Box(um(X0), um(Y0), um(X1), um(Y1)))
def L(l, d=0):
    return kdb.Region(cell.begin_shapes_rec(ly.find_layer(l, d)))
NW, COMP, NP, PP, PO = L(21), L(22), L(32), L(31), L(30)
nw = NW.merged()
tap = (COMP & NP & nw).merged() & W
pdiff = (COMP & PP & nw).merged() & W
poly = PO.merged() & W
nwin = nw & W

# Calibre markers -> SRAM-local
edges = []
for item in ET.parse(lyrdb).getroot().iter("item"):
    if "LU.4c" not in item.findtext("category"):
        continue
    for v in item.iter("value"):
        m = re.match(r"edge: \(([-\d.]+),([-\d.]+);([-\d.]+),([-\d.]+)\)", v.text)
        if m:
            x1, y1, x2, y2 = map(float, m.groups())
            f = lambda x, y: (x - 350.0 - 189.9, (1460.0 - y) - 514.78)
            edges.append((f(x1, y1), f(x2, y2)))

BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
CRIT, INK, INK2, GRID = "#dc3c3d", "#191919", "#666666", "#d9d9d9"

fig, ax = plt.subplots(figsize=(12, 6.4), dpi=150)
def draw(region, **kw):
    for p in region.each():
        pts = [(q.x * ly.dbu, q.y * ly.dbu) for q in p.each_point_hull()]
        ax.add_patch(MPoly(pts, closed=True, **kw))
draw(nwin, facecolor=BLUE, alpha=0.13, edgecolor=BLUE, linewidth=1.2, zorder=1)
draw(poly, facecolor="none", edgecolor=INK2, linewidth=0.5, alpha=0.55, zorder=2)
draw(pdiff, facecolor=ORANGE, alpha=0.85, edgecolor="white", linewidth=1.0, zorder=3)
draw(tap, facecolor=AQUA, alpha=0.95, edgecolor="white", linewidth=1.0, zorder=3)
for b in [(121.5, 37.03, 145.07, 38.41), (121.5, 40.005, 145.07, 41.34)]:
    ax.add_patch(Rectangle((b[0], b[1]), b[2] - b[0], b[3] - b[1], facecolor="none",
                           edgecolor=BLUE, linewidth=1.4, linestyle=(0, (4, 2)), hatch="////", zorder=4))
for (a, b) in edges:
    ax.plot([a[0], b[0]], [a[1], b[1]], color=CRIT, linewidth=3.2, solid_capstyle="round", zorder=6)

# in-well path from the tap strip's west end, round the finger root, to the far PMOS corner
path = [(122.0, 39.485), (122.025, 41.34), (144.64, 44.46)]
ax.add_patch(FancyArrowPatch(path[0], path[1], arrowstyle="-", color=INK, linewidth=1.4, zorder=7))
ax.add_patch(FancyArrowPatch(path[1], path[2], arrowstyle="-|>", mutation_scale=12, color=INK,
                             linewidth=1.4, linestyle=(0, (5, 2)), zorder=7))
ax.add_patch(FancyArrowPatch((141.0, 39.6), (141.0, 41.75), arrowstyle="<|-|>", mutation_scale=10,
                             color=INK, linewidth=1.2, zorder=7))
ax.text(141.4, 40.65, "2.3 µm in a straight line,\nbut across a gap with no N-well", fontsize=8.5,
        color=INK, va="center", zorder=8, bbox=dict(facecolor="white", edgecolor="none", alpha=0.85, pad=1.5))
ax.text(126.0, 45.6, "path inside the N-well: tap west end → finger root (x ≈ 122) → far PMOS edge ≈ 24.7 µm  (rule: ≤ 15 µm)",
        fontsize=8.5, color=INK, zorder=8)
ax.text(113.0, 42.4, "main N-well\n(fingers join here)", fontsize=8.5, color=INK2, zorder=8)
ax.text(146.0, 35.3, "flagged\nPMOS\n(lower row)", fontsize=8.5, color=INK, va="center")
ax.text(146.0, 43.1, "flagged\nPMOS\n(upper row)", fontsize=8.5, color=INK, va="center")
ax.text(146.0, 39.2, "N+ tap\nstrip", fontsize=8.5, color=INK, va="center")

ax.set_xlim(X0, X1); ax.set_ylim(Y0, Y1)
ax.set_aspect("equal")
ax.set_xlabel("x inside the SRAM macro (µm)", color=INK2)
ax.set_ylabel("y inside the SRAM macro (µm)", color=INK2)
ax.tick_params(colors=INK2, labelsize=8)
for s in ax.spines.values():
    s.set_color(GRID)
ax.grid(True, color=GRID, linewidth=0.5, zorder=0)
handles = [
    Rectangle((0, 0), 1, 1, facecolor=BLUE, alpha=0.25, edgecolor=BLUE, label="N-well"),
    Rectangle((0, 0), 1, 1, facecolor=AQUA, label="N+ tap in N-well (holds the well at VDD)"),
    Rectangle((0, 0), 1, 1, facecolor=ORANGE, label="P-diffusion in N-well (PMOS)"),
    Line2D([0], [0], color=INK2, linewidth=0.8, alpha=0.6, label="poly"),
    Line2D([0], [0], color=CRIT, linewidth=3.2, label="✕ Calibre LU.4c_LV marker (14 edges)"),
    Rectangle((0, 0), 1, 1, facecolor="none", edgecolor=BLUE, linestyle=(0, (4, 2)), hatch="////",
              label="proposed N-well bridge (then 0 violations)"),
]
ax.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.5, -0.13), ncol=3, fontsize=8.5,
          frameon=False, labelcolor=INK)
ax.set_title("A56's 14 LU.4c_LV markers are inside the common OCD SRAM (column predecoder ypredec1 / ypredec1_xa),\n"
             "the same in all 8 instances; Calibre placed them on B-buffer column 0 (block-local origin 189.9, 514.78)",
             fontsize=10, color=INK, loc="left")
fig.tight_layout()
fig.savefig(out, facecolor="white")
print("wrote", out, "markers:", len(edges))

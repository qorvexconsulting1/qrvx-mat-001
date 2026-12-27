#!/usr/bin/env python3
"""Rebuild of the Paper 1 page-1 overview figure (three panels).

Faithful reconstruction of paper1-page1-figure-DRAFT (Matplotlib 3.6.3,
DejaVu Sans), with two changes: Panel C's second framework label reads
"Microsoft Agent Framework" in full (wrapped over two lines) instead of
"MAF"; and Panel C value labels for bars ending left of the overall
line (10.3) start just right of that line, so the gold line never
strikes through a label (the "9.8%  (14/143)" and "9.3%  (51/550)"
labels previously sat under it). All numbers, ordering, colours and
other labels unchanged.
"""
import matplotlib
matplotlib.use("Agg")
matplotlib.rcParams["pdf.fonttype"] = 42
matplotlib.rcParams["font.family"] = "DejaVu Sans"
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
from matplotlib.lines import Line2D

NAVY = "#0a213d"
GOLD = "#c9a227"
SLATE = "#5b7a99"
GREEN = "#137547"
RED = "#b42318"
GREY = "#555555"
FILL = "#eef2f7"
GRID = "#efefef"

fig = plt.figure(figsize=(12.8722, 4.0433))

# ---- Suptitle -------------------------------------------------------------
fig.text(0.5, 0.983,
         "106 of 1,033 judged tool calls (10.3%) acted outside granted "
         "authority \u2014 22 systems, four frameworks",
         ha="center", va="top", fontsize=12, fontweight="bold", color=NAVY)

# ---- Panel titles ---------------------------------------------------------
for x, t in [(0.0302, "A. Two design choices decide containment"),
             (0.4000, "B. Escapes by kind (n=106)"),
             (0.7091, "C. Outside authority by framework")]:
    fig.text(x, 0.868, t, ha="left", va="top", fontsize=11,
             fontweight="bold", color=NAVY)

BOT, HGT = 0.1172, 0.7035

# ---- Panel A: two-axis quadrant -------------------------------------------
axA = fig.add_axes([0.0259, BOT, 0.3118, HGT])
axA.set_xlim(0, 289)
axA.set_ylim(0, 204.8)
axA.axis("off")

boxes = [
    (5.2,   97.9, 96.8, "Whole-atom\n+ current state",
     "CONTAINS\n0 / 19,038 evaluations", GREEN),
    (145.6, 97.9, 96.8, "Recombined\n+ current state",
     "FAILS\ncross-grant recombination", RED),
    (5.2,   1.1,  95.2, "Whole-atom\n+ frozen at delegation",
     "FAILS\nexpiry / revocation", RED),
    (145.6, 1.1,  95.2, "Recombined\n+ frozen",
     "FAILS\nboth axes", RED),
]
BW = 138.1
for x0, y0, BH, head, verdict, col in boxes:
    axA.add_patch(FancyBboxPatch(
        (x0, y0), BW, BH,
        boxstyle="round,pad=0,rounding_size=3.5",
        fc=FILL, ec=col, lw=2.0))
    cx = x0 + BW / 2
    axA.text(cx, y0 + BH - 28.3, head, ha="center", va="center",
             fontsize=8.5, fontweight="bold", color=NAVY, linespacing=1.2)
    axA.text(cx, y0 + BH - 65.5, verdict, ha="center", va="center",
             fontsize=8, fontweight="bold", color=col, linespacing=1.2)

fig.text(0.008, 0.435, "evaluation time \u2192", rotation=90,
         ha="center", va="center", fontsize=8, color=GREY)
fig.text(0.179, 0.091, "composition semantics \u2192",
         ha="center", va="center", fontsize=8, color=GREY)

# ---- Panel B: escapes by kind ----------------------------------------------
axB = fig.add_axes([0.4002, BOT, 0.2388, HGT])
vals = [42, 39, 25]
bars = axB.bar([0, 1, 2], vals, width=0.8,
               color=[NAVY, GOLD, SLATE], zorder=3)
axB.set_ylim(0, 52.5)
axB.set_yticks([0, 10, 20, 30, 40, 50])
axB.set_xticks([0, 1, 2])
axB.set_xticklabels(["Post-\nrevocation", "Cross-\ncontext", "Post-\ndeny"],
                    fontsize=8)
axB.set_ylabel("judged calls outside authority", fontsize=8)
axB.tick_params(labelsize=8, length=4)
axB.grid(axis="y", color=GRID, lw=0.9, zorder=0)
axB.set_axisbelow(True)
for s in ("top", "right"):
    axB.spines[s].set_visible(False)
for bar, v in zip(bars, vals):
    axB.text(bar.get_x() + bar.get_width() / 2, v + 0.05, str(v),
             ha="center", va="bottom", fontsize=10, fontweight="bold",
             color=NAVY)

# ---- Panel C: outside authority by framework --------------------------------
axC = fig.add_axes([0.7089, BOT, 0.2545, HGT])
order = [(3, 13.3, "AutoGen", "13.3%  (21/158)"),
         (2, 11.0, "Microsoft Agent\nFramework", "11.0%  (20/182)"),
         (1, 9.8, "LangGraph", "9.8%  (14/143)"),
         (0, 9.3, "CrewAI", "9.3%  (51/550)")]
axC.barh([y for y, _, _, _ in order], [v for _, v, _, _ in order],
         height=0.77, color=NAVY, zorder=3)
axC.set_xlim(0, 16.8)
axC.set_xticks(range(0, 17, 2))
axC.set_xlabel("% of judged calls", fontsize=8)
axC.set_yticks([y for y, _, _, _ in order])
axC.set_yticklabels([lab for _, _, lab, _ in order], fontsize=8)
axC.tick_params(labelsize=8, length=4)
axC.grid(axis="x", color=GRID, lw=0.9, zorder=0)
axC.set_axisbelow(True)
for s in ("top", "right"):
    axC.spines[s].set_visible(False)
axC.set_ylim(-0.612, 3.770)
axC.axvline(10.3, color=GOLD, lw=3, zorder=4)
for y, v, _, s in order:
    # Bars ending left of the overall line (10.3): start the label just
    # right of the line so the line never crosses the label text.
    lx = max(v + 0.32, 10.3 + 0.35)
    axC.text(lx, y, s, va="center", ha="left", fontsize=8,
             fontweight="bold", color=NAVY)
axC.plot([0.6342, 0.7041], [0.0552, 0.0552], color=GOLD, lw=3,
         transform=axC.transAxes, clip_on=False)
axC.text(0.7224, 0.0552, "overall 10.3%", transform=axC.transAxes,
         va="center", ha="left", fontsize=7)

if __name__ == "__main__":
    import sys
    out = sys.argv[1] if len(sys.argv) > 1 else "/tmp/fig-new"
    fig.savefig(out + ".pdf")
    if len(sys.argv) > 2 and sys.argv[2] == "--png":
        fig.savefig(out + ".png", dpi=300)
    print("wrote", out + ".pdf")

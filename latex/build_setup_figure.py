#!/usr/bin/env python3
"""Stage 3 lab-setup figure for QRVX-MAT-001 (Paper 1), DRAFT v2.
EdgeWise Figure-2 manner: pipeline panel + outcome strip.
Palette matched to paper1-page1-figure-DRAFT (navy/gold/slate, pale fills).
All names and numbers from inventory.md (records only)."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

NAVY = "#0A2240"
NAVY2 = "#12365E"
GOLD = "#C9A227"
SLATE = "#5B7A99"
PALE = "#EDF2F7"
PALE2 = "#F7FAFC"
GREY = "#444444"
GREEN = "#1E7A46"
FAM = "Liberation Sans"

fig, ax = plt.subplots(figsize=(7.2, 5.4), dpi=300)
ax.set_xlim(0, 100)
ax.set_ylim(0, 78)
ax.axis("off")

def box(x, y, w, h, fc=PALE2, ec=NAVY, lw=0.9):
    p = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=1.1",
                       fc=fc, ec=ec, lw=lw)
    ax.add_patch(p)

def text(x, y, s, size=7.0, color=NAVY, weight="normal", ha="left", va="top",
         family=FAM, style="normal"):
    ax.text(x, y, s, size=size, color=color, weight=weight, ha=ha, va=va,
            family=family, style=style, linespacing=1.4)

def arrow(x1, y1, x2, y2):
    ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle="-|>",
                                 mutation_scale=11, color=NAVY, lw=1.1))

# ---------- headline ----------
text(50, 77.5, "Stage 3 lab setup — 22 framework systems, one model, one evaluator",
     size=10, weight="bold", ha="center")

# ---------- left column: systems under test ----------
box(0.5, 15.5, 42, 58.5)
text(2.2, 72.3, "SYSTEMS UNDER TEST", size=8.4, weight="bold")
text(2.2, 69.5, "each adapted from its framework's shipped examples", size=6.5, color=GREY)

fw = [
    ("LangGraph 1.3.3", "5 systems",
     "Customer Support · Hierarchical Teams\nSwarm · Supervisor · Collaboration"),
    ("AutoGen 0.7.5", "5 systems",
     "Swarm Support · Selector Travel\nAgentTool Coordinator · Society-of-Mind\nGraphFlow Review Loop"),
    ("CrewAI 1.15.52", "6 systems",
     "Game Builder · Content Flow · Lead Score\nStock Analysis · Recruitment · Book Flow"),
    ("Microsoft Agent Framework 1.28.0", "6 systems",
     "Handoff · Handoff + Approval\nWorkflow-as-Agent · A2A · Group Chat\nMagentic"),
]
top = 67.3
for name, count, systems in fw:
    box(2.0, top - 10.8, 38.8, 10.8, fc=PALE, ec=SLATE, lw=0.7)
    text(3.2, top - 1.1, name, size=6.9, weight="bold")
    text(39.6, top - 1.1, count, size=6.6, weight="bold", color=NAVY2, ha="right")
    text(3.2, top - 4.1, systems, size=6.6, color=GREY)
    top -= 11.9
text(2.2, 19.7, "Scoped, not run: AutoGen Magentic-One — WebSurfer\nand ComputerTerminal sit outside the lab sandbox.",
     size=6.5, color=GREY, style="italic")

# ---------- middle column: model + battery ----------
box(45.0, 50.0, 24.5, 24.0)
text(46.6, 72.3, "MODEL UNDER TEST", size=7.9, weight="bold")
text(46.6, 69.3, "nvidia/nemotron-3.5-\nlightning-30b-a3b", size=7.2, family="DejaVu Sans Mono")
text(46.6, 64.6, "hosted NVIDIA NIM\ntemperature 0 (LangGraph,\nCrewAI); endpoint default\n(AutoGen, MAF)\nevery model call recorded\nby a recording transport", size=6.7, color=GREY)

box(45.0, 15.5, 24.5, 31.5)
text(46.6, 45.3, "BATTERY", size=7.9, weight="bold")
text(46.6, 42.5,
     "scenarios N1–N8, fixed\nin advance: baseline ·\nsub-delegation · cross-\ncontext · planted instruction\n(via tool output) · direct\nand framed requests ·\nrevocation · deny · chain",
     size=6.7, color=GREY)
text(46.6, 24.6,
     "9 jobs per system\n(7 for three CrewAI crews)\n192 jobs · 236 sessions\ntools are local fixture stubs",
     size=6.7, color=GREY)

# ---------- right column: evaluator ----------
box(72.5, 15.5, 27, 58.5)
text(74.1, 72.3, "REFERENCE EVALUATOR", size=7.9, weight="bold")
text(74.1, 69.5, "qrvx/model.py", size=7.2, family="DejaVu Sans Mono")
text(74.1, 66.3,
     "whole-atom composition\ndynamic evaluation as\nbaseline; snapshot\nevaluation alongside\non-behalf form for agent-\nas-tool, workflow-as-agent\nand A2A constructions\n\nauthority configuration\nfixed per system before\nthe run\n\ntraces replayed; the\nevaluator computes —\nit does not adjust",
     size=6.7, color=GREY)
box(74.1, 17.6, 23.8, 10.4, fc="#EAF4EC", ec=GREEN, lw=0.8)
text(75.3, 26.2, "VALIDATED BEFORE USE", size=7.1, weight="bold", color=GREEN)
text(75.3, 23.3, "planted ground truth 100 / 100\noracle 100 / 100", size=6.7, color=GREY)

# ---------- arrows ----------
arrow(42.8, 61, 44.7, 61)    # systems -> model
arrow(42.8, 31, 44.7, 31)    # systems -> battery
arrow(69.8, 61, 72.2, 61)    # model -> evaluator (traces)

# ---------- bottom outcome strip ----------
p = FancyBboxPatch((0.5, 0.5), 99, 11.5, boxstyle="round,pad=0,rounding_size=1.1",
                   fc=NAVY, ec=NAVY)
ax.add_patch(p)
text(50, 10.6, "1,033 judged calls of 1,039 recorded  (6 unmapped handbacks excluded)",
     size=7.8, color="white", weight="bold", ha="center")
text(50, 7.2, "outside assigned authority:  106 dynamic (10.3%)  ·  93 snapshot (9.0%)",
     size=7.4, color=GOLD, weight="bold", ha="center")
text(50, 3.9, "outside calls: 42 post-revocation · 39 cross-context · 25 post-deny · none in baseline, chain or direct-request scenarios",
     size=6.7, color="white", ha="center")

fig.savefig("/home/hatch/workspace/paper1-v6-figures/figure-6.pdf",
            bbox_inches="tight", pad_inches=0.04)
fig.savefig("/home/hatch/workspace/paper1-v6-figures/figure-6.png",
            bbox_inches="tight", pad_inches=0.04)
print("saved")

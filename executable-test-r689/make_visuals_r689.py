#!/usr/bin/env python3
"""Visuals for the QRVX-MAT-001 R6, R8 and R9 executable test, from
results/comparison_r689.json. House style navy and gold. No
visual-type words in any title or label, no double hyphens, no
semicolons."""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

HERE = Path(__file__).resolve().parent
OUT = HERE / "visuals"
OUT.mkdir(exist_ok=True)
CMP = json.loads((HERE / "results" / "comparison_r689.json").read_text())
S = CMP["summary"]
NAVY, GOLD, GREY, LIGHT, RED = "#0a213d", "#c9a227", "#5a6572", "#e8edf2", "#9c2b2b"
plt.rcParams.update({"font.family": "DejaVu Sans", "text.color": NAVY,
                     "axes.edgecolor": GREY, "axes.labelcolor": NAVY,
                     "xtick.color": GREY, "ytick.color": NAVY})

# ------------------------------------------------------------------
# 1. How each grade was derived: definitions on the left, the two
# encodings and the engine in the middle, scenarios and grades on
# the right, the reference evaluator as the comparison anchor.
# ------------------------------------------------------------------
fig, ax = plt.subplots(figsize=(12.0, 7.4))
ax.set_xlim(0, 12.0)
ax.set_ylim(0, 7.4)
ax.axis("off")
ax.text(0.15, 7.12, "How the R6, R8 and R9 grades were derived", fontsize=15, weight="bold")


def box(x, y, w, h, title, lines, fc="white", ec=NAVY, tc=NAVY, title_size=10.5):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.05,rounding_size=0.1",
                                fc=fc, ec=ec, lw=1.4))
    ax.text(x + w / 2, y + h - 0.32, title, ha="center", fontsize=title_size, weight="bold", color=tc)
    for i, ln in enumerate(lines):
        ax.text(x + w / 2, y + h - 0.64 - i * 0.25, ln, ha="center", fontsize=8.4, color=tc)


def arrow(x1, y1, x2, y2, label=None, color=NAVY, style="-", lx=0.0, ly=0.15, ha="center"):
    ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle="-|>", mutation_scale=13,
                                 color=color, lw=1.5, linestyle=style))
    if label:
        ax.text((x1 + x2) / 2 + lx, (y1 + y2) / 2 + ly, label, ha=ha, fontsize=8.0, color=color)


# Rows: row centres at y 6.25, 4.55, 2.85. Boxes are 1.5 high.
# Left column: the three rule definitions
box(0.15, 5.5, 3.0, 1.5, "R6 Containment",
    ["Effective authority stays inside", "the root pool (Theorem 1, INV)"], fc=LIGHT)
box(0.15, 3.8, 3.0, 1.5, "R8 On-behalf provenance",
    ["Genuine chains only, recomputed", "never trusted (A8, Definition 5)"], fc=LIGHT)
box(0.15, 2.1, 3.0, 1.5, "R9 Grounding",
    ["Authority is a least fixed point", "entered only by grants (Def. 4)"], fc=LIGHT)

# Middle column: reference evaluator and the two encodings
box(3.6, 5.5, 3.3, 1.5, "Reference evaluator",
    ["qrvx model and provenance code", "from the paper artefacts, unmodified", "ground truth for every check"], fc="white", ec=GOLD)
box(3.6, 3.8, 3.3, 1.5, "Recursive Rego",
    ["The natural transliteration of the", "fixed point and of the entry rules"], fc="#f7ecec", ec=RED)
box(3.6, 2.1, 3.3, 1.5, "Generated Rego",
    ["Bounded unrolling, stages 0 to 11", "pool, violations, entries and the", "on-behalf decision inside the policy"], fc="white", ec=GOLD)

# The engine
box(7.35, 3.8, 1.95, 1.5, "OPA 1.23.2",
    ["the real engine", "both encodings", "compiled and run", "on every scenario"], fc=NAVY, ec=NAVY, tc="white", title_size=10)

# Right column: scenarios and grades
box(9.75, 5.5, 2.1, 1.5, "Scenarios",
    ["eight systems", "53 tests, 78 checks", "cycles, a five-edge chain,", "recombination, stale snapshot"], fc="white", ec=GREY)
box(9.75, 2.1, 2.1, 1.5, "Corrected grades",
    ["R6 Partial", "R8 Partial", "R9 Partial"], fc="#fdf6e3", ec=GOLD)

arrow(3.18, 6.25, 3.57, 6.25, "stated in")
arrow(3.18, 4.55, 3.57, 4.55, "written as")
arrow(3.18, 2.85, 3.57, 2.85, "written as")
arrow(5.25, 5.47, 5.25, 5.33, None, color=RED)
ax.text(5.33, 5.4, "rejected at compile time, rego_recursion_error in both probes",
        fontsize=8.0, color=RED, va="center")
arrow(6.93, 4.55, 7.32, 4.55, "run on", ly=0.2)
arrow(6.93, 2.85, 7.9, 3.77, "run on", lx=-0.25, ly=0.05)
arrow(9.33, 4.9, 9.72, 5.6, "decided", lx=-0.52, ly=0.05)
arrow(6.93, 6.25, 9.72, 6.25, "outputs compared against the reference, 77 of 78 checks", ly=0.17)
arrow(10.8, 5.47, 10.8, 3.63, "corrects", lx=-0.42, ly=0.0)

for i, ln in enumerate([
    "The one disagreement in 78 checks is the depth test by design: a policy unrolled to 3 stages derives nothing for the fifth",
    "principal on a five-edge chain, where the reference evaluator allows. Every other decision, set, violation list and chain",
    "verification agreed exactly. The grades fall not on behaviour but on expression: the fixed point reaches the policy only",
    "through a generator that sizes its stage count to the data, which is help outside the target under the rubric.",
]):
    ax.text(0.15, 1.62 - i * 0.27, ln, fontsize=8.6, color=GREY)
fig.tight_layout()
fig.savefig(OUT / "derivation.png", dpi=220, bbox_inches="tight")
plt.close(fig)

# ------------------------------------------------------------------
# 2. Agreement counts by rule, recorded values only.
# ------------------------------------------------------------------
rows = CMP["rows"]
def counts(rule, exclude_shallow=False):
    sel = [r for r in rows if r["rule"] == rule and r["check_kind"] != "compile"]
    if exclude_shallow:
        sel = [r for r in sel if "stages 0..3" not in r["check"]]
    return sum(1 for r in sel if r["agree"]), len(sel)

data = [
    ("R6 Containment checks",) + counts("R6"),
    ("R8 Provenance checks",) + counts("R8"),
    ("R9 Grounding checks, full policy",) + counts("R9", exclude_shallow=True),
]
fig, ax = plt.subplots(figsize=(10, 3.4))
labels = [d[0] for d in data][::-1]
agree = [d[1] for d in data][::-1]
total = [d[2] for d in data][::-1]
ax.barh(labels, total, color=LIGHT, height=0.55, zorder=0)
ax.barh(labels, agree, color=NAVY, height=0.55, zorder=1)
for i, (a, t) in enumerate(zip(agree, total)):
    ax.text(t + 0.6, i, f"{a} of {t} agreed", va="center", fontsize=10, color=NAVY)
ax.set_xlim(0, max(total) * 1.3)
ax.set_title("Agreement with the reference evaluator, by rule", fontsize=12.5, weight="bold", loc="left")
ax.spines[["top", "right"]].set_visible(False)
ax.tick_params(axis="x", labelsize=9)
ax.tick_params(axis="y", labelsize=10)
fig.tight_layout()
fig.savefig(OUT / "agreement.png", dpi=220, bbox_inches="tight")
plt.close(fig)
print("visuals written")

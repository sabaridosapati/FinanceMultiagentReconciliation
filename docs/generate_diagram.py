"""Generates a small architecture/flow diagram (PNG) for the implementation
report. Run directly: python docs/generate_diagram.py"""

from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

OUT = Path(__file__).parent / "architecture_diagram.png"

DETERMINISTIC = "#2F5597"   # blue
BOUNDED_LLM = "#0F6B78"     # teal
HITL = "#9C6500"            # amber
TERMINAL = "#5B6573"        # gray
WHITE = "#FFFFFF"


def box(ax, xy, w, h, text, color, fontsize=9.5):
    x, y = xy
    patch = FancyBboxPatch(
        (x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.06",
        linewidth=1.4, edgecolor=color, facecolor=color, alpha=0.16,
    )
    ax.add_patch(patch)
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center",
             fontsize=fontsize, color=color, fontweight="bold", wrap=True)
    return (x + w / 2, y), (x + w / 2, y + h)  # bottom-center, top-center


def arrow(ax, start, end, color="#5B6573"):
    patch = FancyArrowPatch(start, end, arrowstyle="-|>", mutation_scale=14,
                             linewidth=1.3, color=color, shrinkA=2, shrinkB=2)
    ax.add_patch(patch)


fig, ax = plt.subplots(figsize=(7.4, 9.6))
ax.set_xlim(0, 10)
ax.set_ylim(0, 31.6)
ax.axis("off")

W, H = 7.0, 1.35
CX = 1.5

stages = [
    ("1. Generate dummy ACH data\n(originated + returns + mock records)", TERMINAL, 27.6),
    ("2. Deterministic parse, correlate\n& exact return-code taxonomy", DETERMINISTIC, 24.6),
    ("3. Triage: route each case by category\n(coordinator logic, not an LLM)", DETERMINISTIC, 21.6),
    ("4. Bounded LLM specialist investigation\n(account/identity, funds/timing,\nauthorization/compliance -- one read-only\ntool each, evidence-cited proposal)", BOUNDED_LLM, 17.4),
    ("5. Deterministic policy gate\n(risk tier A/B/C/D)", DETERMINISTIC, 14.4),
]

tops = {}
bottoms = {}
for label, color, y in stages:
    b, t = box(ax, (CX, y), W, H if "specialist" not in label else 2.6, label, color,
               fontsize=9.2 if "specialist" not in label else 8.8)
    bottoms[y] = b
    tops[y] = t

# connect stages 1-5 vertically
ys = [s[2] for s in stages]
heights = [H, H, H, 2.6, H]
for i in range(len(ys) - 1):
    top_of_next = ys[i + 1] + heights[i + 1]
    arrow(ax, (CX + W / 2, ys[i]), (CX + W / 2, top_of_next))

# Branch at policy gate -> three outcomes
branch_y = 14.4
outcomes = [
    ("Tier D: always DENIED\n(no approval possible)", HITL, 0.5, 2.3),
    ("Tier A: auto-execute", DETERMINISTIC, 3.3, 2.3),
    ("Tier B/C: human approval\n(LangGraph interrupt, y/n or UI)", HITL, 6.1, 2.3),
]
oy = 11.0
for label, color, x, w in outcomes:
    box(ax, (x, oy), w, 1.9, label, color, fontsize=7.6)
    arrow(ax, (CX + W / 2, branch_y), (x + w / 2, oy + 1.9))

# denied -> terminal end
box(ax, (0.5, 8.2), 2.3, 1.2, "CLOSED\n(escalated / rejected)", TERMINAL, fontsize=8)
arrow(ax, (0.5 + 2.3 / 2, oy), (0.5 + 2.3 / 2, 8.2 + 1.2))

# auto + approved -> execute
box(ax, (3.3, 5.6), 3.4, 1.5, "6. Execute\n(command ledger + idempotency key)", DETERMINISTIC, fontsize=8.4)
arrow(ax, (3.3 + 2.3 / 2, oy), (3.3 + 3.4 / 2 - 0.4, 5.6 + 1.5))
arrow(ax, (6.1 + 2.3 / 2, oy), (3.3 + 3.4 / 2 + 0.4, 5.6 + 1.5))

box(ax, (3.3, 3.0), 3.4, 1.5, "7. Verify\n(independent re-check of the ledger)", DETERMINISTIC, fontsize=8.6)
arrow(ax, (3.3 + 3.4 / 2, 5.6), (3.3 + 3.4 / 2, 3.0 + 1.5))

box(ax, (2.0, 0.3), 6.0, 1.4, "8. Report: batch summary + per-case audit trail\n(data/audit_trail.json)", TERMINAL, fontsize=9)
arrow(ax, (3.3 + 3.4 / 2, 3.0), (5.0, 0.3 + 1.4))
arrow(ax, (0.5 + 2.3 / 2, 8.2), (3.5, 0.3 + 1.4))

# Legend (stacked in the top-right corner)
legend_items = [
    (DETERMINISTIC, "Deterministic code"),
    (BOUNDED_LLM, "Bounded LLM agent"),
    (HITL, "Human-in-the-loop"),
    (TERMINAL, "Data / terminal state"),
]
ly = 31.1
for color, label in legend_items:
    ax.add_patch(FancyBboxPatch((6.6, ly - 0.05), 0.35, 0.3, boxstyle="round,pad=0.02",
                                 facecolor=color, edgecolor=color, alpha=0.5))
    ax.text(7.1, ly + 0.1, label, fontsize=7.6, va="center", ha="left", color="#1F2937")
    ly -= 0.45

plt.tight_layout()
fig.savefig(OUT, dpi=200, bbox_inches="tight")
print(f"Wrote {OUT}")

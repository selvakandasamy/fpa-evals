"""charts_post.py — the chart for the write-up, labelled for a finance reader (run summary.py first).
Usage: DATASET=synthetic python3 src/charts_post.py
Writes chart_post_capture.png. Same numbers as chart_models_capture.png, with plain names for the
three ways of asking, percentages, the legend above the plot and no thinking-off group."""
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.lines import Line2D
from matplotlib.patches import FancyBboxPatch, Rectangle
from load import OUT

# Chart style shared with the Follow the Money charts: warm surface, Arial, quiet grid.
SURFACE, INK, INK2, MUTED, GRID, AXIS = "#fcfcfb", "#0b0b0b", "#52514e", "#898781", "#e1e0d9", "#c3c2b7"
plt.rcParams["font.family"] = ["Arial", "Helvetica", "DejaVu Sans"]
plt.rcParams["text.parse_math"] = False

# What the model was given, least help first. One blue that darkens as the help grows
# (an ordered scale, so one hue; checked with the dataviz validator on this surface).
ARMS = [("A", "Table only", "#84b9f3"),
        ("B", "Table + definitions", "#257de0"),
        ("C", "Table + computed bridge", "#0f4a96")]
ORDER = ["claude-haiku-4-5-20251001", "claude-sonnet-5", "claude-opus-5", "claude-fable-5-1", "gpt-6.1-sol"]
PRETTY = {"claude-haiku-4-5-20251001": "Claude\nHaiku 4.5", "claude-sonnet-5": "Claude\nSonnet 5",
          "claude-opus-5": "Claude\nOpus 5", "claude-fable-5-1": "Claude\nFable 5.1", "gpt-6.1-sol": "GPT-6.1\nSol"}
SKIP = {"claude-sonnet-5-nothink"}      # thinking-off run: reported in the limits, not charted

TITLE = "Handed the computed bridge, four of five models\nnamed the main driver at least 94% of the time."
SUBTITLE = "Percent of answers that named the main driver of a revenue change. Each bar is 18 answers."
FOOT = ("An answer counts when the driver that matters most is in its top three, with the right sign.\n"
        "Six cases, three repeats each. Public synthetic data. Models tested in September and October 2026.")

s = pd.read_csv(os.path.join(OUT, "summary_models.csv"))
have = list(dict.fromkeys(s.model))
models = [m for m in ORDER if m in have] + [m for m in have if m not in ORDER and m not in SKIP]
pct = {(r.model, r.arm): r.capture * 100 for r in s.itertuples()}

# The title states a finding. Check it against the numbers so it cannot go stale when models are added.
reached = [m for m in models if pct[m, "C"] >= 94]
assert len(models) == 5 and len(reached) == 4, "TITLE no longer matches summary_models.csv: rewrite it"

W_IN, H_IN, DPI = 7.4, 5.0, 200
LEFT = 0.035                            # one left edge for title, subtitle, legend, axis labels and notes
PX = W_IN * DPI / 728                   # image pixels per screen pixel at Substack's 728px column
fig = plt.figure(figsize=(W_IN, H_IN), dpi=DPI)
fig.patch.set_facecolor(SURFACE)
ax = fig.add_axes([0.095, 0.215, 0.88, 0.485])
ax.set_facecolor(SURFACE)
Y_TOP = 112
ax.set_xlim(-0.5, len(models) - 0.5)
ax.set_ylim(0, Y_TOP)
fig.canvas.draw()
box = ax.get_window_extent()
px_x, px_y = box.width / len(models), box.height / Y_TOP      # image pixels per data unit
bar_w, gap, r = 24 * PX / px_x, 2 * PX / px_x, 4 * PX / px_x  # 24px bars, 2px gaps, 4px rounded tops
aspect = px_x / px_y                                           # keeps the rounded corners circular

for i, m in enumerate(models):
    x0 = i - (3 * bar_w + 2 * gap) / 2
    for j, (arm, _, color) in enumerate(ARMS):
        v, x = pct[m, arm], x0 + j * (bar_w + gap)
        ax.add_patch(FancyBboxPatch((x, 0), bar_w, v, boxstyle=f"round,pad=0,rounding_size={r}",
                                    mutation_aspect=aspect, fc=color, ec="none"))
        ax.add_patch(Rectangle((x, 0), bar_w, max(v - r * aspect, 0), fc=color, ec="none"))  # square at the baseline
        ax.text(x + bar_w / 2, v + 1.8, f"{round(v)}", ha="center", va="bottom",
                fontsize=10.5, fontweight="bold", color=INK,
                bbox=dict(boxstyle="square,pad=0.1", fc=SURFACE, ec="none"))   # keeps the gridline off the digits

ax.set_xticks(range(len(models)))
ax.set_xticklabels([PRETTY.get(m, m) for m in models], fontsize=11, color=INK, linespacing=1.25)
ax.set_yticks([0, 50, 100])
ax.set_yticklabels(["0%", "50%", "100%"], fontsize=10, color=MUTED)
ax.tick_params(axis="both", length=0)
ax.tick_params(axis="x", pad=9)
ax.tick_params(axis="y", pad=6)
ax.yaxis.grid(True, color=GRID, linewidth=0.8)
ax.set_axisbelow(True)
for side in ("top", "right", "left"):
    ax.spines[side].set_visible(False)
ax.spines["bottom"].set_color(AXIS)
ax.spines["bottom"].set_linewidth(0.8)

# Legend above the plot, in the same left-to-right order as the bars in each group.
LEGEND_Y = 0.745
lead = fig.text(LEFT, LEGEND_Y, "The model was given:", fontsize=10.5, color=INK2, ha="left", va="center")
fig.canvas.draw()
lead_w = lead.get_window_extent().width / (W_IN * DPI)
handles = [Line2D([0], [0], marker="s", ms=9.5, ls="", mfc=color, mec="none", label=name) for _, name, color in ARMS]
leg = ax.legend(handles=handles, loc="center left", bbox_to_anchor=(LEFT + lead_w + 0.012, LEGEND_Y),
                bbox_transform=fig.transFigure, ncol=3, frameon=False, fontsize=10.5,
                handletextpad=0.25, columnspacing=1.5, borderaxespad=0, borderpad=0)
for t in leg.get_texts():
    t.set_color(INK2)

fig.text(LEFT, 0.955, TITLE, fontsize=14.5, fontweight="bold", color=INK, ha="left", va="top", linespacing=1.3)
fig.text(LEFT, 0.838, SUBTITLE, fontsize=11, color=INK2, ha="left", va="top")
fig.text(LEFT, 0.085, FOOT, fontsize=8.8, color=MUTED, ha="left", va="top", linespacing=1.45)

out = os.path.join(OUT, "chart_post_capture.png")
fig.savefig(out, dpi=DPI, facecolor=SURFACE)
print("written", out)

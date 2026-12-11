"""charts_models.py — cross-model charts from summary_models.csv (run summary.py first).
Usage: DATASET=synthetic python3 src/charts_models.py
Writes chart_models_capture.png (capture by model x framing) and chart_models_cost.png (output tokens, naive vs grounded)."""
import os, numpy as np, pandas as pd, matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from load import OUT
ARMS = {"A": ("A  naive", "#c0392b"), "B": ("B  method-primed", "#b8860b"), "C": ("C  tool-grounded", "#0097a7")}   # keep in sync with charts.py (validated set)
ORDER = ["claude-haiku-4-5-20251001", "claude-sonnet-5-nothink", "claude-sonnet-5", "claude-opus-5", "claude-fable-5-1", "gpt-6.1-sol"]
PRETTY = {"claude-haiku-4-5-20251001": "Haiku 4.5", "claude-sonnet-5-nothink": "Sonnet 5\nthinking off", "claude-sonnet-5": "Sonnet 5",
          "claude-opus-5": "Opus 5", "claude-fable-5-1": "Fable 5.1", "gpt-6.1-sol": "GPT-6.1 Sol"}
INK = "#333333"
s = pd.read_csv(os.path.join(OUT, "summary_models.csv"))
models = [m for m in ORDER if m in set(s.model)]
val = lambda m, a, col: s[(s.model == m) & (s.arm == a)][col].iloc[0]
x = np.arange(len(models)); w = 0.26

# 1. capture by model x framing
fig, ax = plt.subplots(figsize=(10.5, 5.2))
for i, (a, (name, col)) in enumerate(ARMS.items()):
    vals = [val(m, a, "capture") for m in models]
    ax.bar(x + (i-1)*w, vals, w, color=col, label=name)
    for xi, v in zip(x + (i-1)*w, vals):          # label only the misses; the 1.00s speak for themselves
        if v < 0.95: ax.text(xi, v + 0.015, f"{v:.2f}", ha="center", va="bottom", fontsize=8, color=INK)
ax.set_xticks(x); ax.set_xticklabels([PRETTY.get(m, m) for m in models], fontsize=10)
ax.set_ylim(0, 1.12); ax.set_ylabel("Critical-driver capture (6 cases x 3 runs)")
ax.set_title("Did the answer name the decision-critical driver?\nGrounded is best or tied on every model; naive Claude misses the mix trap, naive GPT never lists the needle product", fontsize=11)
ax.legend(fontsize=9, loc="lower left"); ax.grid(axis="y", alpha=0.25)
fig.tight_layout(); fig.savefig(os.path.join(OUT, "chart_models_capture.png"), dpi=160)

# 2. output tokens per answer, naive vs grounded
fig, ax = plt.subplots(figsize=(10.5, 4.6))
for i, a in enumerate(["A", "C"]):
    vals = [val(m, a, "out_tokens") for m in models]
    ax.bar(x + (i-0.5)*0.36, vals, 0.34, color=ARMS[a][1], label=ARMS[a][0])
    for xi, v in zip(x + (i-0.5)*0.36, vals): ax.text(xi, v, f"{v:,.0f}", ha="center", va="bottom", fontsize=8, color=INK)
ax.set_xticks(x); ax.set_xticklabels([PRETTY.get(m, m) for m in models], fontsize=10)
ax.set_ylabel("Output tokens per answer (mean, incl. thinking)")
ax.set_title("Grounding removes the deliberation on every thinking model", fontsize=12)
ax.legend(fontsize=9); ax.grid(axis="y", alpha=0.25)
fig.tight_layout(); fig.savefig(os.path.join(OUT, "chart_models_cost.png"), dpi=160)
print("cross-model charts written")

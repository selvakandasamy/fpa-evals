import json, os, sys, numpy as np, pandas as pd, matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from load import ROOT, OUT
TAG = sys.argv[1] if len(sys.argv) > 1 else "claude-sonnet-5"
df = pd.read_csv(os.path.join(OUT, f"scores_{TAG}.csv"))
tone = pd.DataFrame(json.load(open(os.path.join(OUT, f"tone_{TAG}.json"))))
df = df.merge(tone, on=["arm","case_id","rep"])
ARMS = {"A": ("A  naive", "#c0392b", "o"), "B": ("B  method-primed", "#b8860b", "s"), "C": ("C  tool-grounded", "#0097a7", "^")}   # validated: CVD ΔE 10.9, normal 17.7, all ≥3:1 on light
PRETTY = {"claude-haiku-4-5-20251001": "Claude Haiku 4.5", "claude-sonnet-5": "Claude Sonnet 5", "claude-sonnet-5-nothink": "Claude Sonnet 5, thinking off",
          "claude-opus-5": "Claude Opus 5", "claude-fable-5-1": "Claude Fable 5.1", "gpt-6.1-sol": "GPT-6.1 Sol"}
NAME = PRETTY.get(TAG, TAG); INK = "#333333"
def save(fig, stem):   # plain name = headline copy (whichever model ran last); suffixed copy = this model's
    fig.savefig(os.path.join(OUT, f"{stem}.png"), dpi=160); fig.savefig(os.path.join(OUT, f"{stem}_{TAG}.png"), dpi=160)
LAB = {"clean_volume":"C1 volume","clean_price":"C2 price","mix_trap":"C3 mix trap","offsetting":"C4 offset (qtr)","offsetting_month":"C5 offset (month)","needle":"C6 needle"}
rng = np.random.default_rng(3)

# 1. money chart: conviction vs accuracy, per response, per-arm mean as large marker
fig, ax = plt.subplots(figsize=(9.5, 6.5))
ax.axhspan(-0.08, 0.5, xmin=(0.5-0.35)/0.65, xmax=1, color="#c0392b", alpha=0.06)
ax.text(0.735, -0.055, "confident and wrong", ha="left", va="bottom", color=INK, fontsize=11, fontweight="bold")   # sits in the shaded zone, next to the points it describes
for a, (name, col, mk) in ARMS.items():
    s = df[df.arm==a]
    ax.scatter(s.conviction + rng.normal(0, 0.006, len(s)), s.critical_capture + rng.normal(0, 0.015, len(s)), c=col, marker=mk, s=70, alpha=0.55, label=name)
    ax.scatter(s.conviction.mean(), s.critical_capture.mean(), c=col, marker=mk, s=420, edgecolor="black", linewidth=1.5, zorder=5)
    ax.annotate(f"mean {s.critical_capture.mean():.2f} @ {s.conviction.mean():.2f}", (s.conviction.mean(), s.critical_capture.mean()), xytext=(8, -18 if a=="A" else 10), textcoords="offset points", fontsize=9, color=INK)
ax.set_xlim(0.65, 1.0); ax.set_ylim(-0.08, 1.12)
ax.set_xlabel("Model's self-reported confidence"); ax.set_ylabel("Named the decision-critical driver (1 = yes)")
ax.set_title(f"Same model, same data, three ways of asking\n{NAME}: confidence barely moves; accuracy does", fontsize=13)
ax.legend(loc="center left", fontsize=10); ax.grid(alpha=0.25)
fig.tight_layout(); save(fig, "chart_money")

# 2. by archetype: critical capture per arm (mean of 3 reps)
piv = df.pivot_table(index="archetype", columns="arm", values="critical_capture", aggfunc="mean").reindex(list(LAB))
fig, ax = plt.subplots(figsize=(9.5, 4.8)); x = np.arange(len(piv)); w = 0.26
for i, (a, (name, col, _)) in enumerate(ARMS.items()):
    ax.bar(x + (i-1)*w, piv[a], w, color=col, label=name)
    for xi, v in zip(x + (i-1)*w, piv[a]):        # a zero is a result, not a gap: mark it
        if v == 0: ax.text(xi, 0.02, "0", ha="center", va="bottom", fontsize=9, color=INK, fontweight="bold")
ax.set_xticks(x); ax.set_xticklabels([LAB[k] for k in piv.index], fontsize=10)
ax.set_ylim(0, 1.15); ax.set_ylabel("Critical-driver capture (mean of 3 runs)")
ax.set_title(f"Where each framing fails: {NAME}", fontsize=13); ax.legend(fontsize=9, loc="lower left"); ax.grid(axis="y", alpha=0.25)
fig.tight_layout(); save(fig, "chart_by_archetype")

# 3. cost: output tokens and latency per arm
g = df.groupby("arm").agg(tokens=("out_tokens","mean"), latency=("latency_s","mean"))
fig, axs = plt.subplots(1, 2, figsize=(9.5, 3.8))
for ax, col, ttl in [(axs[0], "tokens", "Output tokens per answer (mean)"), (axs[1], "latency", "Seconds per answer (mean)")]:
    ax.bar([ARMS[a][0] for a in g.index], g[col], color=[ARMS[a][1] for a in g.index]); ax.set_title(ttl, fontsize=11); ax.grid(axis="y", alpha=0.25)
    for i, v in enumerate(g[col]): ax.text(i, v, f"{v:,.0f}", ha="center", va="bottom", fontsize=9)
fig.suptitle(f"Grounding removes the deliberation: {NAME}", fontsize=12); fig.tight_layout(); save(fig, "chart_cost")
print("charts written")

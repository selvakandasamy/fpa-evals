"""Read-only: more of the facts the write-up uses. (1) mix trap by way of asking, per model; (2) needle by way of asking, per model;
(3) run dates; (4) the no-thinking Sonnet run; (5) input tokens per route; (6) number of period pairs scanned."""
import csv, json, os, statistics as st

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
A = os.path.join(ROOT, "out", "synthetic")
TAGS = ["claude-haiku-4-5-20251001", "claude-sonnet-5", "claude-opus-5", "claude-fable-5-1", "gpt-6.1-sol"]


def scores(tag):
    return list(csv.DictReader(open(os.path.join(A, f"scores_{tag}.csv"))))


print("== passes of 3 by case and way of asking (A table only / B definitions / C bridge)")
for cid in ("C1", "C2", "C3", "C4", "C5", "C6"):
    line = []
    for tag in TAGS:
        rows = scores(tag)
        line.append(tag.split("-")[1][:6] + " " + "/".join(str(sum(float(r["critical_capture"]) == 1.0 for r in rows if r["arm"] == a and r["case_id"] == cid)) for a in "ABC"))
    print(f"  {cid} {rows[[r['case_id'] for r in rows].index(cid)]['archetype']:18s}", " | ".join(line))

print("\n== run dates")
for tag in TAGS + ["claude-sonnet-5-nothink"]:
    rr = json.load(open(os.path.join(A, "runs", tag + ".json")))
    ts = sorted(str(r.get("ts")) for r in rr)
    print(f"  {tag:28s} n={len(rr)} parsed={sum(1 for r in rr if r['parsed'])} first {ts[0][:19]} last {ts[-1][:19]}")

print("\n== Sonnet 5 with thinking off (low effort)")
rows = scores("claude-sonnet-5-nothink")
print("  ", " / ".join(f"{sum(float(r['critical_capture']) == 1.0 for r in rows if r['arm'] == a)}/{sum(1 for r in rows if r['arm'] == a)}" for a in "ABC"))

print("\n== input tokens per call in the original runs")
for tag in TAGS:
    rr = [r for r in json.load(open(os.path.join(A, "runs", tag + ".json"))) if r["parsed"]]
    ins = [r["usage"]["in"] for r in rr if r["usage"].get("in") is not None]
    print(f"  {tag:28s} min {min(ins):,} median {st.median(ins):,.0f} mean {st.mean(ins):,.0f} max {max(ins):,}")
print("  prompt length in characters (table only / definitions / bridge), case C3:",
      [len(json.load(open(os.path.join(A, 'runs', 'prompts.json')))[a]['C3']) for a in 'ABC'])

print("\n== period pairs scanned")
print("  rows in scan_all_pairs.csv:", sum(1 for _ in csv.DictReader(open(os.path.join(A, "scan_all_pairs.csv")))))

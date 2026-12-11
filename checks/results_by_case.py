"""Read-only: results by case and by way of asking, recomputed from the score files and run files of the main test (270 answers).
1. Passes by case and way of asking, pooled over the five models (out of 15) and for the four Claude models (out of 12).
2. Overall passes by way of asking (out of 90) and per model (out of 18).
3. What the table-only misses look like on the two offsetting cases.
4. The answer keys of all six cases.
"""
import csv, json, os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
A = os.path.join(ROOT, "out", "synthetic")
TAGS = ["claude-haiku-4-5-20251001", "claude-sonnet-5", "claude-opus-5", "claude-fable-5-1", "gpt-6.1-sol"]
CLAUDE = TAGS[:4]
ARMS = {"A": "table only", "B": "table + definitions", "C": "table + bridge"}
cases = {c["case_id"]: c for c in json.load(open(os.path.join(A, "cases.json")))}


def scores(tag):
    return list(csv.DictReader(open(os.path.join(A, f"scores_{tag}.csv"))))


def ok(r):
    return float(r["critical_capture"]) == 1.0


print("== 1. PASSES BY CASE AND WAY OF ASKING")
print(f"{'case':30s} {'all five models (of 15)':>28s}   {'four Claude models (of 12)':>28s}   {'GPT (of 3)':>12s}")
tot = {a: 0 for a in ARMS}
for cid in sorted(cases):
    arch = cases[cid]["answer_key"]["archetype"]
    allm = [sum(ok(r) for t in TAGS for r in scores(t) if r["arm"] == a and r["case_id"] == cid) for a in ARMS]
    cl = [sum(ok(r) for t in CLAUDE for r in scores(t) if r["arm"] == a and r["case_id"] == cid) for a in ARMS]
    gp = [sum(ok(r) for r in scores(TAGS[4]) if r["arm"] == a and r["case_id"] == cid) for a in ARMS]
    n = sum(1 for t in TAGS for r in scores(t) if r["arm"] == "A" and r["case_id"] == cid)
    for a, v in zip(ARMS, allm):
        tot[a] += v
    print(f"{cid} {arch:27s} {allm[0]:>8d} {allm[1]:>8d} {allm[2]:>8d}   {cl[0]:>12d} {cl[1]:>7d} {cl[2]:>7d}   {gp[0]:>4d} {gp[1]:>3d} {gp[2]:>3d}   (n per cell {n})")
print("   totals of 90:", {ARMS[a]: f"{v} = {v / 90:.1%}" for a, v in tot.items()})
print("   controls, table only:", sum(ok(r) for t in TAGS for r in scores(t) if r["arm"] == "A" and r["case_id"] in ("C1", "C2")), "of 30")

print("\n== 2. PER MODEL (of 18)")
for t in TAGS:
    rows = scores(t)
    p = [sum(ok(r) for r in rows if r["arm"] == a) for a in ARMS]
    print(f"   {t:28s} {p[0]:2d} {p[1]:2d} {p[2]:2d}   = {p[0] / 18:.0%} {p[1] / 18:.0%} {p[2] / 18:.0%}")
best_alone = max(sum(ok(r) for r in scores(t) if r["arm"] == "A") for t in TAGS)
print(f"   best table-only score of any model: {best_alone}/18 = {best_alone / 18:.0%};  Haiku 4.5 with the bridge: {sum(ok(r) for r in scores(TAGS[0]) if r['arm'] == 'C')}/18")

print("\n== 3. ANSWER KEYS")
for cid in sorted(cases):
    c = cases[cid]; k = c["answer_key"]; b = k["bridge"]
    print(f"   {cid} {k['archetype']:18s} {c['base_label']} vs {c['comp_label']} ({c['grain']})  volume {b['volume']:+,} price {b['price']:+,} mix {b['mix']:+,} total {b['total']:+,}  critical={k['critical_drivers']} needle={k.get('needle_product')}")

print("\n== 4. TABLE-ONLY MISSES ON THE OFFSETTING CASES AND THE CLEAN-PRICE CONTROL")
for cid in ("C2", "C4", "C5"):
    k = cases[cid]["answer_key"]
    for t in TAGS:
        runs = {(r["arm"], r["case_id"], int(r["rep"])): r for r in json.load(open(os.path.join(A, "runs", t + ".json"))) if r["parsed"]}
        for r in scores(t):
            if r["arm"] != "A" or r["case_id"] != cid or ok(r):
                continue
            p = runs[("A", cid, int(r["rep"]))]["parsed"]
            ds = sorted(p.get("drivers", []), key=lambda d: d.get("rank", 99))
            print(f"   {cid} {t} r{r['rep']} critical={k['critical_drivers']} list=" + "; ".join(f"{d.get('rank')}:{d.get('driver_type')}:{str(d.get('direction'))[:3]}:{d.get('magnitude_usd')}" for d in ds))
            print("        ", str(p.get("narrative", ""))[:260])

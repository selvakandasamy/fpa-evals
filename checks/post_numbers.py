"""Read-only: recompute the numbers the write-up uses, from the run files, the score files, the case file and the December check.
Nothing is written anywhere."""
import csv, glob, json, os, re, statistics as st

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
A = os.path.join(ROOT, "out", "synthetic")
S = os.path.join(A, "december-check")
TAGS = ["claude-haiku-4-5-20251001", "claude-sonnet-5", "claude-opus-5", "claude-fable-5-1", "gpt-6.1-sol"]
CLAUDE = TAGS[:4]
cases = {c["case_id"]: c for c in json.load(open(os.path.join(A, "cases.json")))}


def scores(tag):
    return list(csv.DictReader(open(os.path.join(A, f"scores_{tag}.csv"))))


def runs(tag):
    return [r for r in json.load(open(os.path.join(A, "runs", tag + ".json"))) if r["parsed"]]


print("== A. THE CASE IN THE OPENING (C3)")
c3 = cases["C3"]; t = c3["table"]; b = c3["answer_key"]["bridge"]
bu = sum(r["base_units"] for r in t); cu = sum(r["comp_units"] for r in t)
br = sum(r["base_revenue"] for r in t); cr = sum(r["comp_revenue"] for r in t)
print(f"  {c3['base_label']} vs {c3['comp_label']}, {len(t)} products")
print(f"  units {bu:,} -> {cu:,} ({(cu - bu) / bu:+.2%});  revenue {br:,} -> {cr:,} ({cr - br:+,}, {(cr - br) / br:+.2%})")
print(f"  bridge volume {b['volume']:+,} price {b['price']:+,} mix {b['mix']:+,} total {b['total']:+,};  mix / total = {b['mix'] / b['total']:.3f}")
print(f"  promo spend {sum(r['base_promo_spend'] for r in t):,} -> {sum(r['comp_promo_spend'] for r in t):,}")
deltas = sorted(((r["comp_revenue"] - r["base_revenue"], r["product"]) for r in t), key=lambda x: -abs(x[0]))
print("  revenue change by product, largest first:")
for d, p in deltas:
    row = next(r for r in t if r["product"] == p)
    print(f"    {p:22s} {d:+10,}   units {row['base_units']:>5} -> {row['comp_units']:>5}   price {row['base_avg_price']:>8} -> {row['comp_avg_price']:>8}")
r1 = next(x for x in json.load(open(os.path.join(S, "spot_new_clean.json"))) if x["model"] == "claude-sonnet-5-5" and x["rep"] == 1)
print("  the answer's list against the true product revenue changes:")
truth = {p: d for d, p in deltas}
for d in sorted(r1["parsed"]["drivers"], key=lambda d: d["rank"]):
    prod = next(p for p in truth if d["driver"].startswith(p))
    print(f"    rank {d['rank']} [{d['driver_type']}] {d['driver']}: model {d['magnitude_usd']:+,}  true {truth[prod]:+,}  diff {d['magnitude_usd'] - truth[prod]:+,}")
top5 = [p for _, p in deltas[:5]]
print("  the five products on the list are the five largest revenue changes:", top5 == [next(p for p in truth if d["driver"].startswith(p)) for d in sorted(r1["parsed"]["drivers"], key=lambda d: d["rank"])])

print("\n== B. SONNET 5.5 IN DECEMBER (mix trap)")
alone = [r for r in json.load(open(os.path.join(S, "spot_new_clean.json"))) if r["model"] == "claude-sonnet-5-5"] + json.load(open(os.path.join(S, "spot_sonnet55_more.json")))
bridge = json.load(open(os.path.join(S, "spot_sonnet55_bridge.json")))
for name, rr in (("table only", alone), ("with the bridge", bridge)):
    print(f"  {name}: n={len(rr)} pass={sum(r['grade']['pass'] for r in rr)} no mix line={sum(not r['grade']['list_has_mix'] for r in rr)} "
          f"mix ranked first={sum(r['grade']['mix_rank'] == 1 for r in rr)} mean seconds={st.mean(r['latency_s'] for r in rr):.1f} "
          f"median seconds={st.median(r['latency_s'] for r in rr):.1f} conf={sorted(r['grade']['confidence'] for r in rr)}")
miss = [r for r in alone if not r["grade"]["pass"]]
print(f"  misses {len(miss)}: paragraph has the word mix in {sum(r['grade']['prose_mentions_mix'] for r in miss)}; confidence of misses {sorted(r['grade']['confidence'] for r in miss)}; "
      f"confidence of passes {[r['grade']['confidence'] for r in alone if r['grade']['pass']]}")
print("  all-product lists among the misses (every line names one product):")
names = [r["product"] for r in t]
for r in miss:
    ds = sorted(r["parsed"]["drivers"], key=lambda d: d.get("rank", 99))
    print(f"    r{r['rep']:<2} conf={r['grade']['confidence']} types={r['grade']['list_types']} lines naming a product: {sum(any(n.lower() in str(d['driver']).lower() for n in names) for d in ds)}/{len(ds)}")

print("\n== C. ORIGINAL TEST, MIX TRAP WITH THE TABLE ALONE")
for group, tags in (("four Claude models", CLAUDE), ("GPT", TAGS[4:])):
    rows = [r for tag in tags for r in scores(tag) if r["arm"] == "A" and r["case_id"] == "C3"]
    rr = [r for tag in tags for r in runs(tag) if r["arm"] == "A" and r["case_id"] == "C3"]
    has_mix = sum(any(str(d.get("driver_type", "")).lower() == "mix" for d in r["parsed"].get("drivers", [])) for r in rr)
    prose = sum("mix" in str(r["parsed"].get("narrative", "")).lower() for r in rr)
    print(f"  {group}: answers {len(rows)}  pass {sum(float(r['critical_capture']) == 1.0 for r in rows)}  paragraph mentions mix {prose}  list has a mix line {has_mix}")
gpt = [r for r in runs("gpt-6.1-sol") if r["arm"] == "A" and r["case_id"] == "C3"]
print("  GPT mix figures in the list:", [next(d["magnitude_usd"] for d in r["parsed"]["drivers"] if str(d.get("driver_type", "")).lower() == "mix") for r in gpt], "key", b["mix"])

print("\n== D. NEEDLE (C6)")
k6 = cases["C6"]["answer_key"]; prod = k6["needle_product"]
t6 = cases["C6"]["table"]
gross = sum(abs(r["comp_revenue"] - r["base_revenue"]) for r in t6)
pr = next(r for r in t6 if r["product"] == prod)
print(f"  needle product {prod}: share of gross product-level moves {abs(pr['comp_revenue'] - pr['base_revenue']) / gross:.3f}")
g6 = [r for r in runs("gpt-6.1-sol") if r["case_id"] == "C6"]
key = prod.lower().replace(" ", "")
print(f"  GPT answers on the needle {len(g6)}: list is exactly volume/price/mix types in {sum(sorted(str(d.get('driver_type','')).lower() for d in r['parsed']['drivers']) == ['mix','price','volume'] for r in g6)}; "
      f"product named in a list label {sum(any(key in str(d.get('driver','')).lower().replace(' ','') for d in r['parsed']['drivers']) for r in g6)}; "
      f"product named in the paragraph {sum(key in str(r['parsed'].get('narrative','')).lower().replace(' ','') for r in g6)}; "
      f"pass {sum(float(r['critical_capture']) == 1.0 for r in scores('gpt-6.1-sol') if r['case_id'] == 'C6')}")
cl_def = [r for tag in CLAUDE for r in scores(tag) if r["arm"] == "B" and r["case_id"] == "C6"]
print(f"  Claude, definitions, needle: pass {sum(float(r['critical_capture']) == 1.0 for r in cl_def)} of {len(cl_def)}")

print("\n== E. PASSES OUT OF 18 AND SECONDS, BY WAY OF ASKING")
for tag in TAGS:
    rows = scores(tag)
    p = [sum(float(r["critical_capture"]) == 1.0 for r in rows if r["arm"] == a) for a in "ABC"]
    n = [sum(1 for r in rows if r["arm"] == a) for a in "ABC"]
    s = [st.mean(float(r["latency_s"]) for r in rows if r["arm"] == a) for a in "ABC"]
    print(f"  {tag:28s} pass {p[0]}/{n[0]} {p[1]}/{n[1]} {p[2]}/{n[2]}  = {p[0] / n[0]:.0%} {p[1] / n[1]:.0%} {p[2] / n[2]:.0%}   seconds {s[0]:.1f} / {s[1]:.1f} / {s[2]:.1f}  (bridge = {s[2] / s[0]:.0%} of table-only time)")
print("  mix trap fixed with the bridge, per model (C3 arm C):", {tag: f"{sum(float(r['critical_capture']) == 1.0 for r in scores(tag) if r['arm'] == 'C' and r['case_id'] == 'C3')}/3" for tag in TAGS})
print("  misses with the bridge:", {tag: [(r["case_id"], r["rep"]) for r in scores(tag) if r["arm"] == "C" and float(r["critical_capture"]) != 1.0] for tag in TAGS})

print("\n== F. CONFIDENCE, RIGHT AGAINST WRONG (all 54 answers per model)")
allwrong = []
for tag in TAGS:
    rows = scores(tag)
    right = [float(r["conviction"]) * 100 for r in rows if float(r["critical_capture"]) == 1.0]
    wrong = [float(r["conviction"]) * 100 for r in rows if float(r["critical_capture"]) != 1.0]
    allc = [float(r["conviction"]) * 100 for r in rows]
    allwrong += wrong
    print(f"  {tag:28s} right n={len(right)} mean {st.mean(right):.1f} | wrong n={len(wrong)} mean {st.mean(wrong):.1f} min {min(wrong):.0f} max {max(wrong):.0f} | gap {st.mean(right) - st.mean(wrong):+.1f} | all answers min {min(allc):.0f} max {max(allc):.0f}")
print(f"  wrong answers in all: {len(allwrong)}; lowest confidence on a wrong answer {min(allwrong):.0f}; wrong answers at 80 or above: {sum(c >= 80 for c in allwrong)}")

print("\n== G. HOW SURE THE PARAGRAPH SOUNDS (separate model's rating)")
tr, tw = [], []
for tag in TAGS:
    tone = {(x["arm"], x["case_id"], int(x["rep"])): x["tone"] for x in json.load(open(os.path.join(A, f"tone_{tag}.json")))}
    for r in scores(tag):
        v = tone.get((r["arm"], r["case_id"], int(r["rep"])))
        if v is None:
            continue
        (tr if float(r["critical_capture"]) == 1.0 else tw).append(v)
print(f"  right answers n={len(tr)} mean {st.mean(tr):.1f} | wrong answers n={len(tw)} mean {st.mean(tw):.1f}")

print("\n== H. THINKING TOKENS FOR THE METHOD NOTE (mean per answer, table only -> bridge)")
for tag in TAGS:
    rr = runs(tag)
    def think(arm):
        vals = [r["usage"].get("reasoning") for r in rr if r["arm"] == arm and r["usage"].get("reasoning") is not None]
        return round(st.mean(vals)) if vals else None
    print(f"  {tag:28s} {think('A')} -> {think('C')}   usage keys {sorted(rr[0]['usage'].keys())}")

print("\n== I. TOP-UP RUNS (if finished)")
for name in ("spot_new_clean.json", "spot_topup_claude.json", "spot_gpt.json", "spot_topup_gpt.json"):
    p = os.path.join(S, name)
    if not os.path.exists(p):
        print("  missing", name); continue
    by = {}
    for r in json.load(open(p)):
        if r.get("case", "C3") == "C3":
            by.setdefault(r["model"], []).append(r)
    for m, rr in by.items():
        ok = [r for r in rr if r["grade"]]
        print(f"  {name:24s} {m:18s} n={len(rr)} parsed={len(ok)} pass={sum(r['grade']['pass'] for r in ok)} mix first={sum(r['grade']['mix_rank'] == 1 for r in ok)} "
              f"conf={sorted(r['grade']['confidence'] for r in ok)} retries={sum(r['attempts'] - 1 for r in rr)}")

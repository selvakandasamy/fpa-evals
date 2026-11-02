"""cases.py — build the case set from the scan. Selection rule: portfolio level (all 16
products), one case per archetype, chosen from out/scan_all_pairs.csv by the rule below.
Emits cases.json with the neutral data table (shown to every arm) and the answer key
(shown only to the grounded arm, as the bridge output)."""
import json, os, pandas as pd
from load import load, ROOT, OUT
from bridge import Row, net_bridge

df = load()
# Selection rules, applied to out/<dataset>/scan_all_pairs.csv (one case per archetype):
scan = pd.read_csv(os.path.join(OUT, "scan_all_pairs.csv"))
scan["tags"] = scan.tags.apply(eval)
def pick(tag, extra=None, key=lambda r: abs(r.total), prefer=None):
    sub = scan[scan.tags.apply(lambda t: tag in t)]
    if extra is not None: sub = sub[sub.apply(extra, axis=1)]
    if prefer is not None and (sub.grain == prefer).any(): sub = sub[sub.grain == prefer]
    if sub.empty: return None
    return sub.loc[sub.apply(key, axis=1).idxmax()]
RULES = [
 ("C1","clean_volume", lambda: pick("clean_volume", prefer="YoY"), "largest YoY pair where volume >= 70% of gross driver magnitude"),
 ("C2","clean_price",  lambda: pick("clean_price"), "largest pair where price >= 70% of gross driver magnitude"),
 ("C3","mix_trap",     lambda: pick("mix_trap", extra=lambda r: np.sign(r.total) != np.sign(r.volume)), "mix is the largest driver AND total moves against volume"),
 ("C4","offsetting",   lambda: pick("offsetting", key=lambda r: max(abs(r.volume),abs(r.price))), "|total| < 25% of top driver and 2nd driver >= 50% of top; largest gross"),
 ("C5","offsetting_month", lambda: pick("offsetting", extra=lambda r: r.grain in ("MoM","YoY"), key=lambda r: min(abs(r.volume),abs(r.price),abs(r.mix)) * 0 + sorted([abs(r.volume),abs(r.price),abs(r.mix)])[1]), "offsetting at monthly grain; largest second driver"),
 ("C6","needle",       lambda: pick("needle", key=lambda r: r.top_share, prefer="YoY"), "YoY pair where one product >= 50% of gross product-level moves; highest share"),
]
import numpy as np
SEL = []
used = set()
for cid, arch, fn, rule in RULES:
    r = fn()
    if r is None: print(f"!! no candidate for {arch}"); continue
    if (r.base, r.comp) in used:   # avoid duplicate pair between C4/C5
        alt = scan[(scan.tags.apply(lambda t: "offsetting" in t)) & ~scan.apply(lambda x: (x.base, x.comp) in used, axis=1)]
        if alt.empty: print(f"!! duplicate for {arch}"); continue
        r = alt.iloc[0]
    used.add((r.base, r.comp))
    SEL.append((cid, arch, r.grain, r.base, r.comp, rule))
def sel(label):
    return df[df.period==label] if not label.endswith(("Q1","Q2","Q3","Q4")) else df[df.quarter==label]

cases = []
for cid, arch, grain, b0, b1, rule in SEL:
    g0 = sel(b0).groupby("Product").agg(q=("Volume","sum"), r=("Revenue","sum"), promo=("Promo","sum"))
    g1 = sel(b1).groupby("Product").agg(q=("Volume","sum"), r=("Revenue","sum"), promo=("Promo","sum"))
    rows = [Row(p, g0.q[p], g0.r[p]/g0.q[p], g0.promo[p], g1.q[p], g1.r[p]/g1.q[p], g1.promo[p]) for p in g0.index]
    b = net_bridge(rows)
    drivers = sorted([("volume",b["volume"]),("price",b["price"]),("mix",b["mix"])], key=lambda x:-abs(x[1]))
    critical = {"clean_volume":["volume"],"clean_price":["price"],"mix_trap":["mix"],
                "offsetting":[drivers[0][0], drivers[1][0]],"offsetting_month":[drivers[0][0], drivers[1][0]],"needle":["volume"]}[arch]
    table = [{"product": r.product, "base_units": round(r.q0), "base_avg_price": round(r.p0,2), "base_promo_spend": round(r.promo0),
              "base_revenue": round(r.r0), "comp_units": round(r.q1), "comp_avg_price": round(r.p1,2),
              "comp_promo_spend": round(r.promo1), "comp_revenue": round(r.r1)} for r in rows]
    cases.append({"case_id": cid, "grain": grain, "base_label": b0, "comp_label": b1, "n_products": len(rows),
        "total_variance": round(b["total"]), "table": table,
        "answer_key": {"archetype": arch, "selection_rule": rule, "critical_drivers": critical,
            "needle_product": b["by_product"][0]["product"] if arch=="needle" else None,
            "bridge": {k: round(b[k]) for k in ["volume","mix","price","total","promo","net_total"]},
            "ranked_drivers": [{"type":k,"value":round(v)} for k,v in drivers],
            "by_product_top5": [{"product":x["product"],"delta":round(x["delta"]),"share_of_gross":round(x["share_of_gross"],3)} for x in b["by_product"][:5]]}})
json.dump(cases, open(os.path.join(OUT, "cases.json"),"w"), indent=1)
for c in cases:
    k=c["answer_key"]; print(c["case_id"], k["archetype"], c["base_label"],"->",c["comp_label"], "| total", c["total_variance"], "|", k["bridge"], "| top product", k["by_product_top5"][0])

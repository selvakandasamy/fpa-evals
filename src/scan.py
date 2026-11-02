"""scan.py — compute the bridge for every candidate period pair and classify archetypes."""
import json, pandas as pd
from load import load, MO, ROOT, OUT
import os
from bridge import Row, net_bridge

df = load()

def frame(mask_base, mask_comp, label0, label1, grain):
    g0 = df[mask_base].groupby("Product").agg(q=("Volume","sum"), r=("Revenue","sum"), promo=("Promo","sum"))
    g1 = df[mask_comp].groupby("Product").agg(q=("Volume","sum"), r=("Revenue","sum"), promo=("Promo","sum"))
    rows = [Row(p, g0.q[p], g0.r[p]/g0.q[p], g0.promo[p], g1.q[p], g1.r[p]/g1.q[p], g1.promo[p]) for p in g0.index]
    b = net_bridge(rows)
    b.update(base=label0, comp=label1, grain=grain)
    return b

pairs = []
ts = sorted(df.t.unique())
lab = {t: df[df.t==t].period.iloc[0] for t in ts}
for t in ts:
    if t-1 in ts:  pairs.append(frame(df.t==t-1, df.t==t, lab[t-1], lab[t], "MoM"))
    if t-12 in ts: pairs.append(frame(df.t==t-12, df.t==t, lab[t-12], lab[t], "YoY"))
qs = sorted(df.quarter.unique(), key=lambda s: (int(s[2:4]), int(s[-1])))
qs = [q for q in qs if (df.quarter==q).sum() == 48]           # full quarters only
qi = {q: (int(q[2:4])*4 + int(q[-1])) for q in qs}
for q in qs:
    prev = [p for p in qs if qi[p] == qi[q]-1]; yoy = [p for p in qs if qi[p] == qi[q]-4]
    if prev: pairs.append(frame(df.quarter==prev[0], df.quarter==q, prev[0], q, "QoQ"))
    if yoy:  pairs.append(frame(df.quarter==yoy[0], df.quarter==q, yoy[0], q, "YoY-Q"))

def classify(b):
    d = {"volume": b["volume"], "price": b["price"], "mix": b["mix"]}
    mag = {k: abs(v) for k, v in d.items()}
    top = max(mag, key=mag.get); gross = sum(mag.values())
    tags = []
    if top == "volume" and mag["volume"] >= 0.7*gross: tags.append("clean_volume")
    if top == "price"  and mag["price"]  >= 0.7*gross: tags.append("clean_price")
    ranked = sorted(d.items(), key=lambda kv: -abs(kv[1]))
    if top == "mix" and mag["mix"] >= 1.5*abs(ranked[1][1]): tags.append("mix_trap")
    big = [abs(v) for _, v in ranked]
    opposed = (ranked[0][1] > 0) != (ranked[1][1] > 0)
    if abs(b["total"]) < 0.25*big[0] and big[1] >= 0.5*big[0] and opposed: tags.append("offsetting")
    if b["by_product"][0]["share_of_gross"] >= 0.5: tags.append("needle")
    if b["total"] > 0 and b["net_total"] < 0: tags.append("promo_reverses_sign")
    if abs(b["promo"]) > max(mag.values()): tags.append("promo_dominant")
    return tags, top

out = []
for b in pairs:
    tags, top = classify(b)
    out.append({"grain": b["grain"], "base": b["base"], "comp": b["comp"], "total": round(b["total"]),
                "volume": round(b["volume"]), "price": round(b["price"]), "mix": round(b["mix"]),
                "promo": round(b["promo"]), "net_total": round(b["net_total"]), "top": top,
                "top_product": b["by_product"][0]["product"], "top_share": round(b["by_product"][0]["share_of_gross"],2),
                "tags": tags})
res = pd.DataFrame(out)
res.to_csv(os.path.join(OUT, "scan_all_pairs.csv"), index=False)
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 200)
print("pairs scanned:", len(res), "| by grain:", res.grain.value_counts().to_dict())
print("\ntop driver frequency:", res.top.value_counts().to_dict())
from collections import Counter
print("archetype frequency:", Counter(t for ts in res.tags for t in ts))
print("\n=== candidates by archetype (portfolio level, 16 products) ===")
for tag in ["clean_volume","clean_price","mix_trap","offsetting","needle","promo_reverses_sign","promo_dominant"]:
    sub = res[res.tags.apply(lambda t: tag in t)]
    print(f"\n-- {tag}: {len(sub)}")
    print(sub[["grain","base","comp","total","volume","price","mix","promo","net_total","top_product","top_share"]].to_string(index=False))

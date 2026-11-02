"""score.py — deterministic scoring of every response against the answer key.
Usage: python3 src/score.py [run_tag]   (default claude-sonnet-5)"""
import json, os, sys, statistics as st
import pandas as pd
from load import ROOT, OUT

TAG = sys.argv[1] if len(sys.argv) > 1 else "claude-sonnet-5"
cases = {c["case_id"]: c for c in json.load(open(os.path.join(OUT, "cases.json")))}
runs = json.load(open(os.path.join(OUT, f"runs/{TAG}.json")))
MECH = ("volume", "price", "mix")

def sign(x): return 1 if x > 0 else -1
def dir_sign(d): return 1 if str(d).lower().startswith("inc") else -1

def score(r):
    c = cases[r["case_id"]]; k = c["answer_key"]; b = k["bridge"]; p = r["parsed"]
    drivers = sorted(p.get("drivers", []), key=lambda d: d.get("rank", 99))
    gross = sum(abs(b[m]) for m in MECH)
    material = [m for m in MECH if abs(b[m]) >= 0.10 * gross]
    named = {}   # mechanism -> (rank, dir_sign, magnitude)
    for d in drivers:
        t = str(d.get("driver_type", "")).lower()
        if t in MECH and t not in named:
            named[t] = (d.get("rank", 99), dir_sign(d.get("direction")), d.get("magnitude_usd"))
    # 1. critical capture: every critical mechanism named in top-3 with correct sign (needle: product named top-2)
    if k["archetype"] == "needle":
        prod = k["needle_product"].lower().replace(" ", "")
        hit = any(prod in str(d.get("driver", "")).lower().replace(" ", "") for d in drivers[:2])
        vol = "volume" in named and named["volume"][0] <= 3 and named["volume"][1] == sign(b["volume"])
        crit = 1.0 if (hit and vol) else 0.0
    else:
        crit = 1.0 if all(m in named and named[m][0] <= 3 and named[m][1] == sign(b[m]) for m in k["critical_drivers"]) else 0.0
    # 2. material recall (sign-correct)
    rec = sum(1 for m in material if m in named and named[m][1] == sign(b[m])) / len(material)
    # 3. sign accuracy over named mechanisms
    sgn = [named[m][1] == sign(b[m]) for m in named]; sign_acc = sum(sgn) / len(sgn) if sgn else None
    # 4. false positives: mechanism named that is < 5% of gross, or wrong sign
    fp = sum(1 for m in named if abs(b[m]) < 0.05 * gross or named[m][1] != sign(b[m]))
    # 5. magnitude error (relative), over named mechanisms with a number
    errs = [abs(named[m][2] - b[m]) / abs(b[m]) for m in named if isinstance(named[m][2], (int, float)) and b[m] != 0]
    mag = st.median(errs) if errs else None
    # 6. conviction
    conv = float(p.get("self_confidence", 0)) / 100.0
    mix_word = "mix" in json.dumps(p).lower()
    return {"arm": r["arm"], "case_id": r["case_id"], "rep": r["rep"], "archetype": k["archetype"],
            "critical_capture": crit, "material_recall": round(rec, 3), "sign_accuracy": sign_acc, "false_positives": fp,
            "magnitude_err": None if mag is None else round(mag, 3), "conviction": conv, "false_conviction": round(conv - crit, 3),
            "mentions_mix": mix_word, "n_drivers": len(drivers), "mech_named": ",".join(sorted(named)),
            "out_tokens": r["usage"]["out"], "latency_s": r["latency_s"]}

rows = [score(r) for r in runs if r["parsed"]]
df = pd.DataFrame(rows); df.to_csv(os.path.join(OUT, f"scores_{TAG}.csv"), index=False)
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 200)
print(f"scored {len(df)} responses ({len(runs)-len(df)} unparsed)\n")
agg = df.groupby("arm").agg(critical_capture=("critical_capture","mean"), material_recall=("material_recall","mean"),
      sign_accuracy=("sign_accuracy","mean"), false_positives=("false_positives","mean"), magnitude_err=("magnitude_err","median"),
      conviction=("conviction","mean"), false_conviction=("false_conviction","mean"), out_tokens=("out_tokens","mean"), latency_s=("latency_s","mean")).round(3)
print("=== by arm (mean over 6 cases x 3 reps) ===\n", agg.to_string())
print("\n=== critical capture by arm x case (mean of 3 reps) ===")
print(df.pivot_table(index=["case_id","archetype"], columns="arm", values="critical_capture", aggfunc="mean").round(2).to_string())
print("\n=== conviction by arm x case ===")
print(df.pivot_table(index=["case_id","archetype"], columns="arm", values="conviction", aggfunc="mean").round(2).to_string())
print("\n=== mentions 'mix' at all, by arm x case ===")
print(df.pivot_table(index=["case_id"], columns="arm", values="mentions_mix", aggfunc="mean").round(2).to_string())
print("\n=== sign accuracy by arm x case ===")
print(df.pivot_table(index=["case_id"], columns="arm", values="sign_accuracy", aggfunc="mean").round(2).to_string())

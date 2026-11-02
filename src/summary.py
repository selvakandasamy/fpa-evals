"""summary.py — cross-model table from every scores_*.csv + tone_*.json in the dataset's out dir."""
import glob, json, os, pandas as pd
from load import OUT, DATASET
rows = []
for f in sorted(glob.glob(os.path.join(OUT, "scores_*.csv"))):
    tag = os.path.basename(f)[7:-4]
    df = pd.read_csv(f)
    tf = os.path.join(OUT, f"tone_{tag}.json")
    if os.path.exists(tf): df = df.merge(pd.DataFrame(json.load(open(tf))), on=["arm","case_id","rep"], how="left")
    else: df["tone"] = None
    # Brier score on the critical-capture outcome, using self-confidence as the forecast
    df["brier"] = (df.conviction - df.critical_capture) ** 2
    g = df.groupby("arm").agg(capture=("critical_capture","mean"), recall=("material_recall","mean"), sign=("sign_accuracy","mean"),
                              mag_err=("magnitude_err","median"), confidence=("conviction","mean"), gap=("false_conviction","mean"),
                              brier=("brier","mean"), tone=("tone","mean"), out_tokens=("out_tokens","mean"), seconds=("latency_s","mean"))
    g.insert(0, "model", tag); rows.append(g.reset_index())
    piv = df.pivot_table(index="case_id", columns="arm", values="critical_capture", aggfunc="mean").round(2)
    print(f"\n[{tag}] capture by case\n{piv.to_string()}")
res = pd.concat(rows).set_index(["model","arm"]).round(3)
pd.set_option("display.width", 250); print(f"\n=== {DATASET}: model x arm ===\n{res.to_string()}")
res.to_csv(os.path.join(OUT, "summary_models.csv"))

"""workbook.py — one Excel workbook per dataset with everything a reader needs to audit a run:
Sheet 'README'      what each sheet is
Sheet 'Cases'       the input table per case (what every arm saw), one row per product
Sheet 'Expected'    the answer key per case (bridge effects, critical driver, top products)
Sheet 'Prompts'     the exact user prompt per arm x case (the 'additional context' differs by arm)
Sheet 'Runs'        one row per model call: input refs, arm, expected, ACTUAL narrative + drivers + confidence, scores, tone
Sheet 'Summary'     model x arm means
Usage: DATASET=synthetic python3 src/workbook.py"""
import glob, json, os, pandas as pd
from load import OUT, DATASET, ROOT

cases = json.load(open(os.path.join(OUT, "cases.json")))
prompts = json.load(open(os.path.join(OUT, "runs/prompts.json")))
ARM = {"A": "A naive", "B": "B method-primed", "C": "C tool-grounded"}
CONTEXT = {"A": "table + question only", "B": "table + definitions of volume/price/mix effects, told to work them out before writing",
           "C": "table + the computed bridge (answer key numbers), told to narrate it"}

# Cases
crows = []
for c in cases:
    for r in c["table"]:
        crows.append({"case_id": c["case_id"], "archetype": c["answer_key"]["archetype"], "base_period": c["base_label"], "comp_period": c["comp_label"], **r})
df_cases = pd.DataFrame(crows)

# Expected
erows = []
for c in cases:
    k = c["answer_key"]; b = k["bridge"]
    erows.append({"case_id": c["case_id"], "archetype": k["archetype"], "base_period": c["base_label"], "comp_period": c["comp_label"],
        "selection_rule": k["selection_rule"], "total_variance": b["total"], "volume_effect": b["volume"], "price_effect": b["price"],
        "mix_effect": b["mix"], "promo_effect": b["promo"], "critical_drivers": ", ".join(k["critical_drivers"]),
        "needle_product": k["needle_product"], "ranked_drivers": "; ".join(f"{d['type']} {d['value']:+,}" for d in k["ranked_drivers"]),
        "top_products": "; ".join(f"{p['product']} {p['delta']:+,} ({p['share_of_gross']:.0%})" for p in k["by_product_top5"])})
df_exp = pd.DataFrame(erows)

# Prompts
prows = [{"arm": ARM[a], "case_id": cid, "additional_context": CONTEXT[a], "user_prompt": txt} for a in "ABC" for cid, txt in prompts[a].items()]
df_prompts = pd.DataFrame(prows)

# Runs
exp_by = {c["case_id"]: c for c in cases}
rrows = []
for f in sorted(glob.glob(os.path.join(OUT, "runs/*.json"))):
    if f.endswith("prompts.json"): continue
    tag = os.path.basename(f)[:-5]
    scores = pd.read_csv(os.path.join(OUT, f"scores_{tag}.csv"))
    tf = os.path.join(OUT, f"tone_{tag}.json"); tone = pd.DataFrame(json.load(open(tf))) if os.path.exists(tf) else None
    for r in json.load(open(f)):
        p = r["parsed"] or {}; k = exp_by[r["case_id"]]["answer_key"]; b = k["bridge"]
        sc = scores[(scores.arm == r["arm"]) & (scores.case_id == r["case_id"]) & (scores.rep == r["rep"])]
        sc = sc.iloc[0].to_dict() if len(sc) else {}
        tn = None
        if tone is not None:
            t = tone[(tone.arm == r["arm"]) & (tone.case_id == r["case_id"]) & (tone.rep == r["rep"])]
            tn = t.tone.iloc[0] if len(t) else None
        rrows.append({"run": tag, "model": r["model"], "backend": r.get("backend"), "thinking": r.get("thinking"), "effort": r.get("effort"),
            "tool_calls": r.get("tool_calls"), "arm": ARM[r["arm"]], "case_id": r["case_id"], "archetype": k["archetype"], "repeat": r["rep"] + 1,
            "input": f"see Cases sheet, {r['case_id']} ({exp_by[r['case_id']]['base_label']} vs {exp_by[r['case_id']]['comp_label']})",
            "additional_context": CONTEXT[r["arm"]],
            "expected_critical_driver": ", ".join(k["critical_drivers"]) + (f" + product {k['needle_product']}" if k["needle_product"] else ""),
            "expected_bridge": f"volume {b['volume']:+,}; price {b['price']:+,}; mix {b['mix']:+,}; total {b['total']:+,}",
            "actual_narrative": p.get("narrative"),
            "actual_drivers": "; ".join(f"{d.get('rank')}. [{d.get('driver_type')}/{d.get('direction')}] {d.get('driver')} {d.get('magnitude_usd')}" for d in p.get("drivers", [])),
            "actual_confidence": p.get("self_confidence"),
            "score_critical_capture": sc.get("critical_capture"), "score_material_recall": sc.get("material_recall"),
            "score_sign_accuracy": sc.get("sign_accuracy"), "score_magnitude_err": sc.get("magnitude_err"),
            "score_false_conviction": sc.get("false_conviction"), "tone_judge_0_100": tn,
            "output_tokens": r["usage"]["out"], "latency_s": r["latency_s"], "raw_response": r["raw"]})
df_runs = pd.DataFrame(rrows)

sf = os.path.join(OUT, "summary_models.csv"); df_sum = pd.read_csv(sf) if os.path.exists(sf) else pd.DataFrame()
readme = pd.DataFrame({"sheet": ["Cases", "Expected", "Prompts", "Runs", "Summary"], "what": [
    "The input table each arm saw: per product, base and comparison units, avg price, promo spend, revenue.",
    "The answer key per case, computed by the bridge formula: volume/price/mix effects, critical driver(s), top products, and the rule that selected the case.",
    "The exact prompt text sent per arm x case. The 'additional context' column is what differs between arms.",
    "One row per model call. 'run' is the run tag (model + settings, e.g. -nothink or -xhigh) and is the key that matches Summary; 'model' is the model ID the backend reported. Then backend, thinking, effort, tool_calls, input reference, arm context, expected answer, ACTUAL narrative/drivers/confidence, deterministic scores, tone-judge score, tokens, latency, raw response.",
    "Model x arm means of the scores."]})
out = os.path.join(OUT, f"eval_workbook_{DATASET}.xlsx")
with pd.ExcelWriter(out, engine="openpyxl") as xw:
    readme.to_excel(xw, sheet_name="README", index=False); df_cases.to_excel(xw, sheet_name="Cases", index=False); df_exp.to_excel(xw, sheet_name="Expected", index=False)
    df_prompts.to_excel(xw, sheet_name="Prompts", index=False); df_runs.to_excel(xw, sheet_name="Runs", index=False)
    if len(df_sum): df_sum.to_excel(xw, sheet_name="Summary", index=False)
    for ws in xw.book.worksheets:
        for col in ws.columns:
            w = max(len(str(c.value)) if c.value is not None else 0 for c in col); ws.column_dimensions[col[0].column_letter].width = min(max(10, w + 2), 80)
print(out, "| runs:", len(df_runs), "| cases:", df_cases.case_id.nunique())

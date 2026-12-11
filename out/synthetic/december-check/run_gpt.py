"""Spot check on the newer GPT model through the same Codex route arms.py used (call_codex, unchanged).
Cases: C3 (mix trap) and C6 (needle), table only. Writes only the output file you name.
Usage: python3 run_gpt.py <out.json> <reps> <model>
Env: CASES (default "C3,C6"). CASES=C3 runs the mix trap only, as the top-up run did.
"""
import json, os, sys, time, concurrent.futures as cf

SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "src")
os.environ["DATASET"] = "synthetic"
out_path, reps, model = sys.argv[1], int(sys.argv[2]), sys.argv[3]
sys.argv = ["arms.py", model]                      # arms.py picks vendor and route from the model name at import
sys.path.insert(0, SRC)
import arms                                         # noqa: E402

assert arms.VENDOR == "openai" and arms.BACKEND == "codex-cli"
saved = json.load(open(os.path.join(arms.OUT, "runs", "prompts.json")))
WANTED = tuple(os.environ.get("CASES", "C3,C6").split(","))   # CASES=C3 runs the mix trap only
CASES = {c["case_id"]: c for c in arms.cases if c["case_id"] in WANTED}
for cid, c in CASES.items():
    assert arms.prompt("A", c) == saved["A"][cid], f"prompt for {cid} differs from the saved original"
MECH = ("volume", "price", "mix")


def sign(x): return 1 if x > 0 else -1
def dir_sign(d): return 1 if str(d).lower().startswith("inc") else -1


def grade(c, p):
    """Pass rule copied from score.py, both branches."""
    k = c["answer_key"]; b = k["bridge"]
    drivers = sorted(p.get("drivers", []), key=lambda d: d.get("rank", 99))
    named = {}
    for d in drivers:
        t = str(d.get("driver_type", "")).lower()
        if t in MECH and t not in named:
            named[t] = (d.get("rank", 99), dir_sign(d.get("direction")), d.get("magnitude_usd"))
    g = {"list_types": [str(d.get("driver_type", "")).lower() for d in drivers], "list_has_mix": "mix" in named,
         "mix_rank": named["mix"][0] if "mix" in named else None, "mix_magnitude": named["mix"][2] if "mix" in named else None,
         "prose_mentions_mix": "mix" in str(p.get("narrative", "")).lower(), "confidence": p.get("self_confidence")}
    if k["archetype"] == "needle":
        prod = k["needle_product"].lower().replace(" ", "")
        names = [str(d.get("driver", "")).lower().replace(" ", "") for d in drivers]
        hit = any(prod in n for n in names[:2])
        vol = "volume" in named and named["volume"][0] <= 3 and named["volume"][1] == sign(b["volume"])
        g.update({"pass": bool(hit and vol), "product_in_top2": hit, "product_anywhere_in_list": any(prod in n for n in names),
                  "product_in_prose": prod in str(p.get("narrative", "")).lower().replace(" ", ""), "volume_ok": bool(vol)})
    else:
        g["pass"] = bool(all(m in named and named[m][0] <= 3 and named[m][1] == sign(b[m]) for m in k["critical_drivers"]))
    return g


def run_one(cid, rep):
    c = CASES[cid]; errors = []
    for attempt in range(3):
        t0 = time.time()
        try:
            res = arms.call_codex(arms.prompt("A", c))
        except Exception as e:
            errors.append(str(e)[:400]); time.sleep(10 * (attempt + 1)); continue
        parsed = arms.parse(res["text"])
        if parsed is None or res["tool_calls"]:
            errors.append("parse-fail" if parsed is None else f"tool-use x{res['tool_calls']}"); continue
        return {"model": model, "rep": rep, "route": "codex-cli", "effort": arms.EFFORT or "cli-default", "case": cid, "arm": "A",
                "attempts": attempt + 1, "errors": errors, "in": res["in"], "out": res["out"], "reasoning": res["reasoning"],
                "tool_calls": res["tool_calls"], "cost_usd": None, "latency_s": round(time.time() - t0, 1), "raw": res["text"],
                "parsed": parsed, "grade": grade(c, parsed)}
    return {"model": model, "rep": rep, "route": "codex-cli", "effort": arms.EFFORT or "cli-default", "case": cid, "arm": "A",
            "attempts": 3, "errors": errors, "raw": "", "parsed": None, "grade": None}


if __name__ == "__main__":
    jobs = [(cid, k) for cid in WANTED for k in range(reps)]
    results = []
    with cf.ThreadPoolExecutor(max_workers=2) as ex:
        for r in ex.map(lambda j: run_one(*j), jobs):
            results.append(r); g = r["grade"]
            if g is None:
                print(f"  {model} {r['case']} r{r['rep']} FAILED {r['errors']}", flush=True)
            else:
                extra = f" product_top2={g.get('product_in_top2')} product_in_list={g.get('product_anywhere_in_list')} product_in_prose={g.get('product_in_prose')}" if r["case"] == "C6" else f" mix_rank={g['mix_rank']} mix={g['mix_magnitude']}"
                print(f"  {model} {r['case']} r{r['rep']} {'PASS' if g['pass'] else 'miss'} list={g['list_types']}{extra} conf={g['confidence']} "
                      f"in={r['in']} out={r['out']} think={r['reasoning']} tools={r['tool_calls']} {r['latency_s']}s", flush=True)
            json.dump(results, open(out_path, "w"), indent=1)
    print("saved", out_path)

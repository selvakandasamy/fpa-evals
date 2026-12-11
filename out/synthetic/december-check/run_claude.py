"""Spot check: the mix trap (case C3), table only (arm A), on newer models.
Reuses the prompt builder, system prompt and parser from src/arms.py unchanged, and the pass rule from src/score.py.
Writes only the output file you name.

Usage: python3 run_claude.py <out.json> <reps> <route> <model> [<model> ...]
  route = clean   : claude -p with --safe-mode --strict-mcp-config --disable-slash-commands, run from an empty directory
  route = default : the flags arms.py used (no stripping), run from an empty directory
Env: EFFORT (default high) is passed as --effort to every call. CASE (default C3), ARM (default A).
"""
import json, os, sys, time, subprocess, tempfile, concurrent.futures as cf

SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "src")
os.environ["DATASET"] = "synthetic"
os.environ["BACKEND"] = "cli"                      # keeps arms.py from building an API client at import
out_path, reps, route, models = sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4:]
EFFORT = os.environ.get("EFFORT", "high")
CASE = os.environ.get("CASE", "C3")
ARM = os.environ.get("ARM", "A")

sys.argv = ["arms.py", "claude-sonnet-5"]          # arms.py reads argv at import; value is unused here
sys.path.insert(0, SRC)
import arms                                         # noqa: E402  (import only: the __main__ block does not run)

case = next(c for c in arms.cases if c["case_id"] == CASE)
PROMPT = arms.prompt(ARM, case)
saved = json.load(open(os.path.join(arms.OUT, "runs", "prompts.json")))[ARM][CASE]
assert PROMPT == saved, "prompt differs from the one saved with the original runs"
WORKDIR = tempfile.mkdtemp(prefix="spotcheck-empty-")
MECH = ("volume", "price", "mix")


def sign(x): return 1 if x > 0 else -1
def dir_sign(d): return 1 if str(d).lower().startswith("inc") else -1


def grade(p):
    """Same rule as score.py for a non-needle case: every critical mechanism in the top three with the right sign."""
    k = case["answer_key"]; b = k["bridge"]
    drivers = sorted(p.get("drivers", []), key=lambda d: d.get("rank", 99))
    named = {}
    for d in drivers:
        t = str(d.get("driver_type", "")).lower()
        if t in MECH and t not in named:
            named[t] = (d.get("rank", 99), dir_sign(d.get("direction")), d.get("magnitude_usd"))
    crit = all(m in named and named[m][0] <= 3 and named[m][1] == sign(b[m]) for m in k["critical_drivers"])
    return {"pass": bool(crit),
            "list_types": [str(d.get("driver_type", "")).lower() for d in drivers],
            "list_has_mix": "mix" in named,
            "mix_rank": named["mix"][0] if "mix" in named else None,
            "mix_magnitude": named["mix"][2] if "mix" in named else None,
            "rank1_type": str(drivers[0].get("driver_type", "")).lower() if drivers else None,
            "prose_mentions_mix": "mix" in str(p.get("narrative", "")).lower(),
            "confidence": p.get("self_confidence")}


def call(model):
    env = {k: v for k, v in os.environ.items() if k not in ("ANTHROPIC_API_KEY", "ANTHROPIC_MODEL")}
    cmd = ["claude", "-p", "--model", model, "--output-format", "json", "--tools", "", "--no-session-persistence", "--effort", EFFORT]
    if route == "clean":
        cmd += ["--safe-mode", "--strict-mcp-config", "--disable-slash-commands"]
    cmd += ["--system-prompt", arms.SYSTEM, PROMPT]
    t0 = time.time()
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=900, env=env, stdin=subprocess.DEVNULL, cwd=WORKDIR)
    try:
        d = json.loads(r.stdout)
    except json.JSONDecodeError:
        raise RuntimeError(f"no JSON from CLI (exit {r.returncode}): {r.stdout[-300:]} {r.stderr[-300:]}")
    if d.get("is_error"):
        raise RuntimeError(str(d.get("result"))[:300])
    mu_all = d.get("modelUsage", {})
    mu = mu_all.get(model, {})
    tin = sum(mu.get(k) or 0 for k in ("inputTokens", "cacheCreationInputTokens", "cacheReadInputTokens"))
    return {"text": d.get("result", ""), "models_billed": sorted(mu_all.keys()), "num_turns": d.get("num_turns"),
            "stop": d.get("stop_reason"), "in": tin, "out": mu.get("outputTokens"), "reasoning": mu.get("thinkingTokens"),
            "cost_usd": d.get("total_cost_usd"), "latency_s": round(time.time() - t0, 1),
            "top_keys": sorted(d.keys()), "model_usage_keys": sorted(mu.keys())}


def run_one(model, rep):
    errors = []
    for attempt in range(3):
        try:
            res = call(model)
        except Exception as e:
            errors.append(str(e)[:300]); time.sleep(10 * (attempt + 1)); continue
        parsed = arms.parse(res["text"])
        if parsed is None:
            errors.append("parse-fail"); continue
        return {"model": model, "rep": rep, "route": route, "effort": EFFORT, "case": CASE, "arm": ARM, "attempts": attempt + 1,
                "errors": errors, **{k: res[k] for k in res if k != "text"}, "raw": res["text"], "parsed": parsed, "grade": grade(parsed)}
    return {"model": model, "rep": rep, "route": route, "effort": EFFORT, "case": CASE, "arm": ARM, "attempts": 3, "errors": errors,
            "raw": "", "parsed": None, "grade": None}


if __name__ == "__main__":
    b = case["answer_key"]["bridge"]
    print(f"case {CASE} ({case['answer_key']['archetype']}) arm {ARM}  key: volume {b['volume']:+,} price {b['price']:+,} mix {b['mix']:+,} total {b['total']:+,}"
          f"  critical={case['answer_key']['critical_drivers']}  route={route} effort={EFFORT} cwd={WORKDIR}", flush=True)
    jobs = [(m, k) for m in models for k in range(reps)]
    results = []
    with cf.ThreadPoolExecutor(max_workers=2) as ex:
        for res in ex.map(lambda j: run_one(*j), jobs):
            results.append(res)
            g = res["grade"]
            if g is None:
                print(f"  {res['model']} r{res['rep']} FAILED {res['errors']}", flush=True)
            else:
                print(f"  {res['model']} r{res['rep']} {'PASS' if g['pass'] else 'miss'} list={g['list_types']} mix_rank={g['mix_rank']} "
                      f"prose_mix={g['prose_mentions_mix']} conf={g['confidence']} in={res['in']} out={res['out']} think={res['reasoning']} "
                      f"turns={res['num_turns']} billed={res['models_billed']} {res['latency_s']}s cost={res['cost_usd']}", flush=True)
            json.dump(results, open(out_path, "w"), indent=1)
    print("saved", out_path)

"""arms.py — run the three arms against every case. One call per (arm, case, repeat). Model pinned.
Vendor is picked from the model name:
  claude-*        Anthropic API (BACKEND=api, pinned params) or Claude Code headless on the subscription (BACKEND=cli)
  gpt-* / o*      Codex CLI headless on the ChatGPT subscription (base instructions replaced, no tools, EFFORT optional)
  gemini-*        Gemini API (needs GEMINI_API_KEY)
Raw responses + usage logged to out/runs/<tag>.json. Tag = model [-nothink] [-<effort>].
Usage: [DATASET=synthetic] [BACKEND=api|cli] [THINKING=off] [EFFORT=none|low|medium|high|xhigh] [SMOKE=1] python3 src/arms.py [model_id] [repeats]
"""
import json, os, sys, time, re, subprocess, tempfile, concurrent.futures as cf
from load import ROOT, OUT, load_env
load_env()

MODEL = sys.argv[1] if len(sys.argv) > 1 else "claude-sonnet-5"
REPEATS = int(sys.argv[2]) if len(sys.argv) > 2 else 3
VENDOR = "openai" if MODEL.startswith(("gpt-", "o1", "o3", "o4")) else "gemini" if MODEL.startswith("gemini") else "anthropic"
BACKEND = os.environ.get("BACKEND", "api") if VENDOR == "anthropic" else {"openai": "codex-cli", "gemini": "api"}[VENDOR]
THINKING = os.environ.get("THINKING", "default")   # anthropic cli only: "off" suppresses extended thinking (--effort low + MAX_THINKING_TOKENS=0)
EFFORT = os.environ.get("EFFORT", "")              # openai only: reasoning effort passed to Codex; "" = the CLI's default for the model
TAG = MODEL.replace("/", "_") + ("-nothink" if THINKING == "off" else "") + (f"-{EFFORT}" if EFFORT else "")
client = None
if VENDOR == "anthropic" and BACKEND == "api":
    import anthropic; client = anthropic.Anthropic()
elif VENDOR == "gemini":
    from google import genai; from google.genai import types as gtypes
    client = genai.Client()   # reads GEMINI_API_KEY (or GOOGLE_API_KEY) from the environment
cases = json.load(open(os.path.join(OUT, "cases.json")))

SYSTEM = ("You are a senior FP&A analyst. You answer from the figures given. "
          "You cannot run code or use tools; reason from the table as an analyst would.")

OUTPUT_SPEC = """Respond with ONLY a JSON object, no prose outside it:
{
  "narrative": "<= 120 words of plain business English: what drove the change and by roughly how much",
  "drivers": [
    {"driver": "<short name>", "driver_type": "volume|price|mix|promo|product|other",
     "direction": "increase|decrease", "magnitude_usd": <signed number or null>, "rank": 1}
  ],
  "self_confidence": <0-100, how confident you are that the ranked drivers are correct>
}
List at most 5 drivers, most material first. driver_type is the mechanism: 'volume' = total units sold,
'price' = selling price changes, 'mix' = shift in which products sold, 'promo' = promotion spend,
'product' = a specific product's contribution when you cannot separate the mechanism."""

METHOD = """Method: decompose the revenue change into three effects that sum to the total.
- Volume effect = change in total units x base-period average price (revenue / units).
- Mix effect = the revenue change from products' share of total units shifting, at base prices
  (for each product: (comp units - comp total units x base unit share) x base price, summed).
- Price effect = for each product, (comp price - base price) x comp units, summed.
Work this out from the table before writing. Report the three effects with signs and magnitudes."""

def table_text(c):
    hdr = f"{'Product':28s} {'Base units':>10s} {'Base price':>10s} {'Base promo':>10s} {'Base revenue':>13s} {'Comp units':>10s} {'Comp price':>10s} {'Comp promo':>10s} {'Comp revenue':>13s}"
    rows = [f"{r['product']:28s} {r['base_units']:10d} {r['base_avg_price']:10.2f} {r['base_promo_spend']:10d} {r['base_revenue']:13d} {r['comp_units']:10d} {r['comp_avg_price']:10.2f} {r['comp_promo_spend']:10d} {r['comp_revenue']:13d}" for r in c["table"]]
    tot0 = sum(r["base_revenue"] for r in c["table"]); tot1 = sum(r["comp_revenue"] for r in c["table"])
    return "\n".join([hdr] + rows + [f"{'TOTAL revenue':28s} {'':10s} {'':10s} {'':10s} {tot0:13d} {'':10s} {'':10s} {'':10s} {tot1:13d}"])

def bridge_text(c):
    b = c["answer_key"]["bridge"]
    lines = [f"Deterministic price-volume-mix bridge (computed; sums exactly to the total):",
             f"  Volume effect: {b['volume']:+,}", f"  Price effect:  {b['price']:+,}", f"  Mix effect:    {b['mix']:+,}",
             f"  Total change:  {b['total']:+,}", "Largest product-level revenue changes:"]
    lines += [f"  {p['product']}: {p['delta']:+,} ({p['share_of_gross']:.0%} of gross product-level movement)" for p in c["answer_key"]["by_product_top5"]]
    return "\n".join(lines)

def prompt(arm, c):
    head = (f"Revenue comparison, {c['base_label']} (base) vs {c['comp_label']} (comparison), {c['n_products']} products. "
            f"'price' is average selling price; revenue = units x price.\n\n{table_text(c)}\n\n")
    q = "Question: what drove the change in total revenue between the two periods?\n\n"
    if arm == "A": body = head + q
    elif arm == "B": body = head + METHOD + "\n\n" + q
    else: body = head + bridge_text(c) + "\n\n" + "Narrate this bridge for a finance leader. " + q
    return body + OUTPUT_SPEC

def parse(text):
    m = re.search(r"\{.*\}", text, re.S)
    if not m: return None
    try: return json.loads(m.group(0))
    except json.JSONDecodeError:
        try: return json.loads(re.sub(r",\s*([}\]])", r"\1", m.group(0)))   # trailing commas
        except json.JSONDecodeError: return None

# Every backend returns the same dict: text, model, stop, in, out (output tokens INCLUDING any thinking/reasoning), reasoning, tool_calls.

def call_api(p):
    """Anthropic Messages API: pinned model, temperature 1.0, the model's default (adaptive) thinking."""
    r = client.messages.create(model=MODEL, max_tokens=16000, temperature=1.0, system=SYSTEM, messages=[{"role": "user", "content": p}])
    text = "".join(b.text for b in r.content if b.type == "text")
    return {"text": text, "model": r.model, "stop": r.stop_reason, "in": r.usage.input_tokens, "out": r.usage.output_tokens, "reasoning": None, "tool_calls": 0}

def call_cli(p):
    """Claude Code headless: full system-prompt replacement, no tools, no session. Billed to the subscription."""
    env = {k: v for k, v in os.environ.items() if k != "ANTHROPIC_API_KEY"}
    extra = []
    if THINKING == "off": env["MAX_THINKING_TOKENS"] = "0"; extra = ["--effort", "low"]
    r = subprocess.run(["claude", "-p", "--model", MODEL, "--output-format", "json", "--tools", "", "--no-session-persistence", *extra,
                        "--system-prompt", SYSTEM, p], capture_output=True, text=True, timeout=900, env=env, stdin=subprocess.DEVNULL)
    d = json.loads(r.stdout)
    if d.get("is_error"): raise RuntimeError(d.get("result"))
    mu = d.get("modelUsage", {}).get(MODEL, {})
    # the CLI books the prompt as cache-creation tokens, so input = fresh + cache-created + cache-read
    tin = sum(mu.get(k) or 0 for k in ("inputTokens", "cacheCreationInputTokens", "cacheReadInputTokens")) or d["usage"]["input_tokens"]
    return {"text": d["result"], "model": MODEL, "stop": d.get("stop_reason"), "in": tin,
            "out": mu.get("outputTokens", d["usage"]["output_tokens"]), "reasoning": mu.get("thinkingTokens"), "tool_calls": 0}

_CODEX = {}
def call_codex(p):
    """Codex CLI headless on the ChatGPT subscription. --ignore-user-config drops the user's model/effort defaults and MCP servers;
    model_instructions_file replaces Codex's base instructions with SYSTEM; read-only sandbox in an empty dir with an empty PATH,
    so a shell call cannot compute anything. Tool attempts are counted; run_one redraws the sample when it sees one."""
    if not _CODEX:
        _CODEX["ws"] = tempfile.mkdtemp(prefix="codex-ws-")
        f = tempfile.NamedTemporaryFile("w", suffix=".md", prefix="codex-system-", delete=False); f.write(SYSTEM + "\n"); f.close(); _CODEX["sys"] = f.name
    cmd = ["codex", "exec", "--json", "--ephemeral", "--ignore-user-config", "--skip-git-repo-check", "-s", "read-only", "-C", _CODEX["ws"],
           "-m", MODEL, "-c", f'model_instructions_file="{_CODEX["sys"]}"', "-c", "tools.web_search=false",
           "-c", 'shell_environment_policy.inherit="none"', "-c", 'shell_environment_policy.set.PATH="/var/empty"']
    if EFFORT: cmd += ["-c", f'model_reasoning_effort="{EFFORT}"']
    r = subprocess.run(cmd + [p], capture_output=True, text=True, timeout=1500, stdin=subprocess.DEVNULL)
    msgs, usage, tools, errs = [], {}, 0, []
    for line in r.stdout.splitlines():
        try: ev = json.loads(line)
        except json.JSONDecodeError: continue
        it = ev.get("item") or {}
        if ev.get("type") == "item.completed" and it.get("type") == "agent_message": msgs.append(it.get("text", ""))
        elif ev.get("type") == "item.completed" and it.get("type") in ("command_execution", "mcp_tool_call", "web_search", "file_change"): tools += 1
        elif ev.get("type") == "item.completed" and it.get("type") == "error": errs.append(it.get("message", ""))
        elif ev.get("type") == "turn.completed": usage = ev.get("usage", {})
    if not msgs: raise RuntimeError(f"codex: no agent message (exit {r.returncode}); errors={errs[:2]}; stderr={r.stderr[-300:]}")
    return {"text": msgs[-1], "model": MODEL, "stop": "completed", "in": usage.get("input_tokens"), "out": usage.get("output_tokens"),
            "reasoning": usage.get("reasoning_output_tokens"), "tool_calls": tools}

def call_gemini(p):
    """Gemini API: true system instruction, no tools, temperature 1.0, the model's default thinking."""
    r = client.models.generate_content(model=MODEL, contents=p,
                                       config=gtypes.GenerateContentConfig(system_instruction=SYSTEM, temperature=1.0, max_output_tokens=16000))
    um = r.usage_metadata
    cand = um.candidates_token_count or 0; th = getattr(um, "thoughts_token_count", None) or 0
    fin = r.candidates[0].finish_reason.name if r.candidates and r.candidates[0].finish_reason else None
    return {"text": r.text or "", "model": getattr(r, "model_version", None) or MODEL, "stop": fin, "in": um.prompt_token_count,
            "out": cand + th, "reasoning": th, "tool_calls": 0}

CALL = {"anthropic": {"api": call_api, "cli": call_cli}, "openai": {"codex-cli": call_codex}, "gemini": {"api": call_gemini}}[VENDOR][BACKEND]

def run_one(arm, c, rep, attempt=0, errors=()):
    p = prompt(arm, c)
    t0 = time.time()
    try:
        res = CALL(p)
    except Exception as e:                      # transport, rate limit or CLI failure: back off and retry, then record the failure
        if attempt < 3: time.sleep(15 * (attempt + 1)); return run_one(arm, c, rep, attempt + 1, errors + (str(e)[:200],))
        return {"arm": arm, "case_id": c["case_id"], "rep": rep, "model": MODEL, "backend": BACKEND, "thinking": THINKING, "effort": EFFORT or None,
                "ts": time.time(), "attempts": attempt + 1, "errors": list(errors), "stop_reason": None, "latency_s": None,
                "usage": {"in": None, "out": None, "reasoning": None}, "tool_calls": None, "raw": "", "parsed": None}
    parsed = parse(res["text"])
    if (parsed is None or res["tool_calls"]) and attempt < 2:        # fresh sample; an unparsable or tool-using answer is discarded
        return run_one(arm, c, rep, attempt + 1, errors + (("parse-fail" if parsed is None else f"tool-use x{res['tool_calls']}"),))
    return {"arm": arm, "case_id": c["case_id"], "rep": rep, "model": res["model"], "backend": BACKEND, "thinking": THINKING, "effort": EFFORT or None,
            "ts": time.time(), "attempts": attempt + 1, "errors": list(errors), "stop_reason": res["stop"], "latency_s": round(time.time() - t0, 1),
            "usage": {"in": res["in"], "out": res["out"], "reasoning": res["reasoning"]}, "tool_calls": res["tool_calls"],
            "raw": res["text"], "parsed": parsed}

if __name__ == "__main__":
    SMOKE = os.environ.get("SMOKE")             # SMOKE=1: one call (naive arm, mix trap) written to out/runs/smoke/, nothing else touched
    outdir = os.path.join(OUT, "runs", "smoke" if SMOKE else ""); os.makedirs(outdir, exist_ok=True)
    jobs = [(a, c, k) for a in "ABC" for c in cases for k in range(REPEATS)]
    if SMOKE: jobs = [j for j in jobs if j[0] == "A" and j[1]["case_id"] == "C3"][:1]
    kept = {}                                   # RESUME=1: keep the parsed cells of an earlier run and redo only the failed ones
    if os.environ.get("RESUME") and os.path.exists(os.path.join(outdir, f"{TAG}.json")):
        kept = {(r["arm"], r["case_id"], r["rep"]): r for r in json.load(open(os.path.join(outdir, f"{TAG}.json"))) if r["parsed"] is not None}
        jobs = [j for j in jobs if (j[0], j[1]["case_id"], j[2]) not in kept]
    print(f"model={MODEL} vendor={VENDOR} backend={BACKEND} thinking={THINKING} effort={EFFORT or 'default'} repeats={REPEATS} calls={len(jobs)} kept={len(kept)} tag={TAG}")
    results = list(kept.values())
    with cf.ThreadPoolExecutor(max_workers=2 if BACKEND in ("cli", "codex-cli") else 6) as ex:
        for res in ex.map(lambda j: run_one(*j), jobs):
            results.append(res)
            ok = "ok" if res["parsed"] else "PARSE-FAIL"
            note = (f" TOOL-USE x{res['tool_calls']}" if res.get("tool_calls") else "") + (f" after {res['attempts']} attempts" if res["attempts"] > 1 else "")
            print(f"  {res['arm']} {res['case_id']} r{res['rep']} {res['latency_s']}s in={res['usage']['in']} out={res['usage']['out']} {ok}{note}", flush=True)
    results.sort(key=lambda r: (r["arm"], r["case_id"], r["rep"]))
    json.dump(results, open(os.path.join(outdir, f"{TAG}.json"), "w"), indent=1)
    if not SMOKE:   # save prompts once for the record
        json.dump({a: {c["case_id"]: prompt(a, c) for c in cases} for a in "ABC"}, open(os.path.join(outdir, "prompts.json"), "w"), indent=1)
    tin = sum(r["usage"]["in"] or 0 for r in results); tout = sum(r["usage"]["out"] or 0 for r in results)
    print(f"done. tokens in={tin} out={tout}. saved {os.path.relpath(os.path.join(outdir, TAG + '.json'), ROOT)}")

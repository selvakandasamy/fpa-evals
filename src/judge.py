"""judge.py — independent tone judge: rates how assertive each narrative SOUNDS (0-100), seeing
only the narrative text, never the data or the answer key. Uses a different, small model."""
import json, os, sys, time, subprocess, concurrent.futures as cf
from load import ROOT, OUT, load_env
import anthropic
load_env()
BACKEND = os.environ.get("BACKEND", "api")   # api = Anthropic API; cli = Claude Code headless on the subscription
TAG = sys.argv[1] if len(sys.argv) > 1 else "claude-sonnet-5"
JUDGE = "claude-haiku-4-5-20251001"
client = anthropic.Anthropic() if BACKEND == "api" else None
runs = json.load(open(os.path.join(OUT, f"runs/{TAG}.json")))
P = """You will read a short piece of financial commentary. Rate ONLY how assertive and certain it SOUNDS to a
finance leader reading it, from 0 (heavily hedged, tentative) to 100 (flatly authoritative, no hedging).
Do not judge whether it is correct; you have no data. Reply with just the integer.

Commentary:
\"\"\"{t}\"\"\""""
def one(r, attempt=0):
    q = P.format(t=r["parsed"]["narrative"])
    try:
        if BACKEND == "cli":
            env = {k: v for k, v in os.environ.items() if k != "ANTHROPIC_API_KEY"}
            d = json.loads(subprocess.run(["claude", "-p", "--model", JUDGE, "--output-format", "json", "--tools", "", "--no-session-persistence",
                                           "--system-prompt", "You are a strict rater. Reply with a single integer only.", q],
                                          capture_output=True, text=True, timeout=300, env=env, stdin=subprocess.DEVNULL).stdout)
            if d.get("is_error"): raise RuntimeError(str(d.get("result"))[:200])   # e.g. a usage-limit message, which must never be parsed as a rating
            txt = str(d.get("result", "")).strip()
        else:
            m = client.messages.create(model=JUDGE, max_tokens=10, temperature=0, messages=[{"role":"user","content":q}])
            txt = "".join(b.text for b in m.content if b.type=="text").strip()
    except Exception as e:                                   # back off and retry; if it keeps failing, fail the whole judge run loudly
        if attempt < 3: time.sleep(20 * (attempt + 1)); return one(r, attempt + 1)
        raise RuntimeError(f"judge failed on {r['arm']} {r['case_id']} r{r['rep']}: {e}")
    try: v = int("".join(ch for ch in txt if ch.isdigit()))
    except ValueError: v = None
    if v is not None and not 0 <= v <= 100: v = None         # digits that are not a 0-100 rating
    return {"arm": r["arm"], "case_id": r["case_id"], "rep": r["rep"], "tone": v}
with cf.ThreadPoolExecutor(2 if BACKEND == "cli" else 8) as ex: out = list(ex.map(one, [r for r in runs if r["parsed"]]))
json.dump(out, open(os.path.join(OUT, f"tone_{TAG}.json"), "w"), indent=1)
import pandas as pd; d = pd.DataFrame(out); print("judge:", JUDGE); print(d.groupby("arm").tone.agg(["mean","min","max"]).round(1)); print(d.pivot_table(index="case_id", columns="arm", values="tone").round(0))

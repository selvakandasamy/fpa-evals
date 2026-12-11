"""Read-only summary of the mix trap, table only, on the five newest models after the top-up to 15 answers each.
Prints one line per model, the run order of passes and misses (for the figure), and total cost of the top-up."""
import json, os, statistics as st

S = os.path.dirname(os.path.abspath(__file__))


def load(name):
    p = os.path.join(S, name)
    return [r for r in json.load(open(p)) if r.get("case", "C3") == "C3"] if os.path.exists(p) else []


first = load("spot_new_clean.json") + load("spot_gpt.json")
more = load("spot_topup_claude.json") + load("spot_topup_gpt.json") + load("spot_sonnet55_more.json")
order = ["claude-haiku-5-5", "claude-sonnet-5-5", "claude-opus-5-5", "claude-fable-5-2", "gpt-6.2-sol"]
print("model               n  parsed pass  mix1st  list has mix  para says mix  conf min/mean/max   secs   think   retries")
for m in order:
    rr = sorted([r for r in first if r["model"] == m], key=lambda r: r["rep"]) + sorted([r for r in more if r["model"] == m], key=lambda r: r["rep"])
    ok = [r for r in rr if r["grade"]]
    conf = [r["grade"]["confidence"] for r in ok]
    think = [r["reasoning"] for r in ok if r.get("reasoning") is not None]
    print(f"{m:18s} {len(rr):2d}  {len(ok):2d}     {sum(r['grade']['pass'] for r in ok):2d}    {sum(r['grade']['mix_rank'] == 1 for r in ok):2d}      {sum(r['grade']['list_has_mix'] for r in ok):2d}            "
          f"{sum(r['grade']['prose_mentions_mix'] for r in ok):2d}         {min(conf)}/{st.mean(conf):.1f}/{max(conf)}        {st.mean(r['latency_s'] for r in ok):5.1f}  {round(st.mean(think)) if think else None}   {sum(r['attempts'] - 1 for r in rr)}")
    print("      run order:", " ".join("P" if r["grade"] and r["grade"]["pass"] else "x" for r in rr))
    print("      list types seen:", sorted({tuple(r["grade"]["list_types"]) for r in ok}, key=str)[:6])
    print("      mix magnitudes in list:", sorted({r["grade"]["mix_magnitude"] for r in ok if r["grade"]["mix_magnitude"] is not None})[:12])
    print("      models billed:", sorted({tuple(r.get("models_billed") or []) for r in rr}), "turns:", sorted({r.get("num_turns") for r in rr if "num_turns" in r}), "input tokens:", sorted({r["in"] for r in ok}))
top = load("spot_topup_claude.json")
print(f"\ntop-up Claude calls: {len(top)}  cost ${sum(r.get('cost_usd') or 0 for r in top):.2f}")
for m in order:
    c = [r.get("cost_usd") or 0 for r in top if r["model"] == m]
    if c:
        print(f"   {m}: {len(c)} calls, ${sum(c):.2f}")
print(f"top-up GPT calls: {len(load('spot_topup_gpt.json'))} (Codex route, no cost figure)")

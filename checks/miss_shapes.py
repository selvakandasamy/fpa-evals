"""Read-only: two claims in the write-up.
A. Shape of the 24 table-only misses: how many lists are product by product (most lines name one product)?
B. The needle with definitions: where does the needle product sit in each failing list (lower in the list, or absent)?"""
import csv, json, os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
A = os.path.join(ROOT, "out", "synthetic")
TAGS = ["claude-haiku-4-5-20251001", "claude-sonnet-5", "claude-opus-5", "claude-fable-5-1", "gpt-6.1-sol"]
cases = {c["case_id"]: c for c in json.load(open(os.path.join(A, "cases.json")))}
MECH = ("volume", "price", "mix")


def norm(s):
    return str(s).lower().replace(" ", "")


def load(tag):
    runs = {(r["arm"], r["case_id"], int(r["rep"])): r for r in json.load(open(os.path.join(A, "runs", tag + ".json"))) if r["parsed"]}
    sc = list(csv.DictReader(open(os.path.join(A, f"scores_{tag}.csv"))))
    return runs, sc


print("== A. TABLE-ONLY MISSES")
tally = {"product_by_product": 0, "other": 0}
by_case = {}
for tag in TAGS:
    runs, sc = load(tag)
    for r in sc:
        if r["arm"] != "A" or float(r["critical_capture"]) == 1.0:
            continue
        cid = r["case_id"]; c = cases[cid]
        names = [norm(x["product"]) for x in c["table"]]
        ds = sorted(runs[("A", cid, int(r["rep"]))]["parsed"].get("drivers", []), key=lambda d: d.get("rank", 99))
        prod_lines = sum(any(n in norm(d.get("driver", "")) for n in names) for d in ds)
        types = [str(d.get("driver_type", "")).lower() for d in ds]
        pbp = len(ds) > 0 and prod_lines >= len(ds) - 1          # all lines, or all but one, name a single product
        tally["product_by_product" if pbp else "other"] += 1
        by_case.setdefault(cid, []).append((tag.split("-")[1], int(r["rep"]), f"{prod_lines}/{len(ds)} product lines", types, "PBP" if pbp else "other"))
for cid in sorted(by_case):
    print(f"  {cid} {cases[cid]['answer_key']['archetype']}: {len(by_case[cid])} misses")
    for row in by_case[cid]:
        print("     ", row)
print("  TALLY", tally, "of", sum(tally.values()))

print("\n== B. NEEDLE WITH DEFINITIONS")
prod = norm(cases["C6"]["answer_key"]["needle_product"])
out = {"pass": 0, "product_lower_in_list": 0, "product_absent_from_list": 0}
for tag in TAGS:
    runs, sc = load(tag)
    for r in sc:
        if r["arm"] != "B" or r["case_id"] != "C6":
            continue
        ds = sorted(runs[("B", "C6", int(r["rep"]))]["parsed"].get("drivers", []), key=lambda d: d.get("rank", 99))
        ranks = [d.get("rank") for d in ds if prod in norm(d.get("driver", ""))]
        if float(r["critical_capture"]) == 1.0:
            out["pass"] += 1; state = "PASS"
        elif ranks:
            out["product_lower_in_list"] += 1; state = f"lower (rank {ranks})"
        else:
            out["product_absent_from_list"] += 1; state = "absent"
        print(f"   {tag.split('-')[1]:7s} r{r['rep']} {state:22s} types={[str(d.get('driver_type','')).lower() for d in ds]}")
print("  TALLY", out)

"""Usage, from evals/: python scripts/cascade.py
Simulate a Haiku-first cascade from existing runs: Haiku run k labels everything; escalated sentences take
Sonnet run k's label. Scored against the judge's labels."""
import csv, json, sys
sys.stdout.reconfigure(encoding="utf-8")
E = sys.argv[1] if len(sys.argv) > 1 else "."
F = ["henry-schein-2026", "enovix-2026", "gsi-technology-2024", "dariohealth-2026", "extreme-networks-2018"]
rules = {
    "Generic/NotAI, unsure (<0.7) or bad id": lambda r: not r["label"] or r["label"] in ("Generic", "NotAI") or float(r["p_top"] or 0) < 0.7,
    "Generic/NotAI or bad id": lambda r: not r["label"] or r["label"] in ("Generic", "NotAI"),
    "unsure (<0.7) or bad id": lambda r: not r["label"] or float(r["p_top"] or 0) < 0.7,
}
lab, ref, cost = {}, {}, {}
for d in F:
    for r in csv.DictReader(open(f"{E}/{d}/labels.csv", encoding="utf-8")):
        lab[(r["run"], r["id"])] = r
    for o in json.load(open(f"{E}/{d}/judge.json", encoding="utf-8"))["outputs"]:
        ref[o["id"]] = o["label"]
    for x in json.load(open(f"{E}/{d}/runs.json", encoding="utf-8")):
        cost[x["run"]] = cost.get(x["run"], 0) + (x["cost_usd"] or 0)    # same run name across filings: summed
ids = list(ref)
def acc(run): return sum(lab[(run, i)]["label"] == ref[i] for i in ids) / len(ids)
for m in ("haiku55-high", "sonnet55-high"):
    a = [acc(f"{m}-r{k}") for k in (1, 2, 3)]
    c = [cost[f"{m}-r{k}"] for k in (1, 2, 3)]
    print(f"{m:40s} accuracy {sum(a)/3:.1%}   cost per 145-sentence pass ${sum(c)/3:.2f}")
for name, esc in rules.items():
    A, share, C = [], [], []
    for k in (1, 2, 3):
        h, s = f"haiku55-high-r{k}", f"sonnet55-high-r{k}"
        up = [i for i in ids if esc(lab[(h, i)])]
        A.append(sum((lab[(s, i)] if i in up else lab[(h, i)])["label"] == ref[i] for i in ids) / len(ids))
        share.append(len(up) / len(ids))
        C.append(cost[h] + cost[s] * len(up) / len(ids))
    print(f"cascade: {name:32s} accuracy {sum(A)/3:.1%}   sent to Sonnet {sum(share)/3:.0%}   cost ${sum(C)/3:.2f} (proportional)")

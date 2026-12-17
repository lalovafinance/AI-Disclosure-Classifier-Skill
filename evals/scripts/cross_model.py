"""Cross-model consistency: do different models give the same label to the same sentence?

Usage, from evals/:  python scripts/cross_model.py OUT.json VERSION=CFG,CFG,CFG [VERSION=...] -- DIR [DIR ...]
Example:  python scripts/cross_model.py out.json v04=sonnet55-high,opus55-medium,haiku55-high \
              v06=sonnet55-high-v06,opus55-medium-v06,haiku55-high-v06 -- henry-schein-2026 enovix-2026
Uses runs 1 to 3 of each config, so versions with more runs are compared on equal terms.
Reads labels.csv, input.jsonl and judge.json in each DIR (run analyze.py summarize first).
"""
import csv
import json
import statistics
import sys
from collections import Counter
from itertools import combinations
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
RUNS = ("r1", "r2", "r3")


def majority(labels):
    c = Counter(l for l in labels if l)
    if not c:
        return ""
    top = c.most_common()
    return top[0][0] if len(top) == 1 or top[0][1] > top[1][1] else "tie:" + "/".join(sorted(l for l, k in top if k == top[0][1]))


def kappa(items):
    """Fleiss' kappa; each item is a list of 2 or more labels."""
    items = [x for x in items if len(x) >= 2]
    tot = Counter(l for x in items for l in x)
    n = sum(tot.values())
    p_e = sum((v / n) ** 2 for v in tot.values())
    p = statistics.mean((sum(v * v for v in Counter(x).values()) - len(x)) / (len(x) * (len(x) - 1)) for x in items)
    return (p - p_e) / (1 - p_e) if p_e < 1 else 1.0


def score(cfgs, dirs):
    sent = []
    for d in map(Path, dirs):
        rows = list(csv.DictReader(open(d / "labels.csv", encoding="utf-8")))
        judge = {o["id"]: o["label"] for o in json.loads((d / "judge.json").read_text(encoding="utf-8"))["outputs"]}
        recs = [json.loads(l) for l in (d / "input.jsonl").read_text(encoding="utf-8").splitlines()]
        lab = {}
        for r in rows:
            cfg, run = r["config"], r["run"].rsplit("-", 1)[-1] if "-r" in r["run"] else r["run"]
            if cfg in cfgs and run in RUNS:
                lab.setdefault((cfg, r["id"]), {})[run] = r["label"]
        for rec in recs:
            i = rec["id"]
            runs = {c: [lab.get((c, i), {}).get(k, "") for k in RUNS] for c in cfgs}
            sent.append({"filing": d.name, "id": i, "judge": judge[i], "target": rec["target"], "runs": runs,
                         "maj": {c: majority(v) for c, v in runs.items()}})
    n = len(sent)
    all_runs = [[l for c in cfgs for l in s["runs"][c] if l] for s in sent]
    cross_pairs = [a == b for s in sent for c1, c2 in combinations(cfgs, 2)
                   for a in s["runs"][c1] for b in s["runs"][c2] if a and b]
    out = {
        "sentences": n,
        "model_majorities_all_agree": sum(len(set(s["maj"].values())) == 1 for s in sent),
        "all_9_runs_same_label": sum(len(set(x)) == 1 and len(x) == 3 * len(cfgs) for x in all_runs),
        "cross_model_run_pair_agreement": round(sum(cross_pairs) / len(cross_pairs), 3),
        "fleiss_kappa_model_majorities": round(kappa([[m for m in s["maj"].values() if m and not m.startswith("tie")] for s in sent]), 3),
        "fleiss_kappa_all_runs": round(kappa(all_runs), 3),
        "per_model": {},
        "pairs": {},
        "disagreements": [],
    }
    for c in cfgs:
        labs = [s["runs"][c] for s in sent]
        out["per_model"][c] = {
            "majority_vs_judge": sum(s["maj"][c] == s["judge"] for s in sent),
            "single_run_accuracy": round(sum(l == s["judge"] for s, x in zip(sent, labs) for l in x) / (3 * n), 3),
            "same_label_3_runs": sum(len(set(x)) == 1 and bool(x[0]) for x in labs),
            "labels_missing": sum(1 for x in labs for l in x if not l),
        }
    for c1, c2 in combinations(cfgs, 2):
        out["pairs"][f"{c1} vs {c2}"] = sum(s["maj"][c1] == s["maj"][c2] for s in sent)
    for s in sent:
        if len(set(s["maj"].values())) > 1:
            out["disagreements"].append({"filing": s["filing"], "id": s["id"], "judge": s["judge"],
                                         "majorities": s["maj"], "target": s["target"][:160]})
    return out


def main(argv):
    out_path, rest = argv[0], argv[1:]
    k = rest.index("--")
    versions = dict(a.split("=", 1) for a in rest[:k])
    dirs = rest[k + 1:]
    res = {"filings": [Path(d).name for d in dirs], "runs_used": list(RUNS), "versions": {}}
    for v, cfgs in versions.items():
        res["versions"][v] = {"configs": cfgs.split(","), **score(cfgs.split(","), dirs)}
    Path(out_path).write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    for v, r in res["versions"].items():
        print(v, json.dumps({k: x for k, x in r.items() if k not in ("disagreements",)}))
        for dsg in r["disagreements"]:
            print(f"   {dsg['filing'][:12]:12} {dsg['id']:15} judge={dsg['judge']:8} {list(dsg['majorities'].values())}  {dsg['target'][:70]}")


if __name__ == "__main__":
    main(sys.argv[1:])

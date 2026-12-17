"""Run-to-run consistency of the labelers: does the skill give the same output when run again?

Usage, from evals/:  python scripts/consistency.py OUT.json CONFIG[,CONFIG...] DIR [DIR ...]
Reads runs.json, labels.csv and judge.json in each DIR (run analyze.py summarize first).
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

CLASSES = ["Current", "Plan", "Demand", "Risk", "Generic", "NotAI"]
FIELDS = ["owner", "timing", "kind", "label", "concrete"]


def fleiss_kappa(items):
    """Fleiss' kappa for items rated by a varying number of raters (each item: list of labels, 2 or more)."""
    items = [x for x in items if len(x) >= 2]
    tot = Counter(l for x in items for l in x)
    n_all = sum(tot.values())
    p_e = sum((v / n_all) ** 2 for v in tot.values())
    p_bar = statistics.mean((sum(v * v for v in Counter(x).values()) - len(x)) / (len(x) * (len(x) - 1)) for x in items)
    return (p_bar - p_e) / (1 - p_e) if p_e < 1 else 1.0


def majority(labels):
    c = Counter(l for l in labels if l)
    return c.most_common(1)[0][0] if c else ""


def main(out_path, cfgs, dirs):
    res = {"filings": [Path(d).name for d in dirs], "configs": {}}
    unstable_by_cfg = {}
    for cfg in cfgs:
        sent = []                     # one row per sentence: outputs of each run (None if missing)
        run_acc, run_names = Counter(), set()
        for d in map(Path, dirs):
            runs = [r for r in json.loads((d / "runs.json").read_text(encoding="utf-8"))
                    if r["run"].rsplit("-r", 1)[0] == cfg]
            runs.sort(key=lambda r: int(r["run"].rsplit("-r", 1)[1]))
            judge = {o["id"]: o for o in json.loads((d / "judge.json").read_text(encoding="utf-8"))["outputs"]}
            ids = [json.loads(l)["id"] for l in (d / "input.jsonl").read_text(encoding="utf-8").splitlines()]
            tgt = {json.loads(l)["id"]: json.loads(l)["target"] for l in (d / "input.jsonl").read_text(encoding="utf-8").splitlines()}
            by_run = [{o.get("id"): o for o in r["outputs"]} for r in runs]
            for r, b in zip(runs, by_run):
                k = r["run"].rsplit("-r", 1)[1]
                run_names.add(k)
                run_acc[k] += sum(b.get(i, {}).get("label") == judge[i]["label"] for i in ids)
            for i in ids:
                sent.append({"filing": d.name, "id": i, "target": tgt[i], "judge": judge[i]["label"],
                             "outs": [b.get(i) for b in by_run]})
        n = len(sent)
        nruns = len(run_names)
        labels = [[o["label"] if o else "" for o in s["outs"]] for s in sent]
        present = [[l for l in x if l] for x in labels]
        distinct = Counter(len(set(x)) for x in present)
        pair = [a == b for x in present for a, b in combinations(x, 2)]
        fields_same = sum(all(o for o in s["outs"]) and
                          all(len({str(o.get(f)) for o in s["outs"]}) == 1 for f in FIELDS) for s in sent)
        probs_same = sum(all(o for o in s["outs"]) and len({json.dumps(o.get("probs"), sort_keys=True) for o in s["outs"]}) == 1
                         for s in sent)
        full_same = sum(all(o for o in s["outs"]) and len({json.dumps(o, sort_keys=True) for o in s["outs"]}) == 1 for s in sent)
        sd = []                                  # per sentence: mean over classes of the s.d. of the probability
        for s in sent:
            ps = [o["probs"] for o in s["outs"] if o and isinstance(o.get("probs"), dict)]
            if len(ps) >= 2:
                sd.append(statistics.mean(statistics.pstdev(float(p.get(c, 0) or 0) for p in ps) for c in CLASSES))
        maj3 = [majority(x[:3]) for x in labels]
        majn = [majority(x) for x in labels]
        acc = {k: round(v / n, 3) for k, v in sorted(run_acc.items(), key=lambda kv: int(kv[0]))}
        unstable = [{"filing": s["filing"], "id": s["id"], "judge": s["judge"], "labels": x, "target": s["target"]}
                    for s, x in zip(sent, labels) if len(set(l for l in x if l)) > 1]
        unstable_by_cfg[cfg] = {(u["filing"], u["id"]) for u in unstable}
        res["configs"][cfg] = {
            "runs_per_filing": nruns,
            "sentences": n,
            "same_label_all_runs": distinct.get(1, 0),
            "two_labels": distinct.get(2, 0),
            "three_or_more_labels": sum(v for k, v in distinct.items() if k >= 3),
            "labels_missing": sum(1 for x in labels for l in x if not l),
            "pairwise_label_agreement": round(sum(pair) / len(pair), 3),
            "fleiss_kappa_runs": round(fleiss_kappa(present), 3),
            "owner_timing_kind_label_concrete_identical": fields_same,
            "probabilities_identical": probs_same,
            "full_output_identical": full_same,
            "mean_prob_sd": round(statistics.mean(sd), 4),
            "accuracy_by_run": acc,
            "accuracy_range": [min(acc.values()), max(acc.values())],
            "majority_of_3_vs_judge": sum(m == s["judge"] for m, s in zip(maj3, sent)),
            "majority_of_all_vs_judge": sum(m == s["judge"] for m, s in zip(majn, sent)),
            "majority_changed_3_to_all": sum(a != b for a, b in zip(maj3, majn)),
            "unstable": unstable,
        }
    shared = set.intersection(*unstable_by_cfg.values()) if unstable_by_cfg else set()
    res["unstable_in_every_model"] = sorted(f"{f} {i}" for f, i in shared)
    Path(out_path).write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    for cfg, v in res["configs"].items():
        print(cfg, json.dumps({k: x for k, x in v.items() if k != "unstable"}))
        for u in v["unstable"]:
            print(f"   {u['filing'][:12]:12} {u['id']:15} judge={u['judge']:8} {u['labels']}  {u['target'][:80]}")
    print("unstable in every model:", res["unstable_in_every_model"])


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2].split(","), sys.argv[3:])

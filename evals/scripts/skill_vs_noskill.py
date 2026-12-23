"""Sonnet 5.5 with and without the skill: consistency, accuracy and speed.

Usage, from evals/:  python scripts/skill_vs_noskill.py OUT.json      (run analyze.py summarize on every filing first)
  sonnet55-high-v06      with the v0.6 skill, 50 filings x 3 runs: consistency and accuracy
  sonnet55-high-noskill  no skill, 50 filings x 3 runs: consistency, accuracy and speed
  sonnet55-high-v06b     with the v0.6 skill, 20 filings x 3 runs, queued together with the no-skill runs: speed and cost
"""
import csv
import json
import random
import statistics as st
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from cross_model import RUNS, kappa, majority  # noqa: E402

SKILL, NONE, TIMED = "sonnet55-high-v06", "sonnet55-high-noskill", "sonnet55-high-v06b"
CLASSES = ["Current", "Plan", "Demand", "Risk", "Generic", "NotAI"]
TUNING = {"henry-schein-2026", "enovix-2026", "gsi-technology-2024", "dariohealth-2026", "extreme-networks-2018"}


def load():
    sents, runs = [], []
    for d in sorted(p.parent for p in Path(".").glob("*/labels.csv")):
        judge = {o["id"]: o["label"] for o in json.loads((d / "judge.json").read_text(encoding="utf-8"))["outputs"]}
        lab = {}
        with (d / "labels.csv").open(encoding="utf-8") as f:
            for r in csv.DictReader(f):
                lab[r["config"], r["id"], r["run"].rsplit("-", 1)[-1]] = r["label"]
        ids = [json.loads(l)["id"] for l in (d / "input.jsonl").read_text(encoding="utf-8").splitlines()]
        have = {c for c, _, _ in lab}
        for i in ids:
            sents.append({"filing": d.name, "id": i, "judge": judge[i],
                          "runs": {c: [lab.get((c, i, k), "") for k in RUNS] for c in (SKILL, NONE, TIMED) if c in have}})
        for r in json.loads((d / "runs.json").read_text(encoding="utf-8")):
            c, k = r["run"].rsplit("-", 1)
            if c in (SKILL, NONE, TIMED) and k in RUNS:
                runs.append({"filing": d.name, "config": c, "n": len(ids), **{x: r[x] for x in (
                    "duration_s", "cost_usd", "output_tokens", "turns", "skill_triggered")}})
    return sents, runs


def quality(sents, c):
    n, labs = len(sents), [s["runs"][c] for s in sents]
    maj, judge = [majority(x) for x in labs], [s["judge"] for s in sents]
    pr, f1s = {}, []
    for k in CLASSES:
        tp = sum(m == j == k for m, j in zip(maj, judge))
        said, true = maj.count(k), judge.count(k)
        pr[k] = {"n": true, "precision": round(tp / said, 3) if said else None, "recall": round(tp / true, 3) if true else None}
        if true:
            f1s.append(2 * tp / (said + true))
    pairs = [a == b for x in labs for a, b in ((x[0], x[1]), (x[0], x[2]), (x[1], x[2])) if a and b]
    return {"sentences": n, "same_label_3_runs": sum(bool(x[0]) and len(set(x)) == 1 for x in labs),
            "pairwise_agreement": round(st.mean(pairs), 3),
            "fleiss_kappa": round(kappa([[l for l in x if l] for x in labs]), 3),
            "majority_vs_judge": sum(m == j for m, j in zip(maj, judge)),
            "single_run_accuracy": round(sum(l == j for x, j in zip(labs, judge) for l in x) / (3 * n), 3),
            "accuracy_by_run": [round(sum(x[r] == j for x, j in zip(labs, judge)) / n, 3) for r in range(3)],
            "macro_f1": round(st.mean(f1s), 3), "by_class": pr, "labels_missing": sum(not l for x in labs for l in x),
            "no_majority": sum(m.startswith("tie") for m in maj),
            "errors": dict(Counter(f"{j}->{m}" for m, j in zip(maj, judge) if m != j).most_common())}


def paired(sents):
    """Majority accuracy, skill minus no skill, with a 95% bootstrap interval that resamples whole filings."""
    ok = {}
    both = Counter()
    for s in sents:
        a, b = (majority(s["runs"][c]) == s["judge"] for c in (SKILL, NONE))
        both[a, b] += 1
        ok.setdefault(s["filing"], []).append(a - b)
    groups, rng, boot = list(ok.values()), random.Random(1), []
    for _ in range(5000):
        x = [v for g in rng.choices(groups, k=len(groups)) for v in g]
        boot.append(sum(x) / len(x))
    boot.sort()
    return {"skill_right_only": both[True, False], "noskill_right_only": both[False, True], "both_right": both[True, True],
            "both_wrong": both[False, False], "difference": round(st.mean(v for g in groups for v in g), 3),
            "ci95": [round(boot[125], 3), round(boot[4874], 3)]}


def speed(runs, c, filings):
    x = [r for r in runs if r["config"] == c and r["filing"] in filings]
    sec, n = sum(r["duration_s"] for r in x), sum(r["n"] for r in x)
    return {"runs": len(x), "median_s_per_run": round(st.median(r["duration_s"] for r in x), 1),
            "mean_s_per_run": round(sec / len(x), 1), "s_per_sentence": round(sec / n, 2),
            "output_tokens_per_sentence": round(sum(r["output_tokens"] for r in x) / n),
            "cost_per_100_sentences": round(100 * sum(r["cost_usd"] for r in x) / n, 2),
            "total_cost": round(sum(r["cost_usd"] for r in x), 2), "mean_turns": round(st.mean(r["turns"] for r in x), 1),
            "skill_triggered": sum(r["skill_triggered"] for r in x)}


def main(out):
    sents, runs = load()
    sets = {"all_50": sents, "tuning_5": [s for s in sents if s["filing"] in TUNING],
            "other_45": [s for s in sents if s["filing"] not in TUNING]}
    timed = {r["filing"] for r in runs if r["config"] == TIMED}
    size = {r["filing"]: r["n"] for r in runs}
    bins = {"timed_filings": timed, "1_to_5_sentences": {f for f in timed if size[f] <= 5},
            "6_to_20_sentences": {f for f in timed if 5 < size[f] <= 20}, "over_20_sentences": {f for f in timed if size[f] > 20}}
    med = {(c, f): st.median(r["duration_s"] for r in runs if r["config"] == c and r["filing"] == f)
           for c in (NONE, TIMED) for f in timed}
    res = {"quality": {k: {"filings": len({s["filing"] for s in v}), "skill": quality(v, SKILL), "noskill": quality(v, NONE),
                           "paired": paired(v)} for k, v in sets.items()},
           "speed": {k: {"filings": len(v), "skill": speed(runs, TIMED, v), "noskill": speed(runs, NONE, v)} for k, v in bins.items()},
           "speed_noskill_all_50": speed(runs, NONE, set(size)),
           "filings_where_noskill_is_faster": sum(med[NONE, f] < med[TIMED, f] for f in timed),
           "skill_rerun_check": quality([s for s in sents if s["filing"] in timed], TIMED),
           "skill_original_same_filings": quality([s for s in sents if s["filing"] in timed], SKILL),
           "majority_differences": [{"filing": s["filing"], "id": s["id"], "judge": s["judge"], "skill": majority(s["runs"][SKILL]),
                                     "noskill": majority(s["runs"][NONE])} for s in sents
                                    if majority(s["runs"][SKILL]) != majority(s["runs"][NONE])]}
    Path(out).write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: v for k, v in res.items() if k != "majority_differences"}, indent=1))


if __name__ == "__main__":
    main(sys.argv[1])

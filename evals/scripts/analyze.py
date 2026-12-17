"""Score headless labeling runs, build the blinded judge input, and write the comparison.

The raw transcripts (runs/*/stream.jsonl, judge/stream.jsonl) are not committed; summarize and report save what
the later steps need in runs.json, labels.csv, judge.json and results.json.

  python analyze.py summarize EVAL_DIR            parse runs/*/stream.jsonl -> runs.json, labels.csv
  python analyze.py judge-input EVAL_DIR A B      blinded judge file from configs A and B (majority labels)
  python analyze.py report EVAL_DIR A B           merge judge verdicts -> results.json, prints the tables
  python analyze.py pool OUT A B[,C] DIR...       pool filings; C, D... are scored against the same judge labels
"""
import csv
import json
import random
import re
import sys
from collections import Counter
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):                  # Windows consoles default to a legacy code page
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

CLASSES = ["Current", "Plan", "Demand", "Risk", "Generic", "NotAI"]
FIELDS = ["id", "owner", "timing", "kind", "label", "concrete", "probs", "why"]
ENUMS = {
    "owner": {"firm", "customers", "others", "none"},
    "timing": {"now", "planned", "hypothetical", "none"},
    "kind": {"use", "sell", "build", "invest", "demand", "threat", "regulation", "general", "not_ai"},
}


def implied(o, t, k):
    """Class implied by the Step 3 table."""
    if k == "not_ai":
        return "NotAI"
    if k in ("threat", "regulation"):
        return "Risk"
    if k == "demand":
        return "Demand"
    if o == "firm" and k in ("use", "sell", "build", "invest"):
        return {"now": "Current", "planned": "Plan"}.get(t, "Generic")
    return "Generic"


def json_lines(text):
    out = []
    for m in re.finditer(r"\{.*\}", text or ""):           # one object per line
        try:
            out.append(json.loads(m.group(0)))
        except json.JSONDecodeError:
            pass
    return out


def check(obj):
    """Return list of contract violations for one output object (SKILL.md Step 5)."""
    errs = [f"missing {f}" for f in FIELDS if f not in obj]
    if errs:
        return errs
    for f, ok in ENUMS.items():
        if obj[f] not in ok:
            errs.append(f"bad {f}={obj[f]}")
    p = obj["probs"]
    if set(p) != set(CLASSES):
        errs.append("probs keys")
    else:
        if abs(sum(p.values()) - 1) > 0.01:
            errs.append(f"probs sum {sum(p.values()):.3f}")
        if obj["label"] != max(CLASSES, key=lambda c: p[c]):
            errs.append("label != argmax")
    if obj["label"] not in CLASSES:
        errs.append("bad label")
    elif not errs and obj["label"] != implied(obj["owner"], obj["timing"], obj["kind"]):
        errs.append(f"label {obj['label']} != implied {implied(obj['owner'], obj['timing'], obj['kind'])}")
    if len(str(obj["why"]).split()) > 25:
        errs.append("why > 25 words")
    if obj["label"] == "NotAI" and obj["concrete"]:
        errs.append("NotAI concrete")
    return errs


def parse_run(d):
    ev = [json.loads(l) for l in (d / "stream.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    tools = []
    for e in ev:
        if e.get("type") == "assistant":
            for c in e["message"].get("content", []):
                if c.get("type") == "tool_use":
                    tools.append({"name": c["name"], "input": c.get("input", {})})
    res = next((e for e in reversed(ev) if e.get("type") == "result"), {})
    u = res.get("usage", {}) or {}
    return {
        "run": d.name,
        "skill_triggered": any(t["name"] == "Skill" and "ai-disclosure-classifier" in json.dumps(t["input"]) for t in tools),
        "read_examples": any(t["name"] == "Read" and "examples.md" in json.dumps(t["input"]) for t in tools),
        "tools": [t["name"] + (":" + Path(t["input"].get("file_path", "")).name if t["name"] == "Read" else "") for t in tools],
        "is_error": res.get("is_error"),
        "cost_usd": res.get("total_cost_usd"),
        "duration_s": round((res.get("duration_ms") or 0) / 1000, 1),
        "turns": res.get("num_turns"),
        "input_tokens": (u.get("input_tokens") or 0) + (u.get("cache_read_input_tokens") or 0)
                        + (u.get("cache_creation_input_tokens") or 0),
        "output_tokens": u.get("output_tokens"),
        "outputs": json_lines(res.get("result", "")),
    }


def load_judge(ev_dir):
    """The judge run, parsed from its transcript and saved as judge.json (raw transcripts stay out of git)."""
    saved = ev_dir / "judge.json"
    if (ev_dir / "judge" / "stream.jsonl").exists():
        j = parse_run(ev_dir / "judge")
        saved.write_text(json.dumps(j, indent=1, ensure_ascii=False), encoding="utf-8")
        return j
    return json.loads(saved.read_text(encoding="utf-8"))


def summarize(ev_dir):
    ids = [json.loads(l)["id"] for l in (ev_dir / "input.jsonl").read_text(encoding="utf-8").splitlines()]
    runs = [parse_run(d) for d in sorted((ev_dir / "runs").iterdir()) if (d / "stream.jsonl").exists()]
    rows = []
    for r in runs:
        by_id = {o.get("id"): o for o in r["outputs"]}
        r["missing_ids"] = [i for i in ids if i not in by_id]
        r["extra_ids"] = [i for i in by_id if i not in ids]
        r["violations"] = {i: e for i in ids if i in by_id for e in [check(by_id[i])] if e}
        for i in ids:
            o = by_id.get(i, {})
            rows.append({"run": r["run"], "config": r["run"].rsplit("-r", 1)[0], "id": i, "label": o.get("label", ""),
                         "owner": o.get("owner", ""), "timing": o.get("timing", ""), "kind": o.get("kind", ""),
                         "concrete": o.get("concrete", ""), "p_top": max((o.get("probs") or {"x": 0}).values()),
                         "why": o.get("why", ""), "violations": "; ".join(check(o)) if o else "missing"})
    (ev_dir / "runs.json").write_text(json.dumps(runs, indent=1, ensure_ascii=False), encoding="utf-8")
    with (ev_dir / "labels.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    for r in runs:
        print(f"{r['run']:22} skill={r['skill_triggered']!s:5} examples={r['read_examples']!s:5} "
              f"n={len(r['outputs']):2} missing={len(r['missing_ids'])} viol={len(r['violations'])} "
              f"${r['cost_usd'] or 0:.3f} {r['duration_s']}s in={r['input_tokens']} out={r['output_tokens']} "
              f"tools={r['tools']}")
    return runs, rows


def majority(rows, cfg):
    """Per id: majority label over the config's runs, its share, and the first run's output fields."""
    out = {}
    by = {}
    for r in rows:
        if r["config"] == cfg:
            by.setdefault(r["id"], []).append(r)
    for i, rs in by.items():
        c = Counter(r["label"] for r in rs if r["label"])
        lab, n = c.most_common(1)[0] if c else ("", 0)
        rep = next(r for r in rs if r["label"] == lab) if lab else rs[0]
        out[i] = {"label": lab, "agree": f"{n}/{len(rs)}", "labels": [r["label"] for r in rs],
                  "concrete": rep["concrete"], "owner": rep["owner"], "timing": rep["timing"], "kind": rep["kind"],
                  "why": rep["why"]}
    return out


def judge_input(ev_dir, a, b):
    rows = list(csv.DictReader((ev_dir / "labels.csv").open(encoding="utf-8")))
    ma, mb = majority(rows, a), majority(rows, b)
    rng = random.Random(20261216)
    key, recs = {}, []
    for l in (ev_dir / "input.jsonl").read_text(encoding="utf-8").splitlines():
        rec = json.loads(l)
        pair = [(a, ma[rec["id"]]), (b, mb[rec["id"]])]
        rng.shuffle(pair)
        key[rec["id"]] = {"A": pair[0][0], "B": pair[1][0]}
        for tag, (_, m) in zip("AB", pair):
            rec[f"label_{tag}"] = {k: m[k] for k in ("owner", "timing", "kind", "label", "concrete", "why")}
        recs.append(rec)
    jd = ev_dir / "judge"
    jd.mkdir(exist_ok=True)
    (jd / "candidates.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in recs), encoding="utf-8")
    (ev_dir / "judge_key.json").write_text(json.dumps(key, indent=1), encoding="utf-8")   # kept outside the judge folder
    print(f"{len(recs)} records -> {jd / 'candidates.jsonl'}")


def report(ev_dir, a, b):
    rows = list(csv.DictReader((ev_dir / "labels.csv").open(encoding="utf-8")))
    runs = json.loads((ev_dir / "runs.json").read_text(encoding="utf-8"))
    key = json.loads((ev_dir / "judge_key.json").read_text(encoding="utf-8"))
    jrun = load_judge(ev_dir)
    verdict = {o["id"]: o for o in jrun["outputs"] if "id" in o}
    inp = {json.loads(l)["id"]: json.loads(l) for l in (ev_dir / "input.jsonl").read_text(encoding="utf-8").splitlines()}
    res = {"judge": {k: jrun[k] for k in ("skill_triggered", "read_examples", "cost_usd", "duration_s", "input_tokens",
                                          "output_tokens", "tools")},
           "configs": {}, "sentences": []}
    maj = {c: majority(rows, c) for c in (a, b)}
    for c in (a, b):
        cr = [r for r in runs if r["run"].rsplit("-r", 1)[0] == c]
        crow = [r for r in rows if r["config"] == c]
        ref = {i: verdict[i]["label"] for i in verdict}
        run_acc = []
        for r in cr:
            lab = {x["id"]: x["label"] for x in crow if x["run"] == r["run"]}
            run_acc.append(sum(lab.get(i) == ref[i] for i in ref) / max(len(ref), 1))
        res["configs"][c] = {
            "runs": len(cr),
            "skill_triggered": sum(r["skill_triggered"] for r in cr),
            "read_examples": sum(r["read_examples"] for r in cr),
            "outputs_returned": sum(len(r["outputs"]) for r in cr),
            "outputs_expected": len(cr) * len(inp),
            "contract_violations": sum(len(r["violations"]) for r in cr),
            "violation_examples": [f"{r['run']} {i}: {'; '.join(v)}" for r in cr for i, v in r["violations"].items()][:8],
            "unanimous_across_runs": sum(len(set(m["labels"])) == 1 for m in maj[c].values()),
            "majority_matches_judge": sum(maj[c][i]["label"] == ref.get(i) for i in ref),
            "mean_run_accuracy_vs_judge": round(sum(run_acc) / max(len(run_acc), 1), 3),
            "cost_usd_mean": round(sum(r["cost_usd"] or 0 for r in cr) / max(len(cr), 1), 3),
            "duration_s_mean": round(sum(r["duration_s"] for r in cr) / max(len(cr), 1), 1),
            "output_tokens_mean": round(sum(r["output_tokens"] or 0 for r in cr) / max(len(cr), 1)),
            "label_counts_majority": dict(Counter(m["label"] for m in maj[c].values())),
        }
    for i, rec in inp.items():
        v = verdict.get(i, {})
        k = key[i]
        winner = {"A": k["A"], "B": k["B"], "both": "both", "neither": "neither"}.get(v.get("verdict"), v.get("verdict"))
        res["sentences"].append({
            "id": i, "target": rec["target"], "subheading": rec["subheading"],
            a: maj[a][i]["label"], f"{a}_runs": maj[a][i]["labels"],
            b: maj[b][i]["label"], f"{b}_runs": maj[b][i]["labels"],
            "judge": v.get("label"), "judge_concrete": v.get("concrete"), "correct": winner,
            "judge_note": v.get("explanation") or v.get("why"), "rule_gap": v.get("rule_gap"),
        })
    (ev_dir / "results.json").write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(res["configs"], indent=1))
    print(json.dumps(res["judge"], indent=1))
    for s in res["sentences"]:
        print(f"{s['id']:15} {s[a]:8} {s[b]:8} judge={s['judge']!s:8} correct={s['correct']!s:14} {s['target'][:90]}")


def pool(out_path, a, b, dirs, extra=()):
    """Pool several evaluated filings: python analyze.py pool OUT.json A B[,C...] DIR [DIR ...]
    A and B are the pair the judge saw. Configs after B (comma-separated) are scored against the same judge labels;
    the judge never saw them, so 'judge_says_fields_right' is not defined for them."""
    cfgs = (a, b) + tuple(extra)
    sent = []                                            # one row per sentence
    cost = {c: 0.0 for c in cfgs + ("judge",)}
    runs_all = {c: [] for c in cfgs}
    for d in map(Path, dirs):
        rows = list(csv.DictReader((d / "labels.csv").open(encoding="utf-8")))
        runs = json.loads((d / "runs.json").read_text(encoding="utf-8"))
        j = load_judge(d)
        cost["judge"] += j["cost_usd"] or 0
        jv = {o["id"]: o for o in j["outputs"] if "id" in o}
        key = json.loads((d / "judge_key.json").read_text(encoding="utf-8"))
        maj = {c: majority(rows, c) for c in cfgs}
        for c in cfgs:
            cr = [r for r in runs if r["run"].rsplit("-r", 1)[0] == c]
            runs_all[c] += cr
            cost[c] += sum(r["cost_usd"] or 0 for r in cr)
        tgt = {json.loads(l)["id"]: json.loads(l)["target"] for l in (d / "input.jsonl").read_text(encoding="utf-8").splitlines()}
        for i in tgt:
            v = jv.get(i, {})
            verdict = v.get("verdict")
            right = {"A": {key[i]["A"]}, "B": {key[i]["B"]}, "both": set(cfgs), "neither": set()}.get(verdict, set())
            sent.append({"filing": d.name, "id": i, "target": tgt[i], "judge": v.get("label"),
                         "judge_fields": {k: v.get(k) for k in ("owner", "timing", "kind", "concrete")},
                         "rule_gap": v.get("rule_gap"), "note": v.get("explanation"),
                         **{c: maj[c][i] for c in cfgs}, "fields_right": sorted(right)})
    res = {"n_sentences": len(sent), "filings": [Path(d).name for d in dirs],
           "judge_classes": dict(Counter(s["judge"] for s in sent)), "configs": {}}
    for c in cfgs:
        ok = [s for s in sent if s["judge"]]
        cm = Counter((s["judge"], s[c]["label"]) for s in ok)
        per_class = {k: {"n": sum(1 for s in ok if s["judge"] == k),
                         "recall": round(sum(1 for s in ok if s["judge"] == k and s[c]["label"] == k) /
                                         max(1, sum(1 for s in ok if s["judge"] == k)), 3),
                         "precision": round(sum(1 for s in ok if s[c]["label"] == k and s["judge"] == k) /
                                            max(1, sum(1 for s in ok if s[c]["label"] == k)), 3)}
                     for k in CLASSES if any(s["judge"] == k or s[c]["label"] == k for s in ok)}
        f1 = [2 * p["precision"] * p["recall"] / (p["precision"] + p["recall"]) if p["precision"] + p["recall"] else 0
              for k, p in per_class.items() if p["n"]]
        cr = runs_all[c]
        res["configs"][c] = {
            "runs": len(cr), "skill_triggered": sum(r["skill_triggered"] for r in cr),
            "outputs": sum(len(r["outputs"]) for r in cr), "expected": len(cr) and len(sent) * 3,
            "contract_violations": sum(len(r["violations"]) for r in cr),
            "violations": [f"{r['run']} {i}: {'; '.join(v)}" for r in cr for i, v in r["violations"].items()][:10],
            "majority_accuracy": round(sum(s[c]["label"] == s["judge"] for s in ok) / len(ok), 3),
            "macro_f1": round(sum(f1) / max(1, len(f1)), 3),
            "per_class": per_class,
            "confusion_judge_x_model": {f"{t}->{p}": n for (t, p), n in sorted(cm.items()) if t != p},
            "unanimous_3_runs": sum(len(set(s[c]["labels"])) == 1 for s in sent),
            "concrete_matches_judge": sum(str(s[c]["concrete"]).lower() == str(s["judge_fields"]["concrete"]).lower() for s in ok),
            "owner_timing_kind_match_judge": sum(all(s[c][k] == s["judge_fields"][k] for k in ("owner", "timing", "kind")) for s in ok),
            "judge_says_fields_right": sum(c in s["fields_right"] for s in ok) if c in (a, b) else None,
            "cost_usd_total": round(cost[c], 2),
            "cost_usd_per_100_sentences": round(100 * cost[c] / max(1, len(sent) * 3), 3),   # 3 runs each
        }
    res["judge_cost_usd"] = round(cost["judge"], 2)
    res["models_disagree"] = [{"filing": s["filing"], "id": s["id"], "target": s["target"], "judge": s["judge"],
                               a: s[a]["labels"], b: s[b]["labels"], "note": s["note"]}
                              for s in sent if s[a]["label"] != s[b]["label"]]
    res["unstable"] = [{"filing": s["filing"], "id": s["id"], a: s[a]["labels"], b: s[b]["labels"], "judge": s["judge"]}
                       for s in sent if len(set(s[a]["labels"])) > 1 or len(set(s[b]["labels"])) > 1]
    res["both_wrong"] = [{"filing": s["filing"], "id": s["id"], "target": s["target"], "judge": s["judge"],
                          a: s[a]["label"], b: s[b]["label"], "note": s["note"]}
                         for s in sent if s[a]["label"] != s["judge"] and s[b]["label"] != s["judge"]]
    for c in extra:
        res[f"{c}_differs_from_judge"] = [{"filing": s["filing"], "id": s["id"], "target": s["target"],
                                           "judge": s["judge"], c: s[c]["labels"], a: s[a]["label"], b: s[b]["label"]}
                                          for s in sent if s[c]["label"] != s["judge"]]
    res["rule_gaps"] = [{"filing": s["filing"], "id": s["id"], "gap": s["rule_gap"]} for s in sent if s["rule_gap"]]
    Path(out_path).write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: v for k, v in res.items() if k not in ("rule_gaps",)}, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "pool":
        b, *extra = sys.argv[4].split(",")
        pool(sys.argv[2], sys.argv[3], b, sys.argv[5:], extra)
        sys.exit()
    ev = Path(sys.argv[2])
    {"summarize": lambda: summarize(ev), "judge-input": lambda: judge_input(ev, *sys.argv[3:5]),
     "report": lambda: report(ev, *sys.argv[3:5])}[cmd]()

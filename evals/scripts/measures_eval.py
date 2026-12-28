"""Are the company measures right? Compares the numbers from Sonnet 5.5's labels, with and without the skill, with the numbers
from the judge's labels, on the 50 test 10-Ks. No model is called.

Usage, from evals/:  python scripts/measures_eval.py measures_results.json
Without the skill Sonnet gives no kind and no concrete flag, so only five of the measures can be compared."""
import json
import random
import statistics as st
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "ai-disclosure-classifier" / "scripts"))
import company_measures as cm  # noqa: E402

SETUPS = {"skill": "sonnet55-high-v06", "noskill": "sonnet55-high-noskill"}
NEEDS_FLAGS = {"aicur_conc", "aisell", "aiuse", "substance_share", "product_share"}
TUNING = {"henry-schein-2026", "enovix-2026", "gsi-technology-2024", "dariohealth-2026", "extreme-networks-2018"}


def row(labels, ids, words):
    """labels: {id: label}. None if a sentence has no label: company_measures.py refuses such a run too."""
    if set(ids) - set(labels):
        return None
    item = {i: i.split("-")[-2] for i in ids}
    o = {i: {"kind": "", "concrete": False, **labels[i]} for i in ids}
    return cm.measures([o[i] for i in ids if item[i] != "1a"], words["1"] + words["7"], [o[i] for i in ids if item[i] == "1a"], words["1a"])


def ranks(x):
    return [sum(b < a for b in x) + (sum(b == a for b in x) - 1) / 2 for a in x]


def rho(x, y):
    return st.correlation(ranks(x), ranks(y)) if len(set(x)) > 1 and len(set(y)) > 1 else None


def main(out):
    words, data = json.loads(Path("words.json").read_text()), {}
    for f, w in words.items():
        ids = [json.loads(x)["id"] for x in (Path(f) / "input.jsonl").read_text(encoding="utf-8").splitlines()]
        judge = {o["id"]: o for o in json.loads((Path(f) / "judge.json").read_text(encoding="utf-8"))["outputs"]}
        runs = json.loads((Path(f) / "runs.json").read_text(encoding="utf-8"))
        data[f] = {"judge": row(judge, ids, w), "count": 10000 * sum(i.split("-")[-2] != "1a" for i in ids) / (w["1"] + w["7"])}
        for s, name in SETUPS.items():
            data[f][s] = [row({o["id"]: o for o in r["outputs"]}, ids, w) for r in runs if r["run"].rsplit("-", 1)[0] == name]
            assert len(data[f][s]) == 3, (f, s)
    res = {}
    for m in cm.MEASURES:
        F = [f for f in data if data[f]["judge"][m] is not None]
        ref = [data[f]["judge"][m] for f in F]
        res[m] = {"filings": len(F), "judge_mean": st.mean(ref), "above_zero": sum(x > 0.01 for x in ref), "count_rho": rho([data[f]["count"] for f in F], ref)}
        err = {}
        for s in SETUPS:
            if s == "noskill" and m in NEEDS_FLAGS:
                continue
            v = {f: [r[m] for r in data[f][s] if r and r[m] is not None] for f in F}
            g = [f for f in F if v[f]]
            e = {f: st.mean(abs(x - data[f]["judge"][m]) for x in v[f]) for f in g}
            j = [data[f]["judge"][m] for f in g]
            err[s] = e
            res[m][s] = {"filings": len(g), "error": st.mean(e.values()), "error_pct_of_mean": 100 * st.mean(e.values()) / st.mean(j),
                         "bias_pct_of_mean": 100 * (st.mean(st.mean(v[f]) for f in g) / st.mean(j) - 1),
                         "rho": rho([st.mean(v[f]) for f in g], j),
                         "error_not_tuned_on": st.mean(e[f] for f in g if f not in TUNING)}
        if len(err) == 2:
            g, rng = [f for f in err["skill"] if f in err["noskill"]], random.Random(1)
            d = [err["noskill"][f] - err["skill"][f] for f in g]
            b = sorted(st.mean(rng.choices(d, k=len(d))) for _ in range(5000))
            res[m]["error_saved"] = {"mean": st.mean(d), "ci95": [b[125], b[4874]], "skill_closer": sum(x > 1e-9 for x in d), "noskill_closer": sum(x < -1e-9 for x in d)}
    refused = {s: [f for f in data for r in data[f][s] if r is None] for s in SETUPS}
    print("runs refused because a sentence had no label:", refused)
    Path(out).write_text(json.dumps({"runs_refused": refused, "measures": res, "by_filing": data}, indent=1), encoding="utf-8")
    print(f"{'measure':16}{'10-Ks':>6}{'above 0':>8}{'judge mean':>11} | {'skill: error':>12}{'bias':>7}{'rank':>6} | {'none: error':>11}{'bias':>7}{'rank':>6} | {'count rank':>10} | error saved (95%)")
    for m, r in res.items():
        t = lambda x: f"{x['error_pct_of_mean']:10.0f}% {x['bias_pct_of_mean']:+5.0f}% {x['rho']:5.2f}" if x else f"{'-':>11}{'-':>7}{'-':>6}"
        e = r.get("error_saved")
        print(f"{m:16}{r['filings']:6}{r['above_zero']:8}{r['judge_mean']:11.2f} | {t(r['skill'])}  | {t(r.get('noskill'))} | {r['count_rho']:10.2f} | " + (f"{e['mean']:.3f} ({e['ci95'][0]:.3f} to {e['ci95'][1]:.3f}), closer {e['skill_closer']}:{e['noskill_closer']}" if e else "-"))


if __name__ == "__main__":
    main(sys.argv[1])

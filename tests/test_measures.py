"""Checks for company_measures.py on made-up companies: python tests/test_measures.py"""
import csv
import json
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
S = Path(__file__).resolve().parents[1] / "ai-disclosure-classifier" / "scripts"
sys.path.insert(0, str(S))
import company_measures as cm  # noqa: E402


def lab(i, top, kind="general", concrete=False, p=1.0):
    q = dict.fromkeys(cm.CLASSES, 0.0)
    q[top] = p
    q["Generic"] += 1 - p
    return {"id": i, "owner": "firm", "timing": "now", "kind": kind, "label": top, "concrete": concrete, "probs": q, "why": ""}


def near(a, b):
    return abs(a - b) < 1e-9


def run(*a, ok=True):
    r = subprocess.run([sys.executable, "-B", *map(str, a)], capture_output=True, text=True, encoding="utf-8")
    assert (r.returncode == 0) == ok, r.stdout + r.stderr
    return r.stdout + r.stderr


main = [lab("a", "Current", "sell", True, 0.9), lab("b", "Current", "use"), lab("c", "Generic"), lab("d", "NotAI", "not_ai")]
m = cm.measures(main, 20000, [lab("r", "Risk", "threat")], 10000)
assert near(m["ai_talk"], 1.5) and near(m["aicur"], 0.95) and near(m["aicur_conc"], 0.45)            # 3 real sentences; 1.9; 0.9
assert near(m["aisell"], 0.45) and near(m["aiuse"], 0.5) and near(m["airisk"], 1 / 3)                 # 1 in 30,000 words
assert near(m["substance_share"], 0.3) and near(m["product_share"], 0.9 / 1.9) and m["note"] == "few AI sentences"
half = cm.measures(main, 20000, None, n_main=8)                                                       # half the sentences labeled
assert near(half["aicur"], 1.9) and near(half["substance_share"], 0.3) and half["airisk"] is None and "sample" in half["note"]
none = cm.measures([], 20000, [], 0)                                                                  # no AI: zeros, shares undefined
assert none["aicur"] == 0 and none["airisk"] == 0 and none["substance_share"] is None and none["no_item_1a"] == 1 and none["note"] == ""
assert cm.measures(main, 500, [])["aicur"] is None                                                    # text not found: unknown, not huge
try:
    cm.measures([], 20000, None, n_main=3)
    raise SystemExit("unlabeled sentences were accepted")
except ValueError:
    pass

with tempfile.TemporaryDirectory() as t:
    t = Path(t)
    body = "<p>We make tools for farms and sell them to dealers in many places every day.</p>" * 200
    (t / "k.htm").write_text(f"<html><body><p>Item 1. Business</p>{body}<p>We sell software that uses machine learning to find weeds.</p>"
                             f"<p>Item 1A. Risk Factors</p>{body}<p>Our artificial intelligence tools could make errors.</p>"
                             f"<p>Item 2. Properties</p><p>None.</p><p>Item 7. Management's Discussion and Analysis</p>{body}<p>Item 8. Financial Statements</p></body></html>", encoding="utf-8")
    run(S / "build_records.py", t / "k.htm", "--company", "Demo Farm", "--prefix", "d", "--out", t / "r.jsonl")
    ids = [json.loads(x)["id"] for x in (t / "r.jsonl").read_text(encoding="utf-8").splitlines()]
    words = json.loads((t / "r.words.json").read_text())
    assert len(ids) == 2 and words["1"] > 2500 and words["1a"] > 2500 and words["7"] > 2500, (ids, words)
    L = [lab(ids[0], "Current", "sell", True), lab(ids[1], "Risk", "threat")]
    (t / "l.jsonl").write_text("\n".join(map(json.dumps, L)), encoding="utf-8")
    add = [S / "company_measures.py", "add", t / "l.jsonl", "--meta", t / "r.meta.jsonl", "--words", t / "r.words.json", "--out", t / "m.csv", "--company", "Demo Farm"]
    for _ in range(2):                                                                                # the second run replaces the row
        run(*add, "--cik", "0000123", "--report-date", "2025-12-31")
    run(*add, "--cik", "123", "--report-date", "2024-12-31")
    rows = list(csv.DictReader(open(t / "m.csv", encoding="utf-8")))
    assert len(rows) == 2 and near(float(rows[0]["aicur"]), round(10000 / (words["1"] + words["7"]), 4)) and float(rows[0]["airisk"]) > 0
    (t / "l.jsonl").write_text(json.dumps(L[0]), encoding="utf-8")
    assert "do not match" in run(*add, "--cik", "1", "--report-date", "2025-12-31", ok=False)
    bad = dict(L[0], probs={**L[0]["probs"], "Plan": 0.5})
    (t / "l.jsonl").write_text(json.dumps(bad), encoding="utf-8")
    assert "not a valid label" in run(*add, "--cik", "1", "--report-date", "2025-12-31", ok=False)

rows = [{"cik": str(i), "report_date": d, **dict.fromkeys(cm.MEASURES, ""), "aicur": str(x)} for i in range(1, 12) for d, x in (("2024-12-31", i), ("2025-12-31", i * 2))]
cm.panel(rows, {str(i): "Tools" for i in range(1, 12)})
last = {r["cik"]: r for r in rows if r["report_date"] == "2025-12-31"}
assert last["11"]["pct_aicur"] == 100 and last["1"]["pct_aicur"] == 0 and last["6"]["pct_aicur"] == 50 and last["6"]["d_aicur"] == 6
assert last["6"]["d_aiplan"] is None and "pct_aiplan" not in last["6"]
print("all checks passed")

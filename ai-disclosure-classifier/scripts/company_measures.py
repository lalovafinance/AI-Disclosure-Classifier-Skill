"""Turn the sentence labels of a 10-K into one row of numbers for the company, and compare rows across years and peers.

    python company_measures.py add labels.jsonl --meta records.meta.jsonl --words records.words.json \
        --cik 1000228 --company "Henry Schein" --report-date 2025-12-27 --out measures.csv
    python company_measures.py panel measures.csv --out panel.csv [--industry industry.csv]

add    one 10-K: appends its row to measures.csv (a second run for the same 10-K replaces the row).
       labels.jsonl is the classifier's output; the two records files come from build_records.py.
panel  all rows: adds the change from the year before (d_...) and, with --industry (columns cik, industry), the
       percentile among companies of the same industry and fiscal year (pct_...).

Measures (definitions and test results: references/measures.md). "per 10,000" is per 10,000 words of the items used:
  ai_talk          AI sentences per 10,000 words, whatever they say
  aicur            Current: AI the company uses, sells, builds or invests in now
  aicur_conc       the same, concrete claims only
  aisell, aiuse    the parts of aicur about products it sells, and about its own operations
  aiplan, aidem    Plan and Demand
  airisk           Risk, with Item 1A
  substance_share  concrete Current as a share of all AI sentences (0 to 1)
  product_share    selling AI as a share of all its current AI (0 to 1)
Blank means unknown or undefined, never zero. All but airisk use Items 1 and 7. Standard library only (Python 3.9+)."""
import argparse
import csv
import json
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

CLASSES = ("Current", "Plan", "Demand", "Risk", "Generic", "NotAI")
MEASURES = ["ai_talk", "aicur", "aicur_conc", "aisell", "aiuse", "aiplan", "aidem", "airisk", "substance_share", "product_share"]
COLUMNS = ["cik", "company", "report_date", "filing_date"] + MEASURES + ["n_main", "n_labeled", "words_main", "words_1a", "no_item_1a", "note"]
FEW = 5              # fewer AI sentences than this in Items 1 and 7: the numbers are rough
MIN_WORDS = 2000     # Items 1 and 7 shorter than this usually mean the text sits in an exhibit or was not found
MIN_SHARE = 0.5      # a share needs at least half an expected sentence below the line
MIN_PEERS = 10


def measures(main, words_main, risk=None, words_1a=0, n_main=None):
    """main: labels of the sentences in Items 1 and 7. risk: labels in Item 1A, or None if they were not labeled.
    n_main: number of AI sentences in Items 1 and 7 when only a random sample of them was labeled."""
    n_main = len(main) if n_main is None else n_main
    if n_main and not main:
        raise ValueError("no labels for the AI sentences in Items 1 and 7")
    up = n_main / len(main) if main else 0.0

    def total(c, keep=lambda o: True, rows=main):
        return sum(o["probs"][c] for o in rows if keep(o))

    out = dict.fromkeys(MEASURES)
    cur, conc = total("Current"), total("Current", lambda o: o["concrete"])
    sell, use = (total("Current", lambda o, k=k: o["kind"] == k) for k in ("sell", "use"))
    real = sum(1 - o["probs"]["NotAI"] for o in main)
    if words_main >= MIN_WORDS:
        k = 10000 * up / words_main
        out.update(ai_talk=k * real, aicur=k * cur, aicur_conc=k * conc, aisell=k * sell, aiuse=k * use,
                   aiplan=k * total("Plan"), aidem=k * total("Demand"))
        if risk is not None:
            out["airisk"] = 10000 * (up * total("Risk") + total("Risk", rows=risk)) / (words_main + words_1a)
    if real >= MIN_SHARE:
        out["substance_share"] = conc / real
    if cur >= MIN_SHARE:
        out["product_share"] = sell / cur
    notes = []
    if words_main < MIN_WORDS:
        notes.append("Items 1 and 7 too short")
    if 0 < n_main < FEW:
        notes.append("few AI sentences")
    if len(main) < n_main:
        notes.append("sample")
    out.update(n_main=n_main, n_labeled=len(main), words_main=words_main, words_1a=words_1a,
               no_item_1a=int(not words_1a) if risk is not None else None, note="; ".join(notes))
    return out


def read_labels(path):
    out = {}
    for i, line in enumerate(Path(path).read_text(encoding="utf-8-sig").splitlines(), 1):
        if not line.strip():
            continue
        try:
            o = json.loads(line)
            p = o["probs"]
            if set(p) != set(CLASSES) or abs(sum(p.values()) - 1) > 0.02 or not isinstance(o["concrete"], bool):
                raise ValueError("probabilities must cover the six classes and add up to 1, and concrete must be true or false")
            o["kind"], o["id"]
        except (ValueError, KeyError, TypeError, AttributeError) as e:
            sys.exit(f"{path}, line {i}: not a valid label ({e})")
        if o["id"] in out:
            sys.exit(f"{path}, line {i}: {o['id']} is labeled twice")
        out[o["id"]] = o
    return out


def read_rows(path):
    with open(path, encoding="utf-8-sig", newline="") as h:
        return list(csv.DictReader(h))


def write_rows(path, rows, columns):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as h:
        w = csv.DictWriter(h, columns)
        w.writeheader()
        for r in rows:
            w.writerow({c: "" if r.get(c) is None else round(r[c], 4) if isinstance(r[c], float) else r[c] for c in columns})


def firm(cik):
    return str(cik).strip().lstrip("0")


def cmd_add(a):
    labels = read_labels(a.labels)
    meta = [json.loads(x) for x in Path(a.meta).read_text(encoding="utf-8-sig").splitlines() if x.strip()]
    items = {m["id"]: str(m["item"]).lower() for m in meta}
    words = {k.lower(): int(v) for k, v in json.loads(Path(a.words).read_text(encoding="utf-8-sig")).items()}
    missing, extra = [i for i in items if i not in labels], [i for i in labels if i not in items]
    if missing or extra:
        sys.exit(f"labels and records do not match: {len(missing)} records without a label {missing[:3]}, "
                 f"{len(extra)} labels without a record {extra[:3]}")
    row = {"cik": firm(a.cik), "company": a.company, "report_date": a.report_date.isoformat(),
           "filing_date": a.filing_date.isoformat() if a.filing_date else ""}
    row.update(measures([labels[i] for i, c in items.items() if c in ("1", "7")], words.get("1", 0) + words.get("7", 0),
                        [labels[i] for i, c in items.items() if c == "1a"], words.get("1a", 0)))
    old = read_rows(a.out) if Path(a.out).exists() else []
    if old and set(old[0]) != set(COLUMNS):
        sys.exit(f"{a.out} has other columns; choose a new file")
    rows = [r for r in old if (r["cik"], r["report_date"]) != (row["cik"], row["report_date"])] + [row]
    write_rows(a.out, sorted(rows, key=lambda r: (int(r["cik"]), r["report_date"])), COLUMNS)
    for m in MEASURES:
        print(f"  {m:16} {'-' if row[m] is None else format(row[m], '.2f')}")
    print(f"{row['n_main']} AI sentences in Items 1 and 7" + (f" ({row['note']})" if row["note"] else "") + f" -> {a.out}")


def fiscal_year(d):
    """fiscal years ending in January to May count as the year before, as in Compustat"""
    return d.year - (d.month <= 5)


def panel(rows, industry=None):
    by = defaultdict(dict)
    for r in rows:
        r["cik"] = firm(r["cik"])
        by[r["cik"]][date.fromisoformat(r["report_date"])] = r
        for m in MEASURES:
            r[m] = float(r[m]) if r.get(m) not in ("", None) else None
    for years in by.values():
        for d, r in years.items():
            prev = next((years[e] for e in sorted(years, reverse=True) if 330 <= (d - e).days <= 400), None)
            for m in MEASURES:
                r["d_" + m] = r[m] - prev[m] if prev and r[m] is not None and prev[m] is not None else None
    if industry is not None:
        groups = defaultdict(list)
        for r in rows:
            r["industry"] = industry.get(r["cik"], "")
            if r["industry"]:
                groups[r["industry"], fiscal_year(date.fromisoformat(r["report_date"]))].append(r)
        for g in groups.values():
            for m in MEASURES:
                v = [r[m] for r in g if r[m] is not None]
                for r in g:
                    if r[m] is not None and len(v) >= MIN_PEERS:       # ties count half
                        r["pct_" + m] = 100 * (sum(x < r[m] for x in v) + (sum(x == r[m] for x in v) - 1) / 2) / (len(v) - 1)
    return rows


def cmd_panel(a):
    rows = read_rows(a.measures)
    ind = {firm(r["cik"]): r["industry"].strip() for r in read_rows(a.industry)} if a.industry else None
    panel(rows, ind)
    cols = COLUMNS + ["d_" + m for m in MEASURES] + (["industry"] + ["pct_" + m for m in MEASURES] if ind is not None else [])
    write_rows(a.out, rows, cols)
    print(f"{len(rows)} 10-Ks of {len({r['cik'] for r in rows})} companies, {sum(r['d_ai_talk'] is not None for r in rows)} with the year before"
          + (f", {sum(r.get('pct_ai_talk') is not None for r in rows)} with peers" if ind is not None else "") + f" -> {a.out}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("add", help="one 10-K: labels to a row of measures")
    p.add_argument("labels")
    p.add_argument("--meta", required=True, help="records.meta.jsonl from build_records.py")
    p.add_argument("--words", required=True, help="records.words.json from build_records.py")
    p.add_argument("--cik", required=True)
    p.add_argument("--company", default="")
    p.add_argument("--report-date", required=True, type=date.fromisoformat, help="fiscal year-end, YYYY-MM-DD")
    p.add_argument("--filing-date", type=date.fromisoformat)
    p.add_argument("--out", required=True)
    p.set_defaults(f=cmd_add)
    p = sub.add_parser("panel", help="all rows: change from the year before, percentile among peers")
    p.add_argument("measures")
    p.add_argument("--industry", help="CSV with cik, industry")
    p.add_argument("--out", required=True)
    p.set_defaults(f=cmd_panel)
    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()

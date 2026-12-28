"""Turn one 10-K into masked sentence records for the classifier.

    python build_records.py FILING --company "Henry Schein" --names "Henry Schein, Inc." "Henry Schein" \
        --prefix hsic26 --out records.jsonl

FILING is the 10-K's primary HTML document (.htm, .html, or gzipped .gz), e.g. from fetch_10k.py.

Writes three files:
  OUT             one classifier input per line: id, target, prev, next, subheading (what SKILL.md expects)
  OUT.meta.jsonl  id, item (1, 1A or 7) and the matched AI terms, for building measures; never sent to the model
  OUT.words.json  number of words in Items 1, 1A and 7, for building measures

Rules (references/measures.md section 2):
  - AI sentences are those matching the dictionary in tenk_parse.py, in Items 1, 1A and 7.
  - A sentence repeated in the filing gets one record, assigned to Item 1, then 7, then 1A.
  - The firm's name variants become [FIRM] (also inside product names: "DarioIQ" -> "[FIRM]IQ"), four-digit
    years become [YEAR]. People's names are NOT masked automatically: check the output and replace them with
    [PERSON] by hand.
  - The subheading is the nearest heading above the sentence within its item: a bold or italic paragraph in
    page-layout filings, otherwise a short single-sentence paragraph with no AI term followed by a longer one.

Standard library only (Python 3.9+).
"""
import argparse
import gzip
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import positioned_html as ph  # noqa: E402
import tenk_parse as tp  # noqa: E402

YEAR = re.compile(r"\b(19[5-9]\d|20[0-4]\d)\b")
HEADING_MAX = 400


def read_filing(path):
    data = Path(path).read_bytes()
    if data[:2] == b"\x1f\x8b":
        data = gzip.decompress(data)
    for enc in ("utf-8", "cp1252"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            pass
    return data.decode("utf-8", errors="replace")


def name_pattern(variants):
    # a variant also masks the start of a CamelCase product name ("DarioIQ" -> "[FIRM]IQ"), but not
    # an ordinary word that begins with it ("Extreme" does not touch "extremely")
    return re.compile("|".join(r"\b(?i:" + re.escape(v) + r")(?:\b|(?=[A-Z]))"
                               for v in sorted(variants, key=len, reverse=True)))


def build(raw, company, variants, prefix):
    """Return a list of records (dicts with id, item, terms, target, prev, next, subheading)."""
    name_rx = name_pattern(variants)

    def mask(text):
        return YEAR.sub("[YEAR]", name_rx.sub("[FIRM]", text))

    own_rx = tp._own_name_rx(company)
    styled = ph.paragraphs(raw)
    if styled:                                          # page-layout filing: keep bold/italic headings
        paras = [(t.replace("’", "'"), k) for t, k in styled]
        style = {}
        for text, kind in paras:
            style.setdefault(text, kind)
        full = "\n".join(t for t, _ in paras)

        def is_heading(lines, j):
            return bool(style.get(lines[j])) and 12 <= len(lines[j]) <= HEADING_MAX
    else:
        full = tp.html_to_text(raw)

        def is_heading(lines, j):
            s = lines[j].strip()
            return (12 <= len(s) <= HEADING_MAX and len(list(tp.sentences(s))) == 1
                    and not tp.ai_matches(s, own_rx) and j + 1 < len(lines) and len(lines[j + 1]) > len(s))

    sec = tp.find_sections(full)
    if tp.word_count(sec.get("7")) < 300:
        sec["7"] = tp.find_mdna_fallback(full)

    seen, records, found = set(), [], []                # found: every AI match, for the parse checks
    for code in ("1", "7", "1a"):                       # assignment order for repeated sentences
        lines = sec.get(code, "").split("\n")
        flat, sub = [], ""                              # (sentence, subheading)
        for j, para in enumerate(lines):
            if is_heading(lines, j):
                sub = para.strip()
                continue
            for s in tp.sentences(para):
                flat.append((s, sub))
        for i, (s, sub) in enumerate(flat):
            hits = [h for h in tp.ai_matches(s, own_rx) if not h[2]]
            if not hits:
                continue
            found += [{"sentence": s, "match": h[1], "excluded": ""} for h in hits]
            key = re.sub(r"\s+", " ", s).strip().lower()
            if key in seen:
                continue
            seen.add(key)
            records.append({
                "id": f"{prefix}-{code}-{len(records) + 1:03d}",
                "item": code,
                "terms": sorted({h[0] for h in hits}),
                "target": mask(s),
                "prev": mask(flat[i - 1][0]) if i > 0 else "",
                "next": mask(flat[i + 1][0]) if i + 1 < len(flat) else "",
                "subheading": mask(sub),
            })
    words = {code: tp.word_count(sec.get(code)) for code in ("1", "1a", "7")}
    warnings = tp.parse_warnings({"words_doc": tp.word_count(full), **{"words_" + c: n for c, n in words.items()}},
                                 found)
    return records, words, warnings


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("filing", help="the 10-K primary document (.htm, .html or .gz)")
    ap.add_argument("--company", required=True, help="the company's name, e.g. 'Henry Schein'")
    ap.add_argument("--names", nargs="*", default=[],
                    help="every form of the company's name to mask as [FIRM] (default: --company)")
    ap.add_argument("--prefix", default="s", help="id prefix, e.g. hsic26 (default: s)")
    ap.add_argument("--out", required=True, help="output JSONL of classifier inputs")
    a = ap.parse_args()

    records, words, warnings = build(read_filing(a.filing), a.company, a.names or [a.company], a.prefix)
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps({k: r[k] for k in ("id", "target", "prev", "next", "subheading")},
                               ensure_ascii=False) + "\n")
    meta = out.with_name(out.name + ".meta.jsonl") if out.suffix != ".jsonl" else out.with_suffix(".meta.jsonl")
    with meta.open("w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps({k: r[k] for k in ("id", "item", "terms")}) + "\n")
    meta.with_name(meta.name.replace(".meta.jsonl", ".words.json")).write_text(json.dumps(words) + "\n", encoding="utf-8")
    print(f"{len(records)} AI sentences -> {out} (items and terms -> {meta})")
    for code in ("1", "1a", "7"):
        n = sum(r["item"] == code for r in records)
        print(f"  Item {code.upper():2}: {n:3} sentences, {words[code]:6} words"
              + ("   (section not found)" if not words[code] else ""))
    if warnings:
        print(f"Parse warnings: {warnings}. Read some records before labeling; see parse_warnings in tenk_parse.py.")
    print("Check the records for people's names and replace them with [PERSON].")


if __name__ == "__main__":
    main()

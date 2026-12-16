"""Download a company's 10-K primary document from SEC EDGAR.

    set SEC_USER_AGENT=Your Name your.email@example.com      (PowerShell: $env:SEC_USER_AGENT = "...")
    python fetch_10k.py HSIC                    latest 10-K
    python fetch_10k.py HSIC --year 2024        the 10-K filed in 2024
    python fetch_10k.py 1000228 --out-dir filings

SEC requires every automated request to identify its sender, so the script reads a name and e-mail address
from the SEC_USER_AGENT environment variable; it is sent only to sec.gov and never written to disk.
Only original 10-Ks and 10-KTs are considered (no amendments). Requests stay well under SEC's limit of
10 per second. Prints the saved path, which build_records.py takes as its input.

Standard library only (Python 3.9+).
"""
import argparse
import gzip
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

FORMS = {"10-K", "10-K405", "10-KT"}


def get(url, ua):
    req = urllib.request.Request(url, headers={"User-Agent": ua, "Accept-Encoding": "gzip"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                body = r.read()
                if r.headers.get("Content-Encoding") == "gzip":
                    body = gzip.decompress(body)
                time.sleep(0.2)
                return body
        except urllib.error.HTTPError as e:
            if e.code == 403:
                sys.exit("SEC refused the request (403). Check that SEC_USER_AGENT holds a name and an e-mail "
                         "address, wait a few minutes, and try again.")
            if e.code in (429, 500, 502, 503) and attempt < 2:
                time.sleep(2 * (attempt + 1))
                continue
            raise


def cik_for(company, ua):
    if company.isdigit():
        return company.lstrip("0") or "0"
    tickers = json.loads(get("https://www.sec.gov/files/company_tickers.json", ua))
    for row in tickers.values():
        if row["ticker"].upper() == company.upper():
            return str(row["cik_str"])
    sys.exit(f"No CIK found for ticker {company!r}. Pass the CIK instead.")


def filings(cik, ua):
    sub = json.loads(get(f"https://data.sec.gov/submissions/CIK{cik.zfill(10)}.json", ua))
    name = sub.get("name", "")
    blocks = [sub["filings"]["recent"]]
    for extra in sub["filings"].get("files", []):        # older filings live in extra pages
        blocks.append(json.loads(get(f"https://data.sec.gov/submissions/{extra['name']}", ua)))
    rows = []
    for b in blocks:
        for i, form in enumerate(b["form"]):
            if form in FORMS:
                rows.append({"form": form, "accession": b["accessionNumber"][i], "filed": b["filingDate"][i],
                             "period": b["reportDate"][i], "doc": b["primaryDocument"][i]})
    return name, sorted(rows, key=lambda r: r["filed"], reverse=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("company", help="ticker (e.g. HSIC) or CIK (e.g. 1000228)")
    ap.add_argument("--year", type=int, help="calendar year the 10-K was filed (default: the latest)")
    ap.add_argument("--out-dir", default=".", help="folder to save the document in (default: current folder)")
    a = ap.parse_args()

    ua = os.environ.get("SEC_USER_AGENT", "").strip()
    if not re.search(r"\S+@\S+\.\S+", ua):
        sys.exit("Set SEC_USER_AGENT to your name and e-mail address first, e.g. 'Jane Doe jane@example.com'. "
                 "SEC requires it for automated downloads.")
    cik = cik_for(a.company, ua)
    name, rows = filings(cik, ua)
    if a.year:
        rows = [r for r in rows if r["filed"].startswith(str(a.year))]
    if not rows:
        sys.exit(f"No 10-K found for {name or cik}" + (f" filed in {a.year}." if a.year else "."))
    f = rows[0]
    acc = f["accession"].replace("-", "")
    body = get(f"https://www.sec.gov/Archives/edgar/data/{cik}/{acc}/{f['doc']}", ua)
    out = Path(a.out_dir) / f"{cik}_{acc}_{f['doc']}"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(body)
    print(f"{name} | {f['form']} filed {f['filed']} for period {f['period']} | accession {f['accession']}")
    print(out)


if __name__ == "__main__":
    main()

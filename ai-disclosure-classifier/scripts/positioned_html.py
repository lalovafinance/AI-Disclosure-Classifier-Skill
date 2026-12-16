"""Rebuild paragraphs from 10-K HTML laid out as absolutely positioned line divs.

Some filings (exported from page-layout tools) put every printed line in its own
<div style="position:absolute;...;top:NNNpx">, with inline-block divs as spacers. A generic
HTML-to-text pass then breaks every line. Here a line joins the previous one unless the vertical
gap exceeds one line height, or the line is styled bold/italic (a heading) differently from the
previous one. Page headers and footers are dropped.
"""
import html
import re

LINE_DIV = re.compile(r'<div id="a\d+" style="([^"]*position:absolute[^"]*)">(.*?)(?=<div id="a\d+" style="[^"]*position:absolute|</body>)',
                      re.S)
TOP = re.compile(r"top:(\d+(?:\.\d+)?)px")
SPACER = re.compile(r'<div style="display:inline-block[^"]*"[^>]*>.*?</div>', re.S)
TAG = re.compile(r"<[^>]+>")
FOOTER = re.compile(r"^(?:\d{1,3}|Table of Contents|Index to Financial Statements|[ivx]{1,5})$", re.I)
LINE_GAP = 22  # px; body lines are ~17px apart, paragraph breaks ~34px


def _style_kind(style, body):
    s = (style + " " + body[:400]).lower()
    return ("b" if "font-weight:bold" in s or "font-weight:700" in s else "") + \
           ("i" if "font-style:italic" in s else "")


def paragraphs(raw):
    out, cur, prev_top, prev_kind = [], [], None, None
    for style, body in LINE_DIV.findall(raw):
        m = TOP.search(style)
        top = float(m.group(1)) if m else None
        kind = _style_kind(style, body)
        text = html.unescape(TAG.sub("", SPACER.sub(" ", body)))
        text = re.sub(r"\s+", " ", text.replace("\xa0", " ")).strip()
        if not text or FOOTER.match(text):
            continue
        new_para = (
            prev_top is None
            or (top is not None and top > prev_top and top - prev_top > LINE_GAP)
            or kind != prev_kind
            # a new page: continue the paragraph only if the last line did not end a sentence
            or (top is not None and top <= prev_top and cur and re.search(r"[.!?:]\W*$", cur[-1]))
        )
        if new_para and cur:
            out.append((" ".join(cur), prev_kind))
            cur = []
        cur.append(text)
        prev_top, prev_kind = top, kind
    if cur:
        out.append((" ".join(cur), prev_kind))
    return out  # list of (paragraph_text, style) with style "", "b", "i" or "bi"


def is_positioned(raw):
    return len(LINE_DIV.findall(raw[:200000])) > 200

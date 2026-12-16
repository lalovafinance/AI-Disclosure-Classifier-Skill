"""
10-K text parsing: HTML -> plain text, section extraction (Items 1, 1A, 7),
AI-term counting, AI sentences, employee count.

The skill's build_records.py uses it to turn a 10-K into sentence records. In the research project, the
full download run calls parse_filing() on each filing in memory and keeps only the compact output.
Standard library only (Python 3.9+).
"""
import html
import re
from html.parser import HTMLParser
from collections import Counter

# ---------------------------------------------------------------- HTML -> text

BLOCK_TAGS = {"p", "div", "br", "tr", "li", "ul", "ol", "table", "h1", "h2", "h3",
              "h4", "h5", "h6", "section", "article", "center", "blockquote", "hr",
              "title", "dt", "dd", "pre", "page"}
CELL_TAGS = {"td", "th"}
SKIP_TAGS = {"script", "style", "head", "ix:header", "xbrli:context", "xbrli:unit"}
VOID_TAGS = {"br", "hr", "img", "meta", "link", "input", "col", "area", "base", "wbr"}


class _Line:
    """One printed line of a page-layout filing: an absolutely positioned div (see _join_layout_lines)."""
    __slots__ = ("top", "bold", "italic")

    def __init__(self, top):
        self.top, self.bold, self.italic = top, False, False


_TOP = re.compile(r"top:(-?\d+(?:\.\d+)?)px")


class _TextExtractor(HTMLParser):
    """Collects visible text. Drops scripts, styles, the hidden inline-XBRL header,
    and anything inside an element styled display:none.

    Page-layout filings (e.g. Certent CDM HD) put every printed line in its own
    <div style="position:absolute;top:...px">, with <div style="display:inline-block"> spacers
    inside the line. Such a line div emits a _Line marker instead of a line break, spacers inside
    it emit a space, and html_to_text() rejoins the lines into paragraphs."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out = []
        self.stack = []        # (tag, hidden_here, kind) for non-void elements; kind "", "line" or "spacer"
        self.hidden = 0        # depth of hidden ancestors
        self.line = None       # the _Line currently open, if any

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        style = ""
        for k, v in attrs:
            if k == "style" and v:
                style = v.replace(" ", "").lower()
        kind = ""
        if tag == "div" and "position:absolute" in style and self.line is None:
            m = _TOP.search(style)
            if m:
                kind = "line"
                self.line = _Line(float(m.group(1)))
                self.out.append(self.line)
        elif tag == "div" and self.line is not None and "display:inline-block" in style:
            kind = "spacer"
            self.out.append(" ")
        if self.line is not None and style:
            self.line.bold |= "font-weight:bold" in style or "font-weight:700" in style
            self.line.italic |= "font-style:italic" in style
        if not kind:
            if tag in BLOCK_TAGS:
                self.out.append("\n")
            elif tag in CELL_TAGS:
                self.out.append(" ")
        if tag in VOID_TAGS:
            return
        hide = tag in SKIP_TAGS or "display:none" in style
        self.stack.append((tag, hide, kind))
        if hide:
            self.hidden += 1

    def handle_endtag(self, tag):
        tag = tag.lower()
        if tag in VOID_TAGS:
            if tag in BLOCK_TAGS:
                self.out.append("\n")
            return
        # pop to the matching tag (HTML in filings is often not well-formed)
        kind = ""
        for k in range(len(self.stack) - 1, -1, -1):
            if self.stack[k][0] == tag:
                kind = self.stack[k][2]
                for _, h, kd in self.stack[k:]:
                    if h:
                        self.hidden -= 1
                    if kd == "line":
                        self.line = None
                del self.stack[k:]
                break
        if kind == "spacer":
            self.out.append(" ")
        elif kind == "line":
            pass                # the next _Line marker decides between a space and a line break
        elif tag in BLOCK_TAGS:
            self.out.append("\n")
        elif tag in CELL_TAGS:
            self.out.append(" ")

    def handle_data(self, data):
        if self.hidden <= 0:
            # line breaks inside HTML source are just spaces; real breaks come from block tags
            self.out.append(data.replace("\r", " ").replace("\n", " "))


_WS = re.compile(r"[ \t\r\f\v    ​]+")


# running page headers and footers in page-layout filings: page numbers, "Table of Contents" links
_PAGE_FURNITURE = re.compile(r"^(?:\d{1,3}|[ivxlc]{1,6}|table\s+of\s+contents|index\s+to\s+financial\s+statements)$", re.I)
_ENDS_SENTENCE = re.compile(r"[.!?:;][\"')\]]*$")
_ITEM_START = re.compile(r"^(?:part\s+i{1,3}\b\W*)?items?\s*\d{1,2}[a-c]?\b", re.I)


def _join_layout_lines(out):
    """Rejoin the printed lines of a page-layout filing into paragraphs.

    A line continues the previous one when it sits on the same row, or one line-height lower on the
    same page with the same bold/italic style, or when it opens a new page and the previous line did
    not end a sentence. Otherwise it starts a new paragraph, as does a line starting "Item N" after a
    short line or a sentence end (table-of-contents rows; a wrapped cross-reference stays joined).
    The line height is the most common vertical step between consecutive lines in the document.
    Running headers and footers are dropped: page numbers, "Table of Contents" links, and any line
    that is the first or last on three or more pages (digits ignored, e.g. "Form 10-K 2024 38")."""
    # group the pieces into segments: (line marker or None, text)
    segs, cur, cur_text = [], None, []
    for piece in out:
        if isinstance(piece, _Line):
            segs.append((cur, "".join(cur_text)))
            cur, cur_text = piece, []
        else:
            cur_text.append(piece)
    segs.append((cur, "".join(cur_text)))

    steps = {}
    prev = None
    for line, text in segs:
        if line is None or not text.strip():
            continue
        if prev is not None and 0 < line.top - prev < 60:
            step = round(line.top - prev)
            steps[step] = steps.get(step, 0) + 1
        prev = line.top
    gap = 1.5 * max(steps, key=steps.get) if steps else 22.0

    def flat_of(text):
        return _WS.sub(" ", text.replace("\n", " ")).strip()

    def shape(text):                         # page-independent form of a running header/footer
        return re.sub(r"\d+", "#", text.lower())

    # running headers and footers: the same text first or last on several pages
    pages, page, prev_top = [], [], None
    for line, text in segs:
        flat = flat_of(text) if line is not None else ""
        if not flat:
            continue
        if prev_top is not None and line.top < prev_top - gap:
            pages.append(page)
            page = []
        page.append(shape(flat))
        prev_top = line.top
    pages.append(page)
    edge = {}
    for pg in pages:
        for s in set(pg[:2] + pg[-2:]):
            edge[s] = edge.get(s, 0) + 1
    furniture = {s for s, n in edge.items() if n >= 3 and len(s) <= 150}

    parts, prev, prev_text = [], None, ""
    for line, text in segs:
        if line is None:                     # ordinary HTML between or around the line divs
            parts.append(text)
            if text.strip():
                prev = None
            continue
        flat = flat_of(text)
        if not flat or _PAGE_FURNITURE.match(flat) or shape(flat) in furniture:
            continue
        same_style = prev is not None and (line.bold, line.italic) == (prev.bold, prev.italic)
        if prev is not None and abs(line.top - prev.top) < 1:
            sep = " "                        # same printed row (e.g. table-of-contents columns)
        elif _ITEM_START.match(flat) and (len(prev_text) <= 60 or _ENDS_SENTENCE.search(prev_text)):
            sep = "\n"                       # an item heading or table-of-contents row, not a wrapped cross-reference
        elif same_style and 0 < line.top - prev.top <= gap:
            sep = " "
        elif same_style and line.top < prev.top - gap and not _ENDS_SENTENCE.search(prev_text):
            sep = " "                        # paragraph continues on the next page
        else:
            sep = "\n"
        parts.append(sep + flat)
        prev, prev_text = line, flat
    return "".join(parts)


def html_to_text(raw: str) -> str:
    # plain-text filings (some older or small filers) have no tags to strip
    if "<" not in raw[:5000] or not re.search(r"<(html|body|div|p|table)\b", raw[:20000], re.I):
        text = raw
    else:
        p = _TextExtractor()
        p.feed(raw)
        p.close()
        if any(isinstance(x, _Line) for x in p.out):
            text = _join_layout_lines(p.out)
        else:
            text = "".join(p.out)
    text = html.unescape(text)
    text = text.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    text = text.replace("–", "-").replace("—", "-").replace("‑", "-")
    lines = (_WS.sub(" ", ln).strip() for ln in text.split("\n"))
    return "\n".join(ln for ln in lines if ln)


# ---------------------------------------------------------------- sections

# A heading line: "Item 1. Business", "ITEM 1A - RISK FACTORS", "Item 7.", "Items 1 and 2. Business and Properties"
_ITEM_LINE = re.compile(
    r"^(?:part\s+i{1,3}\s*[,.\-:]?\s*)?items?\s*(\d{1,2})\s*([a-c])?\b"
    r"((?:\s*[.,]?\s*(?:,|and|&)\s*\d{1,2}[a-c]?\b\.?)*)"      # combined: "Items 1., 1A., and 2."
    r"\s*[.:\-]?\s*(.{0,280})$",
    re.I)

# what each section's heading text should look like, used to reject false headings
# (an empty title is allowed: the title may sit on the next line or be missing)
_TITLE_OK = {
    "1":  re.compile(r"^(?:$|.{0,30}\bbusiness\b)", re.I),
    "1a": re.compile(r"^(?:$|.{0,10}\brisk\s*factors)", re.I),
    "7":  re.compile(r"^(?:$|.{0,10}\bmanagement'?s?\s*discussion|management's)", re.I),
}
# items that end each section
_ENDS = {"1": {"1a", "1b", "1c", "2", "3"}, "1a": {"1b", "1c", "2", "3"}, "7": {"7a", "8", "9"}}


def _headings(lines):
    """Return list of (line_index, item_code, title) for lines that look like item headings."""
    out = []
    for i, ln in enumerate(lines):
        # long enough for headings with a note attached, e.g. "ITEM 7. MANAGEMENT'S DISCUSSION ... (all
        # tabular amounts in thousands)"; the title check below keeps ordinary sentences out
        if len(ln) > 300:
            continue
        m = _ITEM_LINE.match(ln)
        if not m:
            continue
        num, letter, title = m.group(1), (m.group(2) or "").lower(), m.group(4).strip()
        # page-number-like trailing digits in a table of contents: "Item 1. Business 4"
        title = re.sub(r"\s*\d{1,3}$", "", title)
        # heading split over two lines: "ITEM 1." then "BUSINESS"
        if not title and i + 1 < len(lines) and len(lines[i + 1]) < 80:
            title = lines[i + 1]
        # a combined heading ("Items 1, 1A and 2") is treated as the start of its first item
        out.append((i, num + letter, title))
    return out


def find_sections(text):
    """Return dict code -> section text for codes 1, 1a, 7.
    Takes, for each section, the start/end pair that gives the longest span: the table of
    contents produces short spans, the real section the long one."""
    lines = text.split("\n")
    heads = _headings(lines)
    sections = {}
    for code in ("1", "1a", "7"):
        best = None
        for k, (i, c, title) in enumerate(heads):
            if c != code or not _TITLE_OK[code].match(title):
                continue
            # end = next heading that belongs to a later item
            j_end = len(lines)
            for (j, c2, _) in heads[k + 1:]:
                if c2 in _ENDS[code] and len(lines[j]) <= 160:   # a closing heading is a short line
                    j_end = j
                    break
            if j_end == len(lines):
                continue  # no closing heading found; don't run to the end of the document
            span = sum(len(x) for x in lines[i + 1:j_end])
            if best is None or span > best[0]:
                best = (span, i, j_end)
        if best:
            sections[code] = "\n".join(lines[best[1] + 1:best[2]])
    return sections


_WORD = re.compile(r"[A-Za-z][A-Za-z'\-]*")


def word_count(s):
    return len(_WORD.findall(s or ""))


# MD&A placed elsewhere in the same document (e.g. a "Financial Supplement"), under a heading
# without "Item 7": take the longest span from such a heading to the next market-risk /
# financial-statements heading.
_MDNA_HEAD = re.compile(r"^management'?s?\s+discussion\s+and\s+analysis\b", re.I)
_MDNA_END = re.compile(r"^(?:quantitative\s+and\s+qualitative\s+disclosures?|report\s+of\s+independent\s+registered"
                       r"|consolidated\s+(?:balance\s+sheets?|statements?\s+of)|financial\s+statements\s+and\s+supplementary"
                       r"|item\s*7a|item\s*8)\b", re.I)
_BYREF = re.compile(r"incorporated\s+(?:herein\s+)?by\s+reference|appears\s+(?:in|on)|set\s+forth\s+(?:in|on|under)"
                    r"|is\s+included\s+in|contained\s+in", re.I)


def find_mdna_fallback(text):
    lines = text.split("\n")
    best = None
    for i, ln in enumerate(lines):
        if len(ln) > 160 or not _MDNA_HEAD.match(ln):
            continue
        for j in range(i + 1, len(lines)):
            if len(lines[j]) < 160 and _MDNA_END.match(lines[j]):
                span = sum(len(x) for x in lines[i + 1:j])
                if best is None or span > best[0]:
                    best = (span, i, j)
                break
    return "\n".join(lines[best[1] + 1:best[2]]) if best else ""


# ---------------------------------------------------------------- AI dictionary

CI, CS = re.I, 0
# (label, pattern, flags). Overlapping matches keep the longest one, so "generative AI"
# counts once as generative AI, not also as AI.
AI_TERMS = [
    ("artificial intelligence", r"\bartificial[\s\-]+intelligence\b", CI),
    ("machine learning", r"\bmachine[\s\-]+learning\b", CI),
    ("deep learning", r"\bdeep[\s\-]+learning\b", CI),
    ("neural network", r"\bneural[\s\-]+net(?:work)?s?\b", CI),
    ("natural language processing", r"\bnatural[\s\-]+language[\s\-]+(?:processing|understanding|generation)\b", CI),
    ("computer vision", r"\bcomputer[\s\-]+vision\b", CI),
    ("generative AI", r"\bgenerative[\s\-]+(?:AI|A\.I\.|artificial[\s\-]+intelligence)\b|\bGen[\s\-]?AI\b", CI),
    ("large language model", r"\blarge[\s\-]+language[\s\-]+models?\b", CI),
    ("LLM", r"\bLLMs?\b", CS),
    ("ChatGPT", r"\bChat[\s\-]?GPT\b", CI),
    ("GPT", r"\bGPT(?:-?\d(?:\.\d)?o?)?\b", CS),
    ("foundation model", r"\bfoundation[\s\-]+models?\b", CI),   # not "foundational model" (business sense)
    ("copilot", r"\bcopilots?\b", CI),
    # not a product code or brand: "AI-1" (Enovix's battery platform), "AI™", "AI®"
    ("AI", r"(?<![A-Za-z0-9.&])(?:AI|A\.I\.)(?![A-Za-z0-9])(?!-\d)(?!\s?[™®])", CS),
]
GENAI_TERMS = {"generative AI", "large language model", "LLM", "ChatGPT", "GPT", "foundation model", "copilot"}
_AI_RX = [(lab, re.compile(p, f)) for lab, p, f in AI_TERMS]

# sentence-level exclusions: a match is dropped when its sentence shows the other meaning
EXCLUDE = {
    "AI": re.compile(r"avian|influenza|bird\s+flu|poultry|insemination|Adobe\s+Illustrator", re.I),
    "LLM": re.compile(r"\bJ\.?\s?D\.?\b|\blaws?\b|taxation|juris|\bdegree\b|universit|school\s+of\s+law|\bLL\.?B\b", re.I),
    "GPT": re.compile(r"\bALT\b|\bAST\b|liver|enzyme|transaminase|hepat", re.I),
    "copilot": re.compile(r"aircraft|aviation|\bflights?\b|cockpit|\bpilots\b", re.I),
}
# Bare words with common non-AI meanings count only next to other AI wording in the same sentence.
# "copilot" is mostly a product name before 2023 (in-cab displays, subscription tiers); Microsoft /
# GitHub Copilot always counts.
NEEDS_AI_CONTEXT = {"GPT", "LLM", "copilot"}
_COPILOT_BRAND = re.compile(r"\b(?:Microsoft|GitHub|M365|365)\s+Copilot", re.I)
_AI_CONTEXT = re.compile(r"(?<![A-Za-z0-9.&])AI(?![A-Za-z0-9])(?!-\d)|artificial\s+intelligence|language\s+models?|generative"
                         r"|OpenAI|chatbot|machine\s+learning|neural|Chat[\s\-]?GPT", re.I)
INVEST_WORDS = re.compile(r"\b(?:develop\w*|invest\w*|products?|platforms?|engineer\w*|R&D|research\s+and\s+development"
                          r"|launch\w*|build\w*|deploy\w*)\b", re.I)

_SENT_SPLIT = re.compile(r"(?<=[.!?])[\"')\]]?\s+(?=[A-Z\"(\[])")
# a period that never ends a sentence: titles, "e.g.", "i.e.", "et al.", a middle initial ("William K. Daniel";
# not "I.", which is usually "Part I.")
_ALWAYS_JOIN = re.compile(r"(?:^|[\s(])(?:Mr|Mrs|Ms|Messrs|Dr|Prof|Sr|Jr|St|vs|approx|e\.g|i\.e|cf|al|[A-HJ-Z])\.$")
# a company or country abbreviation followed by "(": 'MikaMonu Group Ltd. ("MikaMonu"), a ...'
_CORP_END = re.compile(r"(?:Inc|Ltd|Corp|Co|Cos|LLC|L\.L\.C|L\.P|LP|N\.A|S\.A|N\.V|B\.V|A\.G|AG|S\.p\.A|plc|PLC|U\.S|U\.K)\.$")


def sentences(s):
    for para in (s or "").split("\n"):
        out = []
        for piece in _SENT_SPLIT.split(para):
            piece = piece.strip()
            if not piece:
                continue
            if out and (_ALWAYS_JOIN.search(out[-1]) or (piece[0] == "(" and _CORP_END.search(out[-1]))):
                out[-1] += " " + piece
            else:
                out.append(piece)
        yield from out


def _own_name_rx(company):
    """Regex for the firm's own name when it contains 'AI' (e.g. 'SoundHound AI', 'BLUSKY AI'),
    so the name itself is not counted as an AI mention."""
    core = re.sub(r"[,.]?\s+(inc|corp|corporation|co|company|ltd|llc|l\.?p|plc|holdings?|group)\.?\b.*$", "",
                  company or "", flags=re.I).strip()
    if core and re.search(r"(?<![A-Za-z])ai\b|\.ai\b", core, re.I):
        return re.compile(re.escape(core), re.I)
    return None


def ai_matches(sent, own_rx=None):
    """Return list of (label, matched_text, excluded_reason or '') for one sentence."""
    s = own_rx.sub(" ", sent) if own_rx else sent
    found = []
    for lab, rx in _AI_RX:
        for m in rx.finditer(s):
            found.append((m.start(), m.end(), lab, m.group(0)))
    # keep the longest of overlapping matches
    found.sort(key=lambda x: (x[0], -(x[1] - x[0])))
    kept, last_end = [], -1
    for st, en, lab, txt in found:
        if st < last_end:
            continue
        kept.append((lab, txt))
        last_end = en
    out = []
    for lab, txt in kept:
        ex = EXCLUDE.get(lab)
        reason = "context" if ex and ex.search(sent) else ""
        # bare acronyms with many other meanings (e.g. GPT = "Gathering, Processing and Transmission"
        # in oil and gas) count only next to other AI wording; "GPT-4" etc. always count
        if not reason and lab in NEEDS_AI_CONTEXT and not (lab == "GPT" and re.search(r"\d", txt)) \
                and not (lab == "copilot" and _COPILOT_BRAND.search(s)):
            if not _AI_CONTEXT.search(s.replace(txt, " ", 1)):
                reason = "no AI context"
        out.append((lab, txt, reason))
    return out


# ---------------------------------------------------------------- employees

_EMP = re.compile(
    r"\b(\d{1,3}(?:,\d{3})+|\d{1,6})\s+(?:full[\s\-]time(?:[\s\-]equivalent)?\s+|total\s+|permanent\s+|active\s+|regular\s+)?"
    r"(?:employees|associates|team\s+members|colleagues|people|persons|staff)\b", re.I)
_EMP_CTX = re.compile(r"employ|workforce|headcount|human\s+capital|team\s+members|associates", re.I)


_EMP_HEAD = re.compile(r"^(?:our\s+)?(?:employees|human\s+capital(?:\s+resources|\s+management)?|employees\s+and\s+human\s+capital"
                       r"|human\s+capital\s+and\s+employees|personnel|workforce|our\s+people|team\s+members)\s*[.:]?$", re.I)


def _after_emp_heading(t):
    """Text following the first 'Employees' / 'Human Capital' subheading, if there is one."""
    lines = (t or "").split("\n")
    for i, ln in enumerate(lines):
        if len(ln) < 60 and _EMP_HEAD.match(ln):
            return "\n".join(lines[i + 1:i + 40])
    return ""


def employee_count(*texts):
    """First plausible employee count (persons) in the given texts, with its sentence.
    Looks first under an 'Employees' / 'Human Capital' subheading, then anywhere."""
    texts = [_after_emp_heading(t) for t in texts] + list(texts)
    for t in texts:
        for sent in sentences(t):
            if not _EMP_CTX.search(sent):
                continue
            for m in _EMP.finditer(sent):
                num = m.group(1)
                n = int(num.replace(",", ""))
                if "," not in num and 1990 <= n <= 2035:
                    continue  # a year, not a headcount
                return n, sent[:300]
    return None, ""


# ---------------------------------------------------------------- one filing

SECTIONS = ("1", "1a", "7")


def parse_filing(raw, company="", ex13_raw=None):
    """Parse one 10-K. Returns (record, ai_sentences).
    record: compact per-filing measures. ai_sentences: list of dicts, one per AI sentence.
    ex13_raw: the Exhibit 13 (annual report) document, passed when Item 7 refers to it."""
    text = html_to_text(raw)
    sec = find_sections(text)
    rec = {"words_doc": word_count(text)}
    item7_byref = 0
    if word_count(sec.get("7")) < 300:
        fb = find_mdna_fallback(text)
        ex_mdna = find_mdna_fallback(html_to_text(ex13_raw)) if ex13_raw else ""
        if word_count(fb) >= 300:
            sec["7"] = fb
            rec["item7_source"] = "in-document"
        elif word_count(ex_mdna) >= 300:
            sec["7"] = ex_mdna
            rec["item7_source"] = "exhibit 13"
        else:
            item7_byref = int(bool(_BYREF.search(sec.get("7", ""))))
            rec["item7_source"] = "exhibit" if item7_byref else ("missing" if not sec.get("7") else "item 7")
    else:
        rec["item7_source"] = "item 7"
    rec["item7_byref"] = item7_byref
    own_rx = _own_name_rx(company)

    sents_out = []
    term_counts = {lab: 0 for lab, _, _ in AI_TERMS}
    for code in SECTIONS:
        s = sec.get(code, "")
        rec[f"words_{code}"] = word_count(s)
        n_ai = n_sent = n_invest = n_excl = 0
        for sent in sentences(s):
            hits = ai_matches(sent, own_rx)
            if not hits:
                continue
            good = [h for h in hits if not h[2]]
            n_excl += len(hits) - len(good)
            for h in hits:
                sents_out.append({"section": code, "term": h[0], "match": h[1], "excluded": h[2],
                                  "sentence": sent[:1000]})
            if good:
                n_ai += len(good)
                n_sent += 1
                n_invest += bool(INVEST_WORDS.search(sent))
                if code in ("1", "7"):
                    for h in good:
                        term_counts[h[0]] += 1
        rec[f"ai_{code}"] = n_ai
        rec[f"ai_sent_{code}"] = n_sent
        rec[f"ai_sent_invest_{code}"] = n_invest
        rec[f"ai_excluded_{code}"] = n_excl
    for lab, _, _ in AI_TERMS:
        rec["t_" + lab.replace(" ", "_")] = term_counts[lab]
    rec["genai_sections"] = int(any(d["term"] in GENAI_TERMS and not d["excluded"] for d in sents_out))

    # whole document: used for Agg ("10-K mentions AI") and the document-level GenAI flag
    n_doc = 0
    genai_doc = 0
    for sent in sentences(text):
        for lab, _, ex in ai_matches(sent, own_rx):
            if not ex:
                n_doc += 1
                genai_doc |= lab in GENAI_TERMS
    rec["ai_doc"] = n_doc
    rec["genai_doc"] = int(genai_doc)

    emp, emp_sent = employee_count(sec.get("1", ""), text)
    rec["employees"] = emp if emp is not None else ""
    rec["employees_sentence"] = emp_sent
    rec["parse_warnings"] = parse_warnings(rec, sents_out)
    return rec, sents_out


# ---------------------------------------------------------------- checks on one filing's output

_FRAGMENT_START = re.compile(r"^[a-z(),;]")
_MAX_SHARE = {"1": 0.5, "1a": 0.65, "7": 0.4}        # largest share seen when parsed correctly: .41, .58, .31
_PLAIN_SUFFIX = re.compile(r"^-[a-z]+(?:-[a-z]+)*$")      # "AI-powered", "AI-driven": ordinary wording


def parse_warnings(rec, sents_out):
    """Codes for output that looks wrong, separated by ';' ('' when nothing looks wrong). Read the flagged filings
    instead of all of them:
      fragments        a quarter or more of the AI sentences start in lowercase or with '(' or are under 6 words
                       (the sentence splitter or the HTML reader broke them)
      token:X          one word containing an AI term, such as a product code, is 20% or more of the AI matches
                       (a brand name the dictionary should exclude)
      long_section:N   item N is a larger share of the document than any correctly parsed filing in a check of
                       204 filings (item 1 over 50%, 1A over 65%, 7 over 40%): the section finder missed its end"""
    out = []
    good = [d for d in sents_out if not d["excluded"]]
    uniq = {d["sentence"] for d in good}
    if len(uniq) >= 5:
        frag = sum(bool(_FRAGMENT_START.match(s)) or len(s.split()) < 6 for s in uniq)
        if frag / len(uniq) >= 0.25:
            out.append("fragments")
    tokens = Counter()
    for d in good:
        m = re.search(re.escape(d["match"]) + r"(\S*)", d["sentence"])
        rest = m.group(1).rstrip(".,;:)\"'”") if m else ""
        if rest and not _PLAIN_SUFFIX.match(rest):
            tokens[d["match"] + rest] += 1
    for tok, n in tokens.most_common(1):
        if n >= 5 and n / len(good) >= 0.2:
            out.append("token:" + tok)
    doc = rec.get("words_doc") or 0
    for code in SECTIONS:
        if doc >= 20000 and rec.get(f"words_{code}", 0) > _MAX_SHARE[code] * doc:
            out.append("long_section:" + code)
    return ";".join(out)

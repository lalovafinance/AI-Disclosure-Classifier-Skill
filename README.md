# AI Disclosure Classifier Skill

## Overview

More and more companies talk about artificial intelligence in their annual reports, but counting how often a 10-K
says "AI" doesn't tell you whether the company is actually doing anything with it. I built this skill to separate real
AI activity, such as a company using or selling AI today, from plans, from demand created by customers' AI, from risk
warnings and from general talk. I use these labels in my research project, *Does AI Talk Pay Off?*, to test whether
companies that describe concrete AI activity go on to invest more in R&D and become more productive. I'm sharing the
skill so others can label AI disclosures the same way, check the rules and help improve them.

A Claude skill that classifies sentences from 10-K filings that mention artificial intelligence into six classes:

| Class | Meaning | Example |
|---|---|---|
| **Current** | the company uses, sells, builds or invests in AI now | "We use machine learning models to detect fraudulent insurance claims." |
| **Plan** | the company states an intention not yet underway | "We plan to introduce AI-powered features in our mobile application." |
| **Demand** | customers' AI creates demand for what the company sells | "Growing investment in AI data centers has increased demand for our transformers." |
| **Risk** | harm, competition, attacks or regulation from AI | "Our use of AI may expose us to reputational harm or liability." |
| **Generic** | talk about AI with no activity by the company | "AI is transforming the way financial services are delivered." |
| **NotAI** | the keyword means something else | "Outbreaks of highly pathogenic AI (avian influenza)…" |

For each sentence it returns one JSON object: the class, a probability for each class, a flag for concrete claims and
a short reason.

**Status:** version 0.6.0. The labeling rules are not yet validated against human labels. The tests in `evals/` score
them against a blinded Claude judge instead. The triggering tests and the TF-IDF baseline in
`references/validation.md` have not been run yet. Version 0.6 replaced 0.4 on December 23, 2026; it adds fixed answers
for close calls, which make different models agree more often.

## Results

Sonnet 5.5 (high effort) with and without the skill, on 488 AI sentences from 50 10-Ks, three runs each:

| | With the skill | Without the skill |
|---|---|---|
| **Accuracy:** majority label matches the judge | **97.5%** | 82.4% |
| **Accuracy:** single run | **96.7%** | 82.8% |
| **Consistency:** same label in all three runs | **95.7%** | 91.2% |
| **Speed:** seconds per sentence | 1.55 | **1.00** |
| **Speed:** median seconds per filing | 27 | **17** |
| **Cost** per 100 sentences, per run | $0.68 | **$0.35** |

"With the skill" uses the version 0.6 rules. "Without" gives Sonnet only the class names and the output format.
Accuracy is measured against a Claude judge that follows the skill's own rules, not human labels, so it probably
favors the skill. Speed and cost come from 20 of the filings. Details are in
[`evals/SKILL_VS_NO_SKILL.md`](evals/SKILL_VS_NO_SKILL.md).

## Contents

```
ai-disclosure-classifier/        the skill (this folder is what you install)
  SKILL.md                       instructions and frontmatter
  references/
    examples.md                  46 worked examples
    measures.md                  how labels become firm-year measures
    validation.md                human labels, quality bars, tuning, distillation, tests
    papers.md                    full citations for the papers the skill relies on
  assets/
    output_schema.json           JSON schema for the output
  scripts/                       Python 3.9+, standard library only
    fetch_10k.py                 download a 10-K from SEC EDGAR by ticker or CIK
    build_records.py             turn a 10-K into masked sentence records
    company_measures.py          turn the labels into numbers for each company and 10-K
    tenk_parse.py                HTML to text, Items 1/1A/7, sentences, AI dictionary
    positioned_html.py           paragraphs and headings for page-layout filings
docs/
  AI_Disclosure_Classifier_Skill_10K_v0.6.docx   full specification
evals/                           tests on 50 10-Ks (not part of the skill)
tests/                           checks for company_measures.py: python tests/test_measures.py
```

## Install

- **Claude Code:** copy the `ai-disclosure-classifier/` folder into `.claude/skills/` in your project, or into
  `~/.claude/skills/` to use it in every project.
- **Claude.ai:** zip the `ai-disclosure-classifier/` folder and upload it under Settings > Capabilities > Skills.
  The scripts run in Claude's code environment. If that environment can't reach sec.gov, upload the 10-K file
  instead of giving a ticker.
- **Claude API, for labeling many sentences:** send the body of `SKILL.md` plus `references/examples.md` as the system
  prompt through the Message Batches API, with structured outputs using `assets/output_schema.json`. Pin a dated model
  snapshot and record it with every label.

## Use

Ask Claude to label 10-K sentences, or paste sentence records with the fields `id`, `target`, `prev`, `next` and
`subheading`. Firm names should be masked as `[FIRM]`, people's names as `[PERSON]` and years as `[YEAR]`. You can
also ask about a single sentence ("Is this Current or Risk?") or about building or tuning the measures. The skill
picks the right mode and reference file.

### From a 10-K to labels

You can also give Claude a ticker or a 10-K file ("label the AI sentences in Henry Schein's latest 10-K"). The skill
builds the records with its scripts. To run them yourself:

```
# SEC requires a name and e-mail address for automated downloads (PowerShell: $env:SEC_USER_AGENT = "...")
export SEC_USER_AGENT="Jane Doe jane@example.com"
python ai-disclosure-classifier/scripts/fetch_10k.py HSIC --out-dir filings
python ai-disclosure-classifier/scripts/build_records.py filings/1000228_..._hsic-20251227.htm \
    --company "Henry Schein" --names "Henry Schein, Inc." "Henry Schein" --prefix hsic26 --out records.jsonl
```

`records.jsonl` holds one classifier input per AI sentence. `records.meta.jsonl` holds each sentence's 10-K item,
and `records.words.json` the number of words per item. The measures need both, but the model must not see them. Check the records for people's names and replace them with
`[PERSON]`; the script masks only the company's name and years.

### From labels to numbers for each company

`company_measures.py` turns the labels of one 10-K into one row of numbers: how much the company talks about AI, how much
of it is current activity, plans, demand or risk, whether it sells AI or uses it itself, and how much of the talk is
specific. Save the labels as `labels.jsonl`, then:

```
python ai-disclosure-classifier/scripts/company_measures.py add labels.jsonl --meta records.meta.jsonl \
    --words records.words.json --cik 1000228 --company "Henry Schein" --report-date 2025-12-27 --out measures.csv
python ai-disclosure-classifier/scripts/company_measures.py panel measures.csv --out panel.csv
```

The second command adds the change from the year before. The measures and how stable they are, are described in
[`measures.md`](ai-disclosure-classifier/references/measures.md).

## Evaluations

`evals/` runs the skill in headless Claude Code with Sonnet 5.5 (high effort), Opus 5.5 (medium) and Haiku 5.5
(high), usually three runs per filing. A blinded Opus 5.5 judge sets the reference labels.

- `evals/POOLED_REPORT.md`: version 0.4 on 145 sentences from five 10-Ks, comparing the three models.
- `evals/CONSISTENCY_REPORT.md`: whether version 0.4 gives the same labels when run five times.
- `evals/SKILL_VS_NO_SKILL.md`: Sonnet 5.5 with and without the skill on 50 10-Ks: consistency, accuracy and speed.
- `evals/experiments/README.md`: rule versions 0.5 and 0.6, a bare-prompt baseline, a Haiku-then-Sonnet
  cascade, and version 0.6 on 488 sentences from 50 10-Ks. There, each model's majority label matches the judge on
  96.7% to 97.5% of sentences.

The scripts in `evals/scripts/` rerun the tests. They need Python 3.9+ and Claude Code; set `CLAUDE_BIN` if `claude`
is not on your PATH. The runs are billed to the Claude account that runs them.

The skill is for 10-K filings only. It does not count keywords or handle earnings call transcripts.

## License

MIT. See [LICENSE](LICENSE).

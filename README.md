# AI Disclosure Classifier Skill

## Overview

More and more companies talk about artificial intelligence in their annual reports, but counting how often a 10-K
says "AI" doesn't tell you whether the company is actually doing anything with it. This skill makes Claude more accurate
when it analyzes what a 10-K says about AI, and lets it turn that qualitative information into a single quantitative
profile of the company. The profile shows how much of a company's AI talk is specific and about today, and whether it
sells AI or uses it itself, which makes it possible to compare companies and follow them over time.

## Technical specification

The skill works in two main steps: it classifies every sentence about AI in a 10-K, then turns those labels into one row
of numbers for that 10-K.

### Step 1: Classify the sentences

Scripts pull the sentences that mention AI from the business section (Item 1), the risk factors (Item 1A) and
management's discussion (Item 7), and hide the company's name and the years so that Claude judges only the words. The skill
then primes Claude with context on how to read the language of 10-Ks: written rules, fixed answers for close calls and
46 worked examples. The design draws on research on company filings. For example, the split between real activity, general
talk and risk warnings comes from work on AI washing (Woo, working paper). The papers are listed in
[`papers.md`](ai-disclosure-classifier/references/papers.md).

Claude puts each sentence into one of six classes:

| Class | Meaning | Example |
|---|---|---|
| **Current** | the company uses, sells, builds or invests in AI now | "We use machine learning models to detect fraudulent insurance claims." |
| **Plan** | the company states an intention not yet underway | "We plan to introduce AI-powered features in our mobile application." |
| **Demand** | customers' AI creates demand for what the company sells | "Growing investment in AI data centers has increased demand for our transformers." |
| **Risk** | harm, competition, attacks or regulation from AI | "Our use of AI may expose us to reputational harm or liability." |
| **Generic** | talk about AI with no activity by the company | "AI is transforming the way financial services are delivered." |
| **NotAI** | the keyword means something else | "Outbreaks of highly pathogenic AI (avian influenza)…" |

It also gives a probability for each class, says whether the claim is specific, notes the kind of activity (such as using,
selling or building AI) and adds a short reason.

### Step 2: Turn the labels into numbers

A script then combines all the labels from one 10-K into one row of numbers:

1. **Add up each type of sentence.** The script adds the probabilities rather than counting labels, so a sentence that
   could fit two classes counts partly toward each.
2. **Adjust for length.** Each total is divided by the number of words in the sections it comes from and shown per 10,000
   words, so a longer filing doesn't score higher just for being long.
3. **Calculate two shares.** One is how much of the AI talk is specific and about today. The other is how much of the
   current AI activity is in what the company sells, rather than what it uses or builds.
4. **Compare.** With more than one 10-K, the script can add the change from the year before and the rank among companies in
   the same industry.

The formulas and a full example with Playtika's 10-K are in
[How the numbers are calculated](#how-the-numbers-are-calculated).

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
Accuracy is measured against a Claude judge that follows the skill's own rules. Speed and cost come from 20 of the
filings. Details are in [`evals/SKILL_VS_NO_SKILL.md`](evals/SKILL_VS_NO_SKILL.md).

## Contents

```
ai-disclosure-classifier/        the skill (this folder is what you install)
  SKILL.md                       instructions and frontmatter
  references/
    examples.md                  46 worked examples
    measures.md                  how labels become firm-year measures
    validation.md                reference labels, quality bars, tuning, distillation, tests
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

The second command adds the change from the year before and, with `--industry`, the rank among peers.

### How the numbers are calculated

Each sentence label comes with a probability for each class, for example 80% Current and 20% Plan. The script adds up these
probabilities instead of counting labels, so an unclear sentence counts partly in each class. Most sums are then divided by
the length of the 10-K, so that long filings do not score higher just for being long:

> measure = 10,000 × sum of the probabilities ÷ number of words in the sections used

| Measure | What it tells you | What is added up | Divided by |
|---|---|---|---|
| `ai_talk` | how much it talks about AI | 1 − P(NotAI), all sentences | words |
| `aicur` | AI activity now | P(Current) | words |
| `aicur_conc` | specific AI activity now | P(Current), concrete sentences only | words |
| `aisell` | AI in what it sells | P(Current), sentences of kind `sell` | words |
| `aiuse` | AI in its own operations | P(Current), sentences of kind `use` | words |
| `aiplan` | plans | P(Plan) | words |
| `aidem` | demand from customers' AI | P(Demand) | words |
| `airisk` | AI risks | P(Risk), also in Item 1A | words, with Item 1A |
| `substance_share` | how much of the talk is specific and current | P(Current), concrete sentences only | 1 − P(NotAI), all sentences |
| `product_share` | selling AI, against using or building it | P(Current), kind `sell` | P(Current), all kinds |

The words and sentences come from Items 1 (business) and 7 (management's discussion); only `airisk` adds Item 1A (risk
factors). The two shares run from 0 to 1 and are not divided by words. The classifier sets the kind and the concrete flag
for each sentence. A sentence repeated in the filing counts once.

**Example: Playtika's 10-K for 2024.** Playtika makes mobile games. This [10-K](https://www.sec.gov/Archives/edgar/data/1828016/000182801625000011/),
filed in 2025, has 14,480 words in Items 1 and 7, 35,828 in Item 1A, and 12 AI sentences, none of them in Item 7. The labels are from one run of
Sonnet 5.5 with the skill. The sentences are summarized here; the full text and labels are in
[`evals/playtika-2025`](evals/playtika-2025).

| What the sentence says | Item | Kind | Concrete | Probabilities |
|---|---|---|---|---|
| Its platform runs on machine learning and AI engines for marketing, game operations and monetization | 1 | use | yes | Current 0.95, Generic 0.03, Plan 0.02 |
| A studio suite in development uses generative AI for artwork and customer support | 1 | build | yes | Current 0.86, Plan 0.11, Generic 0.03 |
| It automates the making of promotional content with generative AI | 1 | use | yes | Current 0.95, Generic 0.03, Plan 0.02 |
| Its support agents get suggestions from large language models | 1 | use | yes | Current 0.94, Plan 0.03, Generic 0.03 |
| A marketing suite has AI models that recommend how to spend budgets | 1 | sell | yes | Current 0.94, Generic 0.05, Plan 0.01 |
| A testing tool gives AI recommendations | 1 | use | yes | Current 0.93, Generic 0.06, Plan 0.01 |
| It has software to support AI and machine learning models | 1 | build | no | Current 0.88, Generic 0.10, Plan 0.02 |
| Laws it may face, including AI rules such as the EU AI Act | 1 | regulation | yes | Risk 0.93, Generic 0.07 |
| The rest of that sentence: the U.S. executive order on AI | 1 | regulation | yes | Risk 0.93, Generic 0.07 |
| AI rules such as the EU AI Act, in the risk factors | 1A | regulation | yes | Risk 0.94, Generic 0.06 |
| The rest of that sentence: possible penalties and new compliance duties | 1A | regulation | yes | Risk 0.95, Generic 0.05 |
| Attackers use AI to get around security controls | 1A | threat | yes | Risk 0.95, Generic 0.05 |

The first seven sentences are about current AI. Adding up the probabilities in Items 1 and 7:

- `aicur` = 10,000 × 6.45 ÷ 14,480 = **4.45**
- `aicur_conc` = 10,000 × 5.57 ÷ 14,480 = **3.85** (without the seventh sentence, which is not concrete)
- `aiuse` = 10,000 × 3.77 ÷ 14,480 = **2.60** (four sentences of kind `use`)
- `aisell` = 10,000 × 0.94 ÷ 14,480 = **0.65** (one sentence of kind `sell`)
- `aiplan` = 10,000 × 0.22 ÷ 14,480 = **0.15**
- `airisk` = 10,000 × (1.86 + 2.84) ÷ 50,308 = **0.93** (with the three sentences and the words of Item 1A)
- `substance_share` = 5.57 ÷ 9 sentences = **0.62**
- `product_share` = 0.94 ÷ 6.45 = **0.15**

In words: most of what Playtika writes about AI in these sections is specific and current, and it mainly uses AI to run its
own games and marketing. Little of it is about AI in what it sells.

**One label can matter.** The judge labeled the marketing suite (fifth row) `use`, because it is Playtika's own tool, while this
run said `sell`. With the judge's kind, `aisell` and `product_share` would be 0 and `aiuse` would be 3.25. `aicur` would not
change. With only a few AI sentences, read the split between selling and using AI with care.

**Comparisons.** The change (`d_`) is this year's value minus the value of the 10-K about a year earlier. The percentile (`pct_`)
is the share of companies in the same industry and fiscal year with a lower value, with ties counted half. It needs at least 10
companies.

**When a number is blank or rough.** A blank means unknown, not zero: the sections have under 2,000 words, Item 1A was not
labeled, or there is too little AI text for a share. The `note` column marks 10-Ks with fewer than five AI sentences. If only a
random sample of the sentences was labeled, the sums are scaled up to the full number and the row is marked `sample`; the
`add` command itself requires a label for every sentence.

The numbers describe what a company writes, not whether it is true, and have not been shown to predict anything. How stable each
measure is can be found in [`measures.md`](ai-disclosure-classifier/references/measures.md).

## Evaluations

`evals/` runs the skill in headless Claude Code with Sonnet 5.5 (high effort), Opus 5.5 (medium) and Haiku 5.5
(high), usually three runs per filing. A blinded Opus 5.5 judge sets the reference labels.

- `evals/POOLED_REPORT.md`: version 0.4 on 145 sentences from five 10-Ks, comparing the three models.
- `evals/CONSISTENCY_REPORT.md`: whether version 0.4 gives the same labels when run five times.
- `evals/SKILL_VS_NO_SKILL.md`: Sonnet 5.5 with and without the skill on 50 10-Ks: consistency, accuracy and speed.
- `evals/MEASURES.md`: whether the company measures match the judge's, with and without the skill, on the same 50 10-Ks.
- `evals/experiments/README.md`: rule versions 0.5 and 0.6, a bare-prompt baseline, a Haiku-then-Sonnet
  cascade, and version 0.6 on 488 sentences from 50 10-Ks. There, each model's majority label matches the judge on
  96.7% to 97.5% of sentences.

The scripts in `evals/scripts/` rerun the tests. They need Python 3.9+ and Claude Code; set `CLAUDE_BIN` if `claude`
is not on your PATH. The runs are billed to the Claude account that runs them.

The skill is for 10-K filings only. It does not count keywords or handle earnings call transcripts.

## License

MIT. See [LICENSE](LICENSE).

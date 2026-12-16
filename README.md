# AI Disclosure Classifier Skill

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
a short reason. The labels separate evidence of actual AI activity from AI talk. They were built for the research
project *Does AI Talk Pay Off? Forecasting R&D Investment and Labor Productivity from 10-K Text*.

**Status:** version 0.4.0. The labeling rules are drafted but not yet validated against human labels. The triggering,
functional and baseline tests in `references/validation.md` have not been run yet.

## Contents

```
ai-disclosure-classifier/        the skill (this folder is what you install)
  SKILL.md                       instructions and frontmatter
  references/
    examples.md                  34 worked examples
    measures.md                  how labels become firm-year measures
    validation.md                human labels, quality bars, tuning, distillation, tests
    papers.md                    full citations for the papers the skill relies on
    earnings_calls_deferred.md   earlier earnings-call rules, not used now
  assets/
    output_schema.json           JSON schema for the output
  scripts/                       Python 3.9+, standard library only
    fetch_10k.py                 download a 10-K from SEC EDGAR by ticker or CIK
    build_records.py             turn a 10-K into masked sentence records
    tenk_parse.py                HTML to text, Items 1/1A/7, sentences, AI dictionary
    positioned_html.py           paragraphs and headings for page-layout filings
docs/
  AI_Disclosure_Classifier_Skill_10K_v0.4.docx   full specification
evals/                           model comparison on five 10-Ks (not part of the skill)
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
which the measures need but the model must not see. Check the records for people's names and replace them with
`[PERSON]`; the script masks only the company's name and years.

## Evaluations

`evals/` compares Sonnet 5.5 at high effort with Opus 5.5 at medium effort on 145 sentences from five 10-Ks, using
headless Claude Code with this skill and a blinded judge. Read `evals/POOLED_REPORT.md` for the results. The scripts
in `evals/scripts/` rerun the comparison. They need Python 3.9+ and Claude Code; set `CLAUDE_BIN` if `claude` is
not on your PATH.

The skill is for 10-K filings only. It does not count keywords or handle earnings call transcripts.

## Maintaining

- Any change to the labeling rules gets a new version number in `metadata.version` in `SKILL.md` and in the
  instruction version line below the title. Every label records the version it was made under.
- When a rule changes, update `references/examples.md` and the hard-case table in `SKILL.md` together.
- Part 4 of the specification in `docs/` is the body of `SKILL.md`, and Part 5 is `references/examples.md`. Regenerate
  the document after rule changes so they stay identical.
- Keep the frontmatter within the limits in Anthropic's *The Complete Guide to Building Skills for Claude*: a
  description under 1,024 characters, no angle brackets in the frontmatter (by this repo's convention, none in
  SKILL.md, `references/` or `assets/` either; the Python scripts need them), and no README inside the skill
  folder.
- `scripts/tenk_parse.py` is also the research pipeline's parser. Change it here and copy it to the pipeline, so
  the two stay identical.

## License

MIT. See [LICENSE](LICENSE).

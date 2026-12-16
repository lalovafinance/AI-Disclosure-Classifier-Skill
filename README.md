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
docs/
  AI_Disclosure_Classifier_Skill_10K_v0.4.docx   full specification
```

## Install

- **Claude Code:** copy the `ai-disclosure-classifier/` folder into `.claude/skills/` in your project, or into
  `~/.claude/skills/` to use it in every project.
- **Claude.ai:** zip the `ai-disclosure-classifier/` folder and upload it under Settings > Capabilities > Skills.
- **Claude API, for labeling many sentences:** send the body of `SKILL.md` plus `references/examples.md` as the system
  prompt through the Message Batches API, with structured outputs using `assets/output_schema.json`. Pin a dated model
  snapshot and record it with every label.

## Use

Ask Claude to label 10-K sentences, or paste sentence records with the fields `id`, `target`, `prev`, `next` and
`subheading`. Firm names should be masked as `[FIRM]`, people's names as `[PERSON]` and years as `[YEAR]`. You can
also ask about a single sentence ("Is this Current or Risk?") or about building or tuning the measures. The skill
picks the right mode and reference file.

The skill is for 10-K filings only. It does not count keywords or handle earnings call transcripts.

## Maintaining

- Any change to the labeling rules gets a new version number in `metadata.version` in `SKILL.md` and in the
  instruction version line below the title. Every label records the version it was made under.
- When a rule changes, update `references/examples.md` and the hard-case table in `SKILL.md` together.
- Part 4 of the specification in `docs/` is the body of `SKILL.md`, and Part 5 is `references/examples.md`. Regenerate
  the document after rule changes so they stay identical.
- Keep the frontmatter within the limits in Anthropic's *The Complete Guide to Building Skills for Claude*: a
  description under 1,024 characters, no angle brackets in any file, and no README inside the skill folder.

## License

MIT. See [LICENSE](LICENSE).

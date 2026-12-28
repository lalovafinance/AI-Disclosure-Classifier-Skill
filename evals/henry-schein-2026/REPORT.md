# Skill test: Sonnet 5.5 (high) vs Opus 5.5 (medium) on one 10-K

Run 2026-12-16 with skill v0.4.0 (commit b24c3f7) and Claude Code 2.1.330, in headless mode (`claude -p`).

## Setup

- **Filing:** Henry Schein, Inc. 10-K filed 2026-02-24 (CIK 1000228, accession 0001000228-26-000013), from the
  project's cached copy in `edgar/pilot/`.
- **Records:** 19 unique AI sentences (Item 1: 9, Item 1A: 10, Item 7: 0), built with the skill's `scripts/build_records.py`
  using the project's own section finder, sentence splitter and AI dictionary. The firm name was masked as [FIRM] and
  years as [YEAR]; the records contained no person names. The item is not shown to the classifier.
- **Labelers:** `claude-sonnet-5-5 --effort high` and `claude-opus-5-5 --effort medium`, 3 independent runs each.
  The skill was installed as a project skill, and the only tools were Skill and Read. The prompt did not name the
  skill, so every run also tested triggering.
- **Judge:** one headless `claude-opus-5-5 --effort high` run with the skill, in question mode. It saw each
  configuration's majority answer, shown blind as A and B in a random order set per sentence (the key is in
  `judge_key.json`). For each sentence it settled the label itself and said which candidate follows the rules.

## Results

| | Sonnet 5.5 high | Opus 5.5 medium |
|---|---|---|
| Skill triggered / examples.md read | 3 of 3 / 3 of 3 | 3 of 3 / 3 of 3 |
| Outputs returned | 57 of 57 | 57 of 57 |
| Contract violations (Step 5 checks) | 0 | 0 |
| Sentences with the same label in all 3 runs | 18 of 19 | 19 of 19 |
| Majority label = judge label | 19 of 19 | 19 of 19 |
| Mean per-run accuracy vs judge | 0.982 | 1.000 |
| Judge says this candidate's fields are right (label, owner, timing, kind, concrete) | 16 of 19 | 16 of 19 |
| Cost per run (19 sentences) | $0.157 | $0.291 |
| Time per run | 30 s | 34 s |

Labels by majority: Current 3, Risk 16, the same for both configurations. The judge run cost $0.57 and took 150 s.

**Where they differed.** Every disagreement was in the supporting fields, never in the majority label:

- Sonnet flipped once: one of its three runs labeled 1A-010 ("Our future success depends on our ability to …
  utilize new technologies, such as artificial intelligence") Generic instead of Risk. The judge also flagged this
  sentence as one that no rule decides.
- The judge sided with Sonnet on 1-006 (concrete flag), 1A-011 (kind) and 1A-015 (timing). It sided with Opus on
  1-007 and 1A-012 (timing) and 1A-016 (owner).

## Rule gaps the judge proposed

These are candidates for v0.5, not changes. Each would need a new version number and updated examples.

1. **Concrete flag for regulation:** a Risk sentence that names a specific regulator or jurisdiction and a law or
   enforcement action (FDA, the EU AI Act, U.S. federal enforcement) is concrete. "Evolving laws" with no named
   jurisdiction is not.
2. **Timing in Risk sentences:** answer hypothetical when the sentence asserts a possible harm or exposure ("may be
   applicable to our business", "poses risks of potential misdiagnosis"). Answer now only when the harm or the
   government action is stated as happening.
3. **"Our success depends on our ability to adopt AI":** Risk, not concrete.
4. **Employees misusing publicly available generative AI:** Risk, owner others. The owner is firm only when the
   company deploys or provides the tool.

## Limits

- One filing and 19 sentences. Only Current and Risk occur, so this test cannot separate the models on Plan,
  Demand, Generic or NotAI. Those are the harder boundaries.
- The judge, which sets the reference labels, is a model from the same family as one candidate. Blinding reduces that
  bias but does not remove it.
- Each headless run uses about 63,000 input tokens, mostly Claude Code's own prompt plus the skill and examples. Cost
  per sentence in the Message Batches pipeline will be much lower; the ratio between the two models is the useful
  number.

## Pipeline finding (fixed in `pipeline/tenk_parse.py` on 2026-12-16)

This filing is laid out as absolutely positioned line divs, made by Certent CDM HD. The old
`tenk_parse.html_to_text` turned every printed line into a separate block, so sentences came out as fragments: 37
of the 39 AI sentences in `tenk_measures.csv` for this filing were fragments. Section boundaries were also off.
Item 1A started in the middle of a sentence, and the other cached filing of this kind (Coronado Global Resources,
2025) had an Item 7 of 42,732 words that started at a cross-reference.

`html_to_text` now rejoins the printed lines into paragraphs, using the vertical gaps between lines, and drops
running headers and footers. Across the 204 cached pilot filings, only the two page-layout filings change:

- **Henry Schein:** 25 whole AI sentences, none of them fragments. Item 1 has 9 and Item 1A has 16, because the
  risk factors repeat some Item 1 regulation text.
- **Coronado:** Item 7 is 8,761 words and starts at the real MD&A.

The other 202 filings parse exactly as before. The fixed parser's sentences for Henry Schein are the same 19
records used in this test, so the results above stand. The fixed parser now ships with the skill as
`ai-disclosure-classifier/scripts/tenk_parse.py`; `scripts/positioned_html.py` there supplies the `subheading` field.
In the research project, `tenk_measures.csv` and `edgar/text/` were built with the old parser and still hold the old
counts for these filings.

## Files

- `input.jsonl`: the records sent to the models.
- `records.jsonl`: the same records with item and terms.
- `labels.csv`: every label from every run.
- `runs.json`.
- `judge/candidates.jsonl`, `judge_key.json`, `judge.json`: the judge's input, the blinding key and its verdicts.
- `results.json`.

The raw transcripts stay local and are not committed. See `../POOLED_REPORT.md` for how to reproduce.

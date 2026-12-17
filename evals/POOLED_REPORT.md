# Skill test, 5 filings: Sonnet 5.5 (high) vs Opus 5.5 (medium), plus Haiku 5.5 (high)

Run 2026-12-16 with skill v0.4.0 and Claude Code 2.1.330 in headless mode. The setup is the same as in
`henry-schein-2026/REPORT.md`:

- Each configuration labels each filing 3 times.
- The skill is installed as a project skill, the only tools are Skill and Read, and the prompt does not name the
  skill.
- One blinded `claude-opus-5-5 --effort high` judge per filing settles the reference label in question mode.

Records come from the skill's `scripts/build_records.py`, with the fixed parser. Pooled numbers are in
`pooled_results.json` and use runs 1 to 3. Runs 4 and 5 were added later for the consistency test in
`CONSISTENCY_REPORT.md`; `labels.csv` and `runs.json` now hold all 5 runs, so rerunning `analyze.py pool` on them
gives 5-run majorities.

## Filings

| Filing | Filed | AI sentences | What it tests |
|---|---|---|---|
| Henry Schein | 2026-02 | 19 | Current vs Risk in a risk-heavy filing |
| Enovix (batteries) | 2026-02 | 40 | Demand from AI devices; a battery brand named "AI-1" (now excluded) |
| GSI Technology (AI chips, memory) | 2024-06 | 20 | the boundary between Current (selling AI chips) and Demand |
| DarioHealth (digital health) | 2026-03 | 54 | Current, Plan and Generic in AI-heavy marketing text |
| Extreme Networks | 2018-08 | 12 | Generic, before ChatGPT |
| **Total** | | **145** | |

Reference labels from the judge: Current 47, Risk 35, Generic 32, Demand 21, NotAI 9, Plan 1.

## Results

| | Sonnet 5.5 high | Opus 5.5 medium |
|---|---|---|
| Skill triggered | 15 of 15 runs | 15 of 15 runs |
| Outputs returned | 435 of 435 | 435 of 435 |
| Contract violations | 3 ("why" over 25 words) | 1 (label does not follow from owner/timing/kind) |
| Majority label = judge | **136 of 145 (93.8%)** | 133 of 145 (91.7%) |
| Current precision / recall | 0.90 / 0.96 | 0.88 / 0.94 |
| Demand precision / recall | 1.00 / 0.90 | 0.95 / 0.90 |
| Risk precision / recall | 0.95 / 1.00 | 0.92 / 1.00 |
| Generic precision / recall | 0.93 / 0.88 | 0.96 / 0.81 |
| NotAI precision / recall | 1.00 / 1.00 | 1.00 / 1.00 |
| Plan (1 sentence) | missed | missed |
| Same label in all 3 runs | 132 of 145 (91%) | **138 of 145 (95%)** |
| Owner, timing and kind all match the judge | 118 | 122 |
| Concrete flag matches the judge | 131 | 131 |
| Cost per 100 sentences, per run | **$0.62** | $1.17 |
| Total cost (15 runs) | $2.70 | $5.08 |

The judge runs cost $3.58 in all. All costs include about 55,000–77,000 input tokens per run of Claude Code
overhead, so use the ratio between the models, not the amounts.

**Against the quality bars in `references/validation.md`:**
- Both models pass Current (precision and recall of at least 0.80).
- Demand, Risk and Generic all have F1 of at least 0.70 for both models.
- Plan can't be scored: there is only 1 Plan sentence.

### Where the models differ

- **Accuracy:** Sonnet matched the judge on 3 more sentences. That gap is within noise on this sample.
- **Stability:** Opus is more stable from run to run. Sonnet's unstable sentences are mostly Enovix sentences that
  name AI devices as a market; one run in three called them Generic instead of Demand.
- **Errors that matter most:** both models let a few loose sentences into Current, which is the error the skill
  warns about most. The judge called these Generic: Sonnet put 3 of them in Current, Opus 4. Examples:
  - "AI has been instrumental in …", which has no "we".
  - "Our datasets provide a foundation for developing AI".
  - A patent title from a list, with no claim of its own.
- **Majority labels:** the two models disagreed on 7 sentences. The judge sided with Sonnet on 5 and with Opus on 2.
- **Both wrong:** on 7 sentences both models gave the same label and the judge chose a different one. Most of them
  are close calls the judge itself split its probabilities on. For example, GSI's "memory solutions for … AI" is
  Current or Demand, depending on whether compute-in-memory counts as an AI chip.

**Bottom line:** on these 145 sentences, Sonnet 5.5 at high effort is at least as accurate as Opus 5.5 at medium
effort, for about half the cost. Opus is somewhat more consistent across runs. The skill's own rule is to "choose the
cheapest model that meets the bars", and on this evidence that is Sonnet. That conclusion should be confirmed on the
human-labeled select set before it is final.

## Adding Haiku 5.5 (high)

Haiku 5.5 at high effort was run later the same day on the same records, with the same skill version (commit
b24c3f7) and setup: 3 runs per filing. It was not judged separately: its labels are scored against the judge's
existing labels. The judge saw Sonnet's and Opus's labels but not Haiku's, which may favor the first two slightly.

| | Sonnet 5.5 high | Opus 5.5 medium | Haiku 5.5 high |
|---|---|---|---|
| Skill triggered | 15 of 15 | 15 of 15 | 15 of 15 |
| Labels lost to wrong ids | 0 | 0 | 19 (2 runs changed ids such as `envx26-7-017` to `envx26-1-017`) |
| Majority label = judge, all 145 | **136 (93.8%)** | 133 (91.7%) | 118 (81.4%) |
| Majority label = judge, without Enovix (105) | **97 (92.4%)** | 93 (88.6%) | **97 (92.4%)** |
| Enovix (40) | 39 | 40 | 21 |
| Current precision / recall | 0.90 / 0.96 | 0.88 / 0.94 | 0.92 / 0.94 |
| Demand precision / recall | 1.00 / 0.90 | 0.95 / 0.90 | 1.00 / **0.48** |
| Generic precision / recall | 0.93 / 0.88 | 0.96 / 0.81 | **0.61** / 0.88 |
| NotAI precision / recall | 1.00 / 1.00 | 1.00 / 1.00 | **0 / 0** |
| Same label in all 3 runs | 132 | 138 | 116 |
| Owner, timing and kind all match the judge | 118 | 122 | 89 |
| Cost per 100 sentences, per run | $0.62 | $1.17 | **$0.05** |

- **Enovix is where Haiku fails.** It labeled all 9 "AI-1" brand-name sentences Generic instead of NotAI, and 8
  sentences about demand from AI phones and glasses Generic instead of Demand. Both are things Sonnet and Opus got
  right. The parser fix now drops the brand-name sentences before labeling, but the Demand misses would remain.
- **Elsewhere Haiku matches Sonnet:** 97 of 105, and it got Current precision slightly higher than both.
- **Against the quality bars:** Haiku passes Current, but Demand (F1 0.65) misses the 0.70 bar, so it doesn't meet
  them on this sample.
- **Other weaknesses:** less stable across runs, much weaker owner/timing/kind fields, and 2 of 15 runs returned
  changed ids, so a pipeline using it must check ids.
- **Cost:** about 12 times cheaper than Sonnet per sentence.
- **Setup note:** one Haiku run tried to call a claude.ai connector (Claude Docs) that the headless runs could see.
  The call was refused for lack of permission and changed nothing. The run scripts now pass `--strict-mcp-config`
  so the account's connectors are not loaded.

**Bottom line for Haiku:** not good enough as the only labeler on this evidence, mainly because it misses Demand.
It could still be worth testing as a first pass, with Sonnet relabeling what Haiku calls Generic.

## Rule gaps the judge proposed (34, for v0.5)

A v0.5 candidate built from these themes was tested on the same records: see `experiments/README.md`.

The judge proposed a rule fix on 34 of the 145 sentences (23%). They group into nine themes, below. Each needs
human review, a new version number and updated examples before it is adopted.

1. **Owner taken from context.**
   - AI claims with no "we", "our" or product ("AI has been instrumental in …", "Data and AI drives …") are Generic,
     even inside a passage about the firm.
   - The same goes for what AI can do in general ("AI can be applied to …").
2. **Firm AI that is only possible.**
   - "Has the potential to", "may rely on third-party models": Generic, unless a threat is stated.
   - "Can" describing what an existing product does: timing now.
3. **Continuing versus extending.**
   - "We will continue to mature [an existing AI tool]" and "rolling out": Current.
   - Extending AI to new products or conditions: Plan (example 11).
4. **Suppliers to AI markets.**
   - Naming AI devices as a market for a non-AI product, an AI-market opportunity with no sales yet, and a risk to
     supplying an AI market: all Demand.
   - Compute-in-memory that performs AI: Current.
5. **The concrete flag.**
   - Regulation that names a jurisdiction or regulator and a law or action: concrete.
   - A number that belongs to a bundle in which AI is one item, or a list of generic AI purposes: not concrete.
6. **Risk details.**
   - Timing is hypothetical for harms that "may" happen.
   - Employees misusing public generative AI: owner others.
   - AI regulation that raises the cost of the firm's own AI: owner firm.
   - "Our success depends on adopting AI": Risk.
7. **Brand names.** A non-AI product whose name contains "AI" (Enovix's AI-1 battery) is NotAI.
8. **Fragments.**
   - A target split at a parenthesis or abbreviation: label the rejoined sentence.
   - A list item: read it together with its lead-in.
9. **Kind without an activity verb.** Take the kind from the word tied to the AI (built → build, offered → sell).
   Naming AI as a focus or target market with no action is Generic.

## Pipeline findings

1. **Page-layout filings:** fixed earlier today in `tenk_parse.html_to_text` (see `henry-schein-2026/REPORT.md`).
2. **Dictionary false positive, "AI-1":** Enovix's battery platform is called "AI-1™". 9 of Enovix's 40 dictionary
   matches were only this brand. All 15 runs labeled them NotAI, but `tenk_parse.AI_TERMS` counted them, so Enovix's
   keyword measures were inflated. **Fixed:** "AI" followed by a hyphen and a digit, or by ™ or ®, no longer counts.
3. **The sentence splitter broke after "Ltd." and similar abbreviations** before a parenthesis. In GSI Technology
   this left `("MikaMonu"), a development-stage …` as its own target, which both models then mislabeled in some
   runs. The CCC Intelligent Solutions filing in the cache showed the same pattern with "("EvolutionIQ")".
   **Fixed:** the splitter no longer splits after a company abbreviation (Inc., Ltd., Corp., …) followed by "(",
   or after a title, "e.g.", "i.e." or a middle initial.

Both fixes changed 6 of the 204 cached filings, all in the intended way. The parser now also returns
`parse_warnings` for output that looks wrong (fragments, one AI token dominating, an oversized item), which flags
the earlier Henry Schein, Enovix and Coronado problems and none of the 204 filings after the fixes.

The records in this folder were built before these fixes and are kept as tested. Rebuilding them now gives Enovix 31
records (the 9 "AI-1" sentences drop out) and the whole MikaMonu sentence for GSI; the other three filings are
unchanged.

## Limits

- There are no human labels; the judge is the reference. It is the same model family as one of the candidates, but
  it was blinded and in fact sided more often with Sonnet.
- Plan appears once and NotAI only as one brand name. The Plan vs Current boundary, the one the skill flags as
  hardest, is barely tested.
- Five filings were chosen for variety, not at random. Item 1 sentences make up most of the sample.
- Three runs per configuration measure stability only roughly.

## Files

Each filing folder holds:

- `input.jsonl`: the records sent to the models.
- `records.jsonl`: the same records with item and terms.
- `labels.csv`: every label from every run.
- `runs.json`: per-run checks, cost and outputs.
- `judge/candidates.jsonl`, `judge_key.json`, `judge.json`: the judge's input, the blinding key and its verdicts.
- `results.json`.

The raw headless transcripts (`runs/`, `judge/stream.jsonl`) stay local and are not committed, because they record
local paths and account details. To reproduce a filing, run these from `evals/`, with Python 3.9+, Claude Code (set
`CLAUDE_BIN` if `claude` is not on PATH) and bash:

```
python ../ai-disclosure-classifier/scripts/build_records.py FILING.htm --company "COMPANY" --names VARIANT... --prefix PREFIX --out DIR/input.jsonl
bash scripts/run_labelers.sh DIR 3 "sonnet55-high:claude-sonnet-5-5:high" "opus55-medium:claude-opus-5-5:medium"
python scripts/analyze.py summarize DIR
python scripts/analyze.py judge-input DIR sonnet55-high opus55-medium
bash scripts/run_judge.sh DIR claude-opus-5-5 high
python scripts/analyze.py report DIR sonnet55-high opus55-medium
python scripts/analyze.py pool pooled_results.json sonnet55-high opus55-medium,haiku55-high DIR...
```

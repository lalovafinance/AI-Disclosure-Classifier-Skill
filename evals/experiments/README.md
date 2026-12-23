# Three cheap tests: v0.5 rules, bare prompt, Haiku-then-Sonnet cascade

Run 2026-12-16 on the same 145 records from five 10-Ks as `../POOLED_REPORT.md`, scored against the same blinded
Opus 5.5 judge labels. No human labels were used, so "accuracy" means agreement with that judge.

All new runs are Sonnet 5.5 at high effort, 3 runs per filing, with the setup in `../POOLED_REPORT.md`. Only the
skill changes:

- **v0.4:** the skill as tested before (commit b24c3f7).
- **v0.5 candidate:** v0.4 plus the judge's nine rule-gap themes (`skill_v05_candidate/SKILL.md`; 32 added lines,
  examples unchanged). It has not been adopted into the skill.
- **Bare:** only the six class names and the output format (`skill_bare/SKILL.md`), the comparison
  `references/validation.md` asks for.

Numbers are in `results.json` (pooled, as in `../pooled_results.json`) and `cascade_results.txt`.

## Results

| | v0.4 | v0.5 candidate | Bare prompt |
|---|---|---|---|
| Majority label = judge (145) | 136 (93.8%) | **139 (95.9%)** | 121 (83.4%) |
| Single-run accuracy | 91.5% | **95.2%** | 82.3% |
| Average F1 across classes | 0.79 | **0.81** | 0.70 |
| Current precision / recall | 0.90 / 0.96 | 0.90 / **0.98** | 0.82 / 0.87 |
| Generic precision / recall | 0.93 / 0.88 | **1.00 / 0.91** | 0.90 / 0.53 |
| Demand recall | 0.90 | **0.95** | 0.95 |
| NotAI precision | 1.00 | 1.00 | 0.64 |
| On the 34 sentences with a judge rule gap | 26 | **28** | 21 |
| On the other 111 | 110 | **111** | 100 |
| Same label in all 3 runs | 132 | **141** | 121 |
| Cost per 100 sentences, per run | $0.62 | $0.59 | $0.33 |

### v0.4 vs v0.5

- **v0.5 fixed 4 sentences and changed 1:**
  - Fixed: an AI-market risk for a battery supplier (now Demand); the MikaMonu acquisition sentence (now Current);
    "AI has been instrumental in …", which has no "we" (now Generic); "we may rely on third-party models" (now
    Generic).
  - Changed: the GSI fragment `("MikaMonu"), a development-stage …`. Under v0.5's fragment rule it is read together
    with the acquisition sentence before it, so Current; the judge, under v0.4, called the fragment Generic. This is
    the new rule doing what it says, not an error. The parser fix now keeps that sentence whole.
- **More stable:** 141 of 145 sentences got the same label in all three runs, against 132.
- **Owner, timing and kind match the judge less often** (104 against 118; concrete flag 121 against 131). The judge
  answered those fields under v0.4, and v0.5 changes several of them on purpose (owner none without "we", timing
  hypothetical for "may"). Treat this as unscored, not as worse.
- **Still wrong:** 3 sentences the judge calls Generic stay Current, and the 1 Plan sentence is still called Current.
- **Caveat:** the nine themes came from these same 145 sentences, so the gain is likely overstated. v0.5 has to be
  checked on new filings (and on human labels) before it replaces v0.4, and `references/examples.md` needs examples
  for the new rules.

### Bare prompt vs the full skill

The full skill is worth its length: about 10 points more accuracy (93.8% against 83.4%) for about twice the cost per
run. Without the rules, Sonnet pushes loose talk into Current (6 Generic sentences, Current precision 0.82), calls
several Generic sentences NotAI, Plan or Demand (Generic recall 0.53), and is less stable.

### Haiku-then-Sonnet cascade (simulated)

Haiku 5.5 high labels every sentence; a sentence goes to Sonnet 5.5 high when Haiku's label meets the rule below.
Simulated from the existing runs: Haiku run k is paired with Sonnet run k (v0.4 skill), so no new runs were needed.

| Setup (single run) | Accuracy | Sent to Sonnet | Cost per 145-sentence pass |
|---|---|---|---|
| Haiku alone | 77.5% | 0% | $0.08 |
| Sonnet alone | 91.5% | 100% | $0.90 |
| Cascade: Haiku's Generic, NotAI, unsure (top probability under 0.7) or bad id | 91.3% | 47% | $0.50 |
| **Cascade: Haiku's Generic, NotAI or bad id** | **91.3%** | **36%** | **$0.40** |
| Cascade: Haiku unsure or bad id | 88.7% | 26% | $0.31 |

- Sending Haiku's Generic and NotAI labels to Sonnet keeps Sonnet's accuracy for about 45% of its cost. Adding the
  low-confidence rule sends more sentences but gains nothing.
- Cost is proportional to the share of sentences escalated. In Claude Code each run also pays a fixed overhead, so a
  real cascade there would save less. In the Message Batches pipeline the proportional estimate is closer.
- In a real pipeline, Sonnet would see only the escalated sentences, not the whole filing. That may change its labels
  slightly; a live run would confirm the result.
- Combined with v0.5 (which helps Sonnet most on Generic) the cascade should do at least as well, but that was not
  run.

## v0.5 on seven new filings

To check whether v0.5's gain holds beyond the sentences its rules came from, it was run on seven cached 10-Ks that
were not in the first test. Records were built with the fixed parser. Sonnet 5.5 high labeled each filing 3 times
with v0.4 and 3 times with v0.5, and a blinded Opus 5.5 high judge, using the **v0.4** rules, settled the reference
labels (so any bias favors v0.4). Numbers are in `new_filings_results.json`; each filing has its own folder in
`evals/`.

| Filing | Sentences | v0.4 | v0.5 |
|---|---|---|---|
| Butterfly Network (medical imaging), 2024 | 19 | 18 | **19** |
| Global Payments (payments), 2026 | 24 | 24 | 24 |
| Verisk (insurance analytics), 2026 | 15 | 15 | 15 |
| T-Mobile (telecom), 2026 | 17 | 17 | 17 |
| Repligen (bioprocessing), 2026 | 18 | 18 | 18 |
| IFF (flavors and ingredients), 2026 | 17 | 17 | 17 |
| Playtika (mobile games), 2025 | 12 | 12 | 12 |
| **Total** | **122** | **121 (99.2%)** | **122 (100%)** |

| | v0.4 | v0.5 |
|---|---|---|
| Single-run accuracy | 98.4% | **100%** |
| Same label in all 3 runs | 119 | **122** |
| Plan recall (4 sentences) | 0.75 | **1.00** |
| Owner, timing and kind match the judge | 110 | 106 |
| Format errors | 0 | 3 |
| Cost per 100 sentences, per run | $0.68 | $0.69 |

- **The one difference is the rule v0.5 added:** Butterfly's "a key opportunity to leverage our current AI tools on
  more lucrative animal [markets]" is extending an existing AI tool to a new market, so Plan. v0.4 called it Current
  in all 3 runs; v0.5 called it Plan in all 3, and the judge, under v0.4 rules, also chose Plan and proposed the same
  rule.
- **Nothing got worse:** no sentence v0.4 had right went wrong under v0.5, and v0.5 was more stable.
- **The fields and format moved slightly the other way:** 4 fewer owner/timing/kind matches (the judge answered them
  under v0.4) and 3 format errors (each a "why" over 25 words) against none.
- **This sample is easy, so it cannot show a large gain.** 80 of the 122 sentences are Risk, there is no Demand or
  NotAI, and the two versions agreed on 121. The judge also sees both candidate labels, and it agreed with every
  sentence on which they agreed, so agreement here is likely inflated for both versions.
- **New rule gaps:** the judge proposed 23 more, mostly about the fields rather than the label: owner `none` (not
  `others`) for AI with no user; timing for Risk claims; when a named AI application makes a claim concrete; and
  `use` versus `sell` for the company's own platform. One would change a label: "we are transforming into an
  AI-enabled company" from Current to Generic.

**Conclusion:** v0.5 holds up on new filings: it fixed the one sentence it targets and broke nothing. The evidence
is still weak, because these filings rarely hit the hard boundaries. Before adopting v0.5: add worked examples for
its new rules, and test it on harder sentences, ideally human-labeled and rich in Plan, Demand and Generic.

## v0.6: tuning for agreement across models

**Adopted on 2026-12-23** as skill version 0.6.0, with the same labeling rules and examples as `skill_v06_candidate/`.

**Goal:** Sonnet 5.5 high, Opus 5.5 medium and Haiku 5.5 high should give the same label to the same sentence.

**What changed** (`skill_v06_candidate/`): v0.6 is v0.5 plus a "Close calls: fixed answers" table in SKILL.md.
- **12 rows (C1 to C12)** give one fixed answer for each boundary on which the three models split under v0.4. Examples: a product name containing "AI" is NotAI; a non-AI supplier naming AI devices as a market is Demand, even in the future tense; "our AI capabilities rely on data that may raise privacy concerns" is Risk; "we will continue to mature [an AI tool in use]" is Current; a claim about AI with no "we" is Generic.
- **12 invented worked examples (35 to 46)**, one per row.
- **A rule to copy every `id` exactly.**

**Test:** each model labeled each filing 3 times. For v0.4, runs 1 to 3 are used. A majority needs at least 2 of the 3 runs; a three-way split counts as no answer. Reference labels come from the blinded Opus judge (v0.4 rules). Numbers are in `cross_model_tune.json` and `cross_model_holdout.json`; the script is `scripts/cross_model.py`.

### Tuning set: the five filings the rows were written from (145 sentences)

| | v0.4 | v0.6 |
|---|---|---|
| All three models' majorities agree | 115 (79%) | **142 (98%)** |
| All 9 runs give the same label | 95 | **120** |
| Agreement of any run with a run of another model | 86.2% | **97.3%** |
| Fleiss' kappa, model majorities | 0.82 | **0.98** |
| Sonnet and Opus majorities agree | 137 | **145** |
| Haiku and Opus majorities agree | 119 | **142** |
| Majority = judge: Sonnet / Opus / Haiku | 134 / 133 / 116 | **138 / 138 / 139** |
| Single-run accuracy: Sonnet / Opus / Haiku | 91.5% / 91.5% / 77.5% | 92.2% / **94.9%** / **93.8%** |
| Labels lost to changed ids: Sonnet / Opus / Haiku | 0 / 0 / 19 | 13 / 0 / 1 |

The largest change is Haiku. Under v0.4 it called Enovix's "AI-1" battery sentences Generic. Under v0.6 it follows rows C1 and C2, as the other models do. Only 3 sentences still split, all DarioHealth list items: two study titles and one "AI-driven insights" sentence. On these, Haiku says Generic and Sonnet and Opus say Current.

**This is not a fair test.** The rows were written after looking at these sentences and the judge's labels, so the gain is partly fitted to them.

### Held-out set: seven filings the rows were not written from (122 sentences)

| | v0.4 | v0.6 |
|---|---|---|
| All three models' majorities agree | 119 (97.5%) | 119 (97.5%) |
| All 9 runs give the same label | **114** | 113 |
| Agreement of any run with a run of another model | 97.9% | **98.5%** |
| Fleiss' kappa, all runs | 0.964 | **0.973** |
| Majority = judge: Sonnet / Opus / Haiku | 121 / 121 / 120 | 121 / **122** / 120 |
| Same label in all 3 runs: Sonnet / Opus / Haiku | 119 / 121 / **119** | **121** / 121 / 114 |
| Labels lost to changed ids: Sonnet / Opus / Haiku | 1 / 0 / **1** | 0 / 0 / 5 |

- **The models already agreed on these filings under v0.4, so there was little to improve.** Three sentences split under each version. They are different sentences except T-Mobile's "we are transforming into an AI-enabled company": Haiku says Generic, the others Current.
- **v0.6 fixed two v0.4 splits** (Butterfly's tools-to-a-new-market sentence and Verisk's credentials sentence). It opened two new ones on Haiku: a Global Payments "we intend to develop AI responsibly" Risk sentence called Plan, and an IFF "AI is already changing the way we and our competitors…" sentence.
- **Haiku became slightly less stable** under the longer v0.6 prompt. It gave the same label in all 3 runs on 114 sentences, against 119 under v0.4, and lost 5 labels to changed ids.

### Ids

Even with the new rule, Sonnet renamed ids in two v0.6 runs on DarioHealth: `drio26-7-045` came back as `drio26-1-045`, losing 13 labels. Haiku still does it now and then. A prompt rule does not prevent this.

The pipeline should check that each returned id is in the input. A run with an unknown id should be repaired by position or rerun. The Message Batches pipeline avoids the problem by sending one sentence per request under its own `custom_id`.

### Conclusion

v0.6 makes the models agree on the hard cases it names: on the tuning filings, agreement across models went from 79% to 98% and Haiku reached Sonnet's accuracy. It did not hurt agreement on new filings, but those were already at the ceiling, so the held-out test cannot confirm that the gain generalizes.

Next steps:
1. **Test on harder held-out sentences.** These should be rich in Demand, Plan and Generic, ideally from 10-Ks of hardware suppliers and of firms with AI product names, and ideally human-labeled.
2. **Add an id check to the pipeline** rather than relying on the prompt.
3. **Keep the close-calls table short.** Haiku's slight loss of stability suggests that each extra row has a cost for small models.

Cost of this test: about $19 (v0.6 runs $12.94, plus v0.4 Opus and Haiku runs on the held-out filings). 27 of the Opus runs hit the account's spend limit at first and were rerun.

## v0.6 on 50 filings

The eval set now has **50 10-Ks**: the 12 above plus **38 new ones**.
- **How the 38 were chosen:** these are the remaining cached filings with at least one AI sentence. Six of the single-sentence filings were left out at random.
- **The new filings are light on AI:** 221 sentences in all. CCC Intelligent Solutions has 50, Axe Compute 29 and Cross Country Healthcare 17; most have 1 to 5.
- **What runs on them:** v0.6 only. Sonnet 5.5 high, Opus 5.5 medium and Haiku 5.5 high each run 3 times.
- **Reference labels:** a blinded Opus 5.5 high judge under v0.4 rules sets them, as for the first 12 filings. On the 38 new filings it chose between the Sonnet and Opus v0.6 majority labels; on the first 12 it chose between their v0.4 labels.
- **Numbers:** in `fifty_filings.json`, with the `cross_model.py` output for all 50 and for the 38 new filings.

### Results

Majority label of 3 runs per model, v0.6. On the 38 new filings no model had a three-way split.

| | 38 new filings | All 50 filings |
|---|---|---|
| Sentences | 221 | 488 |
| **Majority = judge: Sonnet** | **217 (98.2%)** | **476 (97.5%)** |
| Majority = judge: Opus | 213 (96.4%) | 473 (96.9%) |
| Majority = judge: Haiku | 213 (96.4%) | 472 (96.7%) |
| Single-run accuracy: Sonnet / Opus / Haiku | 98.2% / 96.5% / 96.4% | 96.7% / 96.9% / 95.7% |
| All three models agree | 205 (92.8%) | 466 (95.5%) |
| Sonnet and Opus agree / Sonnet and Haiku / Opus and Haiku | 211 / 213 / 207 | 477 / 474 / 469 |
| Fleiss' kappa across the three models' majorities | 0.92 | 0.96 |
| Same label in all 3 runs: Sonnet / Opus / Haiku | 215 / 212 / 209 | 467¹ / 475 / 457 |
| Labels lost to changed ids: Sonnet / Opus / Haiku | 0 / 0 / 1 | 13¹ / 0 / 7 |
| Cost of 3 runs on the 38 filings: Sonnet / Opus / Haiku | $9.95 / $17.92 / $0.75 | |

¹ Sonnet lost 13 labels to renamed ids on DarioHealth; those sentences count as not stable and not correct.

Other results on the 38 new filings:
- **Where all three models agree, they always match the judge** (205 of 205).
- **A vote of the three majorities matches the judge on 217**, the same as Sonnet alone.
- **The judge's labels:** Risk 100, Current 89, Generic 27, Plan 5. No Demand and no NotAI, so these filings test the Current/Risk/Generic boundaries, not the Demand rows v0.6 added.

### Where the models miss

On the 38 new filings, the misses are mostly Current against Generic, with no class always wrong.

- **Sonnet misses 4.** On three it is one of two models with the same wrong label:
  - AERWINS's "we will seek to capitalize on the relationships of [PERSON]…" (Plan, not Generic);
  - CCC's "we remain committed to delivering … AI solutions" (Current, not Generic);
  - an Oculus acquisition-target description (Current, not Generic).

  It alone calls Mettler-Toledo's "as we introduce AI … into our technology platform" Risk, where the judge says Current.
- **Opus misses 8 and is alone on 6 of them.** It reads too much into weak sentences:
  - it calls these Current where the judge says Generic: two bare Oculus product-list fragments, CCC's "we believe we are uniquely positioned to provide … AI-enhanced workflows", and CCC's "remain committed" sentence;
  - it calls a Health Catalyst data-needs sentence and a Mettler-Toledo sentence about customers' AI Risk;
  - it calls Axe Compute's "going forward … we will focus our resources on applying AI" Current, not Plan;
  - it calls Axe Compute's market-wide demand sentence Demand, not Generic (Haiku does too).
- **Haiku misses 8 and is alone on 5 of them.** It reads too little into sentences where the firm's AI work or AI risk is indirect:
  - it calls Kalaris's "the rapid evolution of AI will require significant resources" and Cross Country's new service lines "using … AI" Generic, not Risk;
  - it calls Prime Medicine's machine-learning process step Generic, not Current;
  - it calls CCC's EvolutionIQ acquisition Plan, not Current;
  - it calls a General Dynamics cloud sentence Current, not Generic.
- **When the models split, the majority of the three is usually right:** on 12 of the 16 splits. On the other 4 the odd model out is right: Opus on 2, Sonnet and Haiku on 1 each.

**The judge proposed 46 new rows or rule sentences on these 221 sentences**, more than one in five. Several would settle the misses above:
- "We are (or believe we are) positioned to provide AI…" is Generic.
- "We remain committed to delivering AI solutions" is Generic.
- A fragment or heading that names an AI product with no claim is Generic.
- Market-wide demand for AI with no company product named is Generic.
- A need for data or staff "to continue" an AI activity means the activity is underway: Current.

They are candidates for v0.7 and are listed in each filing's `judge.json`.

### Reading

- **Under v0.6 the three models are close to each other on accuracy across all 50 filings:** 96.7% to 97.5% majority accuracy, and 95.5% three-way agreement. Under v0.4, Haiku had trailed by 12 points on the tuning filings.
- **On new filings Sonnet is best and Opus does not beat Haiku.** Opus at medium effort over-reads hedged or fragmentary sentences as Current or Risk, while Haiku under-reads indirect ones as Generic. These are opposite errors, which is why the three-model majority is usually right.
- **Haiku is the cost choice:** 96.4% on the new filings at about 1/13 of Sonnet's cost and 1/24 of Opus's. Sonnet is the accuracy choice. Opus medium is the most expensive and not the most accurate here.
- **Agreement between models predicts accuracy.** All 205 sentences where the three agree match the judge, so a cheap screen is possible: run Haiku and Sonnet and send only their disagreements to review. This is the cascade idea, now with v0.6 numbers behind it.
- **Caveats:**
  - These are accuracy against one Opus judge, not human labels.
  - The judge saw only Sonnet's and Opus's labels as candidates, never Haiku's. This may favor the two candidate models a little; the judge still chose "neither" on 8 sentences.
  - The judge ran under v0.4 rules while the models ran under v0.6. v0.6's rows C1 to C12 are not in the judge's rules, but no class v0.6 changes most (Demand, NotAI) occurs in the new filings.

### Cost and runs

- **The new 38 filings cost about $39 in all:** model runs $28.62, judge $9.17 (including one rerun), and about $1 of Opus runs that had to be repeated.
- **Spend limit:** the account hit its monthly spend limit partway through. 13 Opus runs and all 38 judge runs failed and were rerun later.
- **Overlapping reruns:** `run_labelers.sh` takes the last run number as its second argument, and the first rerun passed 3 there for every job. Several jobs then wrote to the same run folder at once, so 4 runs were rerun again one at a time.
- **Two other repeats:**
  - The AERWINS judge output had a stray `}` in each line and was rerun.
  - One Haiku run (Perspecta r1) answered without loading the skill. It is kept as is.

## Reproduce

From `evals/`, with `CLAUDE_BIN` set if needed:

```
SKILL_DIR=V05_COPY/ai-disclosure-classifier bash scripts/run_labelers.sh DIR 3 "sonnet55-high-v05:claude-sonnet-5-5:high"
SKILL_DIR=BARE_COPY/ai-disclosure-classifier bash scripts/run_labelers.sh DIR 3 "sonnet55-high-bare:claude-sonnet-5-5:high"
python scripts/analyze.py summarize DIR
python scripts/analyze.py pool experiments/results.json sonnet55-high opus55-medium,sonnet55-high-v05,sonnet55-high-bare DIR...
python scripts/cascade.py > experiments/cascade_results.txt
```

`SKILL_DIR` must be a folder named `ai-disclosure-classifier`: copy the v0.4 skill (commit b24c3f7) and replace its
`SKILL.md` with the candidate (for the bare prompt, use the bare `SKILL.md` alone).

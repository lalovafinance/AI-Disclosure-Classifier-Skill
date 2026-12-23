# Sonnet 5.5 with and without the skill: consistency, accuracy and speed

Run 2026-12-23 on 488 AI sentences from 50 10-Ks. Sonnet 5.5 at high effort labeled each filing 3 times per setup.

| | With the skill | Without the skill |
|---|---|---|
| **Accuracy:** majority label matches the judge | **476 of 488 (97.5%)** | 402 of 488 (82.4%) |
| Accuracy of a single run | **96.7%** | 82.8% |
| Average F1 across classes | **0.97** | 0.71 |
| **Consistency:** same label in all 3 runs | **467 (95.7%)** | 445 (91.2%) |
| Agreement between two runs | **98.6%** | 94.1% |
| Fleiss' kappa | **0.98** | 0.92 |
| Labels lost to changed ids, of 1,464 | 13 | **0** |
| **Speed:** seconds per sentence (20 filings) | 1.55 | **1.00** |
| Median seconds per filing (20 filings) | 27.0 | **17.3** |
| Cost per 100 sentences, per run (20 filings) | $0.68 | **$0.35** |

The skill adds 15.2 points of accuracy (95% interval 11.4 to 19.6, resampling whole filings). It is also more
consistent, but takes about 54% longer and costs about twice as much.

## Setups

- **With the skill:** the v0.6 rules, tested as a candidate (`experiments/skill_v06_candidate/`) and adopted afterwards,
  on 2026-12-23, as version 0.6.0.
- **Without the skill:** no skill installed. The prompt gives the six class names and the output format, but no
  definitions, rules or examples.
- **Accuracy and consistency** with the skill come from the 50-filing runs of 2026-12-16 and 17 (Claude Code 2.1.330).
  The no-skill runs are new (2.1.355).
- **Speed and cost** use new runs of both setups on 20 filings, in one shuffled queue under the same load. These reruns
  scored 374 of 382 against 373 for the earlier skill runs on the same filings, so the version change did not matter.

## Accuracy

| Judge's class | Sentences | Recall with | Recall without | Precision with | Precision without |
|---|---|---|---|---|---|
| Current | 167 | 0.98 | 0.90 | 0.95 | 0.91 |
| Plan | 10 | 1.00 | 0.90 | 0.91 | 0.32 |
| Demand | 21 | 0.95 | 0.86 | 1.00 | 0.43 |
| Risk | 215 | 1.00 | 0.85 | 0.99 | 0.97 |
| Generic | 66 | 0.88 | 0.48 | 0.98 | 0.63 |
| NotAI | 9 | 1.00 | 1.00 | 1.00 | 0.75 |

On 76 sentences only the skill was right; on 2 only the no-skill setup was. The most common no-skill errors are:

- **AI regulation called Generic** (nearly all of 18 Risk sentences), such as state laws or the EU AI Act.
- **Market talk called Demand** (13 Generic sentences), and **risks about customers accepting AI called Demand** (10 Risk
  sentences).
- **Work already underway called Plan** (11 Current sentences), such as "we are working to incorporate AI".

Many of these are the skill's own conventions, which the class names alone do not convey. The gain therefore measures
how well the skill transmits its definitions, more than how well Sonnet understands the sentences.

v0.6 was tuned on five of the filings, but the gain is the same on the other 45: 338 of 343 (98.5%) with the skill and
286 of 343 (83.4%) without.

On the 12 filings where v0.4, the earlier published version, was also run, majority accuracy is 255 of 267 (95.5%) for v0.4, 259 (97.0%)
for v0.6 and 224 (83.9%) without a skill.

## Consistency

All 13 labels lost with the skill come from two DarioHealth runs that changed ids. They count as unstable and as
wrong in the single-run figure. Without the skill, no ids were changed.

## Speed

| Filing size | Filings | Seconds per run, with | Without | Cost per run, with | Without |
|---|---|---|---|---|---|
| 1 to 5 sentences | 4 | 10.1 | 7.1 | $0.07 | $0.03 |
| 6 to 20 sentences | 11 | 26.3 | 17.2 | $0.12 | $0.06 |
| Over 20 sentences | 5 | 52.3 | 33.2 | $0.20 | $0.11 |

Times are means. The no-skill setup was faster on all 20 filings. The skill is slower because it loads its files (4.9
turns against 2.1) and writes more (243 output tokens per sentence against 156). Part of that is its fuller output: it
also returns owner, timing, kind and concrete, which the no-skill setup does not.

## Limits

- **The reference labels favor the skill.** They come from an Opus 5.5 judge that used the skill's own v0.4 rules and saw
  skill-made labels as candidates. No human labels were used. The size of the accuracy gain needs human labels to
  confirm; consistency and speed do not depend on the judge.
- Plan (10 sentences) and NotAI (9) are too rare for firm per-class conclusions, and all Demand and NotAI sentences come
  from the five tuning filings.
- A no-skill prompt with one-line class definitions was not tested. It would show how much of the gain needs the full
  skill.
- Times include Claude Code's overhead, with up to 12 runs at once. API calls would differ.

## Reproduce

From `evals/`, with `SKILL_DIR` for the skill runs pointing to a v0.6 copy named `ai-disclosure-classifier`:

```
SKILL_DIR=none bash scripts/run_labelers.sh DIR 3 "sonnet55-high-noskill:claude-sonnet-5-5:high"
SKILL_DIR=V06_COPY/ai-disclosure-classifier bash scripts/run_labelers.sh DIR 3 "sonnet55-high-v06b:claude-sonnet-5-5:high"
python scripts/analyze.py summarize DIR
python scripts/skill_vs_noskill.py experiments/skill_vs_noskill.json
```

The new runs cost $14.33.

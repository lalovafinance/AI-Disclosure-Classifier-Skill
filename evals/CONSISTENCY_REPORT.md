# Consistency test: does skill v0.4 give the same output when run again?

Run 2026-12-16. Each model labeled the same five filings 5 times with the same skill (v0.4, commit b24c3f7), the same
records and the same prompt, each run in a fresh headless Claude Code session (Claude Code 2.1.330). Runs 1 to 3 are
the runs in `POOLED_REPORT.md`; runs 4 and 5 were added for this test. Accuracy is measured against the same blinded
Opus 5.5 judge labels. Numbers are in `consistency_results.json`; the script is `scripts/consistency.py`.

| Model | Runs per filing | Records |
|---|---|---|
| Sonnet 5.5, high effort | 5 | 145 sentences from Henry Schein, Enovix, GSI Technology, DarioHealth, Extreme Networks |
| Opus 5.5, medium effort | 5 | the same |
| Haiku 5.5, high effort | 5 | the same |

## Short answer

**The labels are mostly stable, but the output is never identical.** Across 5 runs, Opus gave the same label to 137 of
145 sentences (94%), Sonnet to 130 (90%) and Haiku to 127 (88%). No sentence got byte-identical output in all 5 runs
from any model: the probabilities and the `why` text always vary a little. Taking the majority of several runs makes
the final labels almost fully stable: going from 3 runs to 5 changed the majority label of 1 to 2 sentences per model.

## Results

| | Sonnet 5.5 high | Opus 5.5 medium | Haiku 5.5 high |
|---|---|---|---|
| Same label in all 5 runs | 130 of 145 (90%) | **137 (94%)** | 127 (88%)¹ |
| Two different labels | 13 | 8 | 16 |
| Three different labels | 2 | **0** | 2 |
| Agreement between any two runs (label) | 94.8% | **97.2%** | 94.3%¹ |
| Fleiss' kappa across runs | 0.93 | **0.96** | 0.90¹ |
| Owner, timing, kind, label and concrete all identical in 5 runs | 62 | **78** | 42 |
| Probabilities identical in 5 runs | 0 | **10** | 1 |
| Whole output identical in 5 runs | 0 | 0 | 0 |
| Average spread of a class probability (s.d.) | 0.015 | **0.012** | 0.021 |
| Labels lost to changed ids (of 725) | **0** | **0** | 43 |
| Accuracy of single runs vs judge | 89.0% – 93.1% | 90.3% – 93.1% | 69.7% – 80.7% |
| Majority of 3 runs = judge | **136** | 133 | 118 |
| Majority of 5 runs = judge | **135** | 134 | 117 |
| Majority label changed from 3 runs to 5 | 1 | 1 | 2 |
| Cost of the two added runs | $1.61 | $2.52 | $0.12 |

¹ Haiku is counted over the runs that returned a label. In 3 of its 25 filing runs it changed some record ids (for
example `envx26-7-017` came back as `envx26-1-017`), so 43 of its 725 labels could not be matched to their sentence.

All three models are well above the usual bar for agreement (kappa 0.8 is "almost perfect"). The skill's own bar for
two human labelers is kappa 0.7 (`references/validation.md`); each model agrees with itself more than that.

## What varies

### Labels

The unstable sentences are the boundary cases the skill already flags as hard. Most flip between two classes:

| Boundary | Example | Sonnet | Opus | Haiku |
|---|---|---|---|---|
| Demand vs Generic or Risk (a supplier to AI markets) | Enovix: "this could limit our ability to deliver to … smartphones, IoT …" | 5 runs: Generic ×3, Risk ×2 | Demand ×4, Risk ×1 | Risk ×3, Generic ×1, 1 lost |
| Current vs Generic (no "we", or a fragment) | GSI: `("MikaMonu"), a development-stage …` | Generic ×4, Current ×1 | Current ×3, Generic ×2 | Current ×4, Generic ×1 |
| Current vs Generic (a patent title in a list) | DarioHealth: "US 10,813,584 B2 titled …" | Current ×3, Generic ×2 | stable (Current) | stable (Current) |
| Current vs Plan ("continue to mature", "deployed … and expanding") | DarioHealth: "we will also continue to mature [FIRM]SHIFT …" | Current ×3, Plan ×2 | stable (Plan) | stable (Plan) |
| Demand vs Current (selling into AI applications) | GSI: "we see demand for the APU in artificial intelligence applications" | stable | Demand ×3, Current ×2 | stable |

Three sentences were unstable in all three models: the two Enovix risk sentences about supplying AI devices
(Demand, Generic or Risk) and the GSI MikaMonu fragment. These are exactly the cases the v0.5 candidate addresses
(suppliers to AI markets, fragments); see `experiments/README.md`, where v0.5 gave the same label in all 3 runs on
141 of 145 sentences against 132 for v0.4.

### Whole runs

Instability is not spread evenly. Sometimes one run reads a whole filing differently:

- Sonnet run 2 called four Enovix "AI devices as a market" sentences Generic, where the other four runs said Demand.
  That run is also Sonnet's least accurate (89.0%).
- Haiku run 5 differed from the 5-run majority on 10 sentences; runs 3 and 4 on 0 to 1, but those runs also lost the
  most labels to changed ids.

So a single run can be a few points better or worse than another. Sonnet's single runs range from 89.0% to 93.1%
against the judge, Opus's from 90.3% to 93.1% and Haiku's from 69.7% to 80.7%.

### Fields and probabilities

- **Owner, timing, kind and concrete** vary more than the label: all five fields matched in all 5 runs for 78
  sentences with Opus, 62 with Sonnet and 42 with Haiku. The usual changes are timing (now vs hypothetical for Risk
  sentences), owner (others vs none) and the concrete flag on borderline sentences. These rarely change the label.
- **Probabilities** move by about 0.01 to 0.02 on average between runs, enough that they are almost never identical,
  but small next to the 0.90 the skill puts on clear cases.
- **The `why` text** is reworded on every run, so the full output is never identical.

## What this means for the pipeline

1. **One run is not enough for a final label on boundary sentences.** About 5–10% of sentences can come out
   differently on a rerun. Taking the majority of 3 runs fixes almost all of it: 2 more runs changed at most 2
   majority labels per model.
2. **Opus 5.5 medium is the most consistent; Sonnet 5.5 high is close and cheaper.** Three Sonnet runs cost about the
   same as 1.6 Opus runs and give the most accurate majority (135–136 of 145).
3. **Haiku needs an id check.** Its labels are about as stable as Sonnet's when they come back, but 6% were lost to
   changed ids, and its accuracy varies most from run to run.
4. **Unstable sentences are worth flagging.** A sentence whose runs disagree is a boundary case; sending it to a
   stronger model or a person is cheaper than rerunning everything.
5. **Rule fixes cut instability more than extra runs do.** The sentences that flip are the ones the judge's rule
   gaps describe, and v0.5 made them stable in the earlier test.
6. **For exact reproducibility, store the labels.** The models do not return byte-identical output, so a rerun will
   not reproduce a labeled dataset exactly. Keep the labels, the skill version and the model id for every run.

## Limits

- No human labels: accuracy means agreement with one Opus judge.
- Runs 4 and 5 were made a few hours after runs 1 to 3 and with `--strict-mcp-config` (so the user's claude.ai
  connectors were not loaded). Same Claude Code version, skill, records and prompt.
- Five filings, 145 sentences. Plan has one sentence and NotAI nine.
- The headless runs label a whole filing in one session, so a misreading can repeat across a filing (Sonnet run 2 on
  Enovix). The Message Batches pipeline labels one sentence per request, where errors would be less correlated.

## Reproduce

From `evals/`:

```
FIRST_REP=4 SKILL_DIR=V04_COPY/ai-disclosure-classifier bash scripts/run_labelers.sh DIR 5 "sonnet55-high:claude-sonnet-5-5:high" "opus55-medium:claude-opus-5-5:medium" "haiku55-high:claude-haiku-5-5:high"
python scripts/analyze.py summarize DIR
python scripts/consistency.py consistency_results.json sonnet55-high,opus55-medium,haiku55-high DIR...
```

`V04_COPY` is a copy of the skill folder at commit b24c3f7.

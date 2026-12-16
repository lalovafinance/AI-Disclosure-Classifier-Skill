# Validating and tuning the classifier

Instruction version v0.4 (10-K only). How to build human labels, measure accuracy, tune the instructions with DSPy, distill to a small model and check for hindsight. Matches Parts 6 and 9 of `AI_Disclosure_Classifier_Skill_10K_v0.4.docx`. Full citations for the papers named here are in `papers.md`.

## Contents
1. Human labels
2. Quality bars
3. Choosing the model
4. Tuning the instructions (DSPy / GEPA)
5. Probabilities
6. Repeatability and records
7. Distillation and the point-in-time check
8. Using LLM labels in regressions

## 1. Human labels

- **Size:** about 1,000 10-K sentences.
- **Sampling:** stratified by period (before and after 2023) and by item (1, 1A, 7). Rare classes (Plan, Demand) are oversampled using keyword hints, and sampling weights are kept so the metrics can be reweighted to the population.
- **Split, fixed before anyone looks at results:**
  - **train** (about 400): examples the optimizer learns from
  - **select** (about 200): used to choose among instruction versions and models
  - **test** (about 400): used once, at the end. Nothing is tuned on it.
- **What the labeler sees:** exactly the masked input the model sees, never the model's answer.
- **Labeling sheet columns:** sentence_id, prev, target, next, subheading, owner, timing, kind, label, concrete, confidence (high or low), note.
- **Second labeler** on 150 sentences, drawn across all three sets. Agreement target: Cohen's kappa ≥ 0.7.
- Rules may be changed after looking at **train** labels, never after looking at **test**.
- The invented examples in `examples.md` are not part of any of the three sets.

## 2. Quality bars (on test, reported once)

| Measure | Bar |
|---|---|
| Current precision and recall | ≥ 0.80 each |
| F1 for Plan, Demand, Risk, Generic | ≥ 0.70 each |
| NotAI recall | reported (catches dictionary errors) |
| Macro F1 and confusion matrix | reported |
| Kappa between the two human labelers | ≥ 0.7 |

Report everything before and after 2023 and by item. If a class misses its bar, say so and show results with and without it; do not change the bar.

## 3. Choosing the model

Run Opus, Sonnet and Haiku with the same instructions on **select**. Choose the cheapest model that meets the bars there, unless a larger model is clearly better on Current. Record the pinned model ID (a dated snapshot, not an alias).

## 4. Tuning the instructions (DSPy / GEPA)

- **Method:** GEPA (Agrawal et al. 2025), a reflective prompt optimizer run through DSPy.
- The text optimized is the body of `SKILL.md` plus `examples.md` (Parts 4 and 5 of the Word document).
- **Score:** macro F1 on **train**, with Current counted twice, plus a penalty when `label` disagrees with the class implied by owner/timing/kind.
- **Feedback for GEPA:** for each wrong label, the human label, the model's label and its `why`. This text is what GEPA reads to propose a revision.
- Each candidate version is scored on **select**; the best one there is kept.
- Save every version with its number, date, score and a hash of the text. Keep a cost cap per optimization run and stop when select scores stop improving.
- A human reads the winning version before it is used. Do not accept rules that refer to specific firms, years or outcomes.

## 5. Probabilities

Claude does not report token probabilities, so there are two options:

1. **Stated probabilities** (the default in `SKILL.md`). Check calibration on **select** with Brier scores and reliability plots for each class. If badly calibrated, fit a simple recalibration on **select** and apply it everywhere.
2. **Vote shares:** classify each sentence several times and use the share of votes per class. Costs several times as much; used as a robustness check on a subsample.

## 6. Repeatability and records

- Classify 500 sentences twice. Report the share with the same label and the average change in probabilities.
- For every call, keep: model ID, instruction version, date, the input, the raw output and any refusal. Refusals are labeled by hand and counted.
- A row is rejected and rerun if the JSON is invalid, the probabilities do not sum to 1 (±0.01), or the top class differs from `label`.

## 7. Distillation and the point-in-time check

- **Student:** a small model trained on the main classifier's labels for all sentences. It is cheaper and gives the same answer every time. Scored on human **test** like everything else. It inherits any hindsight the teacher has.
- **ChronoBERT** (He et al. 2025): a language model whose training text ends at a fixed date, fine-tuned only on human labels filed before each forecast date. It has no knowledge of later events, so it is the cleanest test that the results are not driven by hindsight.
- **TF-IDF + multinomial logistic regression** on human labels: the simplest point-in-time baseline.
- The main classifier's training data run to June 2026, so it may know outcomes for every test year 2019–2025. Masking names and years reduces this but does not remove it. The 2027 forecast is free of it.

## 8. Using LLM labels in regressions

Even accurate labels can bias regression coefficients. For coefficients that are interpreted (for example Agg×AICur), apply design-based supervised learning (Egami et al. 2023), which combines the LLM labels with the random human-labeled sample. The forecast comparisons do not need this correction.

## 9. Testing the skill (following Anthropic's "Complete Guide to Building Skills for Claude")

**Triggering tests.** The skill should load for the first list and not for the second. Target: at least 9 of 10.

- Should trigger: "Label these 50 AI sentences from 10-Ks"; "Is 'we are piloting LLMs for supplier emails' Current or Plan?"; "Build AICur and AIRisk for the sample firms"; "Tune the classifier instructions with GEPA"; "Audit the model's labels against my human labels"; "Why was this risk-factor sentence labeled Current?"; "Distill the AI disclosure classifier into a small model".
- Should not trigger: "Count AI keywords in the 10-Ks"; "Download the 10-K filings for 2025"; "Score these earnings call transcripts"; "What is generative AI?"; "Compute R&D intensity from Compustat"; "Fix the employee-count parser".

**Functional tests.** Given a masked sentence, the output is valid JSON with every field, probabilities summing to 1, the label equal to the top probability, the label consistent with the owner, timing and kind answers, and the label matching the human label. Run each test sentence 3 to 5 times and compare labels and probabilities for consistency. Use the select set while tuning and the test set once at the end; never the worked examples, which are part of the prompt.

**Mode tests.** (a) A NotAI sentence returns owner none, timing none, kind not_ai and concrete false. (b) A sentence about a discontinued AI project returns timing none, kind general and Generic, while a completed acquisition returns Current. (c) A question from a person ("Is this Current or Risk?") gets a prose answer that names the deciding rule, hard case or example number and ends with the JSON, not bare JSON. (d) A request to build measures or tune the instructions leads Claude to read `references/measures.md` or `references/validation.md`.

**Performance comparison.** On the select set, compare (a) a bare prompt that only lists the six class names with (b) the full skill. Report macro F1, Current precision and recall, invalid outputs, tokens per sentence and cost. The skill is worth its length only if (b) beats (a).

**Iteration signals.** Labels that contradict the owner, timing and kind answers, frequent boundary splits between two classes, or disagreement with human labels on one kind of sentence show which rule to rewrite. Each rewrite gets a new version number and is checked on the select set, never on the test set.

# From sentence labels to firm-year measures (v0.4, 10-K only)

This file turns classifier output into the variables used in the forecasting model. It matches Part 8 of
`AI_Disclosure_Classifier_Skill_10K_v0.4.docx`. The equations of the forecasting model are in the research
project's `Model_Specification_RD_and_Productivity_v2.docx`, which is not part of this skill. Earnings-call
measures are in `earnings_calls_deferred.md`.

## 1. Timing

Every input is fixed as of **June 30 of year t**, the information date for forecasting RDI_t and ΔLP_t. For each
firm and year, use the latest original 10-K (or 10-KT) filed from July 1 of t−1 through June 30 of t.

## 2. Which sentences are classified

- Sentences matching the AI keyword dictionary in `scripts/tenk_parse.py`, in Items 1, 1A and 7, each sent with the previous and next sentence and its subheading. `scripts/build_records.py` applies all three rules in this section and writes each sentence's item to a separate file for the measures.
- A sentence repeated within one filing counts once. If it appears in several items, it is assigned to Item 1, then 7, then 1A.
- Before classification, replace the firm's name with [FIRM], people's names with [PERSON] and four-digit years with [YEAR]. Keep third-party AI product names.

## 3. The measure

For firm i, year t, class c, with p_{s,c} the classifier's probability for sentence s:

$$
AI^{c}_{i,t} \;=\; 10{,}000 \times \frac{\sum_{s \in S_{i,t}} p_{s,c}}{W_{i,t}}
$$

| Measure | Sentences S | Words W | Notes |
|---|---|---|---|
| AICur | Items 1 and 7 | words in Items 1 and 7 | main measure |
| AICurConc | Items 1 and 7, concrete only | words in Items 1 and 7 | separates specific activity from boilerplate |
| AIPlan | Items 1 and 7 | words in Items 1 and 7 | |
| AIDem | Items 1 and 7 | words in Items 1 and 7 | |
| AIRisk | Items 1, 1A and 7 | words in Items 1, 1A and 7 | plus an indicator for filings with no Item 1A |
| Generic | | | omitted reference class |
| NotAI | | | dropped; its share by year is reported to check the dictionary |

Because the keyword total stays in the model, each class coefficient is measured relative to Generic sentences.

## 4. Variants for robustness

- **Hard labels:** 1 for the top class instead of probabilities.
- **Concrete only:** AICurConc in place of AICur.
- **Item 1A Current:** add Current sentences from Item 1A to AICur.
- **Other classifiers:** the distilled student, the point-in-time ChronoBERT classifier (He et al. 2025), and TF-IDF with logistic regression (see `validation.md`).

## 5. Benchmark built with established methods

In the research project, `pipeline/ai_context.py` and `pipeline/10_ai_context_measures.ipynb` build the same classes
with transparent word lists and grammar rules. That code is not part of this skill: it needs pandas, spaCy,
scikit-learn and the Loughran–McDonald dictionary. The benchmark has the same classes plus continuous measures: exposure and ±10-word risk and sentiment windows (Hassan et al.
2019; Loughran & McDonald 2011), forward-looking share (Li 2010), specificity (Hope, Hu & Lu 2016), boilerplate
(Lang & Stice-Lawrence 2015) and year-to-year change (Brown & Tucker 2011; Cohen, Malloy & Nguyen 2020). The class
keyword sets follow Sautner et al. (2023). The LLM measures must beat this benchmark. Full citations and the
measure-by-measure table are in `papers.md`.

## 6. Aggregate AI measure (Agg)

Agg_{i,t} = average AICur of all other firms in year t (leave-one-out). Agg varies mainly over time, so its own
coefficient is barely identified and is not interpreted; Agg×AICur and Agg×RDI are.

## 7. Nested forecast tests

| Model | AI inputs |
|---|---|
| M0 | none |
| M1 | keyword measures (AI, GenAI) |
| M2d | M1 + context measures from the established-method benchmark |
| M2 | M1 + context measures from the LLM classifier |

Each step is compared out of sample with Clark–West tests clustered by industry × year, overall and year by year
(only three test years after ChatGPT). Test periods: 2019–2022 and 2023–2025, expanding window. The 2027 forecast is
the cleanest because it lies past the classifier's training cutoff.

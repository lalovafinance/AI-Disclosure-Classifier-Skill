# From sentence labels to firm-year measures (v0.6, 10-K only)

This file turns classifier output into the variables used in the forecasting model. It matches Part 8 of
`AI_Disclosure_Classifier_Skill_10K_v0.6.docx`, except for section 3a, which was added later. The equations of the forecasting model are in the research
project's `Model_Specification_RD_and_Productivity_v2.docx`, which is not part of this skill.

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

## 3a. One row of numbers per 10-K

`scripts/company_measures.py` calculates the measures above and five more from the labels of one 10-K:

| Column | What it tells you | Formula |
|---|---|---|
| `ai_talk` | how much the company talks about AI | sentences, less P(NotAI), per 10,000 words |
| `aicur`, `aicur_conc`, `aiplan`, `aidem`, `airisk` | the five measures of section 3 | as above |
| `aisell` | AI in what it sells | P(Current) of sentences with kind `sell`, per 10,000 words |
| `aiuse` | AI in its own operations | the same for kind `use` |
| `substance_share` | how much of its AI talk is specific, current activity | concrete Current / all AI sentences |
| `product_share` | selling AI, against using, building or investing in it | `sell` / all Current |

All but `airisk` use Items 1 and 7. The kinds `build` and `invest` count in `aicur` and `product_share` but have no column of
their own, because such a column was unreliable (0.57 on the split-half test below).

**Reading a row.** Blank means unknown or undefined, never zero: Items 1 and 7 have under 2,000 words, Item 1A was not
labeled, or a share has less than half an expected sentence below the line. `note` marks fewer than five AI sentences (rough numbers)
and 10-Ks where only a sample was labeled. Read `aicur` together with the two shares. One company in the test, a maker of
less-lethal launchers, had a high `aicur` (7.0) and `substance_share` (0.91) but a `product_share` of 0: its AI ran its advertising.

**Test results.** *Split-half*: agreement between two random halves of a 10-K's labels, on 1,173 10-Ks with six or more. *Rerun*: average
rank agreement between three labeling runs of Sonnet 5.5 on 45 10-Ks; the many zeros raise it.

| Column | Split-half | Rerun | Rank correlation with the number of AI sentences per word |
|---|---|---|---|
| `aicur` | 0.95 | 0.999 | 0.83 |
| `aicur_conc` | 0.88 | 0.98 | 0.73 |
| `aisell` | 0.88 | 0.999 | 0.68 |
| `aidem` | 0.81 | 0.82 | 0.37 |
| `substance_share` | 0.74 | 0.96 | 0.10 |
| `product_share` | 0.69 | 0.998 | 0.23 |
| `aiuse` | 0.65 | 0.97 | 0.24 |
| `aiplan` | 0.59 | 0.95 | 0.50 |
| `airisk` | not tested | 0.998 | not tested |

`aiplan` is weak, because few sentences are plans. These results show that the numbers are stable, not that they are right or
that they predict anything. Most of the 10-Ks tested were chosen because they mention AI, so typical values for all companies are lower.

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

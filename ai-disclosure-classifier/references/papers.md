# Papers behind the skill

The full citations for every paper the skill relies on, and where each one is used. Matches the References section of
`AI_Disclosure_Classifier_Skill_10K_v0.4.docx`. Labeling mode does not need this file; read it when building the
benchmark measures, tuning or validating the classifier, or when someone asks where a method comes from.

## Contents
1. Benchmark measures built with established methods
2. Tuning, validation and inference with LLM labels
3. Related work on AI disclosure
4. Building and testing the skill
5. Full reference list

## 1. Benchmark measures built with established methods

Used in `measures.md` section 5. The LLM measures must beat these.

| Benchmark measure | Method | Papers |
|---|---|---|
| Exposure | AI keywords per 10,000 words | Hassan et al. (2019); Sautner et al. (2023) |
| AI risk | AI terms with a risk or uncertainty word within ±10 words | Hassan et al. (2019) |
| AI sentiment, uncertainty | Loughran–McDonald word lists within ±10 words of AI terms | Hassan et al. (2019); Loughran & McDonald (2011) |
| Forward-looking | share of AI sentences with forward-looking words | Li (2010) |
| Specificity | named-entity words ÷ words in AI sentences | Hope, Hu & Lu (2016) |
| Boilerplate | share of AI text in sentences with four-word phrases common across firms | Lang & Stice-Lawrence (2015) |
| Change | 1 − cosine similarity with last year's AI text | Brown & Tucker (2011); Cohen, Malloy & Nguyen (2020) |
| Classes | keyword sets plus who-does-what from a sentence parser | keyword sets as in Sautner et al. (2023); the parser rules are this project's |

## 2. Tuning, validation and inference with LLM labels

| Where | What | Paper |
|---|---|---|
| `validation.md` section 4 | GEPA, the reflective prompt optimizer used through DSPy to rewrite the instructions | Agrawal et al. (2025) |
| `validation.md` section 7; `measures.md` section 4 | ChronoBERT, the point-in-time classifier whose training text ends at a fixed date | He, Lv, Manela & Wu (2025) |
| `validation.md` section 8 | design-based supervised learning: combining LLM labels with the random human-labeled sample for coefficients that are interpreted | Egami, Hinck, Stewart & Wei (2023) |
| `validation.md` sections 7 and 8 | the econometric framework for LLM outputs used as measurements: training leakage for forecasts, validation data for estimates | Ludwig, Mullainathan & Rambachan (2025) |

## 3. Related work on AI disclosure

| Topic | Paper |
|---|---|
| AI washing and AI risk warnings in filings after ChatGPT; the reason the classes separate AI talk (Generic) from activity (Current) and from warnings (Risk) | Woo (working paper) |

## 4. Building and testing the skill

| Where | What | Source |
|---|---|---|
| `validation.md` section 9; README | frontmatter limits, triggering, functional and performance tests, the Reference A checklist | Anthropic (2026) |

## 5. Full reference list

- Agrawal, L. A., et al. (2025). GEPA: Reflective prompt evolution can outperform reinforcement learning. arXiv:2507.19457. [arxiv.org/abs/2507.19457](https://arxiv.org/abs/2507.19457)
- Anthropic (2026). The Complete Guide to Building Skills for Claude.
- Brown, S. V., & Tucker, J. W. (2011). Large-sample evidence on firms' year-over-year MD&A modifications. *Journal of Accounting Research*.
- Cohen, L., Malloy, C., & Nguyen, Q. (2020). Lazy prices. *Journal of Finance*.
- Egami, N., Hinck, M., Stewart, B., & Wei, H. (2023). Using imperfect surrogates for downstream inference: Design-based supervised learning for social science applications of large language models. *NeurIPS*.
- Hassan, T. A., Hollander, S., van Lent, L., & Tahoun, A. (2019). Firm-level political risk: Measurement and effects. *Quarterly Journal of Economics*.
- He, S., Lv, L., Manela, A., & Wu, J. (2025). Chronologically consistent large language models. arXiv:2502.21206. [arxiv.org/abs/2502.21206](https://arxiv.org/abs/2502.21206)
- Hope, O.-K., Hu, D., & Lu, H. (2016). The benefits of specific risk-factor disclosures. *Review of Accounting Studies*.
- Lang, M., & Stice-Lawrence, L. (2015). Textual analysis and international financial reporting: Large sample evidence. *Journal of Accounting and Economics*.
- Li, F. (2010). The information content of forward-looking statements in corporate filings: A naïve Bayesian machine learning approach. *Journal of Accounting Research*.
- Loughran, T., & McDonald, B. (2011). When is a liability not a liability? Textual analysis, dictionaries, and 10-Ks. *Journal of Finance*.
- Ludwig, J., Mullainathan, S., & Rambachan, A. (2025). Large language models: An applied econometric framework. NBER Working Paper 33344. [nber.org/papers/w33344](https://www.nber.org/papers/w33344)
- Sautner, Z., van Lent, L., Vilkov, G., & Zhang, R. (2023). Firm-level climate change exposure. *Journal of Finance*.
- Woo (working paper). AI washing and AI warnings after ChatGPT. SSRN 7629810. [ssrn.com/abstract=7629810](https://ssrn.com/abstract=7629810)

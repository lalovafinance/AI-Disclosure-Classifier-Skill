# Earnings calls: deferred rules (from instruction version v0.1)

Earnings calls were removed from the skill in v0.2 (2026-12-16) so that the first version covers 10-Ks only. These
rules are kept here for when calls are added back. Before reuse, check them against the current SKILL.md, give the
combined text a new version number, and add call sentences to the human-labeled sets.

## Extra input fields for calls

- `speaker_role` (executive, analyst, operator) and `segment` (`prepared` or `qa_answer`)
- `question`: for answers, the analyst question being answered

## Labeling rules for calls

- Only sentences spoken by the firm's representatives (executives, investor relations) are labeled. Analyst questions arrive only as context in `question`.
- "We" means the firm.
- Answers often make sense only with the question. After "Are you using generative AI in customer service?", the answer "Yes, it's live in all of our call centers" is Current, even though it has no AI keyword.
- Spoken enthusiasm without activity is Generic: "We're incredibly excited about what AI can do."
- Statements about AI revenue, AI bookings or AI product guidance are Current when the products already exist.
- Prepared remarks and Q&A follow the same rules; the segment is recorded so the measures can separate them.

## Call examples (invented)

- Prepared: "Revenue from our data center AI accelerators more than doubled from a year ago." → Current, concrete.
- Q&A: Question "Are you using AI in your underwriting yet?" Answer "Yes, it's now part of every small-business policy we write." → Current, concrete.
- Prepared: "We expect our AI software revenue to reach roughly $500 million next year." → Current, concrete.
- Prepared: "We plan to launch AI-powered features in our mobile app in the second half." → Plan, concrete.
- Q&A: "Almost every customer conversation we have now involves how they can run AI workloads on our storage systems." → Demand, not concrete.
- Prepared: "We're incredibly excited about the opportunities AI creates for our business." → Generic, not concrete.

## Call measures

- **Window:** every call held from July 1 of t−1 through June 30 of t.
- **Sentences:** executive sentences matching the AI dictionary, plus every sentence of an answer to an analyst question that matches the dictionary.
- **Measures:** CallCur, CallPlan, CallDem, CallRisk = 10,000 × Σ p / executive words in the window. A sentence repeated in different calls counts once per call.
- **HasCall** = 1 if at least one transcript is in the window; firms without one get 0 and stay in the sample.
- **Optional:** AnalystAI = share of analyst questions in the window that mention AI.
- **Nested tests:** M3 = M2 + call measures and HasCall; M2c = M1 + call measures only.
- **Code:** in the research project (not part of this skill), `ac.call_sentences` in `pipeline/ai_context.py` and section 6 of `pipeline/10_ai_context_measures.ipynb` already implement this, using `transcripts/turns.csv` (one row per speaker turn).

## Transcript source (status on 2026-12-16)

- Not chosen. For the 150 sampled firms: SEC 8-K filings cover 10 firms; the free Hugging Face S&P 500 dataset covers 36 (ends May 2025, no speaker roles). Paid options compared: API Ninjas Business, EarningsCall Premium, ROIC.ai Professional, Alpha Vantage, FMP (unverified). Coverage by firm is in `sample/firm_tickers_coverage.csv`.

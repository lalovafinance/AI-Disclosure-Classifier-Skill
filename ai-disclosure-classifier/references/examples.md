# Worked examples (instruction version v0.4, 10-K only)

These sentences are invented. They resemble 10-K language but are not taken from any filing, so they can never
overlap the human-labeled test set. Each label is a research decision; change any you disagree with before human
labeling starts, and update the examples whenever a rule in SKILL.md changes. This list is identical to Part 5 of
`AI_Disclosure_Classifier_Skill_10K_v0.4.docx`.

Format: sentence → class, concrete flag. Reason. NotAI rows always have owner none, timing none, kind not_ai and concrete false.

## Current

1. "We use machine learning models to detect fraudulent insurance claims before payment." → **Current**, concrete. Company, now, use; names the application.
2. "During [YEAR], we deployed a generative AI assistant to approximately 3,000 customer service representatives." → **Current**, concrete. Deployment with a number.
3. "We continue to invest in artificial intelligence and machine learning capabilities across our platform." → **Current**, not concrete. Ongoing spending, stated vaguely.
4. "Our AI-enabled imaging software is sold to hospitals in more than 40 countries." → **Current**, concrete. Sells an AI product.
5. "In [YEAR], we completed the acquisition of a developer of computer vision software for retail inventory management." → **Current**, concrete. Completed investment.
6. "We are piloting large language models to draft responses to routine supplier inquiries." → **Current**, concrete. A running pilot counts as use.
7. "The platform applies machine learning to route each order to the lowest-cost fulfillment center." → **Current**, concrete. Product description; no "we" needed.
8. "Approximately 4,000 of our employees completed training on the use of generative AI tools in [YEAR]." → **Current**, concrete. Building AI capability.
9. "We use AI tools in our claims process, and errors or biases in these tools could result in regulatory penalties." → **Current**, concrete. Use and risk both asserted; priority rule.
10. "Revenue from our data center AI accelerators more than doubled compared with the prior year." → **Current**, concrete. Sells AI hardware.

## Plan

11. "We intend to expand our use of artificial intelligence in demand forecasting over the next two years." → **Plan**, concrete. Stated intention.
12. "We are evaluating generative AI tools that could automate parts of our software testing." → **Plan**, concrete. Evaluating is not yet use.
13. "We plan to introduce AI-powered features in our mobile application during fiscal [YEAR]." → **Plan**, concrete. Not yet underway.
14. "In [YEAR], we agreed to acquire an AI drug discovery company; the transaction is expected to close in the first quarter." → **Plan**, concrete. Not yet completed.

## Demand

15. "Growing investment in AI data centers has increased demand for our power transformers and switchgear." → **Demand**, concrete. Customers' AI drives sales of a non-AI product.
16. "Higher sales of high-bandwidth memory used in generative AI applications drove the increase in DRAM revenue." → **Demand**, concrete. Memory is an input to customers' AI.
17. "Several of our largest customers have requested AI-driven analytics in future versions of our products." → **Demand**, concrete. The company does not yet offer it.

## Risk

18. "Our use of artificial intelligence may expose us to reputational harm or liability." → **Risk**, not concrete. Use presupposed; the claim is the risk.
19. "Competitors may use AI to develop products faster and at lower cost than we can." → **Risk**, not concrete. Competitive threat.
20. "Threat actors are increasingly using AI to make phishing attacks more convincing." → **Risk**, concrete. Cyber threat.
21. "The European Union has adopted rules governing AI systems, which could increase our compliance costs." → **Risk**, concrete. Regulation.
22. "Our AI governance committee oversees the responsible use of AI across the company." → **Risk**, not concrete. Governance is risk management.
23. "Factors that could cause actual results to differ include developments in artificial intelligence, cybersecurity incidents and changes in interest rates." → **Risk**, not concrete. AI in a risk list.

## Generic

24. "Artificial intelligence is transforming the way financial services are delivered." → **Generic**, not concrete. No one is doing anything.
25. "We do not currently use artificial intelligence in our manufacturing operations." → **Generic**, concrete. Negation.
26. "AI is a strategic priority for [FIRM]." → **Generic**, not concrete. A value, not an action.
27. "Some competitors have introduced AI-based scheduling tools." → **Generic**, concrete. Competitors described without a threat.
28. "During [YEAR], we discontinued our machine learning pricing initiative and recorded an impairment of $12 million." → **Generic**, concrete. Ended activity: timing none, kind general.
29. "[PERSON] has more than 20 years of experience in software, cloud computing and artificial intelligence." → **Generic**, not concrete. Biography.

## NotAI

30. "Outbreaks of highly pathogenic AI in the regions where we source poultry could disrupt our supply." → **NotAI**. Avian influenza.
31. "Our general counsel holds a J.D. and an LLM in taxation." → **NotAI**. Law degree.
32. "Our GPT segment gathers, processes and transports natural gas in the Permian Basin." → **NotAI**. Oil and gas segment.
33. "The breeding program relies on AI and embryo transfer to improve herd genetics." → **NotAI**. Artificial insemination.
34. "Subcontractors must name us as an additional insured (AI) on their liability policies." → **NotAI**. Insurance abbreviation.

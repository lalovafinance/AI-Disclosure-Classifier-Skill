# Worked examples (instruction version v0.6 candidate, 10-K only)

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

## Close calls (v0.6 candidate; rows C1 to C12 in SKILL.md)

35. "We shipped the first production units of our AIR-5 control valve to two pipeline operators." → **NotAI**. C1: a product name, the valve does not perform AI.
36. "Our AIR-5 cells are designed for the power demands of AI-enabled laptops and wearables." → **Demand**, concrete. C2: a non-AI product made for AI devices.
37. "Beyond industrial markets, we are pursuing opportunities to supply our capacitors to edge-AI devices." → **Demand**, not concrete. C3: a supplier naming AI devices as a target, even in the future tense.
38. "If we cannot scale production, we may be unable to supply customers building AI servers." → **Demand**, not concrete. C4: a risk to supplying an AI market.
39. "Our AI tools depend on customer data, and the use of that data may subject us to privacy claims." → **Risk**, not concrete. C5: the AI is presupposed; the sentence asserts dependence and exposure.
40. "To address the risks of generative AI, we are building an internal assistant under the oversight of an AI review board." → **Current**, concrete. C6: the main clause states building now.
41. "We will continue to expand our use of the machine learning scheduler we deployed in our plants last year." → **Current**, concrete. C7: continuing an AI tool already in use.
42. "Our existing wellness programs will also be powered by our AI engine in the coming year." → **Plan**, concrete. C8: AI to be added to products that run without it today.
43. "Artificial intelligence has been central to delivering more personal care." → **Generic**, not concrete. C9: no "we", "our" or company product.
44. "Developers running large language models can use our search accelerator to reduce retrieval errors." → **Current**, concrete. C10: the company's hardware performs the AI computation.
45. Target "("Acme"), a development-stage company specializing in computer vision." after prev "In [YEAR], we acquired all of the outstanding stock of Acme Vision Ltd." → **Current**, concrete. C11: label the joined sentence, a completed acquisition of an AI company.
46. Target "expertise in machine learning and data science;" after a lead-in listing "the qualifications of our board" → **Generic**, not concrete. C12: expertise, no AI work stated.

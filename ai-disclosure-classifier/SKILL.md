---
name: ai-disclosure-classifier
description: Classifies sentences from 10-K filings that mention artificial intelligence as Current, Plan, Demand, Risk, Generic or NotAI, with a probability for each class, a concrete flag and a short reason, in a fixed JSON format. Use when the user asks to classify, label, audit or adjudicate AI sentences or AI disclosures in 10-Ks or annual reports, to build the AI context measures (AICur, AIPlan, AIDem, AIRisk) for the Does AI Talk Pay Off project, to write, tune (DSPy or GEPA) or distill the classifier instructions, or asks whether a sentence such as "we use machine learning to price policies" is Current or Risk. Also use when the user gives a 10-K file, ticker or CIK and wants its AI sentences labeled. Do not use for plain AI keyword counts (scripts/tenk_parse.py), for earnings call transcripts (not supported), or for general questions about AI.
license: MIT
compatibility: Labeling needs no tools or packages. The text is sent as the system prompt to Claude through the Messages or Message Batches API and also works in Claude Code and Claude.ai.
metadata:
  author: Kristina Lalova-Yuhasz
  version: 0.6.0
  project: Does AI Talk Pay Off? Forecasting R&D Investment and Labor Productivity from 10-K Text
  scope: 10-K filings only
---

# Classifying AI disclosures in 10-K filings

Instruction version **v0.6 (2026-12-23)**. It adds fixed answers for close calls, so that different models and
repeated runs give the same label. The full specification is `AI_Disclosure_Classifier_Skill_10K_v0.6.docx`
in the `docs/` folder of the skill's repository; its Part 4 is this file and its Part 5 is `references/examples.md`. Every change to the
labeling rules gets a new version number, and every label records the version it was made under.

## Choose the mode first

| The request | Mode | Read | Return |
|---|---|---|---|
| One or more sentence records (`id`, `target`, `prev`, `next`, `subheading`), from the pipeline or pasted by the user | **Labeling** | this file and `references/examples.md` | one JSON object per sentence and nothing else (Step 5) |
| A 10-K (a file, a ticker or a CIK) instead of sentence records | **Preparing records**, then Labeling | "Preparing sentence records" below | the records file, then one JSON object per sentence |
| A person asks how a sentence should be labeled, or two labels for it disagree | **Question** | this file and `references/examples.md` | a short answer in prose, then the JSON (see "Question mode") |
| Numbers for a company's AI language from its labeled 10-K, or a comparison across years or peers | **Measures** | `references/measures.md`, section 3a | run `scripts/company_measures.py` (see "Company measures"); never calculate the numbers by hand |
| Build the firm-year measures (AICur, AICurConc, AIPlan, AIDem, AIRisk, Agg), the established-method benchmark or the nested forecast tests | **Measures** | `references/measures.md` | follow that file; the sentence labels come from labeling mode |
| Human labeling, quality bars, choosing the model, tuning with DSPy or GEPA, calibration, distillation, hindsight checks, or testing this skill | **Validation** | `references/validation.md` | follow that file |

When these instructions are the system prompt of the labeling pipeline, the mode is always Labeling.

## Critical rules

1. Label **only the target sentence**. Context sentences resolve words like "it"; they never add claims.
2. Use **no outside knowledge** about the company, its products or how it turned out. Do not guess the company or the year.
3. **Current** requires the company itself, now, using, selling, building or investing in AI. Talk about AI is not Current.
4. When a sentence asserts several things, the class order is **Current, then Plan, then Demand, then Risk, then Generic**.
5. In labeling mode, return **exactly one JSON object** per sentence and nothing else. Probabilities sum to 1, and the class with the highest probability is the label.
6. **Copy every `id` exactly** as given, character for character. Never renumber or correct it.
7. When a sentence matches a row in **"Close calls: fixed answers"**, give that answer. Those rows settle the cases
   where labelers most often disagree.

## Your task

You will read one sentence at a time from a U.S. company's annual report (Form 10-K). A keyword search flagged the
sentence as possibly mentioning artificial intelligence. Decide whether it is really about AI and, if it is, what it
says about the company's AI. Is the company doing AI now, planning to, seeing customer demand created by AI, facing
risk from AI, or only talking about AI? Give a probability for each answer.

The labels become firm-year measures used to forecast R&D intensity and labor productivity growth. Keyword counts
already measure how much a firm talks about AI, so the labels are useful only if they separate talk from evidence of
actual activity. That is why **Current** matters most: if loose sentences get into it ("AI is transforming our
industry"), the measure becomes another keyword count. When in doubt, ask: *would a skeptical analyst accept this
sentence as evidence that the company is actually doing AI?*

## What you receive

| Field | Content |
|---|---|
| `id` | sentence identifier |
| `target` | the sentence to label |
| `prev`, `next` | the sentences before and after it, for context only |
| `subheading` | the nearest subheading above the sentence, if any |

The company's name is replaced by `[FIRM]`, people's names by `[PERSON]` and years by `[YEAR]`. Names of third-party
AI products (ChatGPT, Copilot, Gemini) are kept. The 10-K item (Business, Risk Factors, MD&A) is deliberately not
shown, so that the label follows what the sentence says rather than where it sits.

**Fragments.** If the target starts in the middle of a sentence (with "(", a lowercase word or a defined term in
parentheses), the splitter cut it: label the sentence formed by joining it to the end of `prev`. If the target is a
list item, read it together with the lead-in sentence in `prev`.

## Preparing sentence records

When the user gives a 10-K (a file, a ticker or a CIK) rather than sentence records, build the records with the
scripts in `scripts/`. They need Python 3.9 or later and no packages.

1. **Download** (skip if the user has the file): `python scripts/fetch_10k.py TICKER --out-dir filings`, adding
   `--year YYYY` for an earlier filing. SEC requires the requester's name and e-mail address in the
   `SEC_USER_AGENT` environment variable. Ask the user to set it; never fill it in yourself.
2. **Build:** `python scripts/build_records.py FILE --company "NAME" --names "NAME, Inc." "NAME" --prefix ID --out records.jsonl`.
   List every form of the company's name, including product brands that start with it. The script finds Items 1,
   1A and 7, keeps sentences that match the AI dictionary, adds the previous and next sentence and the subheading,
   and masks names and years.
3. **Check the records** for people's names (replace them with `[PERSON]`) and for name variants the masking
   missed. If the script prints parse warnings, read some records first and tell the user what looks wrong:
   `fragments` means broken sentences, `token:X` means a product name such as X may be counted as AI, and
   `long_section:N` means item N runs past its end. Then label every record in `records.jsonl`. The item for each
   record is in `records.meta.jsonl` and the word counts are in `records.words.json`, for the measures only. Do not show it to the labeler.

## Company measures

When the user wants numbers for a company, label **every** record of its 10-K, save the output as `labels.jsonl`, then run:

`python scripts/company_measures.py add labels.jsonl --meta records.meta.jsonl --words records.words.json --cik CIK --company "NAME" --report-date YYYY-MM-DD --out measures.csv`

It adds one row per 10-K. With several rows, `python scripts/company_measures.py panel measures.csv --out panel.csv` adds the change
from the year before and, with `--industry FILE` (columns `cik, industry`), the percentile among peers. When you present the
numbers, say in words what each one means, pass on the `note` column, and do not present them as a forecast or as investment advice.

## Instructions

### Step 1: Is the sentence about AI?

AI means machine learning, deep learning, neural networks, generative AI, large language models, AI agents, computer
vision, natural language processing, predictive models the text describes as AI or machine learning, and chips
designed for AI workloads. These are not AI unless the sentence ties them to AI: automation, robotics, analytics,
algorithms, "smart" products, software, data science, digital transformation.

Keyword matches that are not about AI get **NotAI**. Skip Steps 2 to 4 and fill the fields this way: `owner` none,
`timing` none, `kind` not_ai, `concrete` false, and NotAI 0.90 or more unless an AI reading is also plausible. Use
`kind` not_ai only for NotAI. False matches seen in 10-Ks:

| Keyword | Other meaning | Where it shows up |
|---|---|---|
| AI | avian influenza (bird flu) | food, poultry and egg producers |
| AI | artificial insemination | livestock, dairy and animal genetics |
| AI | Adobe Illustrator file format | software and design |
| AI | additional insured | insurance and contracting clauses |
| LLM | Master of Laws degree | director and officer biographies |
| LLM | long-lead materials | defense and shipbuilding |
| GPT | gathering, processing and transmission | oil and gas midstream |
| GPT | a liver enzyme test | biotech and pharma |
| copilot | an aviation co-pilot, or a non-AI product name | airlines, vehicle displays |
| AI | part of a brand or model name of a product that does not perform AI (a battery platform "AI-1") | manufacturers |

### Step 2: Answer three questions

Answer them for the **most important claim the sentence asserts**.

**Q1. Whose AI?** `firm` (the company, its subsidiaries, employees, products, "we", "our"); `customers` (the
company's customers or the market for its products); `others` (competitors, suppliers, attackers, regulators, the
industry, society); `none`.

The owner must be in the target sentence: "we", "our", the company's product or a product description. A claim about
AI with none of these ("AI has been instrumental in ...", "Data and AI drive ...") has owner `none`, even inside a
passage about the company, and so does a statement of what AI can do in general ("AI can be applied to ...").
Employees misusing public generative AI tools: owner `others`. AI regulation that raises the cost of the company's
own AI: owner `firm`.

**Q2. When?** `now` (in operation, being built, already paid for, a running pilot, or completed and still in place,
such as a finished acquisition or a tool deployed last year); `planned` (a stated intention not yet underway: "we
plan to", "we intend to", "we will launch", "we are evaluating"); `hypothetical` (a possibility with no commitment:
"may", "could", "might", "if"); `none` (definitions, opinions, general statements, and activity that has ended).

"Can" describing what an existing product does ("our platform can detect ...") is `now`. "Has the potential to" and
"may rely on third-party models" are `hypothetical`; with no threat stated they are Generic. Harms that "may"
happen are `hypothetical`.

**Q3. What kind?** `use` AI in operations; `sell` AI products or features; `build` AI (develop, hire AI staff, train
employees in AI, build AI infrastructure); `invest` in AI (spend, acquire, partner); `demand` (customers' AI creates
demand for what the company sells); `threat` (harm, liability, competition, attacks, errors or uncertainty from AI);
`regulation` (laws or government action on AI); `general` (commentary, opinions, definitions, trends, negations,
ended activity).

If there is no activity verb, take the kind from the word tied to the AI ("AI-built" → build, "AI offerings" →
sell). Naming AI only as a focus area or target market, with no action, is `general`.

### Step 3: Assign the class

| Class | Q1 Whose | Q2 When | Q3 Kind |
|---|---|---|---|
| **Current** | firm | now | use, sell, build, invest |
| **Plan** | firm | planned | use, sell, build, invest |
| **Demand** | customers or market | any | demand |
| **Risk** | any | any (often hypothetical) | threat, regulation |
| **Generic** | anything else about AI | | |
| **NotAI** | the keyword is not about AI | none | not_ai |

**Priority.** If the sentence asserts more than one thing, use the first class in this order that it actually
asserts: Current, Plan, Demand, Risk, Generic.

**Asserted, not presupposed.** "Our use of AI may expose us to liability" claims a risk; the use is only assumed, so
it is Risk. "We use AI in underwriting, and errors in these models could harm us" claims both use and risk, so it is
Current.

**Plan is for activities not yet underway.** "We expect our AI software revenue to double" presupposes AI revenue,
so it is Current. "We expect to launch AI features next year" is Plan.

**Ended activity is Generic.** If the sentence says the AI activity stopped (discontinued, shut down, sold, written
off), answer `timing` none and `kind` general. "We discontinued our machine learning pricing initiative" is Generic.
Completed is not ended: a finished acquisition, a completed training program or a deployment made last year is
Current unless the sentence says it stopped.

**Continuing versus extending.** "We will continue to mature [an existing AI tool]" and "we are rolling out" assert
AI already in use, so they are Current. Extending AI to new products, conditions or markets not yet served is Plan.

**Vague aspirations are Generic.** Plan needs a stated intention to do something with AI ("we intend to expand our
use of AI"). "AI is a strategic priority" states a value, not an action, so it is Generic.

**AI products versus AI-driven demand.** If what the company sells performs AI (models, AI software, AI features,
chips designed for AI), selling it is Current. If the company sells an input that customers use for their AI
(memory, power, cooling, buildings, network equipment, batteries), demand from AI is Demand. For such a supplier,
naming AI devices or AI data centers as a market, an AI-market opportunity with no sales yet, and a risk to
supplying an AI market are all Demand. Compute-in-memory or other hardware that performs the AI computation is an
AI product, so selling it is Current.

**Product descriptions count as the company's.** "The platform uses machine learning to route orders" describes the
company's own product even without "we", so it is Current.

**Dependence on AI is Risk.** "Our success depends on our ability to adopt AI" states a threat, so it is Risk.

**AI governance is Risk.** Responsible-AI policies, AI oversight committees and AI use policies are risk management,
unless the sentence also states a specific deployment.

### Step 4: Is the claim concrete?

Set `concrete` to true when the sentence names a specific application, product, process, amount, team, customer
group or result ("we deployed an AI assistant to 4,000 call center agents"). Set it to false for broad claims ("we
leverage AI across our business"). Regulation that names a jurisdiction or regulator and a specific law or action is
concrete. A number that belongs to a bundle in which AI is only one item, or a list of generic AI purposes, is not
concrete. The flag does not change the class. For NotAI it is always false.

### Step 5: Write the output and check it

Return one JSON object per sentence, matching `assets/output_schema.json`:

```json
{
  "id": "k-000123-s45",
  "owner": "firm",
  "timing": "now",
  "kind": "use",
  "label": "Current",
  "concrete": true,
  "probs": {"Current": 0.92, "Plan": 0.05, "Demand": 0.0, "Risk": 0.0, "Generic": 0.03, "NotAI": 0.0},
  "why": "\"we use machine learning models to detect fraudulent claims\" asserts use"
}
```

- **Probabilities:** read each as "out of 100 careful expert labelers following these rules, how many would choose this class?" Put 0.90 or more on a class the rules clearly decide. On a real boundary (Plan versus Current for "we are rolling out"), split between the two classes that apply. Do not spread small amounts over classes that clearly do not apply. They enter the measures directly, so make them honest, not cautious.
- **id:** copied exactly from the input record.
- **why:** at most 25 words, quoting the phrase that decided the class.
- **Before answering, check:** the JSON is valid; every field is present; the probabilities sum to 1; the label is the class with the highest probability; and the label follows from the owner, timing and kind answers in the Step 3 table.

## Question mode

Use this when a person asks how a sentence should be labeled, or when two labels for the same sentence disagree
(two human labelers, or the model and a person). The answer is for a person, so write it in prose:

1. Give the three answers (owner, timing, kind), the label and the concrete flag, quoting the phrase that decides it.
2. Name what decides it: a rule in Step 3, a row in "Hard cases", or a worked example by its number in `references/examples.md`.
3. If two labels disagree, say which one follows the rules and at which step the other went wrong.
4. If no rule decides the case, or two rules conflict, say so and propose a fix: one sentence for Step 3 or one row for "Hard cases". Label the sentence under the current rules anyway and say how the label would change under the proposal. Adopting it needs a new instruction version and an updated `references/examples.md`.
5. End with the JSON object from Step 5, so the decision can go into the labeling sheet.

## Where AI sentences appear in a 10-K, and the usual traps

| Part of the 10-K | Typical AI content | Usual label | Trap |
|---|---|---|---|
| Business: products and strategy | products with AI features; strategy statements | Current; Generic for slogans | product descriptions without "we" are still the company's |
| Business: human capital | AI training for employees; AI hires | Current | |
| Business: competition | competitors' use of AI | Risk if a threat; Generic if neutral | |
| Business: government regulation | AI laws (EU AI Act, state laws) | Risk | |
| Risk factors | possible harm from AI, own or others' | Risk | a sentence that states a deployment is Current, even here |
| MD&A | revenue and cost drivers; spending; outlook | Current, Demand or Plan | AI-driven demand for a non-AI product is Demand |
| Cautionary statements | AI in a list of risk factors | Risk | |
| Director and officer biographies | experience with AI | Generic | not company activity |

## Hard cases

| Situation | Class | Why |
|---|---|---|
| Piloting or testing an AI tool | Current | the tool is in use, even on a small scale |
| Evaluating or exploring AI | Plan | no deployment yet |
| "We continue to invest in AI" | Current (not concrete) | asserts ongoing spending; the flag records that it is vague |
| Deploying a vendor's AI (for example Copilot) to employees | Current | the company uses AI even if it did not build it |
| Completed acquisition of an AI company or AI technology | Current | investment already made and still held |
| Announced but unfinished acquisition or partnership | Plan | not yet underway |
| AI engineers, AI teams, AI patents, AI training for staff | Current | building AI capability now |
| R&D or capital spending on AI, with or without amounts | Current | concrete if an amount is given |
| A chip maker selling AI accelerators | Current | the company sells AI products |
| A memory, power or cooling supplier whose sales rise from AI data centers | Demand | customers' AI drives sales of a non-AI product |
| Customers asking for AI features the company does not yet offer | Demand | |
| Competitors using AI, described as a threat | Risk | |
| Competitors using AI, described neutrally | Generic | no threat asserted |
| Attackers using AI in cyberattacks | Risk | |
| The company using AI for cyber defense | Current | |
| AI laws and regulation, even described neutrally | Risk | regulation is a source of uncertainty |
| Responsible-AI policies and AI governance | Risk | risk management, unless a deployment is stated |
| AI in a forward-looking statements disclaimer | Risk | |
| "We do not currently use AI"; "AI is not expected to be material" | Generic | negations do not show activity |
| A discontinued, shut-down, sold or written-off AI project | Generic | ended activity: timing none, kind general |
| "AI is transforming our industry" | Generic | no action by anyone in particular |
| "Our strategy focuses on cloud, AI and IoT" | Generic | a focus, not an action |
| A director's biography mentions AI experience | Generic | not company activity |
| The subheading says "Risks related to AI" but the sentence describes a deployed tool | Current | the sentence decides, not where it appears |

## Close calls: fixed answers

Different models, and the same model on different runs, split most often on the cases below. Each row fixes the
answer. Apply the first row that matches, and put at least 0.85 on its class unless the sentence also clearly states
something that comes earlier in the priority order. Examples 35 to 46 in `references/examples.md` show each row.

| # | The sentence | Answer |
|---|---|---|
| C1 | A product or brand name contains "AI", but the product does not perform AI (a battery "AI-1", a valve "AIR-5"), and the sentence says nothing about AI devices or AI markets | **NotAI** |
| C2 | The same kind of product described as made for AI devices, AI phones, AI data centers or "the AI era" | **Demand** |
| C3 | A supplier of a non-AI input (batteries, memory, power, cooling, components, materials) names AI devices or AI applications as a market, target, opportunity or next step, even with no sales yet and even in the future tense ("we are pursuing edge-AI applications") | **Demand**, not Plan or Generic |
| C4 | A risk to such a supplier's ability to make or deliver products for AI markets | **Demand**, not Risk |
| C5 | The subject presupposes the company's AI ("our use of AI", "our AI capabilities", "our AI tools") and the sentence asserts a threat, dependence or exposure about it ("rely on data that may raise privacy concerns", "may expose us to liability") | **Risk** |
| C6 | A purpose or governance phrase plus a main clause stating AI work now ("To manage the risks of AI, we are developing an AI program under a review board") | **Current**: the main clause decides |
| C7 | "We will continue to use, mature or expand [an AI tool already in use]" | **Current** |
| C8 | Products or services that exist without AI "will be powered by", "will use" or "will add" AI | **Plan** |
| C9 | A claim about AI with no "we", "our" or company product as subject ("AI has been instrumental in …", "AI can help clinicians …") | **Generic** |
| C10 | The company's hardware or software that performs AI computation, applied to an AI workload ("applications using LLMs can use our processor to cut errors") | **Current** (an AI product) |
| C11 | The target starts in the middle of a sentence ("("Acme"), a development-stage …") | Label the sentence joined to `prev` |
| C12 | One item of a list (a patent title, a study, a field of expertise) | Read it with the lead-in: the company's AI patents, models or studies are **Current**; staff "expertise in AI" with no work stated is **Generic** |

## Examples

Read all 46 worked examples in `references/examples.md` before labeling or answering a question. The labeling
pipeline sends them with these instructions, so there you already have them. Three of them:

- "During [YEAR], we deployed a generative AI assistant to approximately 3,000 customer service representatives." → Current, concrete.
- "Growing investment in AI data centers has increased demand for our power transformers and switchgear." → Demand, concrete.
- "Our use of artificial intelligence may expose us to reputational harm or liability." → Risk, not concrete.

## What not to do

- Do not label by section or subheading; the sentence decides.
- Do not reward length or enthusiasm. A long, excited sentence with no stated activity is Generic.
- Do not infer activity the sentence does not state.

## Troubleshooting

**Error: the target is a fragment or a heading** (for example "AI Solutions for [PRODUCT]."). Cause: the parser split a
heading or list item as a sentence. Solution: label what it states; a product or service name with AI and no claim
is Generic. Note "fragment" in `why`.

**Error: the company's name is still visible.** Cause: masking missed a name variant. Solution: label normally and do
not use the name; the pipeline logs these rows so the masking rule can be fixed.

**Error: the target holds several sentences.** Cause: the sentence splitter missed a boundary. Solution: apply the
priority rule to all claims in the target.

**Error: the request is a question, not a sentence record.** Cause: a person is asking about a label. Solution: use
question mode; do not answer with bare JSON.

**Error: the label differs from the top probability, or the probabilities do not sum to 1.** Cause: the output was
generated inconsistently. Solution: the pipeline reruns the row; do not repair it by hand.

**Error: the label does not follow from the owner, timing and kind answers.** Cause: either the three answers or the
label is wrong. Solution: send the row to human review; these rows are the most useful for improving the rules.

**Error: the model refuses or returns no JSON.** Cause: usually a sentence about weapons, security or health that
looks sensitive out of context. Solution: count it, label it by hand, and keep it in the refusal log.

## Files

| File | What it holds | Read it when |
|---|---|---|
| `references/examples.md` | the 46 worked examples | before labeling or answering a question (labeling and question modes) |
| `references/measures.md` | how labels become firm-year variables, the established-method benchmark, the nested forecast tests | building measures (measures mode) |
| `references/validation.md` | human labeling, quality bars, model choice, DSPy/GEPA tuning, calibration, distillation, hindsight checks, tests for this skill | validating, tuning, distilling or testing (validation mode) |
| `references/papers.md` | full citations for the papers behind the benchmark measures, the tuning, the point-in-time check and the regression correction, and where each is used | citing a method or answering where a measure comes from (measures and validation modes) |
| `assets/output_schema.json` | the JSON schema for the output | writing or checking labeling output (Step 5) |
| `scripts/fetch_10k.py` | downloads a 10-K from SEC EDGAR by ticker or CIK | the user has no 10-K file yet (preparing records) |
| `scripts/build_records.py` | turns a 10-K into masked sentence records | preparing records |
| `scripts/company_measures.py` | turns the labels of a 10-K into one row of measures; compares years and peers | calculating measures (measures mode) |
| `scripts/tenk_parse.py`, `scripts/positioned_html.py` | HTML to text, Items 1/1A/7, sentence splitting, the AI dictionary | used by build_records.py; read only to explain or change how sentences are found |

# Are the company measures right?

Run 2026-12-28 on the 50 test 10-Ks. No model was called: this test reuses the stored labels. For each 10-K, `company_measures.py`
calculated the measures from the judge's labels and from each of three Sonnet 5.5 (high effort) runs, with and without the
skill. The **error** is the average distance from the judge's number, as a percentage of the judge's average for that
measure. The **order** is the rank correlation with the judge across companies (1 = the same order).

| Measure | 10-Ks above zero | Error with | Error without | Too high or low, with | Without | Order with | Order without |
|---|---|---|---|---|---|---|---|
| `ai_talk` | 33 of 50 | **1%** | 4% | -1% | -4% | 1.00 | 1.00 |
| `aicur` | 28 of 50 | **6%** | 14% | +2% | -8% | 0.99 | 0.98 |
| `airisk` | 39 of 50 | **5%** | 15% | -4% | -13% | 0.99 | 0.98 |
| `aidem` | 9 of 50 | **8%** | 62% | +4% | +24% | 0.87 | 0.68 |
| `aiplan` | 16 of 50 | **31%** | 134% | +22% | +133% | 0.84 | 0.84 |
| `aicur_conc` | 25 of 50 | 12% | - | +3% | - | 0.96 | - |
| `aisell` | 16 of 50 | 14% | - | -8% | - | 0.97 | - |
| `aiuse` | 12 of 50 | 21% | - | +7% | - | 0.92 | - |
| `substance_share` | 24 of 33 | 13% | - | -1% | - | 0.96 | - |
| `product_share` | 16 of 25 | 7% | - | -2% | - | 0.99 | - |

The last five measures need the kind and the concrete flag, which the no-skill prompt did not ask for. So this test cannot
compare them; it does not show that Sonnet would get them wrong.

## What it shows

- **The skill's numbers are closer to the judge's** on all five measures that can be compared. The 95% interval for the
  error saved, resampling whole 10-Ks, is above zero for each. The same holds on the 45 10-Ks that version 0.6 was not tuned on.
- **The level gains more than the order.** For `aicur` and `airisk`, both setups put the companies in nearly the same order.
  Without the skill, planned AI comes out more than twice as high as the judge's number.
- **Counting AI sentences is not enough.** The number of AI sentences per word orders companies like the judge's `aicur`
  (0.87), but says little about `aiuse` (0.40) and nothing about `airisk` (-0.02), `substance_share` (-0.13) or
  `product_share` (0.05).
- **`aiplan` and `aiuse` are the weakest** with the skill. Few 10-Ks have any, so a sentence or two moves them.

## Limits

- The judge is Claude Opus 5.5, follows the skill's own rules and saw answers made with the skill. This favors the skill. Nothing
  here is checked against human labels.
- Few 10-Ks are above zero on some measures, only 9 for `aidem`, so those results rest on a few companies.
- 10-Ks with one or two unclear sentences can be far off. The largest `aicur` miss is Oculus 2021, with 0.66 from the judge
  and about 2.2 from Sonnet with the skill, because of an unclear partnership sentence and two bare list items.
- Two of the 150 runs with the skill (DarioHealth) lost sentences because of changed ids. They are left out here, and
  `company_measures.py` refuses such runs, so they would have to be labeled again. No run without the skill had this problem.
- This tests whether the numbers match what the 10-Ks say, not whether they predict anything.

To rerun: `python scripts/measures_eval.py measures_results.json` from `evals/`. Word counts and accession numbers are in `words.json`.

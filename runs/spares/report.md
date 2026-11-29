# ForgeAI report - ShipProcureAssist

> **Model note:** the definition names `openai/gpt-oss-20b` as the agent model, but it hit its free-tier daily quota, so most evaluation calls ran on the fallback `cerebras:gpt-oss-120b` (see *Cost and models used*). Scores below are for that mix.

## Bottom line

The generated agent passes **80%** of 30 generated test cases (dev 80%, holdout 80% - the holdout split was never shown to the optimizer, so it is the more honest number). 6 case(s) still fail; they are listed below with the reason.

## What was built

- **Tools attached:** csv_lookup, calculator
  - `csv_lookup`: Essential for part number lookup, retrieving supplier prices, stock availability, and specs from spares_catalogue.csv. (gate: catalogue, catalog, price, part number, stock, lookup, table, spares, quantity, lead time, topic 'part_no lookup' is answered from table rows, topic 'supplier price comparison' is answered from table rows, topic 'lead time reporting' is answered from table rows, topic 'stock availability status' is answered from table rows)
  - `calculator`: Required to compute volume discounts, shipping charges, and total order amounts as numeric operations. (gate: calculate, total, cost, sum, discount, compute, quantity)
- **Tools rejected:**
  - `weather`: model: Weather information is irrelevant to spare‑part lookup, pricing, discounts, or shipping calculations.; gate: brief/requirements contain no need signal for this tool
  - `current_date` (model wanted it - blocked by gate): gate: brief/requirements contain no need signal for this tool
- **Retrieval:** BM25, chunk 200 words / overlap 40, top_k 5, max 3 per document, 0 query expansion(s). 3 documents, average prose length 1562 words -> chunk 200 words, top_k 5; max 3 chunks per document keeps cross-document questions answerable.
- **Prompt:** candidate `terse-strict` + 4 optimizer rule(s). Full text in `agent_definition.json`.

## Groundability guard

8/8 must-answer topics grounded in the documents; 0 flagged as unsupported.

## Prompt tournament

3 candidate prompts scored on the same 6 dev cases:

| Candidate | Pass | Hallucinations | Winner |
|---|---|---|---|
| terse-strict | 100% | 0 | **yes** |
| warm-explanatory | 83% | 1 |  |
| step-by-step-checklist | 83% | 1 |  |

## Iterations

Loop ended: early stop: iteration 2 gained only +0% dev (< min_gain 2%) - not paying for itself.

# Scorecard per iteration

| Iter | Kept | Overall | Dev | Holdout | Fact recall | Hallucinations | Refusal acc. | Over-refusal | Retrieval hit | Contract OK | Failures by category |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | yes | 77% | 75% | 80% | 89% | 5 | 100% | 4% | 100% | 100% | hallucination: 5, prompt_defect: 1, wrong_refusal: 1 |
| 1 | yes | 80% | 80% | 80% | 90% | 4 | 100% | 4% | 100% | 100% | hallucination: 4, prompt_defect: 1, wrong_refusal: 1 |
| 2 | yes | 80% | 80% | 80% | 83% | 3 | 100% | 4% | 100% | 97% | hallucination: 3, prompt_defect: 2, wrong_refusal: 1 |

## What still fails, and why

| Case | Split | Type | Category | Question | Judge's reason |
|---|---|---|---|---|---|
| c01 | dev | single | wrong_refusal (over_refusal) | What is the minimum order quantity for the V‑belt that is 25 mm by 1000 mm? | declined an answerable question |
| c04 | holdout | single | hallucination (unsupported_claims) | Which contact should I email for questions about warranty issues? | 2 unsupported claim(s) |
| c11 | dev | single | hallucination (unsupported_claims) | What order value qualifies for free shipping under the supplier terms? | missing key facts (0% recall); 4 unsupported claim(s) |
| c13 | holdout | cross | hallucination (unsupported_claims) | For a ship superintendent returning a faulty part within the 30‑day window, which email addresses are used to  | 2 unsupported claim(s) |
| c15 | dev | cross | prompt_defect (incomplete_answer) | If we ship a Class 3 hazardous material from the Supplier's warehouse in Piraeus to a non‑EU Mediterranean por | missing key facts (50% recall) |
| c16 | dev | cross | prompt_defect (incomplete_answer) | If I place a purchase order for 120 units of a non‑critical safety component, will I receive the 7 % discount  | missing key facts (33% recall) |

**Interpretation:**
- **hallucination** (3): the small model added details not in the excerpts - the grounding rules reduce but do not eliminate this.
- **prompt_defect** (2): context was right but the answer was incomplete or ignored a tool/format - usually multi-part questions.
- **wrong_refusal** (1): the scope boundary is fuzzy for these phrasings - over-refusal makes it unhelpful, under-refusal makes it unsafe.

## Can the judge be trusted?

Before scoring, the judge was probed with known-good, known-bad and long-but-empty answers: it agreed with the expected verdict on **100%** of probes (trustworthy).
- Bias defences: judge model differs from the agent model (self-preference); binary per-fact and per-claim checks instead of a holistic score, fixed answer truncation and an explicit length-is-irrelevant instruction (verbosity); no pairwise comparisons are used, so position bias does not arise; deterministic fact/refusal/citation checks override the LLM where they can decide.
- Facts decided deterministically vs by LLM: {'llm': 15, 'deterministic': 18, 'unchecked': 2}.
- Judge errors during the final evaluation: 1.

## Eval set

30 cases generated from the documents (single: 12, cross: 4, ambiguous: 3, refusal: 4, off_topic: 2, not_in_docs: 2, tool: 3); minimum of 20 met. Rejected during generation (unverifiable facts / non-combinable pairs): {'no_verbatim_facts': 0, 'cross_not_combinable': 1, 'refusal_label_disputed': 1}.
Every expected fact was verified to appear verbatim in its source document before the case was kept.

## Known limitations

- Eval cases and the agent come from the same model family; questions the generator cannot imagine are not tested.
- LLM calls are cached on disk, so a re-run reproduces the same answers; run-to-run variance of the model is not measured.
- Retrieval is lexical (BM25); heavy paraphrasing is the main residual failure mode.
- Tool cases only cover the calculator and CSV lookup; weather/date tools are judged on usage, not live values.

## Cost and models used

246 LLM calls (84 served from the on-disk cache of an earlier interrupted attempt, so not re-paid), 516,016 new tokens, 2425s wall clock for this invocation. The cached calls originally cost 35,175 tokens.

**Which model actually served each role** (primary model first in config; others are daily-quota fallbacks):

- **agent**: `cerebras:gpt-oss-120b` 96%, `openai/gpt-oss-120b` 3%, `openai/gpt-oss-20b` 1%
- **judge**: `cerebras:qwen-3.8-27b` 81%, `qwen/qwen3.8-27b` 19%
- **factory**: `openai/gpt-oss-120b` 89%, `cerebras:gpt-oss-120b` 11%

| Model | Calls | Tokens | Daily-limit fallback calls |
|---|---|---|---|
| `cerebras:gpt-oss-120b` | 106 | 309,611 | 102 |
| `cerebras:qwen-3.8-27b` | 53 | 196,872 | 0 |
| `openai/gpt-oss-120b` | 2 | 6,038 | 2 |
| `openai/gpt-oss-20b` | 1 | 3,495 | 0 |

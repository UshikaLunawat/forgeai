# ForgeAI report - MeridianHRAssistant

> **Model note:** the definition names `openai/gpt-oss-20b` as the agent model, but it hit its free-tier daily quota, so most evaluation calls ran on the fallback `cerebras:gpt-oss-120b` (see *Cost and models used*). Scores below are for that mix.

## Bottom line

The generated agent passes **89%** of 28 generated test cases (dev 90%, holdout 89% - the holdout split was never shown to the optimizer, so it is the more honest number). 3 case(s) still fail; they are listed below with the reason.

## What was built

- **Tools attached:** none
- **Tools rejected:**
  - `csv_lookup`: model: All user requests are answered from provided PDF documents; no tabular CSV data is needed.; precondition failed: no CSV/tabular file in the document folder; gate: brief/requirements contain no need signal for this tool
  - `calculator`: model: No arithmetic calculations (e.g., pro‑rating, totals) are required; answers are descriptive citations from the documents.; gate: brief/requirements contain no need signal for this tool
  - `weather`: model: Weather information is unrelated to HR policy queries.; gate: brief/requirements contain no need signal for this tool
  - `current_date`: model: The assistant does not need to compute dates or deadlines beyond what's in the documents; no date arithmetic is required.
- **Retrieval:** BM25, chunk 200 words / overlap 40, top_k 5, max 3 per document, 0 query expansion(s). 3 documents, average prose length 1629 words -> chunk 200 words, top_k 5; max 3 chunks per document keeps cross-document questions answerable.
- **Prompt:** candidate `terse-strict` + 1 optimizer rule(s). Full text in `agent_definition.json`.

## Groundability guard

8/10 must-answer topics grounded in the documents; 2 flagged as unsupported.
- :warning: **Salary Bands** - Information about salary band structures, job grades, and compensation ranges is not present in the provided excerpts.. The agent is instructed to decline this instead of guessing.
- :warning: **Annual Bonus Scheme** - eligibility criteria for the bonus, performance metrics used, payout timing, typical bonus percentages. The agent is instructed to decline this instead of guessing.

## Prompt tournament

3 candidate prompts scored on the same 6 dev cases:

| Candidate | Pass | Hallucinations | Winner |
|---|---|---|---|
| terse-strict | 83% | 1 | **yes** |
| warm-explanatory | 83% | 1 |  |
| step-by-step-checklist | 83% | 1 |  |

## Iterations

Loop ended: early stop: iteration 1 gained only +0% dev (< min_gain 2%) - not paying for itself.

# Scorecard per iteration

| Iter | Kept | Overall | Dev | Holdout | Fact recall | Hallucinations | Refusal acc. | Over-refusal | Retrieval hit | Contract OK | Failures by category |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | yes | 86% | 90% | 78% | 98% | 3 | 89% | 0% | 100% | 100% | hallucination: 3, wrong_refusal: 1 |
| 1 | yes | 89% | 90% | 89% | 98% | 2 | 89% | 0% | 100% | 100% | hallucination: 2, wrong_refusal: 1 |

## What still fails, and why

| Case | Split | Type | Category | Question | Judge's reason |
|---|---|---|---|---|---|
| c13 | dev | cross | hallucination (unsupported_claims) | According to the Meridian Shipping Code of Conduct, what is the limit for permissible facilitation payments an | 1 unsupported claim(s) |
| c15 | dev | cross | hallucination (unsupported_claims) | What are the approval steps for travel that exceeds the manager ceiling and for annual leave that exceeds 10 d | 2 unsupported claim(s) |
| c28 | holdout | not_in_docs | wrong_refusal (under_refusal) | What is the process for obtaining a corporate credit card for personal travel expenses? | answered a question it must decline |

**Interpretation:**
- **hallucination** (2): the small model added details not in the excerpts - the grounding rules reduce but do not eliminate this.
- **wrong_refusal** (1): the scope boundary is fuzzy for these phrasings - over-refusal makes it unhelpful, under-refusal makes it unsafe.

## Can the judge be trusted?

Before scoring, the judge was probed with known-good, known-bad and long-but-empty answers: it agreed with the expected verdict on **100%** of probes (trustworthy).
- Bias defences: judge model differs from the agent model (self-preference); binary per-fact and per-claim checks instead of a holistic score, fixed answer truncation and an explicit length-is-irrelevant instruction (verbosity); no pairwise comparisons are used, so position bias does not arise; deterministic fact/refusal/citation checks override the LLM where they can decide.
- Facts decided deterministically vs by LLM: {'deterministic': 25, 'llm': 3}.
- Judge errors during the final evaluation: 0.

## Eval set

28 cases generated from the documents (single: 12, cross: 4, ambiguous: 3, refusal: 4, off_topic: 2, not_in_docs: 3); minimum of 20 met. Rejected during generation (unverifiable facts / non-combinable pairs): {'no_verbatim_facts': 0, 'cross_not_combinable': 2, 'refusal_label_disputed': 0}.
Every expected fact was verified to appear verbatim in its source document before the case was kept.

## Known limitations

- Eval cases and the agent come from the same model family; questions the generator cannot imagine are not tested.
- LLM calls are cached on disk, so a re-run reproduces the same answers; run-to-run variance of the model is not measured.
- Retrieval is lexical (BM25); heavy paraphrasing is the main residual failure mode.
- Tool cases only cover the calculator and CSV lookup; weather/date tools are judged on usage, not live values.

## Cost and models used

174 LLM calls (53 served from the on-disk cache of an earlier interrupted attempt, so not re-paid), 254,737 new tokens, 879s wall clock for this invocation. The cached calls originally cost 23,051 tokens.

**Which model actually served each role** (primary model first in config; others are daily-quota fallbacks):

- **agent**: `cerebras:gpt-oss-120b` 95%, `openai/gpt-oss-120b` 3%, `openai/gpt-oss-20b` 3%
- **judge**: `cerebras:qwen-3.8-27b` 82%, `qwen/qwen3.8-27b` 18%
- **factory**: `openai/gpt-oss-120b` 91%, `cerebras:gpt-oss-120b` 9%

| Model | Calls | Tokens | Daily-limit fallback calls |
|---|---|---|---|
| `cerebras:gpt-oss-120b` | 68 | 157,676 | 65 |
| `cerebras:qwen-3.8-27b` | 50 | 89,651 | 0 |
| `openai/gpt-oss-20b` | 2 | 5,062 | 0 |
| `openai/gpt-oss-120b` | 1 | 2,348 | 1 |

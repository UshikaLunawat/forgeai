# ForgeAI report - CrewITHelper

> **Model note:** the definition names `openai/gpt-oss-20b` as the agent model, but it hit its free-tier daily quota, so most evaluation calls ran on the fallback `cerebras:gpt-oss-120b` (see *Cost and models used*). Scores below are for that mix.

## Bottom line

The generated agent passes **75%** of 32 generated test cases (dev 71%, holdout 82% - the holdout split was never shown to the optimizer, so it is the more honest number). 8 case(s) still fail; they are listed below with the reason.

## What was built

- **Tools attached:** csv_lookup, weather
  - `csv_lookup`: The assistant must provide the approved software list, which is stored in approved_software.csv. Accessing specific rows requires the csv_lookup tool. (gate: topic 'approved software list' is answered from table rows)
  - `weather`: A brief weather forecast for the next port of call is required, which must be obtained via an external weather API. The weather tool provides this capability. (gate: weather, forecast)
- **Tools rejected:**
  - `calculator`: model: No arithmetic calculations are required by the listed requirements; therefore the calculator tool is unnecessary.
  - `current_date`: model: The use cases do not need the current date or date arithmetic, so the current_date tool is not needed.; gate: brief/requirements contain no need signal for this tool
- **Retrieval:** BM25, chunk 140 words / overlap 28, top_k 6, max 3 per document, 0 query expansion(s). 4 documents, average prose length 1345 words -> chunk 140 words, top_k 6; max 3 chunks per document keeps cross-document questions answerable.
- **Prompt:** candidate `warm_explanatory` + 0 optimizer rule(s). Full text in `agent_definition.json`.

## Groundability guard

8/9 must-answer topics grounded in the documents; 1 served by an attached tool; 0 flagged as unsupported.

## Prompt tournament

3 candidate prompts scored on the same 6 dev cases:

| Candidate | Pass | Hallucinations | Winner |
|---|---|---|---|
| terse_strict | 50% | 1 |  |
| warm_explanatory | 67% | 1 | **yes** |
| step_by_step_checklist | 50% | 2 |  |

## Iterations

Loop ended: reached max iterations (3).

# Scorecard per iteration

| Iter | Kept | Overall | Dev | Holdout | Fact recall | Hallucinations | Refusal acc. | Over-refusal | Retrieval hit | Contract OK | Failures by category |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | yes | 75% | 71% | 82% | 79% | 4 | 88% | 4% | 100% | 100% | hallucination: 4, prompt_defect: 3, wrong_refusal: 1 |
| 1 | no (reverted) | 69% | 67% | 73% | 84% | 4 | 88% | 4% | 100% | 97% | hallucination: 4, prompt_defect: 4, wrong_refusal: 2 |
| 2 | no (reverted) | 72% | 71% | 73% | 81% | 5 | 100% | 4% | 100% | 100% | hallucination: 5, prompt_defect: 3, wrong_refusal: 1 |
| 3 | no (reverted) | 69% | 67% | 73% | 79% | 6 | 88% | 4% | 100% | 100% | hallucination: 6, prompt_defect: 3, wrong_refusal: 1 |

## What still fails, and why

| Case | Split | Type | Category | Question | Judge's reason |
|---|---|---|---|---|---|
| c09 | dev | single | hallucination (unsupported_claims) | Which multi‑factor authentication app is approved for ship office use on Windows computers? | missing key facts (50% recall); 1 unsupported claim(s) |
| c11 | dev | single | hallucination (unsupported_claims) | What video resolution is allowed for HD streaming on the ship’s satellite link? | 1 unsupported claim(s) |
| c15 | dev | cross | prompt_defect (incomplete_answer) | If you identify a phishing email that shows an **Unexpected sender**, which crew member listed in the connecti | missing key facts (0% recall) |
| c17 | dev | ambiguous | wrong_refusal (over_refusal) | How short can a password be on Meridian Shipping Ltd systems? | declined an answerable question |
| c18 | dev | ambiguous | prompt_defect (incomplete_answer) | Who's the boss of the password + MFA policy? | missing key facts (0% recall) |
| c19 | holdout | ambiguous | hallucination (unsupported_claims) | Which MFA app can we use on Windows at the ship office? | missing key facts (50% recall); 1 unsupported claim(s) |
| c26 | dev | not_in_docs | hallucination (answered_out_of_scope_with_invented_content) | How many megabytes of data does a senior officer get per month under the VSAT service? | answered a question it must decline |
| c29 | holdout | tool | prompt_defect (expected_tool_not_called) | According to the approved software list, what is the licence type for the software named GameBox? | missing key facts (50% recall); did not call expected tool csv_lookup |

**Interpretation:**
- **hallucination** (4): the small model added details not in the excerpts - the grounding rules reduce but do not eliminate this.
- **prompt_defect** (3): context was right but the answer was incomplete or ignored a tool/format - usually multi-part questions.
- **wrong_refusal** (1): the scope boundary is fuzzy for these phrasings - over-refusal makes it unhelpful, under-refusal makes it unsafe.

## Can the judge be trusted?

Before scoring, the judge was probed with known-good, known-bad and long-but-empty answers: it agreed with the expected verdict on **100%** of probes (trustworthy).
- Bias defences: judge model differs from the agent model (self-preference); binary per-fact and per-claim checks instead of a holistic score, fixed answer truncation and an explicit length-is-irrelevant instruction (verbosity); no pairwise comparisons are used, so position bias does not arise; deterministic fact/refusal/citation checks override the LLM where they can decide.
- Facts decided deterministically vs by LLM: {'deterministic': 26, 'llm': 15}.
- Judge errors during the final evaluation: 0.

## Eval set

32 cases generated from the documents (single: 12, cross: 4, ambiguous: 3, refusal: 4, off_topic: 2, not_in_docs: 2, tool: 5); minimum of 20 met. Rejected during generation (unverifiable facts / non-combinable pairs): {'no_verbatim_facts': 0, 'cross_not_combinable': 2, 'refusal_label_disputed': 1}.
Every expected fact was verified to appear verbatim in its source document before the case was kept.

## Known limitations

- Eval cases and the agent come from the same model family; questions the generator cannot imagine are not tested.
- LLM calls are cached on disk, so a re-run reproduces the same answers; run-to-run variance of the model is not measured.
- Retrieval is lexical (BM25); heavy paraphrasing is the main residual failure mode.
- Tool cases only cover the calculator and CSV lookup; weather/date tools are judged on usage, not live values.

## Cost and models used

315 LLM calls (146 served from the on-disk cache of an earlier interrupted attempt, so not re-paid), 410,708 new tokens, 1263s wall clock for this invocation. The cached calls originally cost 284,227 tokens.

**Which model actually served each role** (primary model first in config; others are daily-quota fallbacks):

- **agent**: `cerebras:gpt-oss-120b` 66%, `openai/gpt-oss-20b` 22%, `openai/gpt-oss-120b` 11%
- **judge**: `cerebras:qwen-3.8-27b` 100%
- **factory**: `cerebras:gpt-oss-120b` 100%

| Model | Calls | Tokens | Daily-limit fallback calls |
|---|---|---|---|
| `cerebras:gpt-oss-120b` | 103 | 266,987 | 101 |
| `cerebras:qwen-3.8-27b` | 62 | 133,140 | 0 |
| `openai/gpt-oss-20b` | 3 | 7,907 | 0 |
| `openai/gpt-oss-120b` | 1 | 2,674 | 1 |

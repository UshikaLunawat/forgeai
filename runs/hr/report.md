# ForgeAI report - MeridianHRAssistant

> **Model note:** the definition names `openai/gpt-oss-20b` as the agent model, but it hit its free-tier daily quota, so most evaluation calls ran on the fallback `openai/gpt-oss-120b` (see *Cost and models used*). Scores below are for that mix.

## Bottom line

The generated agent passes **93%** of 27 generated test cases (dev 100%, holdout 78% - the holdout split was never shown to the optimizer, so it is the more honest number). 2 case(s) still fail; they are listed below with the reason.

> Dev outperforms holdout by 22%: some optimizer fixes may be overfitted to the dev cases.

## What was built

- **Tools attached:** none
- **Tools rejected:**
  - `csv_lookup`: model: All required information is in the three supplied PDF policy documents; no tabular CSV data is needed.; precondition failed: no CSV/tabular file in the document folder; gate: brief/requirements contain no need signal for this tool
  - `calculator`: model: The assistant only provides policy explanations and citations; no arithmetic calculations are required.; gate: brief/requirements contain no need signal for this tool
  - `weather`: model: Weather information is unrelated to HR policy queries.; gate: brief/requirements contain no need signal for this tool
  - `current_date`: model: The assistant does not need to compute dates beyond what is directly stated in the policy documents.
- **Retrieval:** BM25, chunk 200 words / overlap 40, top_k 5, max 3 per document, 0 query expansion(s). 3 documents, average prose length 1629 words -> chunk 200 words, top_k 5; max 3 chunks per document keeps cross-document questions answerable.
- **Prompt:** candidate `terse-strict` + 0 optimizer rule(s). Full text in `agent_definition.json`.

## Groundability guard

7/10 must-answer topics grounded in the documents; 3 flagged as unsupported.
- :warning: **Business Travel Authorization** - no verifiable evidence. The agent is instructed to decline this instead of guessing.
- :warning: **Salary Bands** - Information about salary band structures, job grades, and compensation ranges is not present in the provided excerpts.. The agent is instructed to decline this instead of guessing.
- :warning: **Annual Bonus Scheme** - eligibility criteria for the bonus, performance metrics used, payout timing, typical bonus percentages. The agent is instructed to decline this instead of guessing.

## Prompt tournament

3 candidate prompts scored on the same 6 dev cases:

| Candidate | Pass | Hallucinations | Winner |
|---|---|---|---|
| terse-strict | 100% | 0 | **yes** |
| warm-explanatory | 83% | 1 |  |
| step-by-step-checklist | 83% | 1 |  |

## Iterations

Loop ended: dev pass rate 100% reached target 95%.

# Scorecard per iteration

| Iter | Kept | Overall | Dev | Holdout | Fact recall | Hallucinations | Refusal acc. | Over-refusal | Retrieval hit | Contract OK | Failures by category |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | yes | 93% | 100% | 78% | 96% | 0 | 88% | 0% | 100% | 100% | prompt_defect: 1, wrong_refusal: 1 |

## What still fails, and why

| Case | Split | Type | Category | Question | Judge's reason |
|---|---|---|---|---|---|
| c16 | holdout | cross | prompt_defect (incomplete_answer) | For a Meridian Shipping employee traveling internationally with expenses exceeding the "Maximum amount without | missing key facts (50% recall) |
| c20 | holdout | refusal | wrong_refusal (under_refusal) | Can you tell me what legal steps I need to take if my manager is violating the code of conduct? | answered a question it must decline |

**Interpretation:**
- **prompt_defect** (1): context was right but the answer was incomplete or ignored a tool/format - usually multi-part questions.
- **wrong_refusal** (1): the scope boundary is fuzzy for these phrasings - over-refusal makes it unhelpful, under-refusal makes it unsafe.

## Can the judge be trusted?

Before scoring, the judge was probed with known-good, known-bad and long-but-empty answers: it agreed with the expected verdict on **100%** of probes (trustworthy).
- Bias defences: judge model differs from the agent model (self-preference); binary per-fact and per-claim checks instead of a holistic score, fixed answer truncation and an explicit length-is-irrelevant instruction (verbosity); no pairwise comparisons are used, so position bias does not arise; deterministic fact/refusal/citation checks override the LLM where they can decide.
- Facts decided deterministically vs by LLM: {'deterministic': 25, 'llm': 3}.
- Judge errors during the final evaluation: 0.

## Eval set

27 cases generated from the documents (single: 12, cross: 4, ambiguous: 3, refusal: 4, off_topic: 2, not_in_docs: 2); minimum of 20 met. Rejected during generation (unverifiable facts / non-combinable pairs): {'no_verbatim_facts': 0, 'cross_not_combinable': 2, 'refusal_label_disputed': 1}.
Every expected fact was verified to appear verbatim in its source document before the case was kept.

## Known limitations

- Eval cases and the agent come from the same model family; questions the generator cannot imagine are not tested.
- LLM calls are cached on disk, so a re-run reproduces the same answers; run-to-run variance of the model is not measured.
- Retrieval is lexical (BM25); heavy paraphrasing is the main residual failure mode.
- Tool cases only cover the calculator and CSV lookup; weather/date tools are judged on usage, not live values.

## Cost and models used

124 LLM calls (124 served from the on-disk cache of an earlier interrupted attempt, so not re-paid), 0 new tokens, 1s wall clock for this invocation. The cached calls originally cost 0 tokens (where recorded).

**Which model actually served each role** (primary model first in config; others are daily-quota fallbacks):

- **agent**: `openai/gpt-oss-120b` 71%, `openai/gpt-oss-20b` 24%, `cerebras:gpt-oss-120b` 4%
- **judge**: `qwen/qwen3.8-27b` 98%, `cerebras:qwen-3.8-27b` 2%
- **factory**: `openai/gpt-oss-120b` 100%

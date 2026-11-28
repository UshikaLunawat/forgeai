# ForgeAI - the agent that builds agents

**Live demo:** https://forgeai-production-64e05d04.up.railway.app - browse both demo runs, chat with the
generated agents, and (with the reviewer access code) build a new agent from your own brief and documents.

Give ForgeAI a one-paragraph brief and a folder of documents. Unattended, it:

1. **interviews** the requester (max 5 questions) and writes a structured requirements document,
2. **checks groundability** - flags anything the brief asks for that the documents cannot support,
3. **generates a declarative agent** - system prompt, retrieval config, tools, output contract,
4. **generates its own eval set** (>= 20 cases) from the documents,
5. **judges** the agent case by case (deterministic checks first, a different-model LLM judge second),
6. **diagnoses and fixes** failures with targeted edits - max 3 iterations, every change logged,
7. ships the agent with a **scorecard per iteration and an honest report** of what still fails and why.

Every stage runs on small open models (Groq: `openai/gpt-oss-120b` as worker/agent,
`qwen/qwen3.8-27b` as judge). The design principle is *distrust the pipeline*: every LLM output that
matters is checked by something that is not an LLM.

```
brief + docs
   |
   v
[intake] --> [groundability guard] --> requirements.json/.md  (human checkpoint in CLI mode)
   |
   +--> [tool selection: LLM proposal AND deterministic gate]
   +--> [eval generator: facts verified verbatim, dev/holdout split] --> evalset.json
   +--> [judge canaries: is the judge itself reliable?]
   v
[prompt tournament: N candidate prompts, eval picks winner]
   v
[evaluate] -> [critic: classify failures] -> [optimizer: one targeted fix per category] -> re-evaluate
   ^__________________ keep if dev improves, else revert; max 3 iterations; budget-aware ______|
   v
agent_definition.json + scorecard.md + changelog.md + report.md      -->  forgeai chat <run>
```

## Quick start

```powershell
pip install -e ".[demo,ui,dev]"
[Environment]::SetEnvironmentVariable('GROQ_API_KEY', '<key>', 'User')   # new terminal afterwards
python -m forgeai doctor                                                   # checks both models

# build (interactive interview + requirements approval)
python -m forgeai build --brief "I need an assistant that ..." --docs path\to\docs --out runs\my-agent

# build unattended (what the review runs)
python -m forgeai build --brief brief.txt --docs path\to\docs --out runs\my-agent --unattended

# talk to any produced agent
python -m forgeai chat runs\my-agent
python -m forgeai chat runs\my-agent -q "How many days of annual leave do I get?"

# documents changed: rebuild and re-run the OLD eval set
python -m forgeai regress --old-run runs\hr --docs path\to\new_docs --out runs\hr-v2

# web UI (factory + chat + reports)
streamlit run app.py
```

**Hosting:** the live demo runs on Railway (`railway.json`: Streamlit on `$PORT`, health check
`/_stcore/health`). Environment variables: `GROQ_API_KEY`, and `FORGEAI_ACCESS_CODE` to lock the Build page.
The same app also deploys unchanged to Streamlit Community Cloud (secrets with the same names).

Other backends: `ANTHROPIC_API_KEY` (Claude via the official SDK) or `CLAUDE_CODE_OAUTH_TOKEN`
(Claude Code CLI) are auto-detected; models per backend live in `config.yaml`.

## How each requirement is met

| # | Requirement | Where | How it avoids trusting the model |
|---|---|---|---|
| 1 | Intake interviewer | `forgeai/intake.py`, `prompts/intake_*.md` | Questions hard-capped at 5; unattended defaults are recorded as explicit assumptions |
| 2 | Groundability guard | `forgeai/groundability.py` | The model must quote evidence; quotes are verified verbatim. "Supported" without a findable quote is downgraded. Unsupported topics become explicit decline rules |
| 3 | Agent generator | `forgeai/generator.py` | Tools need LLM justification **and** a deterministic gate (preconditions such as "a CSV exists" + need signals in the brief). Prompt is built from named sections so fixes stay targeted |
| 4 | Eval generator | `forgeai/evalgen.py`, `prompts/evalgen_*.md` | Every key fact must appear verbatim in its source chunk; calculator answers are computed, not trusted; duplicates dropped; 30% holdout never shown to the optimizer |
| 5 | Judge | `forgeai/judge.py`, `prompts/judge.md` | Deterministic refusal/fact/citation/tool checks first and authoritative; LLM judge is a different model (self-preference), does binary per-fact/per-claim checks on a truncated answer with "length is irrelevant" (verbosity), no pairwise comparisons (position bias); canary probes measure judge reliability each run |
| 6 | Critic-optimizer loop | `forgeai/critic.py`, `forgeai/optimizer.py` | Deterministic categories (retrieval miss / prompt defect / hallucination / wrong refusal); one targeted fix per category; leak guard rejects rules containing test facts; accept only if dev improves, else revert; max 3 iterations; all changes logged with diff and before/after |
| 7 | Honest reporting | `forgeai/report.py` | Reports holdout separately, flags 100% as suspicious, flags dev>>holdout overfitting, lists every remaining failure with its category and judge reason |
| 8 | Runnable product | `forgeai/runner.py`, `forgeai chat`, `app.py` | Generic runtime loads any `agent_definition.json` + its `knowledge/`; output contract validated, invented citations flagged |
| 9 | Two demonstrations | `runs/hr`, `runs/spares` | Complete artifacts committed (see below) |

### Stretch goals implemented
- **Prompt tournament** - 3 candidate prompts scored on the same dev sample; comparison in `tournament.json` and the report.
- **Budget enforcement** - token/time budget (`--budget-tokens`, `--budget-seconds`); the loop stops early when another iteration would exceed it or when an iteration gains less than `min_gain`.
- **Human checkpoint** - in interactive mode the requester approves or edits `requirements.json` before generation.
- **Regression mode** - `forgeai regress` re-runs the old eval set against the regenerated agent; tests whose facts vanished from the new documents are reported as *stale tests*, not regressions.
- **Web UI** - Streamlit app for building, chatting and reading reports (`streamlit run app.py`).

## Run artifacts (per run directory)

| File | Content |
|---|---|
| `brief.txt`, `inventory.json` | input brief, per-document summaries/topics/gaps |
| `requirements.json` / `.md` | scope, audience, tone, must-answer, must-refuse, Q&A, assumptions, groundability verdicts and flags |
| `evalset.json` | generated cases with expected source + key facts, provenance, dev/holdout split |
| `judge_canaries.json` | judge reliability probes |
| `tournament.json` | candidate prompts and their scores |
| `iterations/iter_N/` | agent definition + full results for every iteration |
| `scorecards.json`, `scorecard.md` | per-iteration scorecard |
| `changelog.json`, `changelog.md` | every change: what, why, which failures, score before/after, diff, kept/reverted |
| `agent_definition.json`, `knowledge/` | the shipped agent (self-contained) |
| `final_results.json`, `report.md` | final per-case verdicts and the honest report |
| `ledger.json` | tokens, calls and time per stage |

## Demo results

Full artifacts: [`runs/hr/`](runs/hr) and [`runs/spares/`](runs/spares) - start with each `report.md`.

| | HR policy assistant | Ship-spares procurement assistant |
|---|---|---|
| Documents | 3 policy PDFs (leave, travel & expenses, code of conduct) | spares catalogue CSV (50 rows) + 2 supplier-terms PDFs |
| Groundability guard | **flagged 2 traps planted in the brief**: salary bands and the annual bonus scheme are not in the documents -> agent declines them | 8/8 topics grounded, nothing flagged |
| Tools attached | **none** (all 4 rejected, with reasons) | **csv_lookup + calculator**; weather and date rejected |
| Generated eval cases | 28 (single, cross-doc, ambiguous, refusal, off-topic, not-in-docs) | 30 (incl. 3 tool cases) |
| Judge canaries | 100% agreement | 100% agreement |
| Optimizer | hallucination fix kept (dev tie, fewer hallucinations: 3 -> 2); then **early stop** - next iteration would not pay for itself | 3 iterations: 3 fixes kept, 2 reverted; hallucinating cases 6 -> 4 |
| **Final score** | **89% overall (from 86%), 89% holdout** | **77% overall (from 70%), 70% holdout** |

Both reports also say what still fails and why, and flag when dev outperforms holdout (possible
overfitting). A second spares run from the same inputs took a different optimizer path and also
landed at 77% - the reports state that model variance is not measured by a single run.
On Groq's free tier the small agent model (`gpt-oss-20b`) hit its daily token cap, so most agent
calls fell back to `gpt-oss-120b`; each report's *Cost and models used* section shows the exact mix.

## Repository layout

```
forgeai/        the factory (llm, docs, retrieval, tools, intake, groundability, generator,
                evalgen, runner, judge, critic, optimizer, evaluate, report, pipeline, cli)
prompts/        every prompt the factory uses, incl. eval-generation and synthesis prompts
demos/          briefs, synthesized documents, synthesis spec + source markdown
runs/           committed artifacts of the demo runs
scripts/        synthesize_docs.py
tests/          unit tests + an end-to-end pipeline test on a scripted fake model
app.py          Streamlit UI
config.yaml     models, loop limits, budgets, eval sizes
```

## Known limitations
- BM25 retrieval is lexical; paraphrase-heavy questions are the main residual failure (query expansions help, embeddings would help more).
- Eval cases are generated by the same model family as the agent - blind spots can be shared.
- LLM responses are cached on disk (`.forgeai_cache/`) to make interrupted runs resumable; that also means re-runs do not measure model variance.
- Groq free-tier rate limits make a full run take several minutes; the backend backs off and retries on 429s.

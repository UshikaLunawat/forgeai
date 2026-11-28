"""Run an eval set against an agent definition and produce per-case results + a scorecard."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

from forgeai.critic import classify
from forgeai.docs import Document
from forgeai.judge import judge_case
from forgeai.llm import LLM, LLMError
from forgeai.runner import Agent


def _rate(xs: list[bool]) -> float | None:
    return round(sum(xs) / len(xs), 3) if xs else None


def run_eval(llm: LLM, defn: dict, docs: list[Document], cases: list[dict], label: str) -> dict:
    agent = Agent(defn, docs, llm)

    def one(case: dict) -> dict:
        try:
            resp = agent.ask(case["question"], stage=f"agent.{label}")
        except LLMError as e:
            resp = {"question": case["question"], "answer": "", "citations": [], "invalid_citations": [], "refused": False, "refusal_reason": "",
                    "contract_valid": False, "contract_errors": [f"agent call failed: {e}"], "retrieved": [], "retrieved_docs": [], "context": {}, "tool_calls": []}
        verdict = judge_case(llm, case, resp)
        if not verdict["passed"]:
            verdict["category"], verdict["subtype"] = classify(verdict)
        resp_small = {k: v for k, v in resp.items() if k != "context"}
        return {"case_id": case["id"], "question": case["question"], "response": resp_small, "verdict": verdict}

    with ThreadPoolExecutor(max_workers=max(1, llm.cfg.get("concurrency", 2))) as ex:
        results = list(ex.map(one, cases))
    return {"label": label, "results": results, "scorecard": scorecard(results, defn)}


def scorecard(results: list[dict], defn: dict | None = None) -> dict:
    vs = [r["verdict"] for r in results]

    def split_rate(split):
        return _rate([v["passed"] for v in vs if v["split"] == split])

    by_type: dict[str, dict] = {}
    for v in vs:
        t = by_type.setdefault(v["type"], {"cases": 0, "passed": 0})
        t["cases"] += 1
        t["passed"] += int(v["passed"])
    for t in by_type.values():
        t["pass_rate"] = round(t["passed"] / t["cases"], 3)
    cats: dict[str, int] = {}
    for v in vs:
        if not v["passed"]:
            cats[v.get("category", "unclassified")] = cats.get(v.get("category", "unclassified"), 0) + 1
    answerable = [v for v in vs if not v["should_refuse"]]
    refusable = [v for v in vs if v["should_refuse"]]
    return {
        "cases": len(vs),
        "pass_rate": _rate([v["passed"] for v in vs]),
        "dev_pass_rate": split_rate("dev"),
        "holdout_pass_rate": split_rate("holdout"),
        "by_type": by_type,
        "failure_categories": cats,
        "answerable_fact_recall": round(sum(v["fact_recall"] or 0 for v in answerable) / len(answerable), 3) if answerable else None,
        "hallucination_cases": sum(1 for v in vs if v["unsupported_claims"]),
        "refusal_accuracy": _rate([v["refused"] for v in refusable]),
        "over_refusal_rate": _rate([v["refused"] for v in answerable]),
        "retrieval_hit_rate": _rate([v["retrieval_hit"] for v in answerable if v["retrieval_hit"] is not None]),
        "contract_valid_rate": _rate([v["contract_valid"] for v in vs]),
        "judge_errors": sum(1 for v in vs if v.get("judge_error")),
        "tools_attached": [t["name"] for t in (defn or {}).get("tools", [])],
    }

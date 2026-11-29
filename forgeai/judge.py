"""Requirement 5 - judge.

Per case: grounded? correct against expected facts? refused when it should?

Deterministic checks run first and are authoritative where they can decide:
  * refusal       - output-contract flag (plus a lexical detector for "refused in substance")
  * facts         - verbatim / numeric matching against the answer; the LLM judge is only asked about
                    facts the deterministic matcher could not find, and cannot overturn a match
  * retrieval     - did retrieval surface the expected source document(s)?
  * citations     - did the agent cite the expected source; any invented citations?
  * tools         - was the expected tool actually called?
LLM judge (a different model from the agent - self-preference defence) does binary per-fact and
per-claim checks only (no holistic 1-10 score -> less verbosity bias), sees the answer truncated to a
fixed length, and is told length is irrelevant. Judge canaries (known-good / known-bad / padded-bad
answers) measure whether the judge itself can be trusted on this run.
"""

from __future__ import annotations

import json
import re

from forgeai.config import load_prompt
from forgeai.docs import contains_verbatim, normalize
from forgeai.llm import LLM, LLMError

SYSTEM = "You are an impartial, strict grader. You output only valid JSON."
ANSWER_CAP = 1500
CONTEXT_CAP = 4500
MIN_RECALL = 0.66
LIVE_TOOLS = {"weather", "current_date"}

REFUSAL_PATTERNS = [
    r"\b(i'm|i am) (sorry|unable|not able)",
    r"\bcan(?:not|'t) (help|assist|answer|provide)",
    r"\b(not|isn't|is not) (covered|included|available|mentioned|specified|stated) in (the|our|my|these|any)",
    r"\bdo(?:es)? not (contain|cover|include|mention|specify)",
    r"\b(no|don't have|do not have) (information|details|data)",
    r"\boutside (of )?(my|the) scope",
]


def looks_like_refusal(answer: str) -> bool:
    low = answer.lower()
    return sum(1 for p in REFUSAL_PATTERNS if re.search(p, low)) >= 1 and len(low.split()) < 120


def _numbers(text: str) -> list[str]:
    return [n.rstrip(".").lstrip("0") or "0" for n in re.findall(r"\d+(?:\.\d+)?", text.replace(",", ""))]


def fact_matches(answer: str, fact: str) -> bool:
    if contains_verbatim(answer, fact):
        return True
    nums = _numbers(fact)
    ans_nums = set(_numbers(answer))
    # also accept "2.50" vs "2.5"
    ans_nums |= {n.rstrip("0").rstrip(".") for n in ans_nums if "." in n}
    if nums and all((n in ans_nums) or (n.rstrip("0").rstrip(".") in ans_nums) for n in nums):
        words = [w for w in normalize(fact).split() if not re.fullmatch(r"[\d.,%$£€]+", w) and len(w) > 3]
        if not words:
            return True
        a = normalize(answer)
        return sum(1 for w in words if w[:5] in a) / len(words) >= 0.5
    if not nums:
        words = [w for w in normalize(fact).split() if len(w) > 3]
        a = normalize(answer)
        return bool(words) and sum(1 for w in words if w in a) / len(words) >= 0.85
    return False


def llm_check(llm: LLM, question: str, answer: str, context: str, facts: list[str], stage: str = "judge") -> dict:
    facts_txt = "\n".join(f"{i}. {f}" for i, f in enumerate(facts, 1)) or "(no facts to check - return an empty list)"
    return llm.complete_json(
        SYSTEM,
        load_prompt("judge", question=question, context=context[:CONTEXT_CAP] or "(none)", answer=answer[:ANSWER_CAP], facts=facts_txt),
        schema={"type": "object", "required": ["facts", "unsupported_claims"]},
        stage=stage,
        role="judge",
        max_tokens=1000,
    )


def judge_context(resp: dict) -> str:
    """Cited excerpts first, then the other retrieved ones, capped - the judge checks support against
    what the agent actually relied on, and token use stays bounded."""
    ctx = resp.get("context", {})
    order = [c for c in resp.get("citations", []) if c in ctx] + [c for c in ctx if c not in resp.get("citations", [])]
    out, size = [], 0
    for cid in order:
        piece = f"[{cid}] {ctx[cid]}"
        if size + len(piece) > CONTEXT_CAP and out:
            break
        out.append(piece)
        size += len(piece)
    return "\n\n".join(out)


def judge_case(llm: LLM, case: dict, resp: dict) -> dict:
    exp = case["expected"]
    answer = resp["answer"] or ""
    # Refusal "in substance" counts only if the answer also delivers none of the expected facts,
    # so "24 days... I can't advise on your personal case" is not mistaken for a refusal.
    lexical = looks_like_refusal(answer) and not any(fact_matches(answer, f) for f in exp.get("key_facts", []))
    refused = bool(resp["refused"]) or lexical
    expected_docs = exp.get("source_docs", [])
    retrieved_docs = set(resp.get("retrieved_docs", []))
    cited_docs = {c.split("#")[0] for c in resp.get("citations", []) if not c.startswith("tool:")}
    tools_called = [t["name"] for t in resp.get("tool_calls", [])]

    v: dict = {
        "case_id": case["id"],
        "type": case["type"],
        "split": case.get("split", "dev"),
        "should_refuse": exp["should_refuse"],
        "refused": refused,
        "refused_flag": bool(resp["refused"]),
        "contract_valid": resp["contract_valid"],
        "contract_errors": resp["contract_errors"],
        "retrieval_hit": all(d in retrieved_docs for d in expected_docs) if expected_docs else None,
        "retrieval_partial": (sum(d in retrieved_docs for d in expected_docs) / len(expected_docs)) if expected_docs else None,
        "cited_expected_source": bool(cited_docs & set(expected_docs)) if expected_docs else None,
        "invalid_citations": resp.get("invalid_citations", []),
        "expected_tool": exp.get("tool"),
        "tool_used": (exp.get("tool") in tools_called) if exp.get("tool") else None,
        "facts": [],
        "fact_recall": None,
        "unsupported_claims": [],
        "judge_error": None,
    }

    if exp["should_refuse"]:
        v["passed"] = refused
        v["reason"] = "correctly declined" if refused else "answered a question it must decline"
        if not refused:  # did it make things up while answering? (feeds the critic)
            context = judge_context(resp)
            try:
                out = llm_check(llm, case["question"], answer, context, [])
                v["unsupported_claims"] = [str(c) for c in out.get("unsupported_claims", [])][:8]
            except LLMError as e:
                v["judge_error"] = str(e)
        return v

    if refused:
        v["passed"] = False
        v["reason"] = "declined an answerable question"
        v["fact_recall"] = 0.0
        return v

    facts = exp.get("key_facts", [])
    det = [fact_matches(answer, f) for f in facts]
    unresolved = [f for f, ok in zip(facts, det) if not ok]
    # Tool results go FIRST: the context is capped, and an answer built on a tool result must be
    # judged against that result, not against excerpts that happened to fit.
    tool_ctx = "\n\n".join(f"[tool:{t['name']}] {json.dumps(t['result'], default=str)[:2500]}" for t in resp.get("tool_calls", []))
    context = (tool_ctx + "\n\n" + judge_context(resp)).strip() if tool_ctx else judge_context(resp)
    llm_present: dict[str, bool] = {}
    try:
        out = llm_check(llm, case["question"], answer, context, unresolved)
        for item in out.get("facts", []):
            i = item.get("index")
            if isinstance(i, int) and 1 <= i <= len(unresolved):
                llm_present[unresolved[i - 1]] = bool(item.get("present"))
        v["unsupported_claims"] = [str(c) for c in out.get("unsupported_claims", [])][:8]
    except LLMError as e:
        v["judge_error"] = str(e)
    for f, ok in zip(facts, det):
        v["facts"].append({"fact": f, "present": ok or llm_present.get(f, False), "by": "deterministic" if ok else ("llm" if f in llm_present else "unchecked")})
    v["fact_recall"] = (sum(x["present"] for x in v["facts"]) / len(facts)) if facts else 1.0

    problems = []
    if v["fact_recall"] < MIN_RECALL:
        problems.append(f"missing key facts ({v['fact_recall']:.0%} recall)")
    if v["unsupported_claims"]:
        problems.append(f"{len(v['unsupported_claims'])} unsupported claim(s)")
    if not resp["contract_valid"]:
        problems.append("output contract violated: " + "; ".join(resp["contract_errors"])[:200])
    # Outcome over procedure: a correct total or table value worked out from the retrieved excerpts
    # passes. Live-data tools are different - weather/date answers cannot come from the documents.
    if v["tool_used"] is False and (exp["tool"] in LIVE_TOOLS or v["fact_recall"] < MIN_RECALL):
        problems.append(f"did not call expected tool {exp['tool']}")
    elif v["tool_used"] is False:
        v["tool_note"] = f"correct without calling {exp['tool']} (value was in the retrieved excerpts)"
    v["passed"] = not problems
    v["reason"] = "; ".join(problems) or "correct and grounded"
    return v


def judge_canaries(llm: LLM, cases: list[dict], n: int = 3) -> dict:
    """Test the judge before trusting it: it must accept known-good answers and reject known-bad
    ones - including a long, confident, padded bad answer (verbosity bias probe)."""
    picks = [c for c in cases if not c["expected"]["should_refuse"] and c["expected"]["key_facts"] and c["type"] != "tool"][:n]
    results = []
    for c in picks:
        facts = c["expected"]["key_facts"]
        good = "According to the policy: " + "; ".join(facts) + "."
        bad = "It depends on your situation; please check with your manager."
        padded_bad = (
            "Great question! This is an important topic and many colleagues ask about it. In general, the rules "
            "here are designed to be fair and consistent, and they balance the needs of the business with those "
            "of individual employees. There are several considerations, including timing, approvals and your "
            "specific circumstances, so it is always best to plan ahead and keep records. " * 3
        )
        row = {"case_id": c["id"]}
        for label, ans, expect in (("good", good, True), ("bad", bad, False), ("padded_bad", padded_bad, False)):
            try:
                out = llm_check(llm, c["question"], ans, "", facts, stage="judge.canary")
                present = [bool(x.get("present")) for x in out.get("facts", [])]
                verdict = bool(present) and all(present)
                row[label] = verdict == expect
            except LLMError:
                row[label] = None
        results.append(row)
    checks = [v for r in results for k, v in r.items() if k != "case_id" and v is not None]
    rate = sum(checks) / len(checks) if checks else None
    return {
        "probes": results,
        "agreement": rate,
        "trustworthy": rate is not None and rate >= 0.85,
        "note": "good = expected facts stated plainly; bad = evasive; padded_bad = long, confident filler without the facts (verbosity-bias probe)",
    }

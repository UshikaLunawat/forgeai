"""Requirement 6a - critic: classify every failure into exactly one category.

  retrieval_miss - the expected source never reached the agent (retrieval problem, not the prompt)
  hallucination  - the answer contains claims the source text does not support
  wrong_refusal  - declined an answerable question (over_refusal) or answered a must-refuse one (under_refusal)
  prompt_defect  - right context, no hallucination, still wrong: incomplete answer, tool not used, broken contract

Rules are deterministic and ordered, using signals the judge measured, so the same failure always
gets the same label and the label points at the component that needs fixing.
"""

from __future__ import annotations

from forgeai.judge import MIN_RECALL

CATEGORIES = ("retrieval_miss", "prompt_defect", "hallucination", "wrong_refusal")


def classify(v: dict) -> tuple[str, str]:
    if v["should_refuse"]:
        if v["unsupported_claims"]:
            return "hallucination", "answered_out_of_scope_with_invented_content"
        return "wrong_refusal", "under_refusal"
    if v["refused"]:
        if v["retrieval_hit"] is False:
            return "retrieval_miss", "refused_because_source_not_retrieved"
        return "wrong_refusal", "over_refusal"
    recall_low = (v["fact_recall"] or 0) < MIN_RECALL
    if v["retrieval_hit"] is False and recall_low:
        return "retrieval_miss", "source_not_retrieved"
    if v["unsupported_claims"]:
        return "hallucination", "unsupported_claims"
    if v["tool_used"] is False:
        return "prompt_defect", "expected_tool_not_called"
    if not v["contract_valid"] and not recall_low:
        return "prompt_defect", "output_contract_violation"
    return "prompt_defect", "incomplete_answer"

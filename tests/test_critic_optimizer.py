from forgeai.critic import classify
from forgeai.generator import OUTPUT_SECTION, GROUNDING
from forgeai.optimizer import _leaks, apply_change, diff_definitions


def _v(**kw):
    base = {"should_refuse": False, "refused": False, "retrieval_hit": True, "fact_recall": 0.0, "unsupported_claims": [], "tool_used": None, "contract_valid": True}
    base.update(kw)
    return base


def test_classification_rules():
    assert classify(_v(retrieval_hit=False)) == ("retrieval_miss", "source_not_retrieved")
    assert classify(_v(refused=True)) == ("wrong_refusal", "over_refusal")
    assert classify(_v(refused=True, retrieval_hit=False)) == ("retrieval_miss", "refused_because_source_not_retrieved")
    assert classify(_v(unsupported_claims=["x"], fact_recall=1.0)) == ("hallucination", "unsupported_claims")
    assert classify(_v(should_refuse=True)) == ("wrong_refusal", "under_refusal")
    assert classify(_v(fact_recall=1.0, tool_used=False)) == ("prompt_defect", "expected_tool_not_called")
    assert classify(_v(fact_recall=0.3)) == ("prompt_defect", "incomplete_answer")


def _defn():
    d = {
        "prompt_sections": {"role": "R", "scope": "Scope\n- a: b\nAlso decline anything unrelated to this scope.", "grounding": GROUNDING,
                            "answering_strategy": "A", "style": "S", "rules": [], "output": OUTPUT_SECTION},
        "tools": [], "retrieval": {"chunk_size": 100, "chunk_overlap": 20, "top_k": 5, "max_per_doc": 3, "query_expansions": {}},
    }
    from forgeai.generator import compose_system_prompt
    d["system_prompt"] = compose_system_prompt(d)
    return d


def test_apply_change_is_targeted_and_diffable():
    old = _defn()
    new = apply_change(old, {"rules_add": ["Quote limits exactly."], "refuse_topics_add": ["salary negotiation"], "retrieval": {"top_k": 7}})
    assert old["prompt_sections"]["rules"] == []  # original untouched
    assert new["retrieval"]["top_k"] == 7 and new["retrieval"]["chunk_size"] == 100
    assert "salary negotiation" in new["system_prompt"] and "Quote limits exactly." in new["system_prompt"]
    diff = diff_definitions(old, new)
    assert "+- Quote limits exactly." in diff and "top_k" in diff


def test_leak_guard_catches_test_facts():
    cases = [{"question": "How many days of leave?", "expected": {"key_facts": ["24 days of annual leave"]}}]
    assert _leaks("Always say staff get 24 days of annual leave.", cases)
    assert not _leaks("Always quote numeric limits exactly as written.", cases)

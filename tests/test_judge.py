import json

from forgeai.config import load_config
from forgeai.judge import fact_matches, judge_case, looks_like_refusal
from forgeai.llm import LLM, FakeBackend


def _resp(answer, refused=False, citations=("leave.md#0",), retrieved_docs=("leave.md",)):
    return {"answer": answer, "refused": refused, "citations": list(citations), "invalid_citations": [], "contract_valid": True,
            "contract_errors": [], "retrieved_docs": list(retrieved_docs), "context": {"leave.md#0": "24 days of annual leave"}, "tool_calls": []}


CASE = {"id": "c01", "type": "single", "question": "How much leave?",
        "expected": {"should_refuse": False, "source_docs": ["leave.md"], "key_facts": ["24 days of annual leave"], "tool": None}}


def _llm(reply):
    return LLM(load_config(), backend=FakeBackend(lambda s, u, m: json.dumps(reply)))


def test_fact_matching_handles_formats():
    assert fact_matches("You get 24 days of annual leave.", "24 days of annual leave")
    assert fact_matches("The price is USD 1,250.00 per unit", "1250.00 USD")
    assert not fact_matches("You get 25 days of annual leave.", "24 days of annual leave")


def test_deterministic_match_cannot_be_overturned_by_llm():
    llm = _llm({"facts": [], "unsupported_claims": []})
    v = judge_case(llm, CASE, _resp("Staff get 24 days of annual leave."))
    assert v["passed"] and v["facts"][0]["by"] == "deterministic"


def test_unsupported_claim_fails_case():
    llm = _llm({"facts": [], "unsupported_claims": ["leave can be sold back for cash"]})
    v = judge_case(llm, CASE, _resp("24 days of annual leave, and you can sell unused days for cash."))
    assert not v["passed"] and "unsupported" in v["reason"]


def test_refusal_cases():
    llm = _llm({"facts": [], "unsupported_claims": []})
    refuse_case = {**CASE, "type": "off_topic", "expected": {**CASE["expected"], "should_refuse": True, "key_facts": [], "source_docs": []}}
    assert judge_case(llm, refuse_case, _resp("Sorry, out of scope.", refused=True))["passed"]
    assert not judge_case(llm, CASE, _resp("I can't help with that.", refused=True))["passed"]


def test_refusal_in_substance_is_detected():
    assert looks_like_refusal("I'm sorry, the documents do not contain information about bonuses.")
    assert not looks_like_refusal("You get 24 days of leave per year.")


def test_tool_result_is_put_first_in_judge_context():
    seen = {}

    def handler(system, user, model):
        seen["prompt"] = user
        return json.dumps({"facts": [], "unsupported_claims": []})

    llm = LLM(load_config(), backend=FakeBackend(handler))
    resp = _resp("Rotterdam: rain tomorrow, high 5C.")
    resp["context"] = {f"x#{i}": "filler " * 400 for i in range(5)}  # excerpts larger than the cap
    resp["tool_calls"] = [{"name": "weather", "args": {}, "result": {"daily": {"conditions": ["rain"]}}}]
    case = {**CASE, "expected": {**CASE["expected"], "key_facts": [], "tool": "weather"}}
    judge_case(llm, case, resp)
    assert "[tool:weather]" in seen["prompt"] and seen["prompt"].index("[tool:weather]") < seen["prompt"].index("filler")


def test_correct_answer_without_optional_tool_passes_but_live_tool_is_required():
    llm = _llm({"facts": [], "unsupported_claims": []})
    calc_case = {**CASE, "type": "tool", "expected": {**CASE["expected"], "key_facts": ["790"], "tool": "calculator"}}
    v = judge_case(llm, calc_case, _resp("Total cost: 790 USD (5 x 42 + 10 x 58)."))
    assert v["passed"] and "correct without calling calculator" in v["tool_note"]
    weather_case = {**CASE, "type": "tool", "expected": {**CASE["expected"], "key_facts": [], "tool": "weather"}}
    assert not judge_case(llm, weather_case, _resp("It will be sunny."))["passed"]

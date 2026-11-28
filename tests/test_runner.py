import json

from forgeai.config import load_config
from forgeai.docs import Document
from forgeai.generator import OUTPUT_CONTRACT
from forgeai.llm import LLM, FakeBackend
from forgeai.runner import Agent

DOCS = [
    Document(id="leave.md", path=None, kind="md", text="Shore staff receive 24 days of annual leave per year."),
    Document(id="parts.csv", path=None, kind="csv", text="", table=[{"part": "Impeller", "price": "310"}], columns=["part", "price"]),
]


def _defn(tools=()):
    return {
        "name": "t", "system_prompt": "SYS",
        "retrieval": {"chunk_size": 100, "chunk_overlap": 10, "top_k": 3, "max_per_doc": 2, "query_expansions": {}},
        "tools": [{"name": t} for t in tools], "output_contract": OUTPUT_CONTRACT, "knowledge": {"dir": "knowledge"},
    }


def test_answer_with_valid_citation():
    llm = LLM(load_config(), backend=FakeBackend(lambda s, u, m: json.dumps({"answer": "24 days", "citations": ["leave.md#0"], "refused": False})))
    res = Agent(_defn(), DOCS, llm).ask("how much annual leave?")
    assert res["contract_valid"] and res["citations"] == ["leave.md#0"]


def test_hallucinated_citation_is_flagged():
    llm = LLM(load_config(), backend=FakeBackend(lambda s, u, m: json.dumps({"answer": "x", "citations": ["made_up#9"], "refused": False})))
    res = Agent(_defn(), DOCS, llm).ask("how much annual leave?")
    assert not res["contract_valid"] and res["invalid_citations"] == ["made_up#9"]


def test_tool_loop_runs_calculator():
    def handler(system, user, model):
        if "TOOL RESULT" in user:
            return json.dumps({"answer": "3 impellers cost 930", "citations": ["tool:calculator", "parts.csv#0"], "refused": False})
        return json.dumps({"tool_call": {"name": "calculator", "args": {"expression": "3 * 310"}}})

    llm = LLM(load_config(), backend=FakeBackend(handler))
    res = Agent(_defn(["calculator"]), DOCS, llm).ask("price of 3 impeller")
    assert res["tool_calls"][0]["result"]["result"] == 930
    assert res["contract_valid"], res["contract_errors"]


def test_unattached_tool_is_refused_by_runtime():
    def handler(system, user, model):
        if "TOOL RESULT" in user:
            return json.dumps({"answer": "no", "citations": [], "refused": True, "refusal_reason": "x"})
        return json.dumps({"tool_call": {"name": "weather", "args": {"location": "Oslo"}}})

    llm = LLM(load_config(), backend=FakeBackend(handler))
    res = Agent(_defn(), DOCS, llm).ask("weather?")
    assert "not attached" in res["tool_calls"][0]["result"]["error"]


def test_wrong_chunk_number_on_right_document_is_normalized_not_fabricated():
    llm = LLM(load_config(), backend=FakeBackend(lambda s, u, m: json.dumps({"answer": "24 days", "citations": ["leave.md#2.3"], "refused": False})))
    res = Agent(_defn(), DOCS, llm).ask("how much annual leave?")
    assert res["contract_valid"] and res["citations"] == ["leave.md#0"] and res["normalized_citations"] == ["leave.md#2.3"]

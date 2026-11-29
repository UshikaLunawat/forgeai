"""Found by the unseen-brief rehearsal: a topic served by a tool must not become a refusal rule,
and a table that answers must-answer topics is evidence that csv_lookup is needed."""

import json

from forgeai.config import load_config
from forgeai.docs import Chunk, Document
from forgeai.evalgen import _live_tool_cases
from forgeai.generator import select_tools
from forgeai.groundability import apply_guard, finalize_tool_topics
from forgeai.llm import LLM, FakeBackend


def _req():
    return {
        "brief": "IT assistant for crew; also give the weather forecast at the next port.",
        "scope": "crew IT questions",
        "must_answer": [{"topic": "crew wifi allowance", "description": "GB per month"}, {"topic": "weather forecast for next port", "description": "short forecast"}],
        "must_refuse": [],
        "capabilities": ["weather forecast for a named port"],
    }


def _guard(req):
    chunks = [Chunk("wifi.md#0", "wifi.md", "Each crew member gets a monthly crew wifi allowance of 10 GB")]

    def handler(system, user, model):
        if "weather" in user.lower():
            return json.dumps({"verdict": "unsupported", "evidence": [], "missing": "no forecasts in the documents"})
        return json.dumps({"verdict": "supported", "evidence": [{"chunk_id": "wifi.md#0", "quote": "monthly crew wifi allowance of 10 GB"}]})

    llm = LLM(load_config(), backend=FakeBackend(handler))
    return apply_guard(llm, req, chunks, docs=[])


def test_tool_servable_topic_is_kept_when_tool_attached():
    req = finalize_tool_topics(_guard(_req()), ["weather"])
    assert [t["topic"] for t in req["must_answer"]] == ["crew wifi allowance", "weather forecast for next port"]
    assert req["groundability"]["flagged"] == [] and req["must_refuse"] == []
    assert "served by an attached tool" in req["groundability"]["summary"]


def test_tool_servable_topic_is_flagged_when_tool_not_attached():
    req = finalize_tool_topics(_guard(_req()), [])
    assert [f["topic"] for f in req["groundability"]["flagged"]] == ["weather forecast for next port"]
    assert any(t["topic"] == "weather forecast for next port" for t in req["must_refuse"])


def test_csv_lookup_gate_accepts_table_evidence_without_keywords():
    req = {
        "brief": "Tell crew which software is approved for their laptops.",
        "scope": "crew IT", "capabilities": [],
        "must_answer": [{"topic": "approved software", "description": "which apps are allowed"}],
        "groundability": {"topics": [{"topic": "approved software", "verdict": "supported", "retrieved": ["approved_software.csv#0"]}]},
    }
    docs = [Document(id="approved_software.csv", path=None, kind="csv", text="x", table=[{"software": "KeePass"}], columns=["software"])]
    llm = LLM(load_config(), backend=FakeBackend(lambda s, u, m: json.dumps({"decisions": [{"tool": "csv_lookup", "attach": True, "justification": "approved list is a table"}]})))
    out = select_tools(llm, req, docs)
    assert [t["name"] for t in out["attached"]] == ["csv_lookup"]
    assert "answered from table rows" in out["attached"][0]["gate"]["need_signals"][0]


def test_live_tool_cases_check_tool_use():
    cases = _live_tool_cases(["weather", "calculator"])
    assert cases and all(c["expected"]["tool"] == "weather" and c["expected"]["key_facts"] == [] for c in cases)


def test_whole_table_rows_become_the_asked_cell():
    from forgeai.evalgen import _cellify

    row = "software: ShipVPN; category: VPN Client; platform: Windows / macOS; approved_for: banned; licence: Commercial"
    assert _cellify([row], "What licence type is assigned to ShipVPN?") == ["Commercial"]
    assert _cellify(["up to 5 days"], "how many days?") == ["up to 5 days"]

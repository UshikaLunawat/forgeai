import json

from forgeai.config import load_config
from forgeai.docs import Document
from forgeai.generator import compose_system_prompt, select_tools
from forgeai.llm import LLM, FakeBackend
from forgeai.tools import REGISTRY, signal_hits


def _llm(reply: dict) -> LLM:
    return LLM(load_config(), backend=FakeBackend(lambda s, u, m: json.dumps(reply)))


HR_REQ = {
    "brief": "I need an assistant that answers HR policy questions for shore staff, and keep it up to date.",
    "scope": "Answer leave, travel and conduct policy questions.",
    "must_answer": [{"topic": "annual leave", "description": "entitlement and carry over"}],
    "capabilities": [],
}


def test_gate_blocks_tools_the_model_wrongly_wants():
    # A sloppy model wants every tool for an HR agent; the gate must keep them all off.
    llm = _llm({"decisions": [{"tool": n, "attach": True, "justification": "might help"} for n in REGISTRY]})
    docs = [Document(id="leave.pdf", path=None, kind="pdf", text="Annual leave is 24 days.")]
    out = select_tools(llm, HR_REQ, docs)
    assert out["attached"] == []
    assert {r["name"] for r in out["rejected"]} == set(REGISTRY)


def test_gate_attaches_csv_and_calculator_for_procurement():
    req = {
        "brief": "Procurement assistant: look up spares in the catalogue and calculate order totals with discounts.",
        "scope": "Spares lookup and quotes",
        "must_answer": [{"topic": "part prices", "description": "price per unit"}],
        "capabilities": ["calculate order totals"],
    }
    llm = _llm({"decisions": [
        {"tool": "csv_lookup", "attach": True, "justification": "catalogue lookup"},
        {"tool": "calculator", "attach": True, "justification": "order totals"},
        {"tool": "weather", "attach": False, "justification": "no"},
        {"tool": "current_date", "attach": False, "justification": "no"},
    ]})
    docs = [Document(id="catalogue.csv", path=None, kind="csv", text="x", table=[{"a": "1"}], columns=["a"])]
    names = {t["name"] for t in select_tools(llm, req, docs)["attached"]}
    assert names == {"csv_lookup", "calculator"}


def test_date_signal_does_not_fire_on_update():
    assert signal_hits(REGISTRY["current_date"], "keep the policy up to date") == []
    assert signal_hits(REGISTRY["current_date"], "update the handbook") == []


def test_compose_includes_rules_and_tools():
    defn = {
        "prompt_sections": {"role": "R", "scope": "S", "grounding": "G", "answering_strategy": "A", "style": "St", "rules": ["Never X"], "output": "O"},
        "tools": [{"name": "calculator"}],
    }
    p = compose_system_prompt(defn)
    assert "Never X" in p and "calculator" in p and p.index("## Scope") < p.index("## Output format")

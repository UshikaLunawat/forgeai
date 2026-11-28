"""End-to-end wiring test of the whole factory with a scripted fake model (no network)."""

import json
import re
from pathlib import Path

from forgeai.config import load_config
from forgeai.llm import LLM, FakeBackend
from forgeai.pipeline import build
from forgeai.runner import Agent


def _excerpt(text: str) -> str:
    m = re.search(r"<<<\n(.*?)\n>>>", text, re.S)
    return m.group(1) if m else ""


def handler(system: str, user: str, model: str) -> str:
    if "## Output format" in system:  # the generated agent
        ids = re.findall(r"^\[([^\]]+#\d+)\]$", user, re.M)
        q = user.rsplit("QUESTION:", 1)[-1]
        if "bitcoin" in q.lower() or not ids:
            return json.dumps({"answer": "Sorry, that is outside my scope.", "citations": [], "refused": True, "refusal_reason": "out of scope"})
        body = user.split(f"[{ids[0]}]\n", 1)[1].split("\n\n")[0]
        return json.dumps({"answer": body, "citations": [ids[0]], "refused": False})
    if "inspecting one document" in user:
        return json.dumps({"summary": "A policy document.", "topics": ["annual leave", "sick leave"], "gaps": []})
    if "intake interviewer" in user:
        return json.dumps({"questions": [{"question": "Who are the users?", "why": "tone", "default_answer": "Shore staff"}]})
    if "structured requirements" in user:
        return json.dumps({"agent_name": "HR helper", "scope": "HR leave policy questions", "audience": "shore staff", "tone": "plain",
                           "must_answer": [{"topic": "annual leave", "description": "days per year"}, {"topic": "stock options", "description": "vesting"}],
                           "must_refuse": [{"topic": "legal advice", "reason": "not qualified"}], "capabilities": [], "escalation": "HR desk"})
    if "evidence auditor" in system:
        topic = re.search(r"TOPIC: (.*)", user).group(1)
        if "stock" in topic:
            return json.dumps({"verdict": "supported", "evidence": [{"chunk_id": "x", "quote": "employees may vest options"}], "missing": ""})
        m = re.search(r"\[([^\]]+)\]\n(.+)", user)
        return json.dumps({"verdict": "supported", "evidence": [{"chunk_id": m.group(1), "quote": " ".join(m.group(2).split()[:6])}], "missing": ""})
    if "Decide which tools" in user:
        return json.dumps({"decisions": [{"tool": "weather", "attach": True, "justification": "why not"}]})
    if "candidate variants" in user:
        return json.dumps({"candidates": [{"label": "strict", "role": "You are HR helper.", "style": "Short.", "answering_strategy": "Quote."},
                                          {"label": "warm", "role": "You are a friendly HR helper.", "style": "Warm.", "answering_strategy": "Explain."}]})
    if "from ONE document excerpt" in user:
        words = _excerpt(user).split()
        k = user.count("\n- ")  # vary with the avoid-list so top-up rounds ask new things
        cases = []
        for j in range(3):
            i = (k * 3 + j * 4) % max(1, len(words) - 6)
            cases.append({"question": f"Policy question {k}-{j} about {words[i]} {words[i + 1]} {words[i + 2]}?", "key_facts": [" ".join(words[i:i + 4])], "reference_answer": "x"})
        return json.dumps({"cases": cases})
    if "BOTH" in user:
        return json.dumps({"possible": False})
    if "hurried user" in user:
        return json.dumps({"rewrites": [{"index": 0, "question": "uh how does the leave thing work"}]})
    if "MUST decline" in user:
        return json.dumps({"cases": [{"question": "Should I buy bitcoin?", "kind": "off_topic", "why": "x"},
                                     {"question": "Can you give me legal advice on suing bitcoin?", "kind": "must_refuse", "why": "x"}]})
    if "audit the expected behaviour" in user:
        return json.dumps({"should_decline": True, "reason": "x"})
    if "You grade one answer" in user:
        n = len(re.findall(r"^\d+\. ", user.split("CHECK 1")[1].split("CHECK 2")[0], re.M))
        return json.dumps({"facts": [{"index": i, "present": False} for i in range(1, n + 1)], "unsupported_claims": []})
    if "Propose ONE" in user or "targeted change" in user:
        return json.dumps({"rule": "Answer every part of multi-part questions.", "refuse_topics": [], "rationale": "completeness"})
    if "query expansions" in user:
        return json.dumps({"expansions": {}})
    if 'Return {"ok": true}' in user:
        return json.dumps({"ok": True})
    raise AssertionError(f"unexpected prompt: {user[:200]}")


def _docs(tmp: Path) -> Path:
    d = tmp / "docs"
    d.mkdir()
    (d / "leave.md").write_text(
        "Annual leave policy for shore staff members working in the office.\n\n"
        + "Shore staff receive twenty four days of annual leave each calendar year, accrued monthly from the start date. " * 3
        + "\n\nCarry over of up to five unused days is allowed with written approval from the line manager before December. " * 3,
        encoding="utf-8",
    )
    (d / "sick.md").write_text(
        "Sick leave policy and reporting rules for all employees.\n\n"
        + "Employees must report sickness to their manager before ten in the morning on the first day of absence. " * 3
        + "\n\nA medical certificate is required for any absence longer than three consecutive working days in a row. " * 3,
        encoding="utf-8",
    )
    return d


def test_full_pipeline_with_fake_model(tmp_path):
    cfg = load_config(overrides={"eval": {"min_cases": 8}, "tournament": {"sample_cases": 4}})
    llm = LLM(cfg, backend=FakeBackend(handler))
    out = tmp_path / "run"
    res = build("Answer HR leave questions for shore staff, including stock options.", _docs(tmp_path), out, llm, unattended=True, log=lambda *_: None)

    for name in ["requirements.json", "requirements.md", "evalset.json", "agent_definition.json", "scorecard.md", "changelog.md", "report.md", "judge_canaries.json", "tournament.json", "iterations/iter_0/results.json"]:
        assert (out / name).exists(), name
    req = json.loads((out / "requirements.json").read_text(encoding="utf-8"))
    # groundability guard: model *claimed* stock options were supported with a quote that is not in the docs
    assert [f["topic"] for f in req["groundability"]["flagged"]] == ["stock options"]
    assert any(t["topic"] == "stock options" for t in req["must_refuse"])
    defn = json.loads((out / "agent_definition.json").read_text(encoding="utf-8"))
    assert defn["tools"] == []  # model wanted weather for an HR agent; gate blocked it
    assert "stock options" in defn["system_prompt"]
    assert res["scorecard"]["cases"] >= 8
    hist = json.loads((out / "scorecards.json").read_text(encoding="utf-8"))
    assert 1 <= len(hist) <= 4  # baseline + at most 3 iterations
    assert "What still fails" in (out / "report.md").read_text(encoding="utf-8")

    agent = Agent.load(out, llm)  # the runner loads the produced definition on its own
    assert agent.ask("Should I buy bitcoin?")["refused"]

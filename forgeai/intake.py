"""Requirement 1 - intake interviewer: inventory the documents, ask <=5 clarifying questions,
write a structured requirements document. Stretch: human checkpoint before generation."""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Callable

from forgeai.config import load_prompt
from forgeai.docs import Document
from forgeai.llm import LLM

SYSTEM = "You are a meticulous requirements analyst inside an agent factory. You output only valid JSON."
MAX_QUESTIONS = 5

INVENTORY_SCHEMA = {
    "type": "object",
    "required": ["summary", "topics"],
    "properties": {"summary": {"type": "string"}, "topics": {"type": "array", "items": {"type": "string"}}},
}
QUESTIONS_SCHEMA = {
    "type": "object",
    "required": ["questions"],
    "properties": {
        "questions": {
            "type": "array",
            "items": {"type": "object", "required": ["question", "default_answer"], "properties": {"question": {"type": "string"}, "default_answer": {"type": "string"}}},
        }
    },
}
REQUIREMENTS_SCHEMA = {
    "type": "object",
    "required": ["agent_name", "scope", "audience", "tone", "must_answer", "must_refuse", "capabilities"],
    "properties": {
        "agent_name": {"type": "string"},
        "scope": {"type": "string"},
        "audience": {"type": "string"},
        "tone": {"type": "string"},
        "must_answer": {"type": "array", "items": {"type": "object", "required": ["topic"], "properties": {"topic": {"type": "string"}}}},
        "must_refuse": {"type": "array", "items": {"type": "object", "required": ["topic"], "properties": {"topic": {"type": "string"}}}},
        "capabilities": {"type": "array", "items": {"type": "string"}},
    },
}


def _excerpt(doc: Document, max_words: int = 1400) -> str:
    if doc.table is not None:
        head = doc.table[:15]
        lines = [f"CSV with {len(doc.table)} rows; columns: {', '.join(doc.columns or [])}"]
        lines += ["; ".join(f"{k}: {v}" for k, v in r.items()) for r in head]
        return "\n".join(lines)
    words = doc.text.split()
    text = " ".join(words[:max_words])
    return text + (" [...truncated]" if len(words) > max_words else "")


def build_inventory(llm: LLM, docs: list[Document], skipped: list[str]) -> dict:
    def one(d: Document) -> dict:
        info = llm.complete_json(
            SYSTEM,
            load_prompt("intake_inventory", doc_id=d.id, kind=d.kind, excerpt=_excerpt(d)),
            schema=INVENTORY_SCHEMA,
            stage="intake.inventory",
            max_tokens=1500,
        )
        entry = {"doc_id": d.id, "kind": d.kind, "words": d.words, "sha256": d.sha256, **info}
        if d.table is not None:
            entry["columns"] = d.columns
            entry["rows"] = len(d.table)
        return entry

    with ThreadPoolExecutor(max_workers=max(1, llm.cfg.get("concurrency", 2))) as ex:
        entries = list(ex.map(one, docs))
    return {"documents": entries, "skipped": skipped}


def inventory_text(inv: dict) -> str:
    lines = []
    for e in inv["documents"]:
        extra = f" columns={e['columns']} rows={e['rows']}" if e.get("columns") else ""
        lines.append(f"- {e['doc_id']} ({e['kind']}, {e['words']} words{extra}): {e['summary']} Topics: {', '.join(e['topics'])}. Gaps: {', '.join(e.get('gaps') or []) or 'none noted'}")
    if inv.get("skipped"):
        lines.append(f"- SKIPPED (unreadable): {', '.join(inv['skipped'])}")
    return "\n".join(lines)


def interview(
    llm: LLM,
    brief: str,
    inventory: dict,
    ask: Callable[[str, str], str] | None = None,
    preset_answers: list[str] | None = None,
) -> list[dict]:
    """Generate <=5 questions; answer each via `ask` (CLI), preset answers, or the default (unattended)."""
    out = llm.complete_json(
        SYSTEM,
        load_prompt("intake_questions", brief=brief, inventory=inventory_text(inventory), max_questions=MAX_QUESTIONS),
        schema=QUESTIONS_SCHEMA,
        stage="intake.questions",
        max_tokens=1500,
    )
    questions = out["questions"][:MAX_QUESTIONS]  # hard cap even if the model over-asks
    qa = []
    for i, q in enumerate(questions):
        if preset_answers is not None and i < len(preset_answers) and preset_answers[i].strip():
            answer, source = preset_answers[i].strip(), "requester (answers file)"
        elif ask is not None:
            reply = ask(q["question"], q["default_answer"]).strip()
            answer, source = (reply, "requester") if reply else (q["default_answer"], "default (requester accepted)")
        else:
            answer, source = q["default_answer"], "assumed default (unattended run)"
        qa.append({"question": q["question"], "why": q.get("why", ""), "answer": answer, "source": source})
    return qa


def write_requirements(llm: LLM, brief: str, qa: list[dict], inventory: dict) -> dict:
    qa_text = "\n".join(f"Q: {x['question']}\nA ({x['source']}): {x['answer']}" for x in qa) or "(no questions asked)"
    req = llm.complete_json(
        SYSTEM,
        load_prompt("intake_requirements", brief=brief, qa=qa_text, inventory=inventory_text(inventory)),
        schema=REQUIREMENTS_SCHEMA,
        stage="intake.requirements",
        max_tokens=3000,
    )
    req["brief"] = brief
    req["clarifications"] = qa
    req["documents"] = [{"doc_id": e["doc_id"], "summary": e["summary"]} for e in inventory["documents"]]
    req.setdefault("assumptions", [])
    for x in qa:
        if x["source"].startswith("assumed"):
            req["assumptions"].append(f"{x['question']} -> assumed: {x['answer']}")
    return req


def render_requirements_md(req: dict) -> str:
    L = [f"# Requirements - {req.get('agent_name', 'agent')}", "", "## Brief", req.get("brief", ""), ""]
    L += ["## Scope", req["scope"], "", f"**Audience:** {req['audience']}", "", f"**Tone:** {req['tone']}", ""]
    if req.get("escalation"):
        L += [f"**When it cannot help:** {req['escalation']}", ""]
    L += ["## Must answer", "| Topic | Description | Groundability |", "|---|---|---|"]
    g = {x["topic"]: x for x in req.get("groundability", {}).get("topics", [])}
    for t in req["must_answer"]:
        v = g.get(t["topic"], {}).get("verdict", "not checked")
        L.append(f"| {t['topic']} | {t.get('description', '')} | {v} |")
    L += ["", "## Must refuse", "| Topic | Reason |", "|---|---|"]
    for t in req["must_refuse"]:
        L.append(f"| {t['topic']} | {t.get('reason', '')} |")
    L += ["", "## Capabilities needed beyond document Q&A"]
    L += [f"- {c}" for c in req["capabilities"]] or ["- none"]
    flagged = req.get("groundability", {}).get("flagged", [])
    if flagged:
        L += ["", "## :warning: Groundability flags", "The brief asks for these, but the documents cannot support them. The agent will decline them instead of guessing:"]
        L += [f"- **{f['topic']}** - {f['why']}" for f in flagged]
    L += ["", "## Clarifying questions"]
    for x in req.get("clarifications", []):
        L += [f"- **Q:** {x['question']}", f"  **A** ({x['source']}): {x['answer']}"]
    L += ["", "## Assumptions"] + ([f"- {a}" for a in req.get("assumptions", [])] or ["- none"])
    return "\n".join(L) + "\n"


def human_checkpoint(req: dict, run_dir: Path, input_fn=input, print_fn=print) -> dict:
    """Stretch goal: requester approves or edits requirements.json before generation proceeds."""
    path = run_dir / "requirements.json"
    print_fn("\n" + render_requirements_md(req))
    while True:
        choice = input_fn("Approve requirements? [a]pprove / [e]dit requirements.json then continue / [q]uit: ").strip().lower()
        if choice in ("", "a", "y", "yes", "approve"):
            req["approved_by"] = "requester"
            return req
        if choice in ("q", "quit", "n", "no"):
            raise SystemExit("Requirements rejected by requester; nothing generated.")
        if choice.startswith("e"):
            input_fn(f"Edit {path} in any editor, save, then press Enter... ")
            try:
                edited = json.loads(path.read_text(encoding="utf-8"))
            except ValueError as e:
                print_fn(f"Invalid JSON ({e}); try again.")
                continue
            from forgeai.llm import validate

            errs = validate(edited, REQUIREMENTS_SCHEMA)
            if errs:
                print_fn("Edited file is missing fields: " + "; ".join(errs))
                continue
            req = edited
            req["approved_by"] = "requester (edited)"
            print_fn(render_requirements_md(req))
            return req

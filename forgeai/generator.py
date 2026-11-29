"""Requirement 3 - agent generator.

Produces a complete *declarative* agent definition (JSON): system prompt (assembled from named
sections so the optimizer can patch one section without regenerating the rest), retrieval
parameters, tools from the registry (LLM proposal AND deterministic gate), and an output contract.
"""

from __future__ import annotations

import datetime as dt
import shutil
from pathlib import Path

from forgeai.config import load_prompt
from forgeai.docs import Document
from forgeai.llm import LLM
from forgeai.tools import REGISTRY, signal_hits, tool_manifest

SYSTEM = "You are a senior prompt engineer inside an agent factory. You output only valid JSON."

OUTPUT_CONTRACT = {
    "type": "object",
    "required": ["answer", "citations", "refused"],
    "properties": {
        "answer": {"type": "string"},
        "citations": {"type": "array", "items": {"type": "string"}},
        "refused": {"type": "boolean"},
        "refusal_reason": {"type": "string"},
    },
}

GROUNDING = (
    "Answer ONLY from the document excerpts provided with each question and from tool results. "
    "Never use outside knowledge, never guess, and never invent figures, names, dates or policies. "
    "If the excerpts do not contain the answer, say so plainly and set refused=true with refusal_reason "
    "'not in documents' - a correct 'I don't know' is better than a plausible guess. "
    "Copy numbers, amounts and limits exactly as written, including their conditions and exceptions."
)

OUTPUT_SECTION = (
    "Every reply is ONE JSON object and nothing else.\n"
    "- To answer or decline: {\"answer\": \"text for the user\", \"citations\": [\"<chunk id>\", ...], "
    "\"refused\": false|true, \"refusal_reason\": \"\"}\n"
    "- citations: the bracketed ids of the excerpts you used (and \"tool:<name>\" for tool results). "
    "Cite only ids you were given. A non-refused answer must cite at least one source.\n"
    "- refused=true only when you decline (out of scope, must-refuse topic, or not in documents); then "
    "'answer' politely explains why and where to go instead.\n"
)

TOOL_PROTOCOL = (
    "To use a tool, reply with ONLY {\"tool_call\": {\"name\": \"<tool>\", \"args\": {...}}}. You will receive "
    "the result and can then call another tool or give the final JSON answer. Use tools only when needed; "
    "never invent tool results. If the excerpts do not show the exact value asked for (a table row, a computed "
    "total, live data) and an attached tool can get it, call the tool BEFORE answering or declining, and report "
    "tool data exactly as given."
)

TOOLS_SCHEMA = {
    "type": "object",
    "required": ["decisions"],
    "properties": {"decisions": {"type": "array", "items": {"type": "object", "required": ["tool", "attach"]}}},
}
PROMPT_SCHEMA = {
    "type": "object",
    "required": ["candidates"],
    "properties": {
        "candidates": {
            "type": "array",
            "items": {"type": "object", "required": ["label", "role", "style", "answering_strategy"]},
        }
    },
}


# --------------------------------------------------------------------------- tools


def select_tools(llm: LLM, req: dict, docs: list[Document]) -> dict:
    """LLM proposes; a deterministic gate disposes. Both must agree for a tool to be attached."""
    names = list(REGISTRY)
    out = llm.complete_json(
        SYSTEM,
        load_prompt(
            "generator_tools",
            scope=req["scope"],
            must_answer="; ".join(t["topic"] for t in req["must_answer"]),
            capabilities="; ".join(req["capabilities"]) or "none",
            documents=", ".join(f"{d.id} ({d.kind})" for d in docs),
            tools=tool_manifest(names),
        ),
        schema=TOOLS_SCHEMA,
        stage="generator.tools",
        max_tokens=1500,
    )
    proposals = {d["tool"]: d for d in out["decisions"] if d.get("tool") in REGISTRY}
    need_text = " ".join(
        [req.get("brief", ""), req["scope"], " ".join(req["capabilities"])]
        + [f"{t['topic']} {t.get('description', '')}" for t in req["must_answer"]]
    )
    attached, rejected = [], []
    for name in names:
        spec = REGISTRY[name]
        prop = proposals.get(name, {"attach": False, "justification": "model gave no decision"})
        pre_ok, pre_why = spec.precondition(docs)
        hits = signal_hits(spec, need_text)
        if name == "csv_lookup":
            # Data evidence beats keywords: if the guard answered a must-answer topic from table rows,
            # exact row lookup is a real need whatever words the brief happens to use.
            table_ids = {d.id for d in docs if d.table is not None}
            for t in req.get("groundability", {}).get("topics", []):
                if t.get("verdict") in ("supported", "partial") and any(r.split("#")[0] in table_ids for r in t.get("retrieved", [])[:3]):
                    hits.append(f"topic '{t['topic']}' is answered from table rows")
        if prop.get("attach") and pre_ok and hits:
            attached.append({"name": name, "justification": prop.get("justification", ""), "gate": {"precondition": pre_why, "need_signals": hits}})
        else:
            reasons = []
            if not prop.get("attach"):
                reasons.append(f"model: {prop.get('justification', 'not needed')}")
            if not pre_ok:
                reasons.append(f"precondition failed: {pre_why}")
            if not hits:
                reasons.append("gate: brief/requirements contain no need signal for this tool")
            rejected.append({"name": name, "model_wanted_it": bool(prop.get("attach")), "reasons": reasons})
    return {"attached": attached, "rejected": rejected}


# --------------------------------------------------------------------------- retrieval config


def retrieval_config(docs: list[Document]) -> dict:
    prose = [d for d in docs if d.table is None]
    avg_words = sum(d.words for d in prose) / len(prose) if prose else 0
    chunk_size = 140 if avg_words < 1500 else 200 if avg_words < 6000 else 260
    top_k = 5 if len(docs) <= 3 else 6
    return {
        "chunk_size": chunk_size,
        "chunk_overlap": max(20, chunk_size // 5),
        "top_k": top_k,
        "max_per_doc": 3,
        "query_expansions": {},
        "rationale": f"{len(docs)} documents, average prose length {avg_words:.0f} words -> chunk {chunk_size} words, top_k {top_k}; max 3 chunks per document keeps cross-document questions answerable.",
    }


# --------------------------------------------------------------------------- prompt


def scope_section(req: dict) -> str:
    lines = [f"Scope: {req['scope']}", "You must help with:"]
    for t in req["must_answer"]:
        lim = f" (limits: {t['limits']})" if t.get("limits") else ""
        lines.append(f"- {t['topic']}{lim}")
    lines.append("You must politely decline (refused=true) requests about:")
    for t in req["must_refuse"]:
        lines.append(f"- {t['topic']}: {t.get('reason', '')}")
    lines.append("Also decline anything unrelated to this scope.")
    if req.get("escalation"):
        lines.append(f"When declining or when the documents are silent, point the user to: {req['escalation']}")
    return "\n".join(lines)


def compose_system_prompt(defn: dict) -> str:
    s = defn["prompt_sections"]
    parts = [
        s["role"],
        "## Scope\n" + s["scope"],
        "## Grounding\n" + s["grounding"],
        "## How to answer\n" + s["answering_strategy"],
        "## Style\n" + s["style"],
    ]
    if defn["tools"]:
        parts.append("## Tools\n" + tool_manifest([t["name"] for t in defn["tools"]]) + "\n" + TOOL_PROTOCOL)
    if s.get("rules"):
        parts.append("## Additional rules\n" + "\n".join(f"- {r}" for r in s["rules"]))
    parts.append("## Output format\n" + s["output"])
    return "\n\n".join(parts)


def prompt_candidates(llm: LLM, req: dict, n: int) -> list[dict]:
    out = llm.complete_json(
        SYSTEM,
        load_prompt("generator_prompt", n=n, agent_name=req["agent_name"], scope=req["scope"], audience=req["audience"], tone=req["tone"]),
        schema=PROMPT_SCHEMA,
        stage="generator.prompt",
        max_tokens=3000,
    )
    cands = out["candidates"][:n]
    if not cands:
        raise RuntimeError("generator returned no prompt candidates")
    return cands


def build_definition(req: dict, docs: list[Document], tools: dict, candidate: dict, run_dir: Path, llm: LLM) -> dict:
    defn = {
        "schema_version": 1,
        "name": req["agent_name"],
        "created": dt.datetime.now().isoformat(timespec="seconds"),
        "brief": req.get("brief", ""),
        "model": llm.model_for("agent")[0],
        "backend": llm.backend.name,
        "prompt_candidate": candidate["label"],
        "prompt_sections": {
            "role": candidate["role"],
            "scope": scope_section(req),
            "grounding": GROUNDING,
            "answering_strategy": candidate["answering_strategy"],
            "style": candidate["style"],
            "rules": [],
            "output": OUTPUT_SECTION,
        },
        "retrieval": retrieval_config(docs),
        "tools": tools["attached"],
        "tools_rejected": tools["rejected"],
        "output_contract": OUTPUT_CONTRACT,
        "knowledge": {"dir": "knowledge", "documents": [{"id": d.id, "sha256": d.sha256} for d in docs]},
    }
    defn["system_prompt"] = compose_system_prompt(defn)
    return defn


def copy_knowledge(docs: list[Document], run_dir: Path) -> None:
    """Make the run self-contained: the definition loads its knowledge from <run>/knowledge."""
    kdir = run_dir / "knowledge"
    kdir.mkdir(parents=True, exist_ok=True)
    for d in docs:
        shutil.copy2(d.path, kdir / d.id)

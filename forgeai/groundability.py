"""Requirement 2 - groundability guard.

For every must-answer topic: retrieve evidence, ask the model for a verdict WITH exact quotes, then
verify the quotes deterministically against the retrieved text. A "supported" verdict without a
verifiable quote is downgraded - the model is not trusted on its word. Unsupported topics are flagged
in the requirements and converted into explicit "decline: not in documents" rules, so the generated
agent cannot hallucinate the gap away.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

from forgeai.config import load_prompt
from forgeai.docs import Chunk, contains_near_verbatim
from forgeai.llm import LLM
from forgeai.retrieval import BM25Index

SYSTEM = "You are a strict evidence auditor. You output only valid JSON."
SCHEMA = {
    "type": "object",
    "required": ["verdict", "evidence"],
    "properties": {
        "verdict": {"type": "string", "enum": ["supported", "partial", "unsupported"]},
        "evidence": {"type": "array", "items": {"type": "object", "required": ["chunk_id", "quote"]}},
    },
}


def check_topic(llm: LLM, index: BM25Index, topic: dict, k: int = 6) -> dict:
    query = f"{topic['topic']} {topic.get('description', '')}"
    hits = index.search(query, top_k=k, max_per_doc=3)
    if not hits:
        return {"topic": topic["topic"], "verdict": "unsupported", "model_verdict": None, "verified_quotes": [], "missing": "no document text matches this topic at all", "retrieved": []}
    by_id: dict[str, Chunk] = {c.id: c for c, _ in hits}
    excerpts = "\n\n".join(f"[{c.id}]\n{c.text}" for c, _ in hits)
    out = llm.complete_json(
        SYSTEM,
        load_prompt("groundability", topic=topic["topic"], description=topic.get("description", ""), excerpts=excerpts),
        schema=SCHEMA,
        stage="groundability",
        max_tokens=1200,
    )
    verified, unverified = [], []
    for ev in out.get("evidence", []):
        ch = by_id.get(str(ev.get("chunk_id", "")).strip("[] "))
        quote = str(ev.get("quote", ""))
        # Accept the quote if it is verbatim in the named chunk, or in any retrieved chunk (id typo).
        if (ch and contains_near_verbatim(ch.text, quote)) or any(contains_near_verbatim(c.text, quote) for c in by_id.values()):
            verified.append({"chunk_id": ev.get("chunk_id"), "quote": quote})
        else:
            unverified.append(quote)
    verdict = out["verdict"]
    note = ""
    if verdict == "supported" and not verified:
        verdict, note = "partial", "model claimed support but none of its quotes could be found in the documents"
    if verdict == "partial" and not verified:
        verdict, note = "unsupported", "no verifiable evidence"
    return {
        "topic": topic["topic"],
        "verdict": verdict,
        "model_verdict": out["verdict"],
        "verified_quotes": verified,
        "unverified_quotes": unverified,
        "missing": out.get("missing", ""),
        "note": note,
        "retrieved": [c.id for c, _ in hits],
    }


def tool_candidates(topic: dict, docs) -> list[str]:
    """Registry tools that could serve this topic instead of the documents (need signal in the topic
    text + the tool's precondition holds), e.g. 'weather forecast for next port' -> weather."""
    from forgeai.tools import REGISTRY, signal_hits

    text = f"{topic['topic']} {topic.get('description', '')}"
    return [n for n, spec in REGISTRY.items() if n != "csv_lookup" and signal_hits(spec, text) and spec.precondition(docs or [])[0]]


def apply_guard(llm: LLM, requirements: dict, chunks: list[Chunk], docs=None) -> dict:
    index = BM25Index(chunks)
    with ThreadPoolExecutor(max_workers=max(1, llm.cfg.get("concurrency", 2))) as ex:
        results = list(ex.map(lambda t: check_topic(llm, index, t), requirements["must_answer"]))

    flagged, kept = [], []
    for topic, res in zip(requirements["must_answer"], results):
        cands = tool_candidates(topic, docs) if res["verdict"] == "unsupported" else []
        if cands:
            # Not in the documents, but a registry tool could serve it: decided after tool selection
            # (finalize_tool_topics) instead of being turned into a refusal rule now.
            res["verdict"] = "pending_tool"
            res["tool_candidates"] = cands
            topic["tool_candidates"] = cands
            kept.append(topic)
            continue
        if res["verdict"] == "unsupported":
            why = res.get("note") or res.get("missing") or "documents do not contain this information"
            flagged.append({"topic": topic["topic"], "why": why})
            requirements["must_refuse"].append(
                {"topic": topic["topic"], "reason": "Requested in the brief but NOT covered by the documents (groundability guard) - decline and point to the escalation contact.", "source": "groundability"}
            )
        else:
            if res["verdict"] == "partial":
                topic["limits"] = res["missing"] or "documents only partly cover this; answer only what they state"
            kept.append(topic)
    requirements["must_answer"] = kept
    requirements["groundability"] = {"topics": results, "flagged": flagged}
    _summarize(requirements)
    return requirements


def _summarize(requirements: dict) -> None:
    g = requirements["groundability"]
    total = len(g["topics"])
    by_tool = sum(1 for t in g["topics"] if t["verdict"] == "tool")
    pending = sum(1 for t in g["topics"] if t["verdict"] == "pending_tool")
    s = f"{total - len(g['flagged']) - by_tool - pending}/{total} must-answer topics grounded in the documents"
    if by_tool:
        s += f"; {by_tool} served by an attached tool"
    if pending:
        s += f"; {pending} waiting on tool selection"
    g["summary"] = s + f"; {len(g['flagged'])} flagged as unsupported."


def finalize_tool_topics(requirements: dict, attached: list[str]) -> dict:
    """After tool selection: topics the documents can't answer are kept if an attached tool serves
    them, otherwise flagged and turned into decline rules (same as any unsupported topic)."""
    g = requirements.get("groundability")
    if not g:
        return requirements
    kept = []
    for topic in requirements["must_answer"]:
        cands = topic.get("tool_candidates")
        if not cands:
            kept.append(topic)
            continue
        res = next((t for t in g["topics"] if t["topic"] == topic["topic"]), {})
        served = [c for c in cands if c in attached]
        if served:
            topic["served_by_tool"] = served[0]
            topic["limits"] = f"answer with the {served[0]} tool, not the documents"
            res["verdict"], res["note"] = "tool", f"not in the documents; served by the attached {served[0]} tool"
            kept.append(topic)
        else:
            why = f"not in the documents and no attached tool serves it (candidates: {', '.join(cands)})"
            res["verdict"], res["note"] = "unsupported", why
            g["flagged"].append({"topic": topic["topic"], "why": why})
            requirements["must_refuse"].append({"topic": topic["topic"], "reason": "Requested in the brief but NOT covered by the documents or any attached tool (groundability guard) - decline and point to the escalation contact.", "source": "groundability"})
    requirements["must_answer"] = kept
    _summarize(requirements)
    return requirements

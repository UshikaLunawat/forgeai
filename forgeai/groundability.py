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


def apply_guard(llm: LLM, requirements: dict, chunks: list[Chunk]) -> dict:
    index = BM25Index(chunks)
    with ThreadPoolExecutor(max_workers=max(1, llm.cfg.get("concurrency", 2))) as ex:
        results = list(ex.map(lambda t: check_topic(llm, index, t), requirements["must_answer"]))

    flagged, kept = [], []
    for topic, res in zip(requirements["must_answer"], results):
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
    total = len(results)
    requirements["groundability"] = {
        "topics": results,
        "flagged": flagged,
        "summary": f"{total - len(flagged)}/{total} must-answer topics grounded in the documents; {len(flagged)} flagged as unsupported.",
    }
    return requirements

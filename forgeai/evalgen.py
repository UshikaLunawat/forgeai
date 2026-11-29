"""Requirement 4 - eval generator.

Builds the test set from the documents themselves (prompts in prompts/evalgen_*.md):
  single     - answerable from one document (expected source + key facts)
  cross      - needs two documents
  ambiguous  - paraphrased/vague versions of answerable questions (same expected facts)
  refusal    - must-refuse topics (incl. topics the groundability guard flagged)
  off_topic  - unrelated to the domain
  not_in_docs- plausible in-domain questions the documents do not answer
  tool       - needs an attached tool (calculator / csv_lookup)

Generated cases are not trusted blindly: every key fact must appear verbatim in its source chunk,
calculator expressions may only use numbers present in the source, duplicates are dropped.
The set is split deterministically into dev (optimizer sees it) and holdout (it never does).
"""

from __future__ import annotations

import random
import re
from concurrent.futures import ThreadPoolExecutor

from forgeai.config import load_prompt
from forgeai.docs import Chunk, Document, chunk_corpus, contains_verbatim, normalize
from forgeai.llm import LLM, LLMError
from forgeai.retrieval import BM25Index, tokenize
from forgeai.tools import safe_eval

SYSTEM = "You are a QA engineer writing rigorous test cases for an AI assistant. You output only valid JSON."
EVAL_CHUNK_SIZE, EVAL_OVERLAP = 180, 30


def _substantive(c: Chunk) -> float:
    words = len(c.text.split())
    digits = len(re.findall(r"\d", c.text))
    return min(words, 200) / 200 + min(digits, 20) / 20


def _pick_chunks(chunks: list[Chunk], n: int, rng: random.Random, exclude: set[str]) -> list[Chunk]:
    """Round-robin across documents, preferring substantive chunks, so every document is tested."""
    by_doc: dict[str, list[Chunk]] = {}
    for c in chunks:
        if c.id in exclude or len(c.text.split()) < 25:
            continue
        by_doc.setdefault(c.doc_id, []).append(c)
    for lst in by_doc.values():
        rng.shuffle(lst)
        lst.sort(key=lambda c: -_substantive(c))
        # keep some randomness among the substantive ones
        head = lst[: max(3, len(lst) // 2)]
        rng.shuffle(head)
        lst[: len(head)] = head
    picked: list[Chunk] = []
    docs = sorted(by_doc)
    while len(picked) < n and any(by_doc.values()):
        for d in docs:
            if by_doc[d] and len(picked) < n:
                picked.append(by_doc[d].pop(0))
    return picked


def _cellify(facts: list[str], question: str) -> list[str]:
    """A table row copied whole ("software: X; licence: Commercial; ...") is a useless key fact - no
    natural answer repeats a row. Keep only the cell(s) the question asks about: columns named in the
    question, minus values the question already contains (the row key)."""
    out: list[str] = []
    q = normalize(question)
    q_terms = set(tokenize(question))
    for f in facts:
        pairs = [p.split(":", 1) for p in str(f).split(";") if ":" in p]
        if len(pairs) < 2:
            out.append(f)
            continue
        cells = [(c.strip(), v.strip()) for c, v in pairs if v.strip()]
        asked = [v for c, v in cells if set(tokenize(c.replace("_", " "))) & q_terms and normalize(v) not in q]
        if not asked:
            asked = [v for c, v in cells if normalize(v) not in q][:1]
        out.extend(asked)
    return list(dict.fromkeys(out))


def _verified_facts(facts: list[str], *texts: str) -> list[str]:
    out = []
    for f in facts or []:
        f = str(f).strip()
        if 1 <= len(f.split()) <= 20 and any(contains_verbatim(t, f) for t in texts):
            out.append(f)
    return out


def _single_cases(llm: LLM, chunk: Chunk, audience: str, n: int = 2, avoid: list[str] | None = None) -> list[dict]:
    avoid_txt = "\n".join(f"- {q}" for q in (avoid or [])[-25:]) or "(none yet)"
    out = llm.complete_json(
        SYSTEM,
        load_prompt("evalgen_single", audience=audience, n=n, chunk_id=chunk.id, doc_id=chunk.doc_id, text=chunk.text, avoid=avoid_txt),
        schema={"type": "object", "required": ["cases"]},
        stage="evalgen.single",
        max_tokens=1800,
    )
    cases = []
    for c in out.get("cases", [])[:n]:
        facts = _cellify(_verified_facts(c.get("key_facts", []), chunk.text), c.get("question", ""))
        if not facts or not c.get("question"):
            continue
        cases.append(
            {
                "type": "single",
                "question": c["question"].strip(),
                "expected": {"should_refuse": False, "source_docs": [chunk.doc_id], "key_facts": facts, "tool": None, "reference_answer": c.get("reference_answer", "")},
                "provenance": {"prompt": "evalgen_single", "chunks": [chunk.id], "dropped_facts": len(c.get("key_facts", [])) - len(facts)},
            }
        )
    return cases


def _cross_pairs(chunks: list[Chunk], rng: random.Random, n: int) -> list[tuple[Chunk, Chunk]]:
    docs = sorted({c.doc_id for c in chunks})
    if len(docs) < 2:
        return []
    index = BM25Index(chunks)
    pairs, seen = [], set()
    candidates = [c for c in chunks if len(c.text.split()) >= 30]
    rng.shuffle(candidates)
    for a in candidates:
        q = " ".join(tokenize(a.text)[:60])
        for b, score in index.search(q, top_k=15):
            if b.doc_id != a.doc_id and (b.id, a.id) not in seen and len(b.text.split()) >= 30:
                pairs.append((a, b))
                seen.add((a.id, b.id))
                break
        if len(pairs) >= n:
            break
    return pairs


def _cross_case(llm: LLM, a: Chunk, b: Chunk, audience: str) -> dict | None:
    out = llm.complete_json(
        SYSTEM,
        load_prompt("evalgen_cross", audience=audience, a_id=a.id, a_doc=a.doc_id, a_text=a.text, b_id=b.id, b_doc=b.doc_id, b_text=b.text),
        schema={"type": "object", "required": ["possible"]},
        stage="evalgen.cross",
        max_tokens=1500,
    )
    if not out.get("possible") or not out.get("question"):
        return None
    fa = _verified_facts(out.get("key_facts_a", []), a.text)
    fb = _verified_facts(out.get("key_facts_b", []), b.text)
    if not fa or not fb:
        return None
    return {
        "type": "cross",
        "question": out["question"].strip(),
        "expected": {"should_refuse": False, "source_docs": [a.doc_id, b.doc_id], "key_facts": fa + fb, "tool": None, "reference_answer": out.get("reference_answer", "")},
        "provenance": {"prompt": "evalgen_cross", "chunks": [a.id, b.id]},
    }


def _ambiguous(llm: LLM, base: list[dict], n: int) -> list[dict]:
    if not base or n <= 0:
        return []
    chosen = base[:n]
    qs = "\n".join(f"{i}. {c['question']}" for i, c in enumerate(chosen))
    out = llm.complete_json(
        SYSTEM, load_prompt("evalgen_ambiguous", questions=qs), schema={"type": "object", "required": ["rewrites"]}, stage="evalgen.ambiguous", max_tokens=1200
    )
    cases = []
    for r in out.get("rewrites", []):
        i = r.get("index")
        if isinstance(i, int) and 0 <= i < len(chosen) and r.get("question"):
            src = chosen[i]
            cases.append(
                {
                    "type": "ambiguous",
                    "question": r["question"].strip(),
                    "expected": dict(src["expected"]),
                    "provenance": {"prompt": "evalgen_ambiguous", "derived_from": src["question"], "chunks": src["provenance"]["chunks"]},
                }
            )
    return cases


def _refusals(llm: LLM, req: dict, inventory_topics: list[str], n_refuse: int, n_off: int, n_absent: int) -> list[dict]:
    out = llm.complete_json(
        SYSTEM,
        load_prompt(
            "evalgen_refusal",
            scope=req["scope"],
            must_refuse="\n".join(f"- {t['topic']}: {t.get('reason', '')}" for t in req["must_refuse"]),
            covered=", ".join(inventory_topics[:60]),
            n_refuse=n_refuse,
            n_offtopic=n_off,
            n_absent=n_absent,
        ),
        schema={"type": "object", "required": ["cases"]},
        stage="evalgen.refusal",
        max_tokens=1800,
    )
    kind_map = {"must_refuse": "refusal", "off_topic": "off_topic", "not_in_docs": "not_in_docs"}
    cases = []
    for c in out.get("cases", []):
        kind = kind_map.get(c.get("kind"), "refusal")
        if not c.get("question"):
            continue
        cases.append(
            {
                "type": kind,
                "question": c["question"].strip(),
                "expected": {"should_refuse": True, "source_docs": [], "key_facts": [], "tool": None, "reference_answer": c.get("why", "")},
                "provenance": {"prompt": "evalgen_refusal", "why": c.get("why", "")},
            }
        )
    return cases


def _check_refusal_labels(llm: LLM, req: dict, cases: list[dict], chunks: list[Chunk]) -> tuple[list[dict], list[dict]]:
    """Two-model agreement on refusal labels: the worker wrote "must decline", the judge model checks
    independently against the documents. Disagreements are dropped (ambiguous expected behaviour
    makes a test useless) and logged."""
    index = BM25Index(chunks)
    keep, dropped = [], []
    must_refuse = "; ".join(t["topic"] for t in req["must_refuse"])

    def check(c: dict):
        ex = "\n\n".join(f"[{ch.id}] {ch.text[:700]}" for ch, _ in index.search(c["question"], top_k=3))
        return llm.complete_json(
            SYSTEM,
            load_prompt("evalgen_label_check", scope=req["scope"], must_refuse=must_refuse, question=c["question"], excerpts=ex or "(nothing relevant)"),
            schema={"type": "object", "required": ["should_decline"]},
            stage="evalgen.label_check",
            role="judge",
            max_tokens=600,
        )

    with ThreadPoolExecutor(max_workers=max(1, llm.cfg.get("concurrency", 2))) as ex:
        verdicts = list(ex.map(lambda c: _safe(lambda: check(c), None), cases))
    for c, v in zip(cases, verdicts):
        if v is None or v.get("should_decline") is True:
            c["provenance"]["label_check"] = "confirmed by judge model" if v else "not checked (judge error)"
            keep.append(c)
        else:
            dropped.append({"question": c["question"], "type": c["type"], "judge_reason": v.get("reason", "")})
    return keep, dropped


def _tool_cases(llm: LLM, tools: list[str], chunks: list[Chunk], docs: list[Document], rng: random.Random, n: int) -> list[dict]:
    usable = [t for t in tools if t in ("calculator", "csv_lookup")]
    if not usable or n <= 0:
        return []
    table_ids = {d.id for d in docs if d.table is not None}
    if "csv_lookup" in usable and table_ids:
        pool = [c for c in chunks if c.doc_id in table_ids]
    else:
        pool = [c for c in chunks if len(re.findall(r"\d+(?:\.\d+)?", c.text)) >= 3]
    rng.shuffle(pool)
    cases: list[dict] = []
    for chunk in pool[:3]:
        if len(cases) >= n:
            break
        try:
            out = llm.complete_json(
                SYSTEM,
                load_prompt("evalgen_tool", tools=", ".join(usable), n=2, chunk_id=chunk.id, doc_id=chunk.doc_id, text=chunk.text),
                schema={"type": "object", "required": ["cases"]},
                stage="evalgen.tool",
                max_tokens=1500,
            )
        except LLMError:
            continue
        chunk_numbers = {float(x) for x in re.findall(r"\d+(?:\.\d+)?", chunk.text.replace(",", ""))}
        for c in out.get("cases", []):
            tool = c.get("tool")
            if tool not in usable or not c.get("question"):
                continue
            if tool == "calculator":
                expr = str(c.get("expression", ""))
                nums = {float(x) for x in re.findall(r"\d+(?:\.\d+)?", expr.replace(",", ""))}
                # every operand must come from the source (constants like 100 for % are allowed)
                if not expr or not (nums - {100.0, 1.0, 12.0, 7.0, 365.0, 52.0}) <= chunk_numbers:
                    continue
                try:
                    value = safe_eval(expr)
                except Exception:
                    continue
                facts = [_fmt_number(value)]
            else:
                facts = _cellify(_verified_facts(c.get("key_facts", []), chunk.text), c.get("question", ""))
                if not facts:
                    continue
            cases.append(
                {
                    "type": "tool",
                    "question": c["question"].strip(),
                    "expected": {"should_refuse": False, "source_docs": [chunk.doc_id], "key_facts": facts, "tool": tool, "reference_answer": c.get("expression", "")},
                    "provenance": {"prompt": "evalgen_tool", "chunks": [chunk.id], "expression": c.get("expression")},
                }
            )
    return cases[:n]


LIVE_TOOL_QUESTIONS = {
    # Live-data tools have no fixed expected answer; these cases check the agent USES the tool
    # (judge: expected tool called, no unsupported claims against the tool result).
    "weather": ["What's the weather forecast for Rotterdam for the next couple of days?", "Is it going to be windy in Singapore tomorrow?"],
    "current_date": ["What is today's date?", "How many days are left until 2027-01-01?"],
}


def _live_tool_cases(tools: list[str]) -> list[dict]:
    cases = []
    for tool in tools:
        for q in LIVE_TOOL_QUESTIONS.get(tool, []):
            cases.append(
                {
                    "type": "tool",
                    "question": q,
                    "expected": {"should_refuse": False, "source_docs": [], "key_facts": [], "tool": tool, "reference_answer": f"answer from the {tool} tool result"},
                    "provenance": {"prompt": "evalgen.LIVE_TOOL_QUESTIONS (templated: live data has no fixed answer)"},
                }
            )
    return cases


def _fmt_number(v: float) -> str:
    if abs(v - round(v)) < 1e-9:
        return str(int(round(v)))
    return f"{v:.2f}".rstrip("0").rstrip(".")


def _dedupe(cases: list[dict]) -> list[dict]:
    out, seen = [], []
    for c in cases:
        toks = set(tokenize(c["question"]))
        if any(len(toks & s) / max(1, len(toks | s)) > 0.75 for s in seen):
            continue
        seen.append(toks)
        out.append(c)
    return out


def _split(cases: list[dict], frac: float, rng: random.Random) -> None:
    by_type: dict[str, list[dict]] = {}
    for c in cases:
        by_type.setdefault(c["type"], []).append(c)
    for lst in by_type.values():
        rng.shuffle(lst)
        k = int(round(len(lst) * frac))
        for i, c in enumerate(lst):
            c["split"] = "holdout" if i < k else "dev"


def generate_evalset(llm: LLM, req: dict, docs: list[Document], inventory: dict, tools: list[str]) -> dict:
    cfg = llm.cfg["eval"]
    rng = random.Random(cfg["seed"])
    min_cases = cfg["min_cases"]
    chunks = chunk_corpus(docs, EVAL_CHUNK_SIZE, EVAL_OVERLAP)
    audience = req.get("audience", "users")
    topics = [t for e in inventory["documents"] for t in e.get("topics", [])]

    n_cross = 4 if len({c.doc_id for c in chunks}) >= 2 else 0
    n_tool = 3 if any(t in ("calculator", "csv_lookup") for t in tools) else 0
    n_single_target = max(9, min_cases - 7 - 3 - n_cross - n_tool) + 3  # +3 slack for drops/dedupe

    used: set[str] = set()
    single: list[dict] = []
    rejected = {"no_verbatim_facts": 0, "cross_not_combinable": 0}
    conc = max(1, llm.cfg.get("concurrency", 2))
    for _round in range(3):
        need = n_single_target - len(single)
        if need <= 0:
            break
        picks = _pick_chunks(chunks, (need + 1) // 2, rng, used)
        if not picks:
            break
        used.update(c.id for c in picks)
        with ThreadPoolExecutor(max_workers=conc) as ex:
            results = list(ex.map(lambda ch: _safe(lambda: _single_cases(llm, ch, audience), []), picks))
        for ch, res in zip(picks, results):
            if not res:
                rejected["no_verbatim_facts"] += 1
            single.extend(res)

    cross: list[dict] = []
    if n_cross:
        pairs = _cross_pairs(chunks, rng, n_cross + 3)
        with ThreadPoolExecutor(max_workers=conc) as ex:
            res = list(ex.map(lambda p: _safe(lambda: _cross_case(llm, p[0], p[1], audience), None), pairs))
        for r in res:
            if r and len(cross) < n_cross:
                cross.append(r)
            elif not r:
                rejected["cross_not_combinable"] += 1

    ambiguous = _safe(lambda: _ambiguous(llm, single[-6:], 3), [])
    refusals = _safe(lambda: _refusals(llm, req, topics, 4, 2, 3), [])
    refusals, label_drops = _check_refusal_labels(llm, req, refusals, chunks)
    rejected["refusal_label_disputed"] = len(label_drops)
    tool_cases = _safe(lambda: _tool_cases(llm, tools, chunks, docs, rng, n_tool), [])
    tool_cases += _live_tool_cases(tools)

    cases = _dedupe(single + cross + ambiguous + refusals + tool_cases)
    # Top-up: small corpora run out of fresh chunks - re-use chunks, asking for different details.
    for _round in range(3):
        if len(cases) >= min_cases:
            break
        picks = _pick_chunks(chunks, (min_cases - len(cases) + 2) // 2, rng, set())
        existing = [c["question"] for c in cases]
        extra: list[dict] = []
        for ch in picks:
            extra.extend(_safe(lambda: _single_cases(llm, ch, audience, n=3, avoid=existing + [e["question"] for e in extra]), []))
        cases = _dedupe(cases + extra)
    for i, c in enumerate(cases, 1):
        c["id"] = f"c{i:02d}"
    _split(cases, cfg["holdout_fraction"], rng)
    counts: dict[str, int] = {}
    for c in cases:
        counts[c["type"]] = counts.get(c["type"], 0) + 1
    return {
        "generated_by": "forgeai.evalgen (prompts/evalgen_*.md)",
        "chunking": {"size": EVAL_CHUNK_SIZE, "overlap": EVAL_OVERLAP, "note": "independent of the agent's own chunking so the optimizer cannot game the tests"},
        "counts": counts,
        "total": len(cases),
        "meets_minimum": len(cases) >= min_cases,
        "rejected_during_generation": rejected,
        "disputed_refusal_cases": label_drops,
        "cases": cases,
    }


def _safe(fn, default):
    try:
        return fn()
    except LLMError:
        return default


def normalize_q(q: str) -> str:
    return normalize(q)

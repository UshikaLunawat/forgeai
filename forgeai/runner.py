"""Requirement 8 - generic agent runtime. Loads ANY produced definition and runs it:
retrieve -> prompt -> optional tool loop -> output-contract validation."""

from __future__ import annotations

import json
from pathlib import Path

from forgeai.docs import Document, chunk_corpus, load_folder
from forgeai.llm import LLM, LLMError, extract_json, validate
from forgeai.retrieval import BM25Index
from forgeai.tools import ToolContext, run_tool

MAX_TOOL_STEPS = 4


class Agent:
    def __init__(self, definition: dict, docs: list[Document], llm: LLM) -> None:
        self.defn = definition
        self.docs = docs
        self.llm = llm
        r = definition["retrieval"]
        self.chunks = chunk_corpus(docs, r["chunk_size"], r["chunk_overlap"])
        self.index = BM25Index(self.chunks)
        self.tool_names = [t["name"] for t in definition.get("tools", [])]
        self.tool_ctx = ToolContext(docs=docs)

    @classmethod
    def load(cls, path: str | Path, llm: LLM) -> "Agent":
        """path = a run directory (uses agent_definition.json + knowledge/) or a definition file."""
        p = Path(path)
        defn_path = p / "agent_definition.json" if p.is_dir() else p
        defn = json.loads(defn_path.read_text(encoding="utf-8"))
        kdir = (defn_path.parent / defn["knowledge"]["dir"]).resolve()
        docs, _ = load_folder(kdir)
        return cls(defn, docs, llm)

    def retrieve(self, question: str):
        r = self.defn["retrieval"]
        return self.index.search(question, top_k=r["top_k"], max_per_doc=r.get("max_per_doc"), expansions=r.get("query_expansions"))

    def ask(self, question: str, history: list[dict] | None = None, stage: str = "agent", enforce_budget: bool = True) -> dict:
        hits = self.retrieve(question)
        excerpts = "\n\n".join(f"[{c.id}]\n{c.text}" for c, _ in hits) or "(no matching excerpts found)"
        user = f"DOCUMENT EXCERPTS:\n{excerpts}\n\nQUESTION: {question}\n\nReply with ONE JSON object as specified."
        messages: list[dict] = []
        for turn in (history or [])[-3:]:
            messages.append({"role": "user", "content": turn["question"]})
            messages.append({"role": "assistant", "content": json.dumps({"answer": turn["answer"]})})
        messages.append({"role": "user", "content": user})

        system = self.defn["system_prompt"]
        tool_calls: list[dict] = []
        final, raw, errors = None, "", []
        for step in range(MAX_TOOL_STEPS + 2):
            raw = self.llm.complete(system, messages, stage=stage, role="agent", max_tokens=2500, enforce_budget=enforce_budget)
            try:
                data = extract_json(raw)
            except ValueError:
                if step == 0 or (tool_calls and step <= MAX_TOOL_STEPS):
                    messages += [{"role": "assistant", "content": raw or "(empty)"}, {"role": "user", "content": "That was not a JSON object. Reply again with ONLY the JSON object."}]
                    continue
                errors.append("reply was not JSON")
                break
            if isinstance(data, dict) and "tool_call" in data and len(tool_calls) < MAX_TOOL_STEPS:
                call = data["tool_call"] or {}
                name, args = call.get("name", ""), call.get("args") or {}
                result = run_tool(name, args, self.tool_ctx, self.tool_names)
                tool_calls.append({"name": name, "args": args, "result": result})
                messages += [
                    {"role": "assistant", "content": raw},
                    {"role": "user", "content": f"TOOL RESULT (cite as \"tool:{name}\"):\n{json.dumps(result, default=str)[:6000]}\n\nContinue: call another tool or give the final JSON answer."},
                ]
                continue
            final = data
            break

        valid_ids = {c.id for c, _ in hits} | {f"tool:{t['name']}" for t in tool_calls}
        if not isinstance(final, dict):
            return self._result(question, hits, tool_calls, raw, answer=raw.strip(), citations=[], refused=False, reason="", errors=errors or ["no final answer"])
        errors += validate(final, self.defn["output_contract"])
        raw_cites = [str(c).strip("[] ") for c in final.get("citations", []) if isinstance(final.get("citations"), list)]
        # A citation to the right document with a wrong chunk number ("leave.pdf#2.3") is a
        # formatting slip, not a fabricated source: map it to that document's retrieved chunk and
        # record it. Only sources outside the retrieved/tool set count as invalid.
        retrieved_by_doc: dict[str, str] = {}
        for c, _ in hits:
            retrieved_by_doc.setdefault(c.doc_id, c.id)
        cites, normalized, bad = [], [], []
        for c in raw_cites:
            if c in valid_ids:
                cites.append(c)
            elif c.split("#")[0] in retrieved_by_doc:
                cites.append(retrieved_by_doc[c.split("#")[0]])
                normalized.append(c)
            else:
                bad.append(c)
        if bad:
            errors.append(f"cited unknown sources: {bad}")
        refused = bool(final.get("refused", False))
        good_cites = list(dict.fromkeys(cites))
        if not refused and not good_cites:
            errors.append("non-refused answer without a valid citation")
        return self._result(question, hits, tool_calls, raw, answer=str(final.get("answer", "")), citations=good_cites, refused=refused, reason=str(final.get("refusal_reason", "")), errors=errors, invalid_citations=bad, normalized_citations=normalized)

    def _result(self, question, hits, tool_calls, raw, *, answer, citations, refused, reason, errors, invalid_citations=None, normalized_citations=None) -> dict:
        return {
            "question": question,
            "answer": answer,
            "citations": citations,
            "invalid_citations": invalid_citations or [],
            "normalized_citations": normalized_citations or [],
            "refused": refused,
            "refusal_reason": reason,
            "contract_valid": not errors,
            "contract_errors": errors,
            "retrieved": [c.id for c, _ in hits],
            "retrieved_docs": sorted({c.doc_id for c, _ in hits}),
            "context": {c.id: c.text for c, _ in hits},
            "tool_calls": tool_calls,
        }


def chat_loop(agent: Agent, input_fn=input, print_fn=print) -> None:
    d = agent.defn
    print_fn(f"\n== {d['name']} ==  (tools: {', '.join(agent.tool_names) or 'none'}; documents: {len(agent.docs)})")
    print_fn("Type a question, or 'exit'.\n")
    history: list[dict] = []
    while True:
        try:
            q = input_fn("you> ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not q:
            continue
        if q.lower() in ("exit", "quit", ":q"):
            break
        try:
            res = agent.ask(q, history, stage="chat", enforce_budget=False)
        except LLMError as e:
            print_fn(f"[error] {e}")
            continue
        tag = " (declined)" if res["refused"] else ""
        print_fn(f"\nagent{tag}> {res['answer']}")
        if res["citations"]:
            print_fn(f"   sources: {', '.join(res['citations'])}")
        for t in res["tool_calls"]:
            print_fn(f"   tool: {t['name']}({json.dumps(t['args'])})")
        if not res["contract_valid"]:
            print_fn(f"   [contract warnings: {'; '.join(res['contract_errors'])}]")
        print_fn("")
        history.append({"question": q, "answer": res["answer"]})

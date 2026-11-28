"""Requirement 6b - optimizer: targeted fixes, max 3 iterations, every change logged.

Each iteration: take the dev-split failures (holdout is never shown here), group them by the critic's
category, pick the biggest groups, and apply ONE targeted fix per group:

  retrieval_miss -> retrieval parameters (top_k / per-doc cap) or verified query expansions
  hallucination  -> a grounding rule
  wrong_refusal  -> a scope rule (over-refusal) or decline topics + rule (under-refusal)
  prompt_defect  -> an answering rule (completeness, tool use, output format)

Never a full regeneration: only the named section / parameter changes. Proposed prompt rules are
checked for test-set leakage (they may not contain any expected fact or test question). The fixed
agent is re-evaluated on the FULL set; the change is kept only if the dev score improves (or ties
with fewer hallucinations), otherwise it is reverted and the rejection is logged too.
"""

from __future__ import annotations

import copy
import difflib
import json

from forgeai.config import load_prompt
from forgeai.docs import Document, chunk_corpus, contains_verbatim, normalize
from forgeai.evalgen import EVAL_CHUNK_SIZE, EVAL_OVERLAP
from forgeai.evaluate import run_eval
from forgeai.generator import compose_system_prompt
from forgeai.llm import LLM, BudgetExceeded, LLMError
from forgeai.retrieval import BM25Index

SYSTEM = "You are a senior GenAI engineer fixing a generated assistant. You output only valid JSON."
MEANING = {
    "hallucination": "The assistant stated things the provided document excerpts do not support.",
    "wrong_refusal:over_refusal": "The assistant declined questions that the provided excerpts DO answer.",
    "wrong_refusal:under_refusal": "The assistant answered questions it must decline (out of scope, must-refuse topics, or information not in the documents).",
    "prompt_defect": "The assistant had the right excerpts and did not hallucinate, but its answer was incomplete, skipped a needed tool, or broke the output format.",
}
MAX_TOP_K = 10


def _examples(results: list[dict], ids: list[str], cases: dict, limit: int = 5) -> str:
    out = []
    for r in results:
        if r["case_id"] not in ids or len(out) >= limit:
            continue
        v = r["verdict"]
        c = cases[r["case_id"]]
        out.append(
            f"- Q: {c['question']}\n  expected: {'DECLINE' if c['expected']['should_refuse'] else 'answer containing the key facts'}\n"
            f"  agent answer: {r['response']['answer'][:400]}\n  agent declined: {r['response']['refused']}\n  judge: {v['reason']}"
            + (f"\n  unsupported claims: {v['unsupported_claims'][:3]}" if v["unsupported_claims"] else "")
        )
    return "\n".join(out)


def _leaks(rule: str, all_cases: list[dict]) -> list[str]:
    hits = []
    for c in all_cases:
        for f in c["expected"].get("key_facts", []):
            if len(normalize(f)) >= 6 and contains_verbatim(rule, f):
                hits.append(f)
        if contains_verbatim(rule, c["question"]):
            hits.append(c["question"])
    return hits


def _retrieval_fix(llm: LLM, defn: dict, docs: list[Document], ids: list[str], cases: dict, results: list[dict]) -> dict | None:
    r = defn["retrieval"]
    agent_chunks = chunk_corpus(docs, r["chunk_size"], r["chunk_overlap"])
    index = BM25Index(agent_chunks)
    ranks = []
    for cid in ids:
        c = cases[cid]
        for d in c["expected"]["source_docs"]:
            ranks.append(index.rank_of(c["question"], d, r.get("query_expansions")) or 99)
    near = [x for x in ranks if x <= r["top_k"] + 4]
    if ranks and len(near) >= len(ranks) / 2 and r["top_k"] < MAX_TOP_K:
        new_k = min(MAX_TOP_K, r["top_k"] + 2)
        return {
            "category": "retrieval_miss", "target": "retrieval.top_k / max_per_doc",
            "change": {"retrieval": {"top_k": new_k, "max_per_doc": r.get("max_per_doc", 3) + 1}},
            "why": f"expected sources ranked {sorted(ranks)} - mostly just below the cut-off top_k={r['top_k']}; widening the window is the cheapest fix.",
        }
    # vocabulary mismatch -> query expansions grounded in the real passages
    eval_chunks = {c.id: c for c in chunk_corpus(docs, EVAL_CHUNK_SIZE, EVAL_OVERLAP)}
    ex_lines = []
    for cid in ids[:5]:
        c = cases[cid]
        passages = [eval_chunks[x].text[:600] for x in c.get("provenance", {}).get("chunks", []) if x in eval_chunks]
        if passages:
            ex_lines.append(f"QUESTION: {c['question']}\nPASSAGE THAT SHOULD BE FOUND: {passages[0]}")
    if not ex_lines:
        return None
    out = llm.complete_json(SYSTEM, load_prompt("optimizer_expansion", examples="\n\n".join(ex_lines)), schema={"type": "object", "required": ["expansions"]}, stage="optimizer.expansion", max_tokens=1500)
    corpus = normalize(" ".join(d.text for d in docs))
    questions = normalize(" ".join(cases[i]["question"] for i in ids))
    clean: dict[str, list[str]] = {}
    for k, vals in (out.get("expansions") or {}).items():
        if not isinstance(vals, list) or normalize(k) not in questions:
            continue
        good = [v for v in vals if isinstance(v, str) and normalize(v) and normalize(v) in corpus]
        if good:
            clean[k.lower()] = good[:4]
    if not clean:
        return None
    merged = {**r.get("query_expansions", {}), **clean}
    return {
        "category": "retrieval_miss", "target": "retrieval.query_expansions",
        "change": {"retrieval": {"query_expansions": merged}},
        "why": f"vocabulary mismatch between questions and documents; verified expansions (keys in questions, values in documents): {clean}. {out.get('rationale', '')}",
    }


def _prompt_fix(llm: LLM, defn: dict, key: str, ids: list[str], cases: dict, results: list[dict], all_cases: list[dict]) -> dict | None:
    s = defn["prompt_sections"]
    out = llm.complete_json(
        SYSTEM,
        load_prompt(
            "optimizer_rule",
            category=key,
            meaning=MEANING.get(key, MEANING.get(key.split(":")[0], "")),
            scope=s["scope"],
            strategy=s["answering_strategy"],
            rules="\n".join(f"- {x}" for x in s["rules"]) or "(none)",
            examples=_examples(results, ids, cases),
        ),
        schema={"type": "object", "required": ["rule"]},
        stage="optimizer.rule",
        max_tokens=1500,
    )
    rule = " ".join(str(out.get("rule", "")).split())
    if not rule:
        return None
    leaks = _leaks(rule, all_cases)
    if leaks:
        return {"category": key, "rejected": True, "why": f"proposed rule leaked test content {leaks[:2]} - discarded", "rule": rule}
    change: dict = {"rules_add": [rule]}
    if key.endswith("under_refusal"):
        topics = [t for t in out.get("refuse_topics", []) if isinstance(t, str) and t.strip()][:4]
        if topics:
            change["refuse_topics_add"] = topics
    return {"category": key, "target": "prompt_sections.rules" + (" + scope" if "refuse_topics_add" in change else ""), "change": change, "why": out.get("rationale", "")}


def apply_change(defn: dict, change: dict) -> dict:
    new = copy.deepcopy(defn)
    if "retrieval" in change:
        new["retrieval"].update(change["retrieval"])
    for rule in change.get("rules_add", []):
        new["prompt_sections"]["rules"].append(rule)
    for t in change.get("refuse_topics_add", []):
        new["prompt_sections"]["scope"] = new["prompt_sections"]["scope"].replace(
            "Also decline anything unrelated", f"- {t}: added by optimizer after under-refusal failures\nAlso decline anything unrelated"
        )
    new["system_prompt"] = compose_system_prompt(new)
    return new


def diff_definitions(old: dict, new: dict) -> str:
    d = list(difflib.unified_diff(old["system_prompt"].splitlines(), new["system_prompt"].splitlines(), "system_prompt (before)", "system_prompt (after)", lineterm="", n=1))
    if old["retrieval"] != new["retrieval"]:
        d.append(f"retrieval: {json.dumps(old['retrieval'], sort_keys=True)}\n        -> {json.dumps(new['retrieval'], sort_keys=True)}")
    return "\n".join(d)


def propose_fixes(llm: LLM, defn: dict, docs: list[Document], ev: dict, cases_by_id: dict, all_cases: list[dict], max_fixes: int) -> list[dict]:
    dev_fail = [r for r in ev["results"] if not r["verdict"]["passed"] and r["verdict"]["split"] == "dev"]
    groups: dict[str, list[str]] = {}
    for r in dev_fail:
        v = r["verdict"]
        key = v["category"] + (f":{v['subtype']}" if v["category"] == "wrong_refusal" else "")
        groups.setdefault(key, []).append(r["case_id"])
    fixes = []
    for key, ids in sorted(groups.items(), key=lambda kv: -len(kv[1])):
        if len([f for f in fixes if not f.get("rejected")]) >= max_fixes:
            break
        try:
            if key == "retrieval_miss":
                fix = _retrieval_fix(llm, defn, docs, ids, cases_by_id, ev["results"])
            else:
                fix = _prompt_fix(llm, defn, key, ids, cases_by_id, ev["results"], all_cases)
        except LLMError as e:
            fix = {"category": key, "rejected": True, "why": f"optimizer call failed: {e}"}
        if fix:
            fix["addresses"] = ids
            fixes.append(fix)
    return fixes


def _fix_key(f: dict) -> str:
    return f["category"] + "|" + json.dumps(f.get("change", {}), sort_keys=True)


def _better(new: dict, old: dict) -> bool:
    n, o = new["scorecard"], old["scorecard"]
    nd, od = n["dev_pass_rate"] or 0, o["dev_pass_rate"] or 0
    if nd > od + 1e-9:
        return True
    return abs(nd - od) < 1e-9 and n["hallucination_cases"] < o["hallucination_cases"]


def optimize(llm: LLM, defn: dict, docs: list[Document], cases: list[dict], baseline: dict, on_iteration=None, log=print) -> dict:
    cfg = llm.cfg["loop"]
    cases_by_id = {c["id"]: c for c in cases}
    best_defn, best_eval = defn, baseline
    history = [{"iteration": 0, "scorecard": baseline["scorecard"], "accepted": True, "note": "baseline (tournament winner)"}]
    changelog: list[dict] = []
    stop_reason = f"reached max iterations ({cfg['max_iterations']})"
    per_iter_tokens = None
    queue: list[dict] = []
    tried: set[str] = set()

    for it in range(1, cfg["max_iterations"] + 1):
        dev = best_eval["scorecard"]["dev_pass_rate"] or 0
        if dev >= cfg["target_pass_rate"]:
            stop_reason = f"dev pass rate {dev:.0%} reached target {cfg['target_pass_rate']:.0%}"
            break
        led = llm.ledger
        if per_iter_tokens and led.max_total_tokens and led.total_tokens + per_iter_tokens > led.max_total_tokens:
            stop_reason = f"budget: another iteration (~{per_iter_tokens} tokens) would exceed the token budget"
            break
        tokens_before = led.total_tokens
        try:
            if queue:
                # previous combined attempt was reverted: isolate its fixes one at a time
                applicable = [queue.pop(0)]
            else:
                fixes = propose_fixes(llm, best_defn, docs, best_eval, cases_by_id, cases, cfg["max_fixes_per_iteration"])
                for f in fixes:
                    if f.get("rejected"):
                        changelog.append({"iteration": it, "category": f["category"], "status": "discarded before testing", "why": f["why"], "addresses": f.get("addresses", [])})
                applicable = [f for f in fixes if not f.get("rejected") and _fix_key(f) not in tried]
            if not applicable:
                stop_reason = "no untried fix could be proposed for the remaining failures"
                break
            for f in applicable:
                tried.add(_fix_key(f))
            cand = best_defn
            for f in applicable:
                cand = apply_change(cand, f["change"])
            log(f"  iteration {it}: testing {len(applicable)} fix(es): {', '.join(f['category'] for f in applicable)}")
            ev = run_eval(llm, cand, docs, cases, f"iter{it}")
        except BudgetExceeded as e:
            stop_reason = f"budget exhausted during iteration {it}: {e}"
            break
        per_iter_tokens = led.total_tokens - tokens_before
        accepted = _better(ev, best_eval)
        before, after = best_eval["scorecard"], ev["scorecard"]
        fixed_ids = {r["case_id"] for r in ev["results"] if r["verdict"]["passed"]}
        for f in applicable:
            changelog.append(
                {
                    "iteration": it,
                    "category": f["category"],
                    "target": f["target"],
                    "status": "accepted" if accepted else "reverted (no dev improvement)",
                    "what_changed": f["change"],
                    "why": f["why"],
                    "addresses": f["addresses"],
                    "now_passing": sorted(set(f["addresses"]) & fixed_ids),
                    "dev_before": before["dev_pass_rate"], "dev_after": after["dev_pass_rate"],
                    "overall_before": before["pass_rate"], "overall_after": after["pass_rate"],
                    "holdout_before": before["holdout_pass_rate"], "holdout_after": after["holdout_pass_rate"],
                    "diff": diff_definitions(best_defn, cand),
                }
            )
        history.append({"iteration": it, "scorecard": after, "accepted": accepted, "fixes": [f["category"] for f in applicable], "tokens": per_iter_tokens})
        if on_iteration:
            on_iteration(it, cand, ev, accepted)
        gain = (after["dev_pass_rate"] or 0) - (before["dev_pass_rate"] or 0)
        if accepted:
            best_defn, best_eval = cand, ev
        log(f"  iteration {it}: dev {before['dev_pass_rate']} -> {after['dev_pass_rate']} ({'kept' if accepted else 'reverted'})")
        if not accepted and len(applicable) > 1:
            queue = list(applicable)  # next iterations test each fix in isolation
            continue
        if accepted and gain < cfg["min_gain"] and it < cfg["max_iterations"]:
            stop_reason = f"early stop: iteration {it} gained only {gain:+.0%} dev (< min_gain {cfg['min_gain']:.0%}) - not paying for itself"
            break
    return {"definition": best_defn, "eval": best_eval, "history": history, "changelog": changelog, "stop_reason": stop_reason}

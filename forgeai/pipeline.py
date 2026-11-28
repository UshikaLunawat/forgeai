"""The factory, end to end: brief + documents -> requirements -> agent -> evals -> judge -> fix loop -> report."""

from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Callable

from forgeai import evalgen, generator, groundability, intake, report
from forgeai.docs import chunk_corpus, load_folder
from forgeai.evaluate import run_eval
from forgeai.judge import judge_canaries
from forgeai.llm import LLM, BudgetExceeded
from forgeai.optimizer import optimize


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False, default=str), encoding="utf-8")


def _trim_eval(ev: dict) -> dict:
    return {"label": ev["label"], "scorecard": ev["scorecard"], "results": ev["results"]}


def tournament(llm: LLM, req: dict, docs, tools: dict, cases: list[dict], run_dir: Path, log) -> tuple[dict, dict]:
    """Stretch: several candidate prompts, the eval set picks the winner (each scored independently on
    the same dev sample - no pairwise judging, so no position bias)."""
    tcfg = llm.cfg["tournament"]
    cands = generator.prompt_candidates(llm, req, tcfg["candidates"])
    dev = [c for c in cases if c["split"] == "dev"]
    rng = random.Random(llm.cfg["eval"]["seed"])
    by_type: dict[str, list] = {}
    for c in dev:
        by_type.setdefault(c["type"], []).append(c)
    sample: list[dict] = []
    while len(sample) < min(tcfg["sample_cases"], len(dev)):
        for lst in by_type.values():
            if lst and len(sample) < tcfg["sample_cases"]:
                sample.append(lst.pop(rng.randrange(len(lst))))
    rows, defs = [], {}
    for cand in cands:
        d = generator.build_definition(req, docs, tools, cand, run_dir, llm)
        ev = run_eval(llm, d, docs, sample, f"tournament.{cand['label']}")
        s = ev["scorecard"]
        rows.append({"label": cand["label"], "pass_rate": s["pass_rate"], "hallucinations": s["hallucination_cases"], "prompt_chars": len(d["system_prompt"]), "case_results": {r["case_id"]: r["verdict"]["passed"] for r in ev["results"]}})
        defs[cand["label"]] = d
        log(f"  candidate '{cand['label']}': {s['pass_rate']:.0%} on {len(sample)} cases")
    best = sorted(rows, key=lambda r: (-(r["pass_rate"] or 0), r["hallucinations"], r["prompt_chars"]))[0]
    return defs[best["label"]], {"sample_size": len(sample), "sample_case_ids": [c["id"] for c in sample], "candidates": rows, "winner": best["label"], "candidate_prompts": cands}


def draft_questions(brief: str, docs_dir: str | Path, llm: LLM) -> list[dict]:
    """UI helper: inventory the documents and return the <=5 clarifying questions with defaults.
    Identical prompts are reused by build() afterwards (disk cache), so nothing is paid twice."""
    docs, skipped = load_folder(docs_dir)
    inv = intake.build_inventory(llm, docs, skipped)
    return intake.interview(llm, brief, inv, ask=None)


def build(
    brief: str,
    docs_dir: str | Path,
    out_dir: str | Path,
    llm: LLM,
    *,
    unattended: bool = True,
    ask: Callable[[str, str], str] | None = None,
    preset_answers: list[str] | None = None,
    checkpoint_input: Callable | None = None,
    log: Callable[[str], None] = print,
    stop_after_requirements: bool = False,
    approved_requirements: dict | None = None,
) -> dict:
    """Run the factory. For a UI human checkpoint: call once with stop_after_requirements=True,
    let the requester edit/approve, then call again with approved_requirements=<edited dict>."""
    run = Path(out_dir)
    run.mkdir(parents=True, exist_ok=True)
    (run / "brief.txt").write_text(brief.strip() + "\n", encoding="utf-8")
    status = {"stage": "start", "completed": False}
    try:
        log("[1/9] Loading documents")
        docs, skipped = load_folder(docs_dir)
        if not docs:
            raise RuntimeError(f"no readable documents in {docs_dir} (skipped: {skipped})")
        generator.copy_knowledge(docs, run)
        log(f"  {len(docs)} documents ({', '.join(d.id for d in docs)}); skipped: {skipped or 'none'}")

        if approved_requirements is not None:
            log("[2/9] Intake: using the requirements approved by the requester")
            inv = json.loads((run / "inventory.json").read_text(encoding="utf-8"))
            req = approved_requirements
            req.setdefault("approved_by", "requester (web UI)")
            log("[3/9] Groundability guard: already applied before approval")
            write_json(run / "requirements.json", req)
            (run / "requirements.md").write_text(intake.render_requirements_md(req), encoding="utf-8")
        else:
            status["stage"] = "intake"
            log("[2/9] Intake: inventorying documents and interviewing the requester")
            inv = intake.build_inventory(llm, docs, skipped)
            write_json(run / "inventory.json", inv)
            qa = intake.interview(llm, brief, inv, ask=None if unattended else ask, preset_answers=preset_answers)
            req = intake.write_requirements(llm, brief, qa, inv)

            status["stage"] = "groundability"
            log("[3/9] Groundability guard")
            req = groundability.apply_guard(llm, req, chunk_corpus(docs, 180, 30), docs)
            log(f"  {req['groundability']['summary']}")
            write_json(run / "requirements.json", req)
            (run / "requirements.md").write_text(intake.render_requirements_md(req), encoding="utf-8")
            if stop_after_requirements:
                return {"run_dir": str(run), "requirements": req}
            if not unattended:
                req = intake.human_checkpoint(req, run, input_fn=checkpoint_input or input, print_fn=log)
                write_json(run / "requirements.json", req)
                (run / "requirements.md").write_text(intake.render_requirements_md(req), encoding="utf-8")

        status["stage"] = "tools"
        log("[4/9] Selecting tools")
        tools = generator.select_tools(llm, req, docs)
        log(f"  attached: {[t['name'] for t in tools['attached']] or 'none'}; rejected: {[t['name'] for t in tools['rejected']]}")
        # Topics the documents can't answer but a tool could: keep them only if that tool was attached.
        req = groundability.finalize_tool_topics(req, [t["name"] for t in tools["attached"]])
        log(f"  groundability after tool selection: {req['groundability']['summary']}")
        write_json(run / "requirements.json", req)
        (run / "requirements.md").write_text(intake.render_requirements_md(req), encoding="utf-8")

        status["stage"] = "evalgen"
        log("[5/9] Generating the eval set from the documents")
        evalset = evalgen.generate_evalset(llm, req, docs, inv, [t["name"] for t in tools["attached"]])
        write_json(run / "evalset.json", evalset)
        log(f"  {evalset['total']} cases: {evalset['counts']}")
        cases = evalset["cases"]

        status["stage"] = "judge_canaries"
        log("[6/9] Probing the judge with canary answers")
        canaries = judge_canaries(llm, cases)
        write_json(run / "judge_canaries.json", canaries)
        log(f"  judge agreement on canaries: {canaries['agreement']}")

        status["stage"] = "tournament"
        log("[7/9] Prompt tournament")
        defn, tour = tournament(llm, req, docs, tools, cases, run, log)
        write_json(run / "tournament.json", tour)
        log(f"  winner: {tour['winner']}")

        status["stage"] = "baseline_eval"
        log("[8/9] Baseline evaluation + critic/optimizer loop (max 3 iterations)")
        baseline = run_eval(llm, defn, docs, cases, "iter0")
        write_json(run / "iterations" / "iter_0" / "agent_definition.json", defn)
        write_json(run / "iterations" / "iter_0" / "results.json", _trim_eval(baseline))
        log(f"  baseline: overall {baseline['scorecard']['pass_rate']:.0%}, dev {baseline['scorecard']['dev_pass_rate']:.0%}")

        def on_iter(it, cand, ev, accepted):
            write_json(run / "iterations" / f"iter_{it}" / "agent_definition.json", cand)
            write_json(run / "iterations" / f"iter_{it}" / "results.json", {**_trim_eval(ev), "accepted": accepted})

        status["stage"] = "optimize"
        opt = optimize(llm, defn, docs, cases, baseline, on_iteration=on_iter, log=log)
        final_defn, final_eval = opt["definition"], opt["eval"]
        status["completed"] = True
    except BudgetExceeded as e:
        status["error"] = f"budget exhausted at stage '{status['stage']}': {e}"
        log("  " + status["error"])
        write_json(run / "ledger.json", llm.ledger.summary())
        write_json(run / "status.json", status)
        raise

    log("[9/9] Writing agent definition, scorecards and report")
    write_json(run / "agent_definition.json", final_defn)
    write_json(run / "final_results.json", _trim_eval(final_eval))
    write_json(run / "scorecards.json", opt["history"])
    write_json(run / "changelog.json", opt["changelog"])
    sc_md = report.scorecard_md(opt["history"])
    (run / "scorecard.md").write_text(sc_md, encoding="utf-8")
    (run / "changelog.md").write_text(report.changelog_md(opt["changelog"], opt["stop_reason"]), encoding="utf-8")
    fact_sources: dict[str, int] = {}
    for r in final_eval["results"]:
        for f in r["verdict"]["facts"]:
            fact_sources[f["by"]] = fact_sources.get(f["by"], 0) + 1
    ledger = llm.ledger.summary()
    write_json(run / "ledger.json", ledger)
    rep = report.build_report(
        {"requirements": req, "definition": final_defn, "final_eval": final_eval, "optimization": opt, "evalset": evalset, "canaries": canaries,
         "tournament": tour, "ledger": ledger, "scorecard_md": sc_md, "fact_sources": fact_sources}
    )
    (run / "report.md").write_text(rep, encoding="utf-8")
    write_json(run / "status.json", status)
    s = final_eval["scorecard"]
    log(f"\nDone. Final: overall {s['pass_rate']:.0%} (dev {s['dev_pass_rate']:.0%}, holdout {s['holdout_pass_rate']:.0%}). Report: {run / 'report.md'}")
    return {"run_dir": str(run), "scorecard": s, "stop_reason": opt["stop_reason"]}


def regress(old_run: str | Path, new_docs: str | Path, out_dir: str | Path, llm: LLM, log=print) -> dict:
    """Stretch: documents changed -> regenerate the agent and re-run the OLD eval set against it.
    Cases whose expected facts vanished from the new documents are reported as stale tests, not
    regressions."""
    old = Path(old_run)
    brief = (old / "brief.txt").read_text(encoding="utf-8")
    old_cases = json.loads((old / "evalset.json").read_text(encoding="utf-8"))["cases"]
    old_results = {r["case_id"]: r["verdict"]["passed"] for r in json.loads((old / "final_results.json").read_text(encoding="utf-8"))["results"]}
    log("Regenerating the agent on the changed documents (unattended)...")
    build(brief, new_docs, out_dir, llm, unattended=True, log=log)
    out = Path(out_dir)
    docs, _ = load_folder(out / "knowledge")
    new_defn = json.loads((out / "agent_definition.json").read_text(encoding="utf-8"))
    from forgeai.docs import contains_verbatim

    corpus = {d.id: d.text for d in docs}
    stale = set()
    for c in old_cases:
        facts = c["expected"].get("key_facts", [])
        if facts and c["type"] != "tool" and not all(any(contains_verbatim(t, f) for t in corpus.values()) for f in facts):
            stale.add(c["id"])
    log("Re-running the OLD eval set against the regenerated agent...")
    ev = run_eval(llm, new_defn, docs, old_cases, "regression")
    rows = []
    for r in ev["results"]:
        cid = r["case_id"]
        was, now = old_results.get(cid), r["verdict"]["passed"]
        status = "stale test (facts no longer in documents)" if cid in stale else ("BROKE" if was and not now else "fixed" if (was is False and now) else "unchanged")
        rows.append({"case_id": cid, "question": r["question"], "before": was, "after": now, "status": status, "reason": r["verdict"]["reason"]})
    summary = {s: sum(1 for x in rows if x["status"] == s) for s in {x["status"] for x in rows}}
    write_json(out / "regression.json", {"old_run": str(old), "summary": summary, "cases": rows, "scorecard_old_set_new_agent": ev["scorecard"]})
    L = ["# Regression report", "", f"Old run: `{old}`  ->  new run: `{out}`", "", f"Summary: {summary}", "", "| Case | Before | After | Status | Question |", "|---|---|---|---|---|"]
    for x in rows:
        L.append(f"| {x['case_id']} | {x['before']} | {x['after']} | {x['status']} | {x['question'][:90]} |")
    (out / "regression.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    log(f"Regression summary: {summary}")
    return summary

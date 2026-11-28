"""ForgeAI web UI: overview of demo runs, run explorer, chat with any produced agent, and the factory
itself (with clarifying questions and a requirements-approval checkpoint).

    streamlit run app.py

Hosted: set GROQ_API_KEY (and optionally FORGEAI_ACCESS_CODE to lock the Build page) in Streamlit secrets.
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

import pandas as pd
import streamlit as st

# ---- secrets -> environment (Streamlit Cloud) -------------------------------------------------
try:
    for _k in ("GROQ_API_KEY", "FORGEAI_ACCESS_CODE", "FORGEAI_CHAT_LIMIT"):
        if _k in st.secrets and not os.environ.get(_k):
            os.environ[_k] = str(st.secrets[_k])
except Exception:  # no secrets file locally
    pass

from forgeai.config import ROOT, load_config  # noqa: E402
from forgeai.llm import LLM, LLMError, detect_backend  # noqa: E402

RUNS = ROOT / "runs"
UPLOADS = ROOT / "scratch" / "uploads"
CHAT_LIMIT = int(os.environ.get("FORGEAI_CHAT_LIMIT", "30"))
CAT_LABEL = {"retrieval_miss": "Retrieval miss", "prompt_defect": "Prompt defect", "hallucination": "Hallucination", "wrong_refusal": "Wrong refusal"}

st.set_page_config(page_title="ForgeAI", page_icon=":material/precision_manufacturing:", layout="wide")
st.markdown(
    """<style>
    .block-container {padding-top: 2rem; max-width: 1200px;}
    .forge-hero {font-size: 2.4rem; font-weight: 800; letter-spacing: -0.02em; margin-bottom: 0;}
    .forge-sub {font-size: 1.1rem; opacity: 0.75; margin-top: 0.2rem;}
    .pill {display:inline-block; padding:2px 10px; border-radius:999px; font-size:0.8rem; margin:2px 4px 2px 0;
           border:1px solid rgba(128,128,128,0.35);}
    .pill-ok {background: rgba(34,197,94,0.12); border-color: rgba(34,197,94,0.5);}
    .pill-no {background: rgba(239,68,68,0.10); border-color: rgba(239,68,68,0.45);}
    .pill-warn {background: rgba(245,158,11,0.12); border-color: rgba(245,158,11,0.5);}
    div[data-testid="stMetricValue"] {font-size: 1.8rem;}
    </style>""",
    unsafe_allow_html=True,
)


# ---- helpers -------------------------------------------------------------------------------
@st.cache_resource
def get_llm() -> LLM:
    return LLM(load_config())


def backend_ok() -> bool:
    return detect_backend()[0] != "none"


def load_json(p: Path):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def completed_runs() -> list[Path]:
    runs = [p for p in RUNS.glob("*") if (p / "report.md").exists() and (p / "agent_definition.json").exists()]
    demo_order = {"hr": 0, "spares": 1}
    return sorted(runs, key=lambda p: (demo_order.get(p.name, 9), -p.stat().st_mtime))


def run_summary(run: Path) -> dict:
    hist = load_json(run / "scorecards.json") or []
    final = load_json(run / "final_results.json") or {"scorecard": {}}
    defn = load_json(run / "agent_definition.json") or {}
    req = load_json(run / "requirements.json") or {}
    ev = load_json(run / "evalset.json") or {}
    led = load_json(run / "ledger.json") or {}
    s = final.get("scorecard", {})
    base = hist[0]["scorecard"] if hist else {}
    return {
        "name": defn.get("name", run.name), "run": run, "s": s, "base": base, "hist": hist, "defn": defn, "req": req,
        "evalset": ev, "ledger": led, "iterations": max(0, len(hist) - 1),
        "brief": (run / "brief.txt").read_text(encoding="utf-8").strip() if (run / "brief.txt").exists() else "",
    }


def md_file(p: Path) -> str:
    """Render a run's markdown inside a tab: drop the file's own H1 and shrink headings."""
    if not p.exists():
        return ""
    lines = p.read_text(encoding="utf-8").splitlines()
    if lines and lines[0].startswith("# "):
        lines = lines[1:]
    return "\n".join(re.sub(r"^(#{1,3}) ", lambda m: "#" * (len(m.group(1)) + 2) + " ", ln) for ln in lines)


def pct(x) -> str:
    return "–" if x is None else f"{x:.0%}"


def pills(items: list[str], kind: str) -> str:
    return "".join(f'<span class="pill pill-{kind}">{i}</span>' for i in items) or '<span class="pill">none</span>'


# ---- pages ---------------------------------------------------------------------------------
def page_overview():
    st.markdown('<p class="forge-hero">ForgeAI</p>', unsafe_allow_html=True)
    st.markdown('<p class="forge-sub">The agent that builds agents. One paragraph and a folder of documents in &rarr; a working, tested agent and an honest quality report out.</p>', unsafe_allow_html=True)
    st.write("")
    c = st.columns(4)
    steps = [
        ("1 · Interview", "Inventories the documents, asks at most 5 clarifying questions, writes structured requirements."),
        ("2 · Ground-check", "Flags anything the brief wants that the documents cannot support, before any agent exists."),
        ("3 · Generate & test", "Declarative agent (prompt, retrieval, gated tools, output contract) plus a self-generated eval set."),
        ("4 · Judge & fix", "Deterministic + cross-model judging, failure diagnosis, targeted fixes, max 3 iterations, every change logged."),
    ]
    for col, (t, d) in zip(c, steps):
        with col.container(border=True):
            st.markdown(f"**{t}**")
            st.caption(d)

    runs = completed_runs()
    st.subheader("Demo runs")
    if not runs:
        st.info("No completed runs yet.")
    for run in runs:
        r = run_summary(run)
        s, b = r["s"], r["base"]
        with st.container(border=True):
            top = st.columns([3, 1])
            top[0].markdown(f"### {r['name']}")
            top[0].caption(r["brief"][:400])
            if top[1].button("Explore run", key=f"exp_{run.name}", use_container_width=True):
                st.session_state.explore_run = run.name
                st.switch_page(PAGES["explore"])
            if top[1].button("Chat with agent", key=f"chat_{run.name}", use_container_width=True):
                st.session_state.chat_run = run.name
                st.switch_page(PAGES["chat"])
            m = st.columns(5)
            m[0].metric("Final pass rate", pct(s.get("pass_rate")), None if not b else f"{(s.get('pass_rate') or 0) - (b.get('pass_rate') or 0):+.0%} vs baseline")
            m[1].metric("Holdout (never optimised on)", pct(s.get("holdout_pass_rate")))
            m[2].metric("Eval cases (generated)", s.get("cases", "–"))
            m[3].metric("Hallucination cases", s.get("hallucination_cases", "–"), None if not b else f"{(s.get('hallucination_cases') or 0) - (b.get('hallucination_cases') or 0):+d}", delta_color="inverse")
            m[4].metric("Optimizer iterations", r["iterations"])
            tools = [t["name"] for t in r["defn"].get("tools", [])]
            rejected = [t["name"] for t in r["defn"].get("tools_rejected", [])]
            flagged = [f["topic"] for f in r["req"].get("groundability", {}).get("flagged", [])]
            st.markdown("**Tools attached** " + pills(tools, "ok") + " &nbsp; **rejected** " + pills(rejected, "no"), unsafe_allow_html=True)
            st.markdown("**Groundability flags** (asked for, not in the documents &rarr; agent declines) " + pills(flagged, "warn"), unsafe_allow_html=True)

    with st.expander("Why trust the numbers? (how ForgeAI checks itself)"):
        st.markdown(
            """
- **Evidence is verified, not believed** - groundability quotes and every expected eval fact must appear verbatim in the documents.
- **Tools need two keys** - the LLM must justify a tool *and* a deterministic gate must agree (preconditions + need signals in the brief).
- **Deterministic checks first** - refusals, facts, citations and tool use are checked by code; the LLM judge only decides what code cannot.
- **Judge bias defences** - judge is a different model family (self-preference), grades binary per-fact/per-claim with truncated answers (verbosity), no pairwise judging (position), and is probed with canary answers every run.
- **Holdout split** - 30% of generated cases are never shown to the optimizer; it is the honest number.
- **Leak guard** - optimizer rules containing test facts or questions are rejected; fixes that don't improve dev are reverted.
"""
        )


def page_explore():
    runs = completed_runs()
    if not runs:
        st.info("No completed runs yet.")
        return
    names = [r.name for r in runs]
    default = names.index(st.session_state.get("explore_run")) if st.session_state.get("explore_run") in names else 0
    run = runs[st.selectbox("Run", range(len(runs)), index=default, format_func=lambda i: names[i])]
    r = run_summary(run)
    st.title(r["name"])
    st.caption(r["brief"])
    tabs = st.tabs(["Scorecard", "Requirements", "Eval set & verdicts", "Change log", "Tournament & judge", "Agent definition", "Report", "Cost"])

    with tabs[0]:
        hist = r["hist"]
        if hist:
            df = pd.DataFrame([{"iteration": h["iteration"], "overall": h["scorecard"]["pass_rate"], "dev": h["scorecard"]["dev_pass_rate"], "holdout": h["scorecard"]["holdout_pass_rate"]} for h in hist]).set_index("iteration")
            c1, c2 = st.columns(2)
            with c1:
                st.markdown("**Pass rate per iteration**")
                st.bar_chart(df, stack=False, y_label="pass rate", x_label="iteration")
            with c2:
                st.markdown("**Failures by category per iteration**")
                cat = pd.DataFrame([{**{CAT_LABEL.get(k, k): v for k, v in h["scorecard"]["failure_categories"].items()}, "iteration": h["iteration"]} for h in hist]).set_index("iteration").fillna(0)
                if not cat.empty and len(cat.columns):
                    st.bar_chart(cat, stack=True, y_label="failing cases")
            st.markdown(md_file(run / "scorecard.md"))
            bt = r["s"].get("by_type", {})
            if bt:
                st.markdown("**Final pass rate by case type**")
                st.bar_chart(pd.DataFrame({t: [v["pass_rate"]] for t, v in bt.items()}).T.rename(columns={0: "pass rate"}), horizontal=True)

    with tabs[1]:
        req = r["req"]
        g = req.get("groundability", {})
        if g.get("flagged"):
            for f in g["flagged"]:
                st.warning(f"**{f['topic']}** - requested in the brief but not supported by the documents ({f['why']}). The agent declines it instead of guessing.", icon=":material/report:")
        st.markdown(md_file(run / "requirements.md"))
        if g.get("topics"):
            with st.expander("Groundability evidence (quotes verified verbatim)"):
                for t in g["topics"]:
                    st.markdown(f"**{t['topic']}** - `{t['verdict']}` (model said `{t['model_verdict']}`) {t.get('note', '')}")
                    for q in t.get("verified_quotes", [])[:3]:
                        st.caption(f"[{q['chunk_id']}] \"{q['quote']}\"")

    with tabs[2]:
        ev = r["evalset"]
        final = load_json(run / "final_results.json") or {"results": []}
        verdicts = {x["case_id"]: x for x in final["results"]}
        rows = []
        for c in ev.get("cases", []):
            v = verdicts.get(c["id"], {}).get("verdict", {})
            rows.append({"id": c["id"], "split": c["split"], "type": c["type"], "question": c["question"], "passed": v.get("passed"),
                         "category": CAT_LABEL.get(v.get("category", ""), "") if v and not v.get("passed") else "", "expected": "DECLINE" if c["expected"]["should_refuse"] else "; ".join(c["expected"]["key_facts"])})
        df = pd.DataFrame(rows)
        if not df.empty:
            f1, f2, f3 = st.columns(3)
            types = f1.multiselect("Type", sorted(df.type.unique()))
            split = f2.multiselect("Split", sorted(df.split.unique()))
            only_fail = f3.toggle("Only failures")
            view = df[(df.type.isin(types) if types else True) & (df.split.isin(split) if split else True)]
            if only_fail:
                view = view[view.passed == False]  # noqa: E712
            st.dataframe(view, hide_index=True, use_container_width=True, column_config={"passed": st.column_config.CheckboxColumn("passed")})
            st.caption(f"{ev.get('total')} generated cases · counts {ev.get('counts')} · rejected during generation {ev.get('rejected_during_generation')}")
            pick = st.selectbox("Inspect a case", list(df.id), format_func=lambda i: f"{i} - {df[df.id == i].question.iloc[0][:90]}")
            res = verdicts.get(pick)
            case = next(c for c in ev["cases"] if c["id"] == pick)
            if res:
                v, resp = res["verdict"], res["response"]
                a, b = st.columns(2)
                with a:
                    st.markdown(f"**Question** ({case['type']}, {case['split']})")
                    st.write(case["question"])
                    st.markdown("**Expected**")
                    st.write("Decline" if case["expected"]["should_refuse"] else case["expected"]["key_facts"])
                    st.caption(f"source: {case['expected']['source_docs']} · generated by {case['provenance'].get('prompt')}")
                with b:
                    st.markdown(f"**Agent answer** {'(declined)' if resp['refused'] else ''}")
                    st.write(resp["answer"])
                    st.caption(f"citations: {resp['citations']} · retrieved docs: {resp['retrieved_docs']}")
                    (st.success if v["passed"] else st.error)(f"Judge: {v['reason']}" + (f" · category: {CAT_LABEL.get(v.get('category'), '')}" if not v["passed"] else ""))
                    if v.get("facts"):
                        st.dataframe(pd.DataFrame(v["facts"]), hide_index=True, use_container_width=True)

    with tabs[3]:
        st.markdown(md_file(run / "changelog.md") or "No change log.")

    with tabs[4]:
        tour = load_json(run / "tournament.json")
        if tour:
            st.markdown(f"**Prompt tournament** - {len(tour['candidates'])} candidate prompts scored on the same {tour['sample_size']} dev cases. Winner: `{tour['winner']}`")
            st.bar_chart(pd.DataFrame({c["label"]: [c["pass_rate"]] for c in tour["candidates"]}).T.rename(columns={0: "pass rate"}), horizontal=True)
            for cp in tour.get("candidate_prompts", []):
                with st.expander(f"Candidate `{cp['label']}`"):
                    st.write(cp["role"]); st.write(cp["style"]); st.write(cp["answering_strategy"])
        can = load_json(run / "judge_canaries.json")
        if can:
            st.markdown(f"**Judge canaries** - agreement with expected verdicts: **{pct(can.get('agreement'))}** ({'trustworthy' if can.get('trustworthy') else 'treat LLM-judged facts with caution'})")
            st.caption(can.get("note", ""))
            st.dataframe(pd.DataFrame(can.get("probes", [])), hide_index=True)

    with tabs[5]:
        d = r["defn"]
        st.markdown(f"**Agent model:** `{d.get('model')}` · **prompt:** `{d.get('prompt_candidate')}` + {len(d.get('prompt_sections', {}).get('rules', []))} optimizer rule(s)")
        st.markdown("**Retrieval:** " + ", ".join(f"{k}={v}" for k, v in d.get("retrieval", {}).items() if k not in ("rationale", "query_expansions")))
        if d.get("retrieval", {}).get("query_expansions"):
            st.json(d["retrieval"]["query_expansions"])
        for t in d.get("tools", []):
            st.markdown(f"- `{t['name']}` - {t['justification']}")
        with st.expander("Rejected tools and why"):
            for t in d.get("tools_rejected", []):
                st.markdown(f"- `{t['name']}`{' **(model wanted it - gate blocked)**' if t['model_wanted_it'] else ''}: {'; '.join(t['reasons'])}")
        st.markdown("**System prompt**")
        st.code(d.get("system_prompt", ""), language="markdown")
        st.download_button("Download agent_definition.json", json.dumps(d, indent=2), file_name=f"{run.name}_agent_definition.json")

    with tabs[6]:
        st.markdown(md_file(run / "report.md"))

    with tabs[7]:
        led = r["ledger"]
        if led:
            c = st.columns(3)
            c[0].metric("LLM calls", led.get("total_calls"))
            c[1].metric("Tokens", f"{led.get('total_tokens', 0):,}")
            c[2].metric("Wall clock", f"{led.get('elapsed_seconds', 0) / 60:.0f} min")
            st.dataframe(pd.DataFrame(led.get("by_stage", {})).T.sort_values("tokens_in", ascending=False), use_container_width=True)


def page_chat():
    from forgeai.runner import Agent

    runs = [p for p in RUNS.glob("*") if (p / "agent_definition.json").exists()]
    if not runs:
        st.info("No agents yet - build one first.")
        return
    names = sorted(p.name for p in runs)
    default = names.index(st.session_state.get("chat_run")) if st.session_state.get("chat_run") in names else 0
    name = st.selectbox("Agent", names, index=default)
    run = RUNS / name
    if not backend_ok():
        st.error("No LLM credential configured (GROQ_API_KEY).")
        return
    if st.session_state.get("agent_path") != str(run):
        st.session_state.agent = Agent.load(run, get_llm())
        st.session_state.agent_path = str(run)
        st.session_state.history = []
    agent = st.session_state.agent
    st.title(agent.defn["name"])
    st.markdown("**Tools:** " + pills(agent.tool_names, "ok") + " &nbsp; **Knowledge:** " + pills([d.id for d in agent.docs], "warn"), unsafe_allow_html=True)

    ev = load_json(run / "evalset.json") or {"cases": []}
    examples = [c["question"] for c in ev["cases"] if c["type"] in ("single", "cross", "tool")][:4] + [c["question"] for c in ev["cases"] if c["type"] in ("refusal", "not_in_docs")][:2]
    if examples and not st.session_state.history:
        st.caption("Try one of the generated test questions:")
        cols = st.columns(3)
        for i, q in enumerate(examples[:6]):
            if cols[i % 3].button(q[:80], key=f"ex{i}", use_container_width=True):
                st.session_state.pending_q = q
                st.rerun()

    for turn in st.session_state.history:
        st.chat_message("user").write(turn["question"])
        render_answer(turn["res"])

    used = sum(1 for _ in st.session_state.history)
    q = st.chat_input("Ask the agent" if used < CHAT_LIMIT else "Question limit for this session reached", disabled=used >= CHAT_LIMIT)
    q = q or st.session_state.pop("pending_q", None)
    if q:
        st.chat_message("user").write(q)
        with st.spinner("Retrieving and answering..."):
            try:
                hist = [{"question": t["question"], "answer": t["res"]["answer"]} for t in st.session_state.history]
                res = agent.ask(q, hist, stage="chat", enforce_budget=False)
            except LLMError as e:
                st.error(str(e))
                return
        render_answer(res)
        st.session_state.history.append({"question": q, "res": res})


def render_answer(res: dict):
    with st.chat_message("assistant"):
        st.write(res["answer"])
        tags = []
        if res["refused"]:
            tags.append('<span class="pill pill-warn">declined</span>')
        tags += [f'<span class="pill pill-ok">{c}</span>' for c in res["citations"]]
        tags += [f'<span class="pill">tool: {t["name"]}</span>' for t in res["tool_calls"]]
        if not res["contract_valid"]:
            tags.append(f'<span class="pill pill-no">contract: {"; ".join(res["contract_errors"])[:80]}</span>')
        st.markdown("".join(tags), unsafe_allow_html=True)
        ctx = res.get("context", {})
        cited = [c for c in res["citations"] if c in ctx]
        if cited or res["tool_calls"]:
            with st.expander("Sources"):
                for c in cited:
                    st.markdown(f"**[{c}]**")
                    st.caption(ctx[c][:1200])
                for t in res["tool_calls"]:
                    st.markdown(f"**tool:{t['name']}** `{json.dumps(t['args'])}`")
                    st.json(t["result"], expanded=False)


def page_build():
    st.title("Build an agent")
    st.caption("Brief + documents in. ForgeAI interviews you, checks the documents can support the brief, lets you approve the requirements, then generates, tests and improves the agent.")
    if not backend_ok():
        st.error("No LLM credential configured (GROQ_API_KEY).")
        return
    code = os.environ.get("FORGEAI_ACCESS_CODE")
    if code and not st.session_state.get("unlocked"):
        st.info("Building runs many LLM calls on the host's quota, so this page is locked on the public deployment. Enter the access code (shared with reviewers) to continue - exploring runs and chatting with agents need no code.")
        if st.text_input("Access code", type="password") == code:
            st.session_state.unlocked = True
            st.rerun()
        return

    b = st.session_state.setdefault("build", {"step": "input"})
    if b["step"] == "input":
        brief = st.text_area("Brief - one paragraph", height=130, placeholder="I need an assistant that answers HR policy questions for shore staff...")
        files = st.file_uploader("Documents (PDF, MD, TXT, CSV, JSON, HTML, DOCX)", accept_multiple_files=True, type=["pdf", "md", "txt", "csv", "json", "html", "htm", "docx"])
        name = st.text_input("Run name", value="my-agent")
        mode = st.radio("Mode", ["Interactive - answer questions and approve requirements", "Unattended - defaults recorded as assumptions"], horizontal=False)
        if st.button("Start", type="primary", disabled=not (brief.strip() and files)):
            safe = re.sub(r"[^a-zA-Z0-9_-]", "-", name).strip("-") or "my-agent"
            docs_dir = UPLOADS / safe
            docs_dir.mkdir(parents=True, exist_ok=True)
            for f in files:
                (docs_dir / Path(f.name).name).write_bytes(f.getbuffer())
            b.update(brief=brief, docs=str(docs_dir), name=safe, unattended=mode.startswith("Unattended"))
            b["step"] = "build" if b["unattended"] else "questions"
            st.rerun()

    elif b["step"] == "questions":
        if "qa" not in b:
            with st.spinner("Reading the documents and preparing clarifying questions..."):
                from forgeai.pipeline import draft_questions

                b["qa"] = draft_questions(b["brief"], b["docs"], get_llm())
        st.subheader(f"Clarifying questions ({len(b['qa'])} of max 5)")
        with st.form("qa"):
            answers = []
            for i, x in enumerate(b["qa"]):
                st.markdown(f"**{i + 1}. {x['question']}**")
                if x.get("why"):
                    st.caption(f"Why it matters: {x['why']}")
                answers.append(st.text_input("Answer", value=x["answer"], key=f"ans{i}", label_visibility="collapsed"))
            if st.form_submit_button("Write requirements", type="primary"):
                b["answers"] = answers
                b["step"] = "requirements"
                st.rerun()

    elif b["step"] == "requirements":
        if "req" not in b:
            with st.status("Writing requirements and running the groundability guard...", expanded=True) as s:
                from forgeai.pipeline import build

                out = build(b["brief"], b["docs"], RUNS / b["name"], get_llm(), unattended=True, preset_answers=b["answers"], stop_after_requirements=True, log=s.write)
                b["req"] = out["requirements"]
                s.update(label="Requirements ready for review", state="complete")
        req = b["req"]
        st.subheader("Review the requirements")
        for f in req.get("groundability", {}).get("flagged", []):
            st.warning(f"**{f['topic']}** cannot be answered from these documents - the agent will decline it. ({f['why']})")
        from forgeai.intake import render_requirements_md

        with st.expander("Rendered requirements", expanded=True):
            st.markdown(render_requirements_md(req))
        edited = st.text_area("Edit as JSON (optional)", json.dumps({k: req[k] for k in ("scope", "audience", "tone", "must_answer", "must_refuse", "capabilities", "escalation") if k in req}, indent=2), height=300)
        c1, c2 = st.columns(2)
        if c1.button("Approve and build", type="primary"):
            try:
                req.update(json.loads(edited))
            except ValueError as e:
                st.error(f"Invalid JSON: {e}")
                st.stop()
            req["approved_by"] = "requester (web UI)"
            b["approved"] = req
            b["step"] = "build"
            st.rerun()
        if c2.button("Start over"):
            st.session_state.build = {"step": "input"}
            st.rerun()

    elif b["step"] == "build":
        from forgeai.pipeline import build

        with st.status("Forging the agent - this takes several minutes on free-tier rate limits...", expanded=True) as s:
            try:
                res = build(b["brief"], b["docs"], RUNS / b["name"], get_llm(), unattended=True, approved_requirements=b.get("approved"), log=s.write)
                s.update(label=f"Done - overall {res['scorecard']['pass_rate']:.0%}, holdout {pct(res['scorecard']['holdout_pass_rate'])}", state="complete")
                b["step"] = "done"
                b["result"] = res
            except Exception as e:
                s.update(label="Build failed", state="error")
                st.exception(e)
                if st.button("Start over"):
                    st.session_state.build = {"step": "input"}
                    st.rerun()
                return
        st.rerun()

    elif b["step"] == "done":
        st.success(f"Agent built: overall {pct(b['result']['scorecard']['pass_rate'])} · holdout {pct(b['result']['scorecard']['holdout_pass_rate'])} · {b['result']['stop_reason']}")
        c1, c2, c3 = st.columns(3)
        if c1.button("Explore the run", type="primary"):
            st.session_state.explore_run = b["name"]
            st.switch_page(PAGES["explore"])
        if c2.button("Chat with it"):
            st.session_state.chat_run = b["name"]
            st.switch_page(PAGES["chat"])
        if c3.button("Build another"):
            st.session_state.build = {"step": "input"}
            st.rerun()


PAGES = {
    "overview": st.Page(page_overview, title="Overview", icon=":material/dashboard:", default=True),
    "explore": st.Page(page_explore, title="Run explorer", icon=":material/query_stats:", url_path="explore"),
    "chat": st.Page(page_chat, title="Chat with an agent", icon=":material/forum:", url_path="chat"),
    "build": st.Page(page_build, title="Build an agent", icon=":material/construction:", url_path="build"),
}

with st.sidebar:
    st.markdown("### ForgeAI")
    st.caption(f"Backend: `{detect_backend()[0]}`")
    m = load_config()["models"].get(detect_backend()[0], {})

    def first(x):
        return (x[0] if isinstance(x, list) else x) or "-"

    if m:
        st.caption(f"Factory: `{first(m.get('worker'))}`  \nAgent: `{first(m.get('agent', m.get('worker')))}`  \nJudge: `{first(m.get('judge'))}`  \n(each with daily-quota fallbacks)")
    st.caption("[Source on GitHub](https://github.com/UshikaLunawat/forgeai)")

st.navigation(list(PAGES.values())).run()

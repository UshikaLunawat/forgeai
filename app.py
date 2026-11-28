"""ForgeAI web UI (stretch goal): build agents, chat with any produced agent, read the reports.

Run:  streamlit run app.py
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import streamlit as st

from forgeai.config import ROOT, load_config
from forgeai.llm import LLM, LLMError, detect_backend

RUNS = ROOT / "runs"
UPLOADS = ROOT / "scratch" / "uploads"

st.set_page_config(page_title="ForgeAI", page_icon=":hammer_and_wrench:", layout="wide")
st.title("ForgeAI")
st.caption("The agent that builds agents - brief + documents in, tested agent + honest report out.")

backend, why = detect_backend()
if backend == "none":
    st.error(f"No LLM credential: {why}")


@st.cache_resource
def get_llm() -> LLM:
    return LLM(load_config())


def run_dirs() -> list[Path]:
    return sorted([p for p in RUNS.glob("*") if (p / "agent_definition.json").exists()], key=lambda p: p.stat().st_mtime, reverse=True)


tab_build, tab_chat, tab_report = st.tabs(["Build an agent", "Chat with an agent", "Reports"])

with tab_build:
    st.subheader("1. Brief")
    brief = st.text_area("One paragraph: what assistant do you need?", height=120, placeholder="I need an assistant that answers HR policy questions for shore staff...")
    st.subheader("2. Documents")
    col1, col2 = st.columns(2)
    with col1:
        folder = st.text_input("Path to a document folder on this machine")
    with col2:
        files = st.file_uploader("...or upload files", accept_multiple_files=True, type=["pdf", "md", "txt", "csv", "json", "html", "docx"])
    name = st.text_input("Run name", value="my-agent")
    st.caption("The web UI runs unattended: clarifying questions are answered with conservative defaults and recorded as assumptions. Use the CLI for the interactive interview and requirements checkpoint.")
    if st.button("Build agent", type="primary", disabled=backend == "none"):
        safe = re.sub(r"[^a-zA-Z0-9_-]", "-", name) or "my-agent"
        if files:
            docs_dir = UPLOADS / safe
            docs_dir.mkdir(parents=True, exist_ok=True)
            for f in files:
                (docs_dir / Path(f.name).name).write_bytes(f.getbuffer())
        else:
            docs_dir = Path(folder)
        if not brief.strip() or not docs_dir.is_dir():
            st.error("Need a brief and a document folder (or uploads).")
        else:
            from forgeai.pipeline import build

            log_box = st.empty()
            lines: list[str] = []

            def log(msg: str) -> None:
                lines.append(msg)
                log_box.code("\n".join(lines[-40:]))

            with st.spinner("Forging... this takes several minutes"):
                try:
                    res = build(brief, docs_dir, RUNS / safe, get_llm(), unattended=True, log=log)
                    st.success(f"Done: overall {res['scorecard']['pass_rate']:.0%}, holdout {res['scorecard']['holdout_pass_rate']:.0%}. See the Reports tab.")
                except Exception as e:  # surface any failure in the UI
                    st.exception(e)

with tab_chat:
    runs = run_dirs()
    if not runs:
        st.info("No agents built yet.")
    else:
        pick = st.selectbox("Agent", runs, format_func=lambda p: p.name, key="chat_pick")
        from forgeai.runner import Agent

        if st.session_state.get("agent_path") != str(pick):
            st.session_state.agent = Agent.load(pick, get_llm())
            st.session_state.agent_path = str(pick)
            st.session_state.history = []
        agent = st.session_state.agent
        st.caption(f"Tools: {', '.join(agent.tool_names) or 'none'} | documents: {', '.join(d.id for d in agent.docs)}")
        for turn in st.session_state.history:
            st.chat_message("user").write(turn["question"])
            with st.chat_message("assistant"):
                st.write(turn["answer"])
                if turn.get("meta"):
                    st.caption(turn["meta"])
        q = st.chat_input("Ask the agent")
        if q:
            st.chat_message("user").write(q)
            try:
                res = agent.ask(q, st.session_state.history, stage="chat", enforce_budget=False)
                meta = ("declined - " if res["refused"] else "") + "sources: " + (", ".join(res["citations"]) or "none")
                if res["tool_calls"]:
                    meta += " | tools: " + ", ".join(t["name"] for t in res["tool_calls"])
                if not res["contract_valid"]:
                    meta += " | contract warnings: " + "; ".join(res["contract_errors"])
                with st.chat_message("assistant"):
                    st.write(res["answer"])
                    st.caption(meta)
                st.session_state.history.append({"question": q, "answer": res["answer"], "meta": meta})
            except LLMError as e:
                st.error(str(e))

with tab_report:
    runs = run_dirs()
    if runs:
        pick = st.selectbox("Run", runs, format_func=lambda p: p.name, key="report_pick")
        for fname, label in [("report.md", "Report"), ("scorecard.md", "Scorecard"), ("changelog.md", "Change log"), ("requirements.md", "Requirements")]:
            p = pick / fname
            if p.exists():
                with st.expander(label, expanded=fname == "report.md"):
                    st.markdown(p.read_text(encoding="utf-8"))
        ev = pick / "evalset.json"
        if ev.exists():
            with st.expander("Generated eval set"):
                st.dataframe([{"id": c["id"], "split": c["split"], "type": c["type"], "question": c["question"], "refuse": c["expected"]["should_refuse"], "facts": "; ".join(c["expected"]["key_facts"])} for c in json.loads(ev.read_text(encoding="utf-8"))["cases"]])
        with st.expander("Agent definition (JSON)"):
            st.json(json.loads((pick / "agent_definition.json").read_text(encoding="utf-8")))

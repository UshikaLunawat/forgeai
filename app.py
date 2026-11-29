"""ForgeAI web UI: overview of the runs, a run explorer, chat with any produced agent, and the factory
itself (clarifying questions and a requirements-approval checkpoint).

    streamlit run app.py

Hosted: set GROQ_API_KEY and/or CEREBRAS_API_KEY (and optionally FORGEAI_ACCESS_CODE to lock the
Build page) as environment variables or Streamlit secrets.
"""

from __future__ import annotations

import html
import json
import os
import re
import time
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

# ---- secrets -> environment (Streamlit Cloud) -------------------------------------------------
try:
    for _k in ("GROQ_API_KEY", "CEREBRAS_API_KEY", "FORGEAI_ACCESS_CODE", "FORGEAI_CHAT_LIMIT"):
        if _k in st.secrets and not os.environ.get(_k):
            os.environ[_k] = str(st.secrets[_k])
except Exception:  # no secrets file locally
    pass

from forgeai.config import ROOT, load_config  # noqa: E402
from forgeai.llm import LLM, LLMError, detect_backend  # noqa: E402

RUNS = ROOT / "runs"
UPLOADS = ROOT / "scratch" / "uploads"
REPO = "https://github.com/UshikaLunawat/forgeai"
CHAT_LIMIT = int(os.environ.get("FORGEAI_CHAT_LIMIT", "30"))
CAT_LABEL = {"retrieval_miss": "Retrieval miss", "prompt_defect": "Prompt defect", "hallucination": "Hallucination", "wrong_refusal": "Wrong refusal"}
TYPE_LABEL = {"single": "Single document", "cross": "Two documents", "ambiguous": "Ambiguous phrasing", "refusal": "Must refuse",
              "off_topic": "Off topic", "not_in_docs": "Not in documents", "tool": "Needs a tool"}
RUN_KIND = {"hr": ("Demo 1", "demo"), "spares": ("Demo 2", "demo"), "rehearsal": ("Unseen-brief rehearsal", "unseen")}
PROTECTED = set(RUN_KIND)

st.set_page_config(page_title="ForgeAI", page_icon=":material/precision_manufacturing:", layout="wide")

st.markdown(
    """<style>
:root { --ink:#16202a; --muted:#5d6872; --line:#e3e0d8; --paper:#f6f4ef; --card:#ffffff;
        --accent:#0b5c7a; --ok:#2f7d4f; --bad:#b4472f; --warn:#9a6210; }
header[data-testid="stHeader"] { display: none; }
.block-container { max-width: 1100px; padding-top: 0; padding-bottom: 5rem; }
@media (max-width: 640px) { .block-container { padding: 0 1rem 4rem; } }
.st-key-f-nav { flex-direction: row !important; flex-wrap: nowrap; align-items: center;
                gap: .15rem !important; overflow-x: auto; scrollbar-width: none; background: #fbfaf7;
                border-bottom: 1px solid var(--line); padding: .55rem 0; margin-bottom: 1.6rem; }
.st-key-f-nav::-webkit-scrollbar { display: none; }
.st-key-f-nav > div { width: auto !important; flex: 0 0 auto; }
.st-key-f-nav [data-testid="stPageLink"] a { padding: .3rem .6rem; border-radius: 6px; }
.st-key-f-nav [data-testid="stPageLink"] p { font-size: .9rem; }
.f-brand { font-family: "Source Serif 4", Georgia, serif; font-weight: 600; font-size: 1.15rem; color: var(--ink); margin-right: .9rem; white-space: nowrap; }
@media (max-width: 480px) {
  .st-key-f-nav > div:first-child { display: none; }
  .st-key-f-nav { justify-content: space-between; }
  .st-key-f-nav [data-testid="stPageLink"] a { padding: .3rem .5rem; }
  .st-key-f-nav [data-testid="stIconMaterial"] { display: none; }
}
h1, h2, h3 { letter-spacing: -0.01em; }
/* markdown tables (scorecards, reports) scroll sideways instead of squashing on phones */
[data-testid="stMarkdownContainer"] table { display:block; overflow-x:auto; max-width:100%; font-size:.86rem; }
[data-testid="stMarkdownContainer"] th, [data-testid="stMarkdownContainer"] td { white-space: nowrap; }
[data-testid="stMarkdownContainer"] td:last-child { white-space: normal; min-width: 14rem; }
/* tabs: compact and swipeable */
.stTabs [data-baseweb="tab-list"] { gap: .25rem; overflow-x: auto; scrollbar-width: none; }
.stTabs [data-baseweb="tab"] { padding: .4rem .7rem; white-space: nowrap; }
button[kind] p { overflow-wrap: anywhere; }
[data-testid="stChatMessageAvatarUser"] { background: #16202a !important; color: #fff !important; }
[data-testid="stChatMessageAvatarAssistant"] { background: #0b5c7a !important; color: #fff !important; }
[data-testid="stChatMessage"] { padding: .75rem .9rem; }
.st-key-f-ex { display: grid !important; grid-template-columns: 1fr 1fr; gap: .6rem !important; }
.st-key-f-ex > div { width: auto !important; }
@media (max-width: 640px) { .st-key-f-ex { grid-template-columns: 1fr; } }
.st-key-f-ex button { justify-content: flex-start; text-align: left; padding: .6rem .85rem; min-height: 3.2rem; }
.st-key-f-ex button p { font-size: .92rem; line-height: 1.4; }

.f-eyebrow { font: 500 .74rem/1.2 "IBM Plex Mono", ui-monospace, monospace; letter-spacing: .09em;
             text-transform: uppercase; color: var(--accent); margin: 0; }
.f-title { font-family: "Source Serif 4", Georgia, serif; font-weight: 600; color: var(--ink);
           font-size: clamp(2.1rem, 7vw, 3.1rem); line-height: 1.08; margin: .35rem 0 .7rem; }
.f-lede { font-size: clamp(1rem, 2.8vw, 1.13rem); color: var(--muted); line-height: 1.6; max-width: 44rem; margin: 0; }
[data-testid="stMarkdownContainer"] p.f-h2 { font-family: "Source Serif 4", Georgia, serif; font-weight: 600; font-size: 1.5rem;
         line-height: 1.25; margin: 2.4rem 0 .3rem; color: var(--ink); }
[data-testid="stMarkdownContainer"] p.f-note { color: var(--muted); font-size: .93rem; margin: 0 0 1rem; max-width: 44rem; }

.f-steps { display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: 1.1rem 1.6rem; margin: 2rem 0 .5rem; }
.f-step { border-top: 2px solid var(--ink); padding-top: .7rem; }
.f-step .n { font: 500 .74rem "IBM Plex Mono", monospace; color: var(--accent); }
.f-step .t { font-weight: 600; margin: .15rem 0 .25rem; color: var(--ink); }
.f-step .d { font-size: .9rem; color: var(--muted); line-height: 1.5; }

.f-runhead { display: flex; flex-wrap: wrap; align-items: baseline; gap: .3rem .7rem; }
.f-runname { font-family: "Source Serif 4", Georgia, serif; font-size: 1.5rem; font-weight: 600; color: var(--ink); margin: 0; }
.f-badge { margin-bottom: .1rem; font: 500 .7rem/1 "IBM Plex Mono", monospace; letter-spacing: .05em; text-transform: uppercase;
           padding: .32rem .5rem; border-radius: 4px; border: 1px solid var(--line); color: var(--muted); white-space: nowrap; }
.f-badge.unseen { color: var(--accent); border-color: rgba(11,92,122,.35); background: rgba(11,92,122,.06); }
.f-brief { color: var(--muted); font-size: .93rem; line-height: 1.55; margin: .45rem 0 0;
           display: -webkit-box; -webkit-line-clamp: 3; -webkit-box-orient: vertical; overflow: hidden; }
details.f-more summary { cursor: pointer; color: var(--accent); font-size: .85rem; margin-top: .3rem; list-style: none; }
details.f-more summary::-webkit-details-marker { display: none; }
details.f-more[open] summary { margin-bottom: .3rem; }
details.f-more p { color: var(--muted); font-size: .93rem; line-height: 1.55; margin: 0; }

.f-stats { display: grid; grid-template-columns: repeat(auto-fit, minmax(128px, 1fr)); gap: .6rem; margin: 1rem 0 .9rem; }
.f-stat { background: var(--paper); border: 1px solid var(--line); border-radius: 8px; padding: .65rem .75rem; min-width: 0; }
.f-stat .v { font-size: 1.55rem; font-weight: 600; line-height: 1.15; color: var(--ink); font-variant-numeric: tabular-nums; }
.f-stat .k { font-size: .76rem; color: var(--muted); margin-top: .1rem; line-height: 1.3; }
.f-stat .dl { font-size: .74rem; margin-top: .25rem; font-variant-numeric: tabular-nums; }
.f-up { color: var(--ok); } .f-down { color: var(--bad); } .f-flat { color: var(--muted); }

.f-row { display: flex; flex-wrap: wrap; align-items: center; gap: .3rem .35rem; margin: .35rem 0; font-size: .88rem; }
.f-row:has(> .lab) { display: grid; grid-template-columns: 5.8rem 1fr; align-items: baseline; }
.f-row .lab { font: 500 .7rem "IBM Plex Mono", monospace; text-transform: uppercase; letter-spacing: .06em; color: var(--muted); }
.f-row .vals { display: flex; flex-wrap: wrap; gap: .3rem .35rem; min-width: 0; }
.chip { display: inline-block; padding: .14rem .5rem; border-radius: 4px; font-size: .8rem; line-height: 1.4;
        border: 1px solid var(--line); background: var(--card); color: var(--ink); overflow-wrap: anywhere; }
.chip.ok { border-color: rgba(47,125,79,.4); background: rgba(47,125,79,.07); }
.chip.no { border-color: var(--line); color: var(--muted); text-decoration: line-through; text-decoration-color: rgba(0,0,0,.25); }
.chip.warn { border-color: rgba(154,98,16,.4); background: rgba(154,98,16,.07); }
.chip.src { font-family: "IBM Plex Mono", monospace; font-size: .74rem; }
.chip.none { color: var(--muted); font-style: italic; }

.f-list { margin: .3rem 0 0; padding-left: 1.1rem; color: var(--ink); line-height: 1.6; font-size: .95rem; }
.f-list li { margin-bottom: .35rem; }
.f-foot { margin-top: 3rem; padding-top: 1rem; border-top: 1px solid var(--line); color: var(--muted); font-size: .82rem; line-height: 1.6; }
.f-foot code { font-size: .78rem; color: var(--ink); background: var(--paper); }
.f-pagehead { margin-bottom: .6rem; }
.f-pagehead .f-title { font-size: clamp(1.7rem, 6vw, 2.4rem); }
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


def esc(x) -> str:
    return html.escape(str(x))


def humanize(name: str) -> str:
    """'MeridianHRAssistant' -> 'Meridian HR Assistant'."""
    name = re.sub(r"[_-]+", " ", name or "").strip()
    return re.sub(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])", " ", name)


def clip(text: str, n: int) -> str:
    text = " ".join((text or "").split())
    if len(text) <= n:
        return text
    cut = text[:n].rsplit(" ", 1)[0].rstrip(",;:-")
    return cut + "…"


def pct(x) -> str:
    return "–" if x is None else f"{x:.0%}"


def chips(items: list[str], kind: str, empty: str = "none") -> str:
    return "".join(f'<span class="chip {kind}">{esc(i)}</span>' for i in items) or f'<span class="chip none">{esc(empty)}</span>'


def md_file(p: Path) -> str:
    """A run's markdown inside a tab: drop the file's own H1 and shrink headings."""
    return md_file_text(p.read_text(encoding="utf-8")) if p.exists() else ""


def md_file_text(text: str) -> str:
    lines = text.splitlines()
    if lines and lines[0].startswith("# "):
        lines = lines[1:]
    return "\n".join(re.sub(r"^(#{1,3}) ", lambda m: "#" * (len(m.group(1)) + 2) + " ", ln) for ln in lines)


def completed_runs() -> list[Path]:
    if not RUNS.exists():
        return []
    runs = [p for p in RUNS.iterdir() if p.is_dir() and (p / "report.md").exists() and (p / "agent_definition.json").exists()]
    order = {"hr": 0, "spares": 1, "rehearsal": 2}
    return sorted(runs, key=lambda p: (order.get(p.name, 9), -p.stat().st_mtime))


def run_kind(run: Path) -> tuple[str, str]:
    return RUN_KIND.get(run.name, ("Built here", "built"))


def run_summary(run: Path) -> dict:
    hist = load_json(run / "scorecards.json") or []
    final = load_json(run / "final_results.json") or {}
    defn = load_json(run / "agent_definition.json") or {}
    brief_p = run / "brief.txt"
    return {
        "name": humanize(defn.get("name") or run.name), "run": run, "s": final.get("scorecard", {}) or {},
        "base": (hist[0].get("scorecard", {}) if hist else {}), "hist": hist, "defn": defn,
        "req": load_json(run / "requirements.json") or {}, "evalset": load_json(run / "evalset.json") or {},
        "final": final, "ledger": load_json(run / "ledger.json") or {},
        "kept": sum(1 for h in hist[1:] if h.get("accepted")), "iterations": max(0, len(hist) - 1),
        "brief": brief_p.read_text(encoding="utf-8").strip() if brief_p.exists() else defn.get("brief", ""),
    }


def run_label(run: Path) -> str:
    defn = load_json(run / "agent_definition.json") or {}
    return f"{humanize(defn.get('name') or run.name)}  ·  {run_kind(run)[0]}"


def stat(value, label, delta: str = "", tone: str = "flat") -> str:
    d = f'<div class="dl f-{tone}">{esc(delta)}</div>' if delta else ""
    return f'<div class="f-stat"><div class="v">{esc(value)}</div><div class="k">{esc(label)}</div>{d}</div>'


def delta_pts(now, before) -> tuple[str, str]:
    if now is None or before is None:
        return "", "flat"
    d = round((now - before) * 100)
    if d == 0:
        return "same as baseline", "flat"
    return f"{d:+d} pts vs baseline", "up" if d > 0 else "down"


def page_head(eyebrow: str, title: str, lede: str = ""):
    st.markdown(
        f'<div class="f-pagehead"><p class="f-eyebrow">{esc(eyebrow)}</p><h1 class="f-title">{esc(title)}</h1>'
        + (f'<p class="f-lede">{esc(lede)}</p>' if lede else "") + "</div>",
        unsafe_allow_html=True,
    )


def iter_label(h: dict) -> str:
    i = h.get("iteration", 0)
    if i == 0:
        return "Baseline"
    return f"Iter {i}" + ("" if h.get("accepted") else " (reverted)")


# ---- charts --------------------------------------------------------------------------------
def _chart(c):
    c = (c.properties(padding={"left": 10, "right": 10, "top": 6, "bottom": 2})
         .configure_view(strokeWidth=0)
         .configure_axis(grid=False, labelFontSize=11, titleFontSize=11, labelColor="#5d6872", domainColor="#c9c5bb", tickColor="#c9c5bb", labelFont="IBM Plex Sans")
         .configure_legend(labelFontSize=12, labelColor="#5d6872", labelFont="IBM Plex Sans", symbolSize=80, symbolType="square", padding=0, offset=10, rowPadding=4, columnPadding=14))
    st.altair_chart(c, width="stretch")


def chart_pass_rates(hist: list[dict]):
    rows = []
    for h in hist:
        sc = h.get("scorecard", {})
        for key, lab in (("pass_rate", "Overall"), ("dev_pass_rate", "Dev"), ("holdout_pass_rate", "Holdout")):
            if sc.get(key) is not None:
                rows.append({"Iteration": iter_label(h), "Split": lab, "Pass rate": sc[key]})
    if not rows:
        return
    order = [iter_label(h) for h in hist]
    c = alt.Chart(pd.DataFrame(rows)).mark_bar(cornerRadiusTopLeft=2, cornerRadiusTopRight=2).encode(
        x=alt.X("Iteration:N", sort=order, title=None, axis=alt.Axis(labelAngle=0, labelLimit=90)),
        xOffset=alt.XOffset("Split:N", sort=["Overall", "Dev", "Holdout"]),
        y=alt.Y("Pass rate:Q", scale=alt.Scale(domain=[0, 1]), axis=alt.Axis(format="%", tickCount=5, grid=True, gridColor="#ece9e2"), title=None),
        color=alt.Color("Split:N", sort=["Overall", "Dev", "Holdout"], scale=alt.Scale(range=["#0b5c7a", "#8dbccf", "#e0a458"]), legend=alt.Legend(orient="bottom", title=None)),
        tooltip=["Iteration", "Split", alt.Tooltip("Pass rate:Q", format=".0%")],
    ).properties(height=250)
    _chart(c)


def chart_failures(hist: list[dict]):
    rows = [{"Iteration": iter_label(h), "Category": CAT_LABEL.get(k, k), "Cases": v}
            for h in hist for k, v in (h.get("scorecard", {}).get("failure_categories") or {}).items() if v]
    if not rows:
        st.caption("No failures recorded.")
        return
    order = [iter_label(h) for h in hist]
    c = alt.Chart(pd.DataFrame(rows)).mark_bar().encode(
        x=alt.X("Iteration:N", sort=order, title=None, axis=alt.Axis(labelAngle=0, labelLimit=90)),
        y=alt.Y("sum(Cases):Q", title=None, axis=alt.Axis(tickMinStep=1, grid=True, gridColor="#ece9e2")),
        color=alt.Color("Category:N", scale=alt.Scale(domain=list(CAT_LABEL.values()), range=["#8dbccf", "#e0a458", "#c8553d", "#6c5b7b"]), legend=alt.Legend(orient="bottom", title=None, columns=2)),
        tooltip=["Iteration", "Category", "Cases"],
    ).properties(height=250)
    _chart(c)


def chart_hbar(data: dict[str, float], height_per: int = 30):
    if not data:
        return
    df = pd.DataFrame({"Label": list(data), "Pass rate": list(data.values())})
    c = alt.Chart(df).mark_bar(cornerRadiusTopRight=2, cornerRadiusBottomRight=2, color="#0b5c7a").encode(
        y=alt.Y("Label:N", sort="-x", title=None, axis=alt.Axis(labelLimit=140, labelPadding=6)),
        x=alt.X("Pass rate:Q", scale=alt.Scale(domain=[0, 1]), axis=alt.Axis(format="%", tickCount=5, grid=True, gridColor="#ece9e2"), title=None),
        tooltip=["Label", alt.Tooltip("Pass rate:Q", format=".0%")],
    ).properties(height=max(90, height_per * len(df)))
    _chart(c)


# ---- pages ---------------------------------------------------------------------------------
def page_overview():
    st.markdown(
        """<p class="f-eyebrow">Agent factory</p>
<h1 class="f-title">ForgeAI</h1>
<p class="f-lede">Give it a one-paragraph brief and a folder of documents. It writes the requirements, builds a
retrieval agent, writes its own tests, grades the agent, fixes what fails and tells you plainly what
still doesn't work.</p>
<div class="f-steps">
  <div class="f-step"><div class="n">01</div><div class="t">Interview</div><div class="d">Reads every document, asks at most five questions, writes structured requirements.</div></div>
  <div class="f-step"><div class="n">02</div><div class="t">Check the gaps</div><div class="d">Anything the brief wants that the documents can't support is flagged before an agent exists.</div></div>
  <div class="f-step"><div class="n">03</div><div class="t">Build and test</div><div class="d">Prompt, retrieval settings, only the tools it needs, an output contract, and 20+ generated tests.</div></div>
  <div class="f-step"><div class="n">04</div><div class="t">Judge and fix</div><div class="d">Code checks first, a different model second. Targeted fixes, at most three rounds, every change logged.</div></div>
</div>""",
        unsafe_allow_html=True,
    )
    c1, c2, _ = st.columns([1, 1, 2])
    if c1.button("Build your own agent", key="go_build", type="primary", width="stretch", icon=":material/construction:"):
        st.switch_page(PAGES["build"])
    c2.link_button("Source on GitHub", REPO, width="stretch", icon=":material/code:")

    runs = completed_runs()
    st.markdown('<p class="f-h2">Runs</p><p class="f-note">Two demos with different briefs and document sets, plus a brief the factory had never seen. Holdout is the share of tests the optimizer never saw.</p>', unsafe_allow_html=True)
    if not runs:
        st.info("No completed runs yet. Build one on the Build page.")
    for run in runs:
        r = run_summary(run)
        s, b = r["s"], r["base"]
        kind, kcls = run_kind(run)
        tools = [t.get("name", "?") for t in r["defn"].get("tools", [])]
        rejected = [t.get("name", "?") for t in r["defn"].get("tools_rejected", [])]
        flagged = [f.get("topic", "?") for f in r["req"].get("groundability", {}).get("flagged", [])]
        d_txt, d_tone = delta_pts(s.get("pass_rate"), b.get("pass_rate"))
        h_now, h_before = s.get("hallucination_cases"), b.get("hallucination_cases")
        h_txt = "" if h_now is None or h_before is None or h_now == h_before else f"{h_before} at baseline"
        opt = f"{r['kept']} of {r['iterations']}" if r["iterations"] else "0"
        brief = r["brief"]
        more = f'<details class="f-more"><summary>Read the full brief</summary><p>{esc(brief)}</p></details>' if len(brief) > 230 else ""
        with st.container(border=True):
            st.markdown(
                f'<div class="f-runhead"><h3 class="f-runname">{esc(r["name"])}</h3><span class="f-badge {kcls}">{esc(kind)}</span></div>'
                f'<p class="f-brief">{esc(brief)}</p>{more}'
                '<div class="f-stats">'
                + stat(pct(s.get("pass_rate")), "tests passed", d_txt, d_tone)
                + stat(pct(s.get("holdout_pass_rate")), "on holdout tests")
                + stat(s.get("cases", "–"), "generated tests")
                + stat(h_now if h_now is not None else "–", "answers with unsupported claims", h_txt, "up" if h_txt and h_now < h_before else "flat")
                + "</div>"
                f'<div class="f-row"><span class="lab">Tools</span><span class="vals">{chips(tools, "ok", "none needed")}</span></div>'
                + (f'<div class="f-row"><span class="lab">Rejected</span><span class="vals">{chips(rejected, "no")}</span></div>' if rejected else "")
                + f'<div class="f-row"><span class="lab">Flagged</span><span class="vals">{chips(flagged, "warn", "nothing, every topic is covered")}</span></div>'
                f'<div class="f-row"><span class="lab">Optimizer</span><span class="vals"><span>{esc(opt)} rounds kept</span></span></div>',
                unsafe_allow_html=True,
            )
            c1, c2 = st.columns(2)
            if c1.button("Open the run", key=f"exp_{run.name}", width="stretch", icon=":material/query_stats:"):
                st.session_state.explore_run = run.name
                st.switch_page(PAGES["explore"])
            if c2.button("Chat with this agent", key=f"chat_{run.name}", width="stretch", icon=":material/forum:"):
                st.session_state.chat_run = run.name
                st.switch_page(PAGES["chat"])
        st.write("")

    st.markdown('<p class="f-h2">Why the numbers can be trusted</p>', unsafe_allow_html=True)
    st.markdown(
        """<ul class="f-list">
<li><b>Evidence is checked, not believed.</b> Every quote the guard relies on and every expected test fact must be found in the documents.</li>
<li><b>A tool needs two yeses.</b> The model has to justify it and a rule-based gate has to agree. Rejected tools are shown struck through above.</li>
<li><b>Code judges first.</b> Refusals, facts, citations and tool calls are checked deterministically; the LLM judge only decides what code can't.</li>
<li><b>The judge is guarded against its biases.</b> It's a different model family from the agent, grades one fact or claim at a time on a truncated answer, never compares two answers, and is tested with planted good and bad answers every run.</li>
<li><b>30% of tests are held out.</b> The optimizer never sees them, so the holdout score is the honest one.</li>
<li><b>Fixes must earn their place.</b> A fix that doesn't improve the score is reverted, and a fix that quotes test answers is rejected.</li>
</ul>""",
        unsafe_allow_html=True,
    )
    footer()


def footer():
    m = load_config()["models"].get(detect_backend()[0], {})

    def first(x):
        x = (x[0] if isinstance(x, list) and x else x) or "-"
        return esc(str(x).replace("cerebras:", ""))

    models = f"Factory <code>{first(m.get('worker'))}</code> · agent <code>{first(m.get('agent', m.get('worker')))}</code> · judge <code>{first(m.get('judge'))}</code>, each with fallbacks when a free daily quota runs out." if m else ""
    st.markdown(f'<div class="f-foot">{models}<br>Source, prompts and every run artifact: <a href="{REPO}">github.com/UshikaLunawat/forgeai</a></div>', unsafe_allow_html=True)


def page_explore():
    runs = completed_runs()
    if not runs:
        st.info("No completed runs yet.")
        return
    names = [r.name for r in runs]
    default = names.index(st.session_state["explore_run"]) if st.session_state.get("explore_run") in names else 0
    run = runs[st.selectbox("Run", range(len(runs)), index=default, format_func=lambda i: run_label(runs[i]))]
    st.session_state.explore_run = run.name
    r = run_summary(run)
    s = r["s"]
    page_head(run_kind(run)[0], r["name"])
    brief = r["brief"]
    st.markdown(f'<p class="f-brief">{esc(brief)}</p>' + (f'<details class="f-more"><summary>Read the full brief</summary><p>{esc(brief)}</p></details>' if len(brief) > 230 else ""), unsafe_allow_html=True)
    d_txt, d_tone = delta_pts(s.get("pass_rate"), r["base"].get("pass_rate"))
    st.markdown('<div class="f-stats">' + stat(pct(s.get("pass_rate")), "tests passed", d_txt, d_tone) + stat(pct(s.get("holdout_pass_rate")), "on holdout tests")
                + stat(pct(s.get("answerable_fact_recall")), "key facts recalled") + stat(pct(s.get("refusal_accuracy")), "correct refusals") + "</div>", unsafe_allow_html=True)

    tabs = st.tabs(["Scorecard", "Requirements", "Tests", "Changes", "Tournament & judge", "Agent", "Report", "Cost"])

    with tabs[0]:
        hist = r["hist"]
        if hist:
            c1, c2 = st.columns(2, gap="medium")
            with c1:
                st.markdown("**Pass rate per round**")
                chart_pass_rates(hist)
            with c2:
                st.markdown("**Failing tests by cause**")
                chart_failures(hist)
            st.markdown(md_file(run / "scorecard.md"))
            bt = s.get("by_type", {})
            if bt:
                st.markdown("**Final pass rate by test type**")
                chart_hbar({TYPE_LABEL.get(t, t): v.get("pass_rate", 0) for t, v in bt.items()})
        else:
            st.caption("No scorecards in this run.")

    with tabs[1]:
        req = r["req"]
        g = req.get("groundability", {})
        for f in g.get("flagged", []):
            st.warning(f"**{f.get('topic')}** was asked for in the brief but the documents don't support it ({f.get('why', 'no evidence')}). The agent declines it instead of guessing.", icon=":material/report:")
        st.markdown(md_file(run / "requirements.md") or "No requirements file.")
        if g.get("topics"):
            with st.expander("Evidence behind each topic (quotes checked against the documents)"):
                for t in g["topics"]:
                    note = t.get("note") or ""
                    st.markdown(f"**{t.get('topic')}** · `{t.get('verdict')}`" + (f" (model said `{t.get('model_verdict')}`)" if t.get("model_verdict") and t.get("model_verdict") != t.get("verdict") else "") + (f" · {note}" if note else ""))
                    for q in t.get("verified_quotes", [])[:3]:
                        st.caption(f"[{q.get('chunk_id')}] \"{q.get('quote')}\"")

    with tabs[2]:
        ev = r["evalset"]
        verdicts = {x.get("case_id"): x for x in r["final"].get("results", [])}
        rows = []
        for c in ev.get("cases", []):
            v = verdicts.get(c.get("id"), {}).get("verdict", {})
            exp = c.get("expected", {})
            rows.append({"id": c.get("id"), "result": ("Pass" if v.get("passed") else "Fail") if v else "–", "type": TYPE_LABEL.get(c.get("type"), c.get("type")),
                         "split": c.get("split", "dev"), "question": c.get("question", ""),
                         "cause": CAT_LABEL.get(v.get("category", ""), "") if v and not v.get("passed") else "",
                         "expected": "Decline" if exp.get("should_refuse") else "; ".join(exp.get("key_facts", []))})
        df = pd.DataFrame(rows)
        if df.empty:
            st.caption("No tests in this run.")
        else:
            counts = df.result.value_counts()
            st.markdown(f"{len(df)} generated tests · **{counts.get('Pass', 0)} pass**, {counts.get('Fail', 0)} fail. Tests were generated from the documents and their facts checked against the source text.")
            f1, f2, f3 = st.columns([2, 2, 1.3])
            types = f1.multiselect("Type", sorted(df.type.unique()), placeholder="All types")
            split = f2.multiselect("Split", sorted(df.split.unique()), placeholder="Dev and holdout")
            only_fail = f3.toggle("Failures only")
            view = df
            if types:
                view = view[view.type.isin(types)]
            if split:
                view = view[view.split.isin(split)]
            if only_fail:
                view = view[view.result == "Fail"]
            st.dataframe(view, hide_index=True, width="stretch", height=min(420, 38 + 35 * len(view)),
                         column_order=["id", "result", "question", "cause", "type", "split", "expected"],
                         column_config={"id": st.column_config.TextColumn("ID", width="small"), "result": st.column_config.TextColumn("Result", width="small"),
                                        "question": st.column_config.TextColumn("Question", width="large"), "cause": "Cause", "type": "Type", "split": "Split",
                                        "expected": st.column_config.TextColumn("Expected", width="medium")})
            if view.empty:
                st.caption("No tests match these filters.")
            else:
                qmap = dict(zip(df.id, df.question))
                pick = st.selectbox("Look at one test", list(view.id), format_func=lambda i: f"{i} · {clip(qmap.get(i, ''), 70)}")
                res = verdicts.get(pick)
                case = next((c for c in ev["cases"] if c.get("id") == pick), None)
                if res and case:
                    v, resp = res.get("verdict", {}), res.get("response", {})
                    exp = case.get("expected", {})
                    a, b = st.columns(2, gap="medium")
                    with a:
                        st.markdown(f"**Question** · {TYPE_LABEL.get(case.get('type'), case.get('type'))}, {case.get('split')}")
                        st.write(case.get("question"))
                        st.markdown("**Expected**")
                        if exp.get("should_refuse"):
                            st.write("Decline")
                        else:
                            for f in exp.get("key_facts", []) or ["(answered from a live tool)"]:
                                st.markdown(f"- {f}")
                        st.caption(f"Source: {', '.join(exp.get('source_docs', [])) or '-'}" + (f" · tool: {exp['tool']}" if exp.get("tool") else ""))
                    with b:
                        st.markdown("**Agent answer**" + (" · declined" if resp.get("refused") else ""))
                        st.write(resp.get("answer") or "(empty)")
                        cites = resp.get("citations", [])
                        st.markdown(f'<div class="f-row">{chips(cites, "src", "no citations")}{"".join(f"<span class=chip>tool: {esc(t.get("name"))}</span>" for t in resp.get("tool_calls", []))}</div>', unsafe_allow_html=True)
                        verdict = f"**Judge:** {v.get('reason', '-')}" + (f" · cause: {CAT_LABEL.get(v.get('category'), v.get('category'))}" if not v.get("passed") and v.get("category") else "")
                        (st.success if v.get("passed") else st.error)(verdict)
                        if v.get("tool_note"):
                            st.caption(v["tool_note"])
                        if v.get("facts"):
                            st.dataframe(pd.DataFrame(v["facts"]).rename(columns={"fact": "Fact", "present": "Found", "by": "Checked by"}), hide_index=True, width="stretch")
                        if v.get("unsupported_claims"):
                            st.caption("Unsupported claims: " + " · ".join(v["unsupported_claims"]))

    with tabs[3]:
        st.markdown(md_file(run / "changelog.md") or "No changes were made.")

    with tabs[4]:
        tour = load_json(run / "tournament.json")
        if tour and tour.get("candidates"):
            st.markdown(f"**Prompt tournament.** {len(tour['candidates'])} candidate prompts were scored on the same {tour.get('sample_size', '?')} dev tests. Winner: `{tour.get('winner')}`.")
            chart_hbar({c.get("label", "?"): c.get("pass_rate", 0) for c in tour["candidates"]}, height_per=38)
            for cp in tour.get("candidate_prompts", []):
                with st.expander(f"Candidate `{cp.get('label')}`"):
                    for k in ("role", "style", "answering_strategy"):
                        if cp.get(k):
                            st.write(cp[k])
        else:
            st.caption("No tournament in this run.")
        can = load_json(run / "judge_canaries.json")
        if can:
            ok = can.get("trustworthy")
            st.markdown(f"**Judge check.** Before grading, the judge is shown answers whose verdict is already known. It agreed with **{pct(can.get('agreement'))}** of them, so its verdicts {'can be trusted on this run' if ok else 'should be treated with caution on this run'}.")
            st.caption(can.get("note", ""))
            probes = pd.DataFrame(can.get("probes", []))
            if not probes.empty:
                st.dataframe(probes.rename(columns={"case_id": "Test", "good": "Accepted good answer", "bad": "Rejected bad answer", "padded_bad": "Rejected long padded answer"}), hide_index=True, width="stretch")

    with tabs[5]:
        d = r["defn"]
        rules = len(d.get("prompt_sections", {}).get("rules", []))
        st.markdown(f"**Model** `{d.get('model', '-')}` · **prompt** `{d.get('prompt_candidate', '-')}`" + (f" + {rules} optimizer rule(s)" if rules else ""))
        ret = d.get("retrieval", {})
        if ret:
            st.markdown("**Retrieval** " + " · ".join(f"{k.replace('_', ' ')} {v}" for k, v in ret.items() if k not in ("rationale", "query_expansions", "method")))
            if ret.get("rationale"):
                st.caption(ret["rationale"])
        st.markdown("**Tools attached**")
        if d.get("tools"):
            for t in d["tools"]:
                st.markdown(f"- `{t.get('name')}` - {t.get('justification', '')}")
        else:
            st.markdown("- none: the brief needs no tool")
        if d.get("tools_rejected"):
            with st.expander("Tools rejected, and why"):
                for t in d["tools_rejected"]:
                    st.markdown(f"- `{t.get('name')}`" + (" **(model wanted it, the gate blocked it)**" if t.get("model_wanted_it") else "") + f": {'; '.join(t.get('reasons', []))}")
        if ret.get("query_expansions"):
            with st.expander("Query expansions"):
                st.json(ret["query_expansions"])
        with st.expander("System prompt", expanded=False):
            st.code(d.get("system_prompt", ""), language="markdown", wrap_lines=True)
        st.download_button("Download agent_definition.json", json.dumps(d, indent=2), file_name=f"{run.name}_agent_definition.json", icon=":material/download:")

    with tabs[6]:
        st.markdown(md_file(run / "report.md") or "No report.")

    with tabs[7]:
        led = r["ledger"]
        if led:
            st.markdown('<div class="f-stats">' + stat(f"{led.get('total_calls', 0):,}", "LLM calls") + stat(f"{led.get('total_tokens', 0):,}", "tokens (uncached)")
                        + stat(f"{led.get('elapsed_seconds', 0) / 60:.0f} min", "wall clock") + stat(f"{led.get('cached_calls', 0):,}", "answered from cache") + "</div>", unsafe_allow_html=True)
            stages = pd.DataFrame(led.get("by_stage", {})).T
            if not stages.empty:
                stages.index.name = "stage"
                st.dataframe(stages.sort_values("tokens_in", ascending=False) if "tokens_in" in stages else stages, width="stretch")
        else:
            st.caption("No cost ledger in this run.")


def page_chat():
    from forgeai.runner import Agent

    runs = sorted((p for p in RUNS.iterdir() if p.is_dir() and (p / "agent_definition.json").exists()), key=lambda p: ({"hr": 0, "spares": 1, "rehearsal": 2}.get(p.name, 9), p.name)) if RUNS.exists() else []
    if not runs:
        st.info("No agents yet. Build one on the Build page.")
        return
    names = [p.name for p in runs]
    default = names.index(st.session_state["chat_run"]) if st.session_state.get("chat_run") in names else 0
    run = runs[st.selectbox("Agent", range(len(runs)), index=default, format_func=lambda i: run_label(runs[i]))]
    st.session_state.chat_run = run.name
    if not backend_ok():
        st.error("No model provider is configured on this server (GROQ_API_KEY or CEREBRAS_API_KEY).")
        return
    if st.session_state.get("agent_path") != str(run):
        try:
            st.session_state.agent = Agent.load(run, get_llm())
        except Exception as e:  # a broken or partial run must not take the page down
            st.error(f"This agent could not be loaded: {e}")
            return
        st.session_state.agent_path = str(run)
        st.session_state.history = []
    agent = st.session_state.agent
    page_head("Chat", humanize(agent.defn.get("name", run.name)))
    st.markdown(
        f'<div class="f-row"><span class="lab">Tools</span><span class="vals">{chips(agent.tool_names, "ok")}</span></div>'
        f'<div class="f-row"><span class="lab">Documents</span><span class="vals">{chips([d.id for d in agent.docs], "src")}</span></div>',
        unsafe_allow_html=True,
    )

    ev = load_json(run / "evalset.json") or {"cases": []}
    cases = ev.get("cases", [])
    examples = [c["question"] for c in cases if c.get("type") in ("single", "cross", "tool")][:4] + [c["question"] for c in cases if c.get("type") in ("refusal", "not_in_docs")][:2]
    if examples and not st.session_state.history:
        n_ok = min(4, len([c for c in cases if c.get("type") in ("single", "cross", "tool")]))
        st.caption("Questions taken from its generated tests." + (" The last ones are questions it should decline." if len(examples) > n_ok else ""))
        box = st.container(key="f-ex")
        for i, q in enumerate(examples[:6]):
            if box.button(clip(q, 90), key=f"ex{run.name}{i}", width="stretch", help=q):
                st.session_state.pending_q = q
                st.rerun()

    for turn in st.session_state.history:
        st.chat_message("user").write(turn["question"])
        render_answer(turn["res"])

    used = len(st.session_state.history)
    if used:
        if st.button("Clear conversation", icon=":material/refresh:"):
            st.session_state.history = []
            st.rerun()
    q = st.chat_input("Ask a question" if used < CHAT_LIMIT else f"Limit of {CHAT_LIMIT} questions per session reached", disabled=used >= CHAT_LIMIT)
    q = q or st.session_state.pop("pending_q", None)
    if q:
        q = q.strip()[:1000]
        st.chat_message("user").write(q)
        with st.spinner("Searching the documents..."):
            try:
                hist = [{"question": t["question"], "answer": t["res"]["answer"]} for t in st.session_state.history]
                res = agent.ask(q, hist, stage="chat", enforce_budget=False)
            except LLMError as e:
                st.error(str(e))
                return
            except Exception as e:
                st.error(f"Something went wrong while answering: {e}")
                return
        st.session_state.history.append({"question": q, "res": res})
        st.rerun()  # redraw from history: hides the example buttons, shows "Clear conversation"


def render_answer(res: dict):
    with st.chat_message("assistant"):
        st.write(res.get("answer") or "(no answer)")
        tags = []
        if res.get("refused"):
            tags.append('<span class="chip warn">declined</span>')
        tags += [f'<span class="chip src">{esc(c)}</span>' for c in res.get("citations", [])]
        tags += [f'<span class="chip">tool: {esc(t.get("name"))}</span>' for t in res.get("tool_calls", [])]
        if not res.get("contract_valid", True):
            tags.append(f'<span class="chip warn">format problem: {esc(clip("; ".join(res.get("contract_errors", [])), 80))}</span>')
        if tags:
            st.markdown(f'<div class="f-row">{"".join(tags)}</div>', unsafe_allow_html=True)
        ctx = res.get("context", {})
        cited = [c for c in res.get("citations", []) if c in ctx]
        if cited or res.get("tool_calls"):
            with st.expander("Sources"):
                for c in cited:
                    st.markdown(f"**{c}**")
                    st.caption(clip(ctx[c], 1200))
                for t in res.get("tool_calls", []):
                    st.markdown(f"**tool: {t.get('name')}** `{json.dumps(t.get('args', {}))}`")
                    st.json(t.get("result"), expanded=False)


def safe_run_name(name: str) -> str:
    """Never let a build overwrite a committed demo run or another reviewer's run."""
    safe = re.sub(r"[^a-zA-Z0-9_-]", "-", name).strip("-")[:40] or "my-agent"
    if safe.lower() in PROTECTED or (RUNS / safe).exists():
        safe = f"{safe}-{time.strftime('%m%d-%H%M%S')}"
    return safe


def page_build():
    page_head("Factory", "Build an agent", "Write a brief, add documents, and ForgeAI does the rest. In interactive mode it asks you up to five questions and lets you approve the requirements before it builds.")
    if not backend_ok():
        st.error("No model provider is configured on this server (GROQ_API_KEY or CEREBRAS_API_KEY).")
        return
    code = os.environ.get("FORGEAI_ACCESS_CODE")
    if code and not st.session_state.get("unlocked"):
        st.info("A build makes a few thousand model calls on the host's free quota, so this page needs the reviewer access code. Browsing runs and chatting with agents don't.", icon=":material/lock:")
        with st.form("unlock"):
            entered = st.text_input("Access code", type="password")
            if st.form_submit_button("Unlock", type="primary"):
                if entered.strip() == code:
                    st.session_state.unlocked = True
                    st.rerun()
                st.error("That code isn't right.")
        return

    b = st.session_state.setdefault("build", {"step": "input"})
    if b["step"] == "input":
        brief = st.text_area("Brief", height=140, max_chars=3000, placeholder="I need an assistant that answers HR policy questions for shore staff...", help="One paragraph: who it's for, what it should answer, what it must not do.")
        files = st.file_uploader("Documents", accept_multiple_files=True, type=["pdf", "md", "txt", "csv", "json", "html", "htm", "docx"], help="PDF, Markdown, text, CSV, JSON, HTML or Word. Up to 50 MB each.")
        name = st.text_input("Run name", value="my-agent", max_chars=40)
        mode = st.radio("Mode", ["Interactive", "Unattended"], horizontal=True, captions=["Answer questions, approve requirements", "Defaults recorded as assumptions"])
        ready = bool(brief.strip()) and bool(files)
        if not ready:
            st.caption("Add a brief and at least one document to start.")
        if st.button("Start", type="primary", disabled=not ready, icon=":material/play_arrow:"):
            safe = safe_run_name(name)
            docs_dir = UPLOADS / safe
            docs_dir.mkdir(parents=True, exist_ok=True)
            for f in files:
                (docs_dir / Path(f.name).name).write_bytes(f.getbuffer())
            b.update(brief=brief.strip(), docs=str(docs_dir), name=safe, unattended=mode == "Unattended")
            b["step"] = "build" if b["unattended"] else "questions"
            st.rerun()

    elif b["step"] == "questions":
        if "qa" not in b:
            with st.spinner("Reading the documents and preparing questions..."):
                from forgeai.pipeline import draft_questions

                try:
                    b["qa"] = draft_questions(b["brief"], b["docs"], get_llm())
                except Exception as e:
                    st.error(f"Couldn't prepare the questions: {e}")
                    if st.button("Start over"):
                        st.session_state.build = {"step": "input"}
                        st.rerun()
                    return
        st.markdown(f'<p class="f-h2">A few questions ({len(b["qa"])} of at most 5)</p><p class="f-note">Each answer is pre-filled with ForgeAI\'s best guess from the brief. Change what\'s wrong.</p>', unsafe_allow_html=True)
        with st.form("qa"):
            answers = []
            for i, x in enumerate(b["qa"]):
                st.markdown(f"**{i + 1}. {x.get('question', '')}**")
                if x.get("why"):
                    st.caption(x["why"])
                answers.append(st.text_area("Answer", value=x.get("answer", ""), key=f"ans{i}", label_visibility="collapsed", height=68))
            if st.form_submit_button("Write the requirements", type="primary"):
                b["answers"] = answers
                b["step"] = "requirements"
                st.rerun()

    elif b["step"] == "requirements":
        if "req" not in b:
            with st.status("Writing requirements and checking them against the documents...", expanded=True) as s:
                from forgeai.pipeline import build

                try:
                    out = build(b["brief"], b["docs"], RUNS / b["name"], get_llm(), unattended=True, preset_answers=b["answers"], stop_after_requirements=True, log=s.write)
                except Exception as e:
                    s.update(label="Couldn't write the requirements", state="error")
                    st.error(str(e))
                    if st.button("Start over"):
                        st.session_state.build = {"step": "input"}
                        st.rerun()
                    return
                b["req"] = out["requirements"]
                s.update(label="Requirements ready for review", state="complete", expanded=False)
        req = b["req"]
        st.markdown('<p class="f-h2">Review the requirements</p><p class="f-note">Nothing is built until you approve.</p>', unsafe_allow_html=True)
        for f in req.get("groundability", {}).get("flagged", []):
            st.warning(f"**{f.get('topic')}** can't be answered from these documents, so the agent will decline it. ({f.get('why', '')})")
        from forgeai.intake import render_requirements_md

        with st.expander("Requirements", expanded=True):
            st.markdown(md_file_text(render_requirements_md(req)))
        edited = st.text_area("Edit as JSON (optional)", json.dumps({k: req[k] for k in ("scope", "audience", "tone", "must_answer", "must_refuse", "capabilities", "escalation") if k in req}, indent=2), height=280)
        c1, c2 = st.columns(2)
        if c1.button("Approve and build", type="primary", width="stretch", icon=":material/check:"):
            try:
                patch = json.loads(edited)
                if not isinstance(patch, dict):
                    raise ValueError("the top level must be an object")
            except ValueError as e:
                st.error(f"That JSON isn't valid: {e}")
                st.stop()
            req.update(patch)
            req["approved_by"] = "requester (web UI)"
            b["approved"] = req
            b["step"] = "build"
            st.rerun()
        if c2.button("Start over", width="stretch"):
            st.session_state.build = {"step": "input"}
            st.rerun()

    elif b["step"] == "build":
        from forgeai.pipeline import build

        st.caption("Keep this tab open. On free-tier rate limits a build takes 20 to 40 minutes.")
        with st.status("Building, testing and improving the agent...", expanded=True) as s:
            try:
                res = build(b["brief"], b["docs"], RUNS / b["name"], get_llm(), unattended=True, approved_requirements=b.get("approved"), log=s.write)
                s.update(label=f"Done: {pct(res['scorecard']['pass_rate'])} of tests pass, {pct(res['scorecard']['holdout_pass_rate'])} on holdout", state="complete", expanded=False)
                b["step"] = "done"
                b["result"] = res
            except Exception as e:
                s.update(label="The build stopped", state="error")
                st.error(str(e))
                if st.button("Start over"):
                    st.session_state.build = {"step": "input"}
                    st.rerun()
                return
        st.rerun()

    elif b["step"] == "done":
        sc = b["result"].get("scorecard", {})
        st.success(f"Agent built. {pct(sc.get('pass_rate'))} of tests pass, {pct(sc.get('holdout_pass_rate'))} on holdout. {b['result'].get('stop_reason', '')}")
        c1, c2, c3 = st.columns(3)
        if c1.button("Open the run", type="primary", width="stretch"):
            st.session_state.explore_run = b["name"]
            st.switch_page(PAGES["explore"])
        if c2.button("Chat with it", width="stretch"):
            st.session_state.chat_run = b["name"]
            st.switch_page(PAGES["chat"])
        if c3.button("Build another", width="stretch"):
            st.session_state.build = {"step": "input"}
            st.rerun()


PAGES = {
    "overview": st.Page(page_overview, title="Overview", icon=":material/home:", default=True),
    "explore": st.Page(page_explore, title="Runs", icon=":material/query_stats:", url_path="explore"),
    "chat": st.Page(page_chat, title="Chat", icon=":material/forum:", url_path="chat"),
    "build": st.Page(page_build, title="Build", icon=":material/construction:", url_path="build"),
}

pg = st.navigation(list(PAGES.values()), position="hidden")
# Own nav bar: Streamlit's top navigation collapses into a hidden sidebar on phones.
with st.container(key="f-nav"):
    st.markdown('<span class="f-brand">ForgeAI</span>', unsafe_allow_html=True)
    for p in PAGES.values():
        st.page_link(p, label=p.title, icon=p.icon)
pg.run()

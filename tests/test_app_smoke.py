"""The web UI renders every page and every tab of every committed run without raising.

Uses Streamlit's headless AppTest; no model calls are made (chat and build stop before calling a model).
"""

from pathlib import Path

import pytest

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest  # noqa: E402

RUNS = ["hr", "spares", "rehearsal"]


def _app(monkeypatch, page: str | None = None, **state):
    monkeypatch.setenv("GROQ_API_KEY", "test-key-not-used")
    at = AppTest.from_file(str(Path(__file__).resolve().parent.parent / "app.py"), default_timeout=60)
    for k, v in state.items():
        at.session_state[k] = v
    at.run()
    if page:  # navigate the way a user does: the overview's buttons switch pages
        key = {"explore": "exp_", "chat": "chat_"}.get(page)
        if key:
            at.button(key=key + (state.get("explore_run") or state.get("chat_run"))).click().run()
        else:
            at.button(key="go_build").click().run()
    return at


def test_overview_lists_every_run(monkeypatch):
    at = _app(monkeypatch)
    assert not at.exception
    text = " ".join(m.value for m in at.markdown)
    for name in ("Meridian HR Assistant", "Ship Procure Assist", "Crew IT Helper"):
        assert name in text
    assert "Unseen-brief rehearsal" in text


@pytest.mark.parametrize("run", RUNS)
def test_run_explorer_renders_all_tabs(monkeypatch, run):
    at = _app(monkeypatch, "explore", explore_run=run)
    assert not at.exception, at.exception
    assert len(at.tabs) == 8
    # pick a different test case in the inspector, then re-render
    sb = [s for s in at.selectbox if s.label == "Look at one test"][0]
    sb.set_value("c05").run()  # raw id (AppTest's select_index mishandles format_func labels)
    assert not at.exception


def test_run_explorer_filters_to_nothing_without_crashing(monkeypatch):
    at = _app(monkeypatch, "explore", explore_run="hr")
    at.multiselect[0].select("Needs a tool").run()  # HR has no tool tests
    assert not at.exception


@pytest.mark.parametrize("run", RUNS)
def test_chat_page_loads_each_agent(monkeypatch, run):
    at = _app(monkeypatch, "chat", chat_run=run)
    assert not at.exception, at.exception
    assert at.chat_input and at.button  # input box and example questions


def test_build_page_is_locked_by_access_code(monkeypatch):
    monkeypatch.setenv("FORGEAI_ACCESS_CODE", "local-test")
    at = _app(monkeypatch, "build")
    assert not at.exception
    # (submitting the form is checked in the browser: AppTest drops the page on a form-submit rerun)
    assert [t.label for t in at.text_input] == ["Access code"]
    assert not at.text_area  # the brief form is hidden until unlocked


def test_build_never_overwrites_a_demo_run():
    import importlib.util
    import sys
    import types

    src = open("app.py", encoding="utf-8").read()
    fn_src = src[src.index("def safe_run_name"):src.index("def page_build")]
    ns = {"re": __import__("re"), "time": __import__("time"), "PROTECTED": {"hr", "spares", "rehearsal"}}
    from pathlib import Path

    ns["RUNS"] = Path("runs")
    exec(fn_src, ns)
    assert ns["safe_run_name"]("hr") != "hr"
    traversal = ns["safe_run_name"]("../../etc")
    assert "/" not in traversal and "\\" not in traversal and ".." not in traversal
    assert ns["safe_run_name"]("brand-new-name-xyz") == "brand-new-name-xyz"

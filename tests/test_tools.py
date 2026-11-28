import datetime as dt

import pytest

from forgeai.docs import Document
from forgeai.tools import REGISTRY, ToolContext, run_tool, safe_eval, signal_hits


def test_calculator_basic_and_percent():
    assert safe_eval("3 * 42.50") == 127.5
    assert safe_eval("200 * 10%") == 20
    assert safe_eval("round(10 / 3, 2)") == 3.33
    assert safe_eval("$1,200 + 300") == 1500


@pytest.mark.parametrize("bad", ["__import__('os')", "open('x')", "2 ** 1000", "a + 1", "(1).real"])
def test_calculator_rejects_unsafe(bad):
    with pytest.raises(Exception):
        safe_eval(bad)


def test_csv_lookup_with_filters():
    doc = Document(
        id="parts.csv", path=None, kind="csv", text="",
        table=[{"part_no": "P-100", "name": "Fuel filter", "price": "42.5"}, {"part_no": "P-200", "name": "Impeller", "price": "310"}],
        columns=["part_no", "name", "price"],
    )
    ctx = ToolContext(docs=[doc])
    out = run_tool("csv_lookup", {"query": "impeller"}, ctx, ["csv_lookup"])
    assert out["matches"][0]["row"]["part_no"] == "P-200"
    out = run_tool("csv_lookup", {"query": "", "filters": {"part_no": "p-100"}}, ctx, ["csv_lookup"])
    assert out["total_matches"] == 1


def test_tool_not_attached_is_refused():
    out = run_tool("weather", {"location": "Oslo"}, ToolContext(docs=[]), ["calculator"])
    assert "not attached" in out["error"]


def test_current_date_arithmetic():
    ctx = ToolContext(docs=[], today=dt.date(2026, 1, 10))
    out = run_tool("current_date", {"days_until": "2026-01-20", "add_days": 5}, ctx, ["current_date"])
    assert out == {"today": "2026-01-10", "weekday": "Saturday", "days_until": 10, "date_after_adding": "2026-01-15"}


def test_csv_precondition_and_signals():
    ok, _ = REGISTRY["csv_lookup"].precondition([])
    assert not ok
    assert signal_hits(REGISTRY["weather"], "Answer HR leave policy questions") == []
    assert "price" in signal_hits(REGISTRY["csv_lookup"], "look up the price of spares")

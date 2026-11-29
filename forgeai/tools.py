"""Tool registry the factory chooses from.

Each tool declares:
* description / args  - shown to the generated agent
* need_signals        - phrases in the brief/requirements that indicate a real need
* precondition(docs)  - hard requirement on the knowledge folder (e.g. csv_lookup needs a CSV)

Attaching a tool requires BOTH an LLM justification and the deterministic gate in `gate_tools`
(see generator.py): an HR agent with a weather tool is a factory defect.
"""

from __future__ import annotations

import ast
import datetime as dt
import json
import math
import operator
import re
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from forgeai.docs import Document, normalize


@dataclass
class ToolSpec:
    name: str
    description: str
    args: dict[str, str]
    need_signals: list[str]
    precondition: Callable[[list[Document]], tuple[bool, str]]
    run: Callable[[dict, "ToolContext"], Any]


@dataclass
class ToolContext:
    docs: list[Document]
    today: dt.date | None = None


# --------------------------------------------------------------------------- calculator

_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}
_FUNCS = {"round": round, "min": min, "max": max, "abs": abs, "sum": lambda *a: sum(a), "ceil": math.ceil, "floor": math.floor, "sqrt": math.sqrt}


def safe_eval(expr: str) -> float:
    expr = re.sub(r"(?<=\d),(?=\d{3}\b)", "", expr)  # thousands separators only, keep arg commas
    expr = re.sub(r"(?<![\d.])(\d+(?:\.\d+)?)\s*%(?!\s*[\d(])", r"(\1/100)", expr)  # "10%" -> percent, "7 % 3" -> modulo
    expr = expr.replace("^", "**").replace("×", "*").replace("÷", "/")
    expr = re.sub(r"[$£€]", "", expr)

    def ev(node):
        if isinstance(node, ast.Expression):
            return ev(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
            return node.value
        if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
            left, right = ev(node.left), ev(node.right)
            if isinstance(node.op, ast.Pow) and abs(right) > 100:
                raise ValueError("exponent too large")
            return _OPS[type(node.op)](left, right)
        if isinstance(node, ast.UnaryOp) and type(node.op) in _OPS:
            return _OPS[type(node.op)](ev(node.operand))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in _FUNCS and not node.keywords:
            return _FUNCS[node.func.id](*[ev(a) for a in node.args])
        raise ValueError(f"unsupported expression element: {type(node).__name__}")

    if len(expr) > 300:
        raise ValueError("expression too long")
    return ev(ast.parse(expr, mode="eval"))


def _calculator(args: dict, ctx: ToolContext) -> Any:
    value = safe_eval(str(args.get("expression", "")))
    if isinstance(value, float):
        value = round(value, 6)
    return {"expression": args.get("expression"), "result": value}


# --------------------------------------------------------------------------- csv lookup


def _csv_lookup(args: dict, ctx: ToolContext) -> Any:
    tables = [d for d in ctx.docs if d.table is not None]
    if args.get("file"):
        tables = [d for d in tables if d.id == args["file"]] or tables
    query = normalize(str(args.get("query", "")))
    filters = args.get("filters") or {}
    max_rows = int(args.get("max_rows", 10))
    q_terms = [t for t in query.split() if len(t) > 1]
    results = []
    for d in tables:
        for row in d.table or []:
            ok = True
            for col, val in filters.items():
                cell = next((v for k, v in row.items() if k.lower() == str(col).lower()), None)
                if cell is None or normalize(str(val)) not in normalize(cell):
                    ok = False
                    break
            if not ok:
                continue
            hay = normalize(" ".join(row.values()))
            score = sum(1 for t in q_terms if t in hay) if q_terms else 1
            if score > 0:
                results.append((score, d.id, row))
    results.sort(key=lambda r: -r[0])
    return {
        "matches": [{"file": f, "row": r} for _, f, r in results[:max_rows]],
        "total_matches": len(results),
        "columns": {d.id: d.columns for d in tables},
    }


# --------------------------------------------------------------------------- weather (open-meteo, keyless)


def _http_json(url: str, timeout: int = 15) -> Any:
    req = urllib.request.Request(url, headers={"User-Agent": "forgeai-agent/0.1"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def _weather(args: dict, ctx: ToolContext) -> Any:
    lat, lon, place = args.get("latitude"), args.get("longitude"), args.get("location")
    if (lat is None or lon is None) and place:
        geo = _http_json(
            "https://geocoding-api.open-meteo.com/v1/search?" + urllib.parse.urlencode({"name": place, "count": 1})
        )
        if not geo.get("results"):
            return {"error": f"location not found: {place}"}
        g = geo["results"][0]
        lat, lon, place = g["latitude"], g["longitude"], f"{g['name']}, {g.get('country', '')}"
    if lat is None or lon is None:
        return {"error": "provide location or latitude/longitude"}
    days = max(1, min(int(args.get("days", 3)), 7))
    q = urllib.parse.urlencode(
        {
            "latitude": lat,
            "longitude": lon,
            "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_sum,wind_speed_10m_max",
            "current": "temperature_2m,wind_speed_10m,weather_code",
            "forecast_days": days,
            "timezone": "auto",
        }
    )
    data = _http_json("https://api.open-meteo.com/v1/forecast?" + q)
    daily = data.get("daily") or {}
    # Spell out the conditions so the agent never has to infer "clear"/"rain" from raw numbers.
    daily["conditions"] = [WMO_CODES.get(c, f"code {c}") for c in daily.get("weather_code", [])]
    current = data.get("current") or {}
    if "weather_code" in current:
        current["conditions"] = WMO_CODES.get(current["weather_code"], f"code {current['weather_code']}")
    return {"location": place, "latitude": lat, "longitude": lon, "current": current, "daily": daily,
            "units": {"temperature": "°C", "precipitation": "mm", "wind": "km/h"}}


WMO_CODES = {
    0: "clear sky", 1: "mainly clear", 2: "partly cloudy", 3: "overcast", 45: "fog", 48: "freezing fog",
    51: "light drizzle", 53: "drizzle", 55: "dense drizzle", 61: "light rain", 63: "rain", 65: "heavy rain",
    66: "freezing rain", 67: "heavy freezing rain", 71: "light snow", 73: "snow", 75: "heavy snow", 77: "snow grains",
    80: "light showers", 81: "showers", 82: "violent showers", 85: "snow showers", 86: "heavy snow showers",
    95: "thunderstorm", 96: "thunderstorm with hail", 99: "severe thunderstorm with hail",
}


# --------------------------------------------------------------------------- date


def _current_date(args: dict, ctx: ToolContext) -> Any:
    today = ctx.today or dt.date.today()
    out = {"today": today.isoformat(), "weekday": today.strftime("%A")}
    if args.get("days_until"):
        try:
            target = dt.date.fromisoformat(str(args["days_until"]))
            out["days_until"] = (target - today).days
        except ValueError:
            out["error"] = "days_until must be YYYY-MM-DD"
    if args.get("add_days") is not None:
        out["date_after_adding"] = (today + dt.timedelta(days=int(args["add_days"]))).isoformat()
    return out


# --------------------------------------------------------------------------- registry


def _has_csv(docs: list[Document]) -> tuple[bool, str]:
    csvs = [d.id for d in docs if d.table is not None]
    return (bool(csvs), f"tabular files present: {csvs}" if csvs else "no CSV/tabular file in the document folder")


def _always(docs: list[Document]) -> tuple[bool, str]:
    return True, "no document precondition"


REGISTRY: dict[str, ToolSpec] = {
    "csv_lookup": ToolSpec(
        "csv_lookup",
        "Search rows of the tabular (CSV) documents. Use for exact values such as part numbers, prices, stock, specs.",
        {"query": "free-text terms to match in any column", "filters": "optional {column: value} exact-ish filters", "file": "optional CSV file name", "max_rows": "optional, default 10"},
        ["catalogue", "catalog", "price", "part number", "stock", "inventory", "sku", "lookup", "spreadsheet", "table", "list of", "spares", "quantity", "lead time"],
        _has_csv,
        _csv_lookup,
    ),
    "calculator": ToolSpec(
        "calculator",
        "Evaluate an arithmetic expression exactly (+ - * / ** %, round, min, max, sum, ceil, floor). Use for totals, unit conversions, pro-rating, percentages.",
        {"expression": "arithmetic expression, e.g. '3 * 42.50 * (1 - 0.05)'"},
        ["calculate", "total", "cost", "sum", "quote", "how much", "percentage", "percent", "discount", "multiply", "pro-rat", "prorat", "allowance", "reimburse", "convert", "compute", "budget", "estimate", "quantity"],
        _always,
        _calculator,
    ),
    "weather": ToolSpec(
        "weather",
        "Get current conditions and a short daily forecast for a place (open-meteo, no key).",
        {"location": "place name, e.g. 'Rotterdam'", "latitude": "optional", "longitude": "optional", "days": "1-7"},
        ["weather", "forecast", "wind", "temperature", "rain", "storm", "sea state", "conditions at", "climate today"],
        _always,
        _weather,
    ),
    "current_date": ToolSpec(
        "current_date",
        "Today's date and weekday; optionally days until a YYYY-MM-DD date or the date after adding N days.",
        {"days_until": "optional YYYY-MM-DD", "add_days": "optional integer"},
        ["today", "current date", "deadline", "days until", "how many days", "expiry", "expire", "due date", "how long until", "this week", "notice period", "by when", "what date", "which date"],
        _always,
        _current_date,
    ),
}


def signal_hits(tool: ToolSpec, text: str) -> list[str]:
    # Word-start boundary so "date" does not fire on "update" (prefixes like "prorat" still match).
    low = text.lower()
    return [s for s in tool.need_signals if re.search(r"(?<![a-z])" + re.escape(s), low)]


def tool_manifest(names: list[str]) -> str:
    lines = []
    for n in names:
        t = REGISTRY[n]
        args = ", ".join(f"{k}: {v}" for k, v in t.args.items())
        lines.append(f"- {t.name}: {t.description} Args: {{{args}}}")
    return "\n".join(lines) if lines else "(no tools)"


def run_tool(name: str, args: dict, ctx: ToolContext, allowed: list[str]) -> Any:
    if name not in allowed:
        return {"error": f"tool '{name}' is not attached to this agent"}
    try:
        return REGISTRY[name].run(args or {}, ctx)
    except Exception as e:  # tool errors go back to the agent, not up the stack
        return {"error": f"{type(e).__name__}: {e}"}


def knowledge_dir_docs(path: Path) -> list[Document]:
    from forgeai.docs import load_folder

    docs, _ = load_folder(path)
    return docs

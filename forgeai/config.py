"""Configuration loading (config.yaml next to the repo root, overridable per run)."""

from __future__ import annotations

import copy
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parent.parent
PROMPTS_DIR = ROOT / "prompts"

DEFAULTS: dict[str, Any] = {
    "models": {
        "groq": {"worker": ["cerebras:gpt-oss-120b", "openai/gpt-oss-120b", "openai/gpt-oss-20b"], "agent": ["openai/gpt-oss-20b", "openai/gpt-oss-120b", "cerebras:gpt-oss-120b"], "judge": ["cerebras:qwen-3.8-27b", "qwen/qwen3.8-27b"], "worker_effort": "low", "agent_effort": "low", "judge_effort": "none"},
        "fake": {"worker": "fake-worker", "judge": "fake-judge", "worker_effort": None, "judge_effort": None},
    },
    "cache": True,
    "loop": {"max_iterations": 3, "target_pass_rate": 0.95, "min_gain": 0.02, "max_fixes_per_iteration": 2},
    "budget": {"max_total_tokens": 3_000_000, "max_seconds": 5400},
    "eval": {"min_cases": 24, "holdout_fraction": 0.3, "seed": 7},
    "tournament": {"candidates": 3, "sample_cases": 12},
    "concurrency": 4,
}


def _merge(base: dict, override: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in (override or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v)
        else:
            out[k] = v
    return out


def load_config(path: str | Path | None = None, overrides: dict | None = None) -> dict:
    cfg = DEFAULTS
    p = Path(path) if path else ROOT / "config.yaml"
    if p.exists():
        cfg = _merge(cfg, yaml.safe_load(p.read_text(encoding="utf-8")) or {})
    if overrides:
        cfg = _merge(cfg, overrides)
    # Hard cap from the assignment: never more than 3 optimisation iterations.
    cfg["loop"]["max_iterations"] = min(int(cfg["loop"]["max_iterations"]), 3)
    return cfg


def load_prompt(name: str, **variables: Any) -> str:
    """Load prompts/<name>.md and substitute {{var}} placeholders."""
    text = (PROMPTS_DIR / f"{name}.md").read_text(encoding="utf-8")
    for key, value in variables.items():
        text = text.replace("{{" + key + "}}", str(value))
    return text

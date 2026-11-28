"""LLM access layer.

One interface (`LLM.complete` / `LLM.complete_json`) over interchangeable backends:

* AnthropicBackend - the official `anthropic` SDK (ANTHROPIC_API_KEY / ANTHROPIC_AUTH_TOKEN).
* ClaudeCLIBackend  - drives the Claude Code CLI headlessly (`claude -p`), for a
                      CLAUDE_CODE_OAUTH_TOKEN subscription token.
* FakeBackend       - deterministic, scripted responses for unit tests.

Every call is recorded in a Ledger (tokens + latency per stage) which also enforces the run budget.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import threading
import time
from dataclasses import dataclass, field
from typing import Any, Callable


class BudgetExceeded(RuntimeError):
    pass


class LLMError(RuntimeError):
    pass


# --------------------------------------------------------------------------- ledger / budget


@dataclass
class Ledger:
    max_total_tokens: int | None = None
    max_seconds: float | None = None
    started: float = field(default_factory=time.time)
    calls: list[dict] = field(default_factory=list)
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def record(self, stage: str, model: str, tokens_in: int, tokens_out: int, seconds: float) -> None:
        with self._lock:
            self.calls.append(
                {"stage": stage, "model": model, "in": tokens_in, "out": tokens_out, "seconds": round(seconds, 2)}
            )

    @property
    def total_tokens(self) -> int:
        return sum(c["in"] + c["out"] for c in self.calls)

    @property
    def elapsed(self) -> float:
        return time.time() - self.started

    def check(self) -> None:
        if self.max_total_tokens and self.total_tokens > self.max_total_tokens:
            raise BudgetExceeded(f"token budget exhausted ({self.total_tokens} > {self.max_total_tokens})")
        if self.max_seconds and self.elapsed > self.max_seconds:
            raise BudgetExceeded(f"time budget exhausted ({self.elapsed:.0f}s > {self.max_seconds}s)")

    def remaining_fraction(self) -> float:
        fracs = [1.0]
        if self.max_total_tokens:
            fracs.append(1 - self.total_tokens / self.max_total_tokens)
        if self.max_seconds:
            fracs.append(1 - self.elapsed / self.max_seconds)
        return max(0.0, min(fracs))

    def summary(self) -> dict:
        by_stage: dict[str, dict] = {}
        for c in self.calls:
            s = by_stage.setdefault(c["stage"], {"calls": 0, "tokens_in": 0, "tokens_out": 0, "seconds": 0.0})
            s["calls"] += 1
            s["tokens_in"] += c["in"]
            s["tokens_out"] += c["out"]
            s["seconds"] = round(s["seconds"] + c["seconds"], 2)
        return {
            "total_calls": len(self.calls),
            "total_tokens": self.total_tokens,
            "elapsed_seconds": round(self.elapsed, 1),
            "budget": {"max_total_tokens": self.max_total_tokens, "max_seconds": self.max_seconds},
            "by_stage": by_stage,
        }


# --------------------------------------------------------------------------- backends


@dataclass
class Completion:
    text: str
    tokens_in: int = 0
    tokens_out: int = 0


class AnthropicBackend:
    name = "anthropic-sdk"

    def __init__(self) -> None:
        import anthropic  # imported lazily so tests run without credentials

        self._anthropic = anthropic
        self.client = anthropic.Anthropic(max_retries=4)

    def complete(self, system: str, messages: list[dict], model: str, max_tokens: int, effort: str | None) -> Completion:
        kwargs: dict[str, Any] = {"model": model, "max_tokens": max_tokens, "system": system, "messages": messages}
        if effort:
            kwargs["output_config"] = {"effort": effort}
        try:
            resp = self.client.messages.create(**kwargs)
        except self._anthropic.BadRequestError as e:  # e.g. effort unsupported on a configured model
            if effort and "effort" in str(e).lower():
                kwargs.pop("output_config", None)
                resp = self.client.messages.create(**kwargs)
            else:
                raise LLMError(str(e)) from e
        except self._anthropic.APIStatusError as e:
            raise LLMError(f"API error {e.status_code}: {e.message}") from e
        except self._anthropic.APIConnectionError as e:
            raise LLMError(f"connection error: {e}") from e
        if resp.stop_reason == "refusal":
            raise LLMError("model declined the request (stop_reason=refusal)")
        text = "".join(b.text for b in resp.content if getattr(b, "type", "") == "text")
        return Completion(text, resp.usage.input_tokens, resp.usage.output_tokens)


class ClaudeCLIBackend:
    """Headless Claude Code (`claude -p`). Used when only a subscription OAuth token is available."""

    name = "claude-code-cli"

    def __init__(self) -> None:
        exe = shutil.which("claude")
        if not exe:
            raise LLMError("Claude Code CLI ('claude') not found on PATH")
        self.exe = exe

    def complete(self, system: str, messages: list[dict], model: str, max_tokens: int, effort: str | None) -> Completion:
        # Flatten the conversation into one prompt; the CLI is single-shot here.
        parts = []
        for m in messages:
            role = "USER" if m["role"] == "user" else "ASSISTANT"
            content = m["content"] if isinstance(m["content"], str) else json.dumps(m["content"])
            parts.append(f"[{role}]\n{content}")
        prompt = "\n\n".join(parts)
        cmd = [self.exe, "-p", "--output-format", "json", "--model", model, "--system-prompt", system, "--max-turns", "1"]
        proc = subprocess.run(cmd, input=prompt, capture_output=True, text=True, encoding="utf-8", timeout=600)
        if proc.returncode != 0:
            raise LLMError(f"claude CLI failed: {proc.stderr.strip()[:500]}")
        data = json.loads(proc.stdout)
        if data.get("is_error"):
            raise LLMError(f"claude CLI error: {data.get('result')}")
        usage = data.get("usage") or {}
        return Completion(
            data.get("result", ""),
            int(usage.get("input_tokens", 0)) + int(usage.get("cache_read_input_tokens", 0)),
            int(usage.get("output_tokens", 0)),
        )


class FakeBackend:
    """Scripted backend for tests: handler(system, last_user_text, model) -> str."""

    name = "fake"

    def __init__(self, handler: Callable[[str, str, str], str]) -> None:
        self.handler = handler

    def complete(self, system: str, messages: list[dict], model: str, max_tokens: int, effort: str | None) -> Completion:
        last = messages[-1]["content"]
        text = self.handler(system, last if isinstance(last, str) else json.dumps(last), model)
        return Completion(text, len(system) // 4 + len(str(last)) // 4, len(text) // 4)


def detect_backend() -> tuple[str, str]:
    """Return (backend_name, explanation) without revealing any secret."""
    if os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN"):
        key = os.environ.get("ANTHROPIC_API_KEY") or ""
        if key.startswith("sk-ant-oat"):
            return "claude-code-cli", "ANTHROPIC_API_KEY holds a subscription (oat) token; use CLAUDE_CODE_OAUTH_TOKEN + Claude Code CLI"
        return "anthropic-sdk", "API credential found in environment"
    if os.environ.get("CLAUDE_CODE_OAUTH_TOKEN"):
        return "claude-code-cli", "CLAUDE_CODE_OAUTH_TOKEN found; using the Claude Code CLI headlessly"
    return "none", "no Claude credential found (set ANTHROPIC_API_KEY or CLAUDE_CODE_OAUTH_TOKEN)"


def make_backend(name: str | None = None):
    name = name or os.environ.get("FORGEAI_BACKEND") or detect_backend()[0]
    if name == "anthropic-sdk":
        return AnthropicBackend()
    if name == "claude-code-cli":
        return ClaudeCLIBackend()
    raise LLMError(detect_backend()[1])


# --------------------------------------------------------------------------- JSON helpers


def extract_json(text: str) -> Any:
    """Parse the first JSON object/array in a model reply (tolerates code fences and prose)."""
    t = text.strip()
    if t.startswith("```"):
        t = t.split("\n", 1)[1] if "\n" in t else t
        t = t.rsplit("```", 1)[0]
    try:
        return json.loads(t)
    except json.JSONDecodeError:
        pass
    for opener, closer in (("{", "}"), ("[", "]")):
        start = t.find(opener)
        while start != -1:
            depth, in_str, esc = 0, False, False
            for i in range(start, len(t)):
                ch = t[i]
                if in_str:
                    if esc:
                        esc = False
                    elif ch == "\\":
                        esc = True
                    elif ch == '"':
                        in_str = False
                    continue
                if ch == '"':
                    in_str = True
                elif ch == opener:
                    depth += 1
                elif ch == closer:
                    depth -= 1
                    if depth == 0:
                        try:
                            return json.loads(t[start : i + 1])
                        except json.JSONDecodeError:
                            break
            start = t.find(opener, start + 1)
    raise ValueError("no JSON value found in model output")


_TYPES = {
    "object": dict,
    "array": list,
    "string": str,
    "boolean": bool,
    "integer": int,
    "number": (int, float),
}


def validate(value: Any, schema: dict, path: str = "$") -> list[str]:
    """Small JSON-schema subset validator: type, required, properties, items, enum."""
    errors: list[str] = []
    typ = schema.get("type")
    if typ:
        types = typ if isinstance(typ, list) else [typ]
        ok = any(
            isinstance(value, _TYPES[t]) and not (t in ("integer", "number") and isinstance(value, bool))
            for t in types
            if t in _TYPES
        ) or ("null" in types and value is None)
        if not ok:
            return [f"{path}: expected {typ}, got {type(value).__name__}"]
    if "enum" in schema and value not in schema["enum"]:
        errors.append(f"{path}: {value!r} not in {schema['enum']}")
    if isinstance(value, dict):
        for req in schema.get("required", []):
            if req not in value:
                errors.append(f"{path}: missing required key '{req}'")
        for k, sub in schema.get("properties", {}).items():
            if k in value:
                errors.extend(validate(value[k], sub, f"{path}.{k}"))
    if isinstance(value, list) and "items" in schema:
        for i, item in enumerate(value):
            errors.extend(validate(item, schema["items"], f"{path}[{i}]"))
    return errors


# --------------------------------------------------------------------------- facade


class LLM:
    def __init__(self, cfg: dict, backend=None, ledger: Ledger | None = None) -> None:
        self.cfg = cfg
        self.backend = backend if backend is not None else make_backend()
        self.ledger = ledger or Ledger(
            max_total_tokens=cfg["budget"]["max_total_tokens"], max_seconds=cfg["budget"]["max_seconds"]
        )

    def model_for(self, role: str) -> tuple[str, str | None]:
        m = self.cfg["models"]
        if role == "judge":
            return m["judge"], m.get("judge_effort")
        return m["worker"], m.get("worker_effort")

    def complete(
        self,
        system: str,
        prompt: str | list[dict],
        *,
        stage: str,
        role: str = "worker",
        max_tokens: int = 8000,
        enforce_budget: bool = True,
    ) -> str:
        if enforce_budget:
            self.ledger.check()
        model, effort = self.model_for(role)
        messages = [{"role": "user", "content": prompt}] if isinstance(prompt, str) else prompt
        t0 = time.time()
        comp = self.backend.complete(system, messages, model, max_tokens, effort)
        self.ledger.record(stage, model, comp.tokens_in, comp.tokens_out, time.time() - t0)
        return comp.text

    def complete_json(
        self,
        system: str,
        prompt: str,
        *,
        schema: dict | None = None,
        stage: str,
        role: str = "worker",
        max_tokens: int = 8000,
        retries: int = 1,
        enforce_budget: bool = True,
    ) -> Any:
        """Ask for JSON, parse it, validate it; on failure re-ask once with the error, then fail loudly."""
        messages: list[dict] = [{"role": "user", "content": prompt}]
        last_err = ""
        for attempt in range(retries + 1):
            text = self.complete(
                system, messages, stage=stage, role=role, max_tokens=max_tokens, enforce_budget=enforce_budget
            )
            try:
                data = extract_json(text)
                errs = validate(data, schema) if schema else []
                if not errs:
                    return data
                last_err = "; ".join(errs[:5])
            except ValueError as e:
                last_err = str(e)
            messages = messages + [
                {"role": "assistant", "content": text or "(empty)"},
                {
                    "role": "user",
                    "content": f"Your reply was not valid: {last_err}. Reply again with ONLY the corrected JSON, no prose.",
                },
            ]
        raise LLMError(f"[{stage}] model did not return valid JSON after {retries + 1} attempts: {last_err}")

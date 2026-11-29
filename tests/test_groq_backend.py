"""The open-model backend must tell a per-minute 429 (wait and retry) from a daily cap (fall back)."""

import io
import json
import urllib.error

import pytest

from forgeai import llm as llm_mod
from forgeai.llm import DailyLimitExceeded, GroqBackend


class _Headers(dict):
    def get(self, k, default=None):
        return super().get(k.lower(), default)


def _http_error(code, body, headers):
    return urllib.error.HTTPError("https://x", code, "err", _Headers({k.lower(): v for k, v in headers.items()}), io.BytesIO(body.encode()))


class _Resp:
    def __init__(self, payload):
        self._b = json.dumps(payload).encode()
        self.headers = _Headers()

    def read(self):
        return self._b

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


OK = {"choices": [{"message": {"content": '{"ok": true}'}, "finish_reason": "stop"}], "usage": {"prompt_tokens": 3, "completion_tokens": 2}}


@pytest.fixture
def backend(monkeypatch):
    monkeypatch.setenv("CEREBRAS_API_KEY", "test")
    monkeypatch.setattr(llm_mod.time, "sleep", lambda s: None)
    GroqBackend._limits.clear()
    return GroqBackend()


def test_per_minute_429_with_quota_wording_is_retried_not_treated_as_daily(backend, monkeypatch):
    calls = []

    def fake_urlopen(req, timeout=0):
        calls.append(1)
        if len(calls) == 1:
            raise _http_error(429, '{"message": "Requests per minute quota exceeded"}', {"x-ratelimit-remaining-requests-day": "2390", "x-ratelimit-remaining-tokens-day": "900000"})
        return _Resp(OK)

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    out = backend.complete("s", [{"role": "user", "content": "p"}], "cerebras:gpt-oss-120b", 100, None)
    assert out.text == '{"ok": true}' and len(calls) == 2


def test_daily_counter_at_zero_is_a_daily_cap(backend, monkeypatch):
    def fake_urlopen(req, timeout=0):
        raise _http_error(429, '{"message": "Too many tokens"}', {"x-ratelimit-remaining-tokens-day": "0"})

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    with pytest.raises(DailyLimitExceeded):
        backend.complete("s", [{"role": "user", "content": "p"}], "cerebras:gpt-oss-120b", 100, None)


def test_provider_without_key_is_skipped(backend, monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    b = GroqBackend()
    with pytest.raises(DailyLimitExceeded):
        b.complete("s", [{"role": "user", "content": "p"}], "openai/gpt-oss-20b", 100, None)


def test_endless_throttling_falls_through_instead_of_stalling(backend, monkeypatch):
    monkeypatch.setattr(GroqBackend, "MAX_WAIT_PER_CALL", 1.0)

    def fake_urlopen(req, timeout=0):
        raise _http_error(429, '{"message": "Too many requests"}', {"retry-after": "30"})

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    with pytest.raises(DailyLimitExceeded):  # ProviderUnavailable is a DailyLimitExceeded -> pool moves on
        backend.complete("s", [{"role": "user", "content": "p"}], "cerebras:gpt-oss-120b", 100, None)


def test_day_counter_below_request_size_is_daily(backend, monkeypatch):
    def fake_urlopen(req, timeout=0):
        raise _http_error(429, '{"message": "Rate limit"}', {"x-ratelimit-remaining-tokens-day": "120"})

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    with pytest.raises(DailyLimitExceeded):
        backend.complete("s", [{"role": "user", "content": "p"}], "cerebras:gpt-oss-120b", 1000, None)

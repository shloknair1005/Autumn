"""Tests for Groq 413 TPM limit fallback and max_tokens clamping in shared/llm.py."""

from __future__ import annotations

import httpx
from shared import llm


def test_generate_recovers_from_413_by_clamping_tokens_and_rotating_model(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    monkeypatch.setenv("GROQ_MODEL", "openai/gpt-oss-120b")

    seen_payloads = []

    class _FakeResp:
        def __init__(self, status_code: int, text: str = "", data=None):
            self.status_code = status_code
            self.text = text
            self._data = data or {}
            self.headers = {}

        def json(self):
            return self._data

    class _FakeClient:
        def __init__(self, *a, **kw):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def post(self, url, headers=None, json=None):
            seen_payloads.append(dict(json))
            if len(seen_payloads) == 1:
                return _FakeResp(
                    413,
                    text='{"error":{"message":"Request too large for model `openai/gpt-oss-120b` on tokens per minute (TPM): Limit 8000, Requested 9500"}}',
                )
            return _FakeResp(200, data={"choices": [{"message": {"content": "ok-generated"}}]})

    monkeypatch.setattr(httpx, "Client", _FakeClient)

    out = llm.generate("sys", "user prompt", max_tokens=8192, max_retries=3)
    assert out == "ok-generated"
    assert len(seen_payloads) == 2
    assert seen_payloads[0]["model"] == "openai/gpt-oss-120b"
    assert seen_payloads[0]["max_tokens"] == 8192
    assert seen_payloads[1]["max_tokens"] < 8192
    assert seen_payloads[1]["model"] != "openai/gpt-oss-120b"

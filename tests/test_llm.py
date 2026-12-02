"""Kiểm thử lớp gọi LLM (app/services/llm.py) bằng một module `openai` giả, không gọi mạng."""

import sys
import types

import pytest

from app.core import config
from app.services import llm


class _FakeCompletions:
    def __init__(self, recorder):
        self.recorder = recorder

    def create(self, **kwargs):
        self.recorder.append(kwargs)
        message = types.SimpleNamespace(content="  Câu trả lời mẫu.  ")
        return types.SimpleNamespace(
            choices=[types.SimpleNamespace(message=message)],
            model=kwargs["model"],
            usage=types.SimpleNamespace(total_tokens=42),
        )


@pytest.fixture
def fake_openai(monkeypatch):
    calls, clients = [], []

    class FakeOpenAI:
        def __init__(self, **kwargs):
            clients.append(kwargs)
            self.chat = types.SimpleNamespace(completions=_FakeCompletions(calls))

    module = types.ModuleType("openai")
    module.OpenAI = FakeOpenAI
    module.APIError = type("APIError", (Exception,), {})
    module.APITimeoutError = type("APITimeoutError", (Exception,), {})
    monkeypatch.setitem(sys.modules, "openai", module)
    monkeypatch.setattr(llm, "_client", None)
    return calls, clients


def test_openai_compatible_provider_sends_config(monkeypatch, fake_openai):
    calls, clients = fake_openai
    monkeypatch.setattr(config, "LLM_PROVIDER", "openai_compatible")
    monkeypatch.setattr(config, "LLM_BASE_URL", "https://openrouter.ai/api/v1")
    monkeypatch.setattr(config, "LLM_API_KEY", "test-key")
    monkeypatch.setattr(config, "LLM_MODEL", "some/model")
    monkeypatch.setattr(config, "LLM_TEMPERATURE", 0.1)

    assert llm.call_llm("Xin chào") == "Câu trả lời mẫu."
    assert clients[0]["base_url"] == "https://openrouter.ai/api/v1"
    assert clients[0]["api_key"] == "test-key"
    assert calls[0]["model"] == "some/model"
    assert calls[0]["messages"] == [{"role": "user", "content": "Xin chào"}]


def test_local_server_without_key_uses_placeholder(monkeypatch, fake_openai):
    _, clients = fake_openai
    monkeypatch.setattr(config, "LLM_PROVIDER", "openai_compatible")
    monkeypatch.setattr(config, "LLM_API_KEY", "")
    llm.call_llm("Xin chào")
    assert clients[0]["api_key"] == "not-needed"


def test_power_automate_provider_is_used_when_selected(monkeypatch):
    monkeypatch.setattr(config, "LLM_PROVIDER", "power_automate")
    monkeypatch.setattr(llm, "call_power_automate", lambda prompt: f"PA:{prompt}")
    assert llm.call_llm("Xin chào") == "PA:Xin chào"

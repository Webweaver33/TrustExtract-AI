import sys
import types
from types import SimpleNamespace

import pytest

from trustextract.config import load_settings
from trustextract.exceptions import ConfigurationError, ExtractionError
from trustextract.extraction import (
    AnthropicProvider,
    MockProvider,
    OpenAIProvider,
    create_provider,
)


class FakeAnthropic:
    def __init__(self, text="{}", exc=None, blocks=None):
        self.messages = self
        self.calls = []
        self._text, self._exc, self._blocks = text, exc, blocks

    def create(self, **kwargs):
        self.calls.append(kwargs)
        if self._exc:
            raise self._exc
        blocks = self._blocks if self._blocks is not None else [SimpleNamespace(type="text", text=self._text)]
        return SimpleNamespace(content=blocks)


class FakeOpenAI:
    def __init__(self, text="{}", exc=None, response=None):
        self.chat = SimpleNamespace(completions=self)
        self.calls = []
        self._text, self._exc, self._response = text, exc, response

    def create(self, **kwargs):
        self.calls.append(kwargs)
        if self._exc:
            raise self._exc
        if self._response is not None:
            return self._response
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=self._text))])


def test_anthropic_request_and_response():
    client = FakeAnthropic(text='{"claims": []}')
    p = AnthropicProvider("key", "some-model", client=client)
    assert p.complete("SYS", "USER") == '{"claims": []}'
    call = client.calls[0]
    assert call["model"] == "some-model" and call["system"] == "SYS"
    assert call["messages"] == [{"role": "user", "content": "USER"}]
    assert call["max_tokens"] > 0 and "temperature" not in call


def test_anthropic_joins_text_blocks_and_ignores_others():
    blocks = [SimpleNamespace(type="text", text="a"), SimpleNamespace(type="tool_use"),
              SimpleNamespace(type="text", text="b")]
    p = AnthropicProvider("key", "m", client=FakeAnthropic(blocks=blocks))
    assert p.complete("s", "u") == "ab"


def test_anthropic_empty_and_error_responses():
    with pytest.raises(ExtractionError):
        AnthropicProvider("key", "m", client=FakeAnthropic(blocks=[])).complete("s", "u")
    with pytest.raises(ExtractionError):
        AnthropicProvider("key", "m", client=FakeAnthropic(text="  ")).complete("s", "u")


def test_api_key_is_redacted_from_error_messages():
    secret = "sk-ant-SECRET123"
    p = AnthropicProvider(secret, "m", client=FakeAnthropic(exc=RuntimeError(f"bad key {secret}")))
    with pytest.raises(ExtractionError) as exc:
        p.complete("s", "u")
    assert secret not in str(exc.value) and "***" in str(exc.value)

    p = OpenAIProvider(secret, "m", client=FakeOpenAI(exc=RuntimeError(f"bad key {secret}")))
    with pytest.raises(ExtractionError) as exc:
        p.complete("s", "u")
    assert secret not in str(exc.value)


def test_openai_request_and_response():
    client = FakeOpenAI(text='{"claims": []}')
    p = OpenAIProvider("key", "gpt-x", client=client)
    assert p.complete("SYS", "USER") == '{"claims": []}'
    call = client.calls[0]
    assert call["model"] == "gpt-x"
    assert call["messages"][0] == {"role": "system", "content": "SYS"}
    assert call["messages"][1] == {"role": "user", "content": "USER"}
    assert call["response_format"] == {"type": "json_object"}


def test_openai_bad_shapes():
    with pytest.raises(ExtractionError):
        OpenAIProvider("k", "m", client=FakeOpenAI(response=SimpleNamespace(choices=[]))).complete("s", "u")
    with pytest.raises(ExtractionError):
        OpenAIProvider("k", "m", client=FakeOpenAI(text="")).complete("s", "u")


@pytest.mark.parametrize("module,cls", [("anthropic", AnthropicProvider), ("openai", OpenAIProvider)])
def test_missing_sdk_gives_a_clear_error(monkeypatch, module, cls):
    monkeypatch.setitem(sys.modules, module, None)
    with pytest.raises(ConfigurationError) as exc:
        cls("key", "m")
    assert "requirements-llm.txt" in str(exc.value)


def test_factory_mock_and_faults():
    s = load_settings(env={}, use_dotenv=False)
    p = create_provider(s, ["altered_amount"])
    assert isinstance(p, MockProvider) and p.faults == ("altered_amount",)


def test_factory_builds_real_providers_with_settings(monkeypatch):
    captured = {}

    def fake_ctor(**kwargs):
        captured.update(kwargs)
        return FakeAnthropic()

    fake_mod = types.ModuleType("anthropic")
    fake_mod.Anthropic = fake_ctor
    monkeypatch.setitem(sys.modules, "anthropic", fake_mod)
    s = load_settings(env={"LLM_PROVIDER": "anthropic", "ANTHROPIC_API_KEY": "k1",
                           "ANTHROPIC_MODEL": "model-z", "LLM_TIMEOUT_SECONDS": "12"},
                      use_dotenv=False)
    p = create_provider(s)
    assert isinstance(p, AnthropicProvider) and p.model == "model-z"
    assert captured == {"api_key": "k1", "timeout": 12.0}

    captured.clear()
    fake_oa = types.ModuleType("openai")
    fake_oa.OpenAI = lambda **kw: (captured.update(kw), FakeOpenAI())[1]
    monkeypatch.setitem(sys.modules, "openai", fake_oa)
    s = load_settings(env={"LLM_PROVIDER": "openai", "OPENAI_API_KEY": "k2"}, use_dotenv=False)
    assert isinstance(create_provider(s), OpenAIProvider)
    assert captured["api_key"] == "k2"


def test_faults_rejected_for_real_providers(monkeypatch):
    fake_mod = types.ModuleType("openai")
    fake_mod.OpenAI = lambda **kw: FakeOpenAI()
    monkeypatch.setitem(sys.modules, "openai", fake_mod)
    s = load_settings(env={"LLM_PROVIDER": "openai", "OPENAI_API_KEY": "k"}, use_dotenv=False)
    with pytest.raises(ConfigurationError):
        create_provider(s, ["altered_amount"])

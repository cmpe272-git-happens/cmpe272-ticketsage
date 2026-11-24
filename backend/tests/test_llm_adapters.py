"""LLM adapters and the provider factory, with the SDK clients replaced by fakes (no network)."""

from types import SimpleNamespace
from typing import Any

import anthropic
import httpx2
import openai
import pytest

from app.ai.classify import output_schema
from app.ai.llm.anthropic_llm import AnthropicLLM
from app.ai.llm.base import LLMError
from app.ai.llm.factory import get_classify_llm
from app.ai.llm.fake import FakeLLM
from app.ai.llm.openai_llm import OpenAILLM
from app.config import Settings
from app.pii import mask_pii

USER = mask_pii("VPN fails for jane@corp.com")
SCHEMA = output_schema()
REQUEST = httpx2.Request("POST", "https://api.example.test")


class Recorder:
    """Stands in for chat.completions / messages: records the kwargs, returns or raises."""

    def __init__(self, result: Any) -> None:
        self.result = result
        self.kwargs: dict[str, Any] = {}

    def create(self, **kwargs: Any) -> Any:
        self.kwargs = kwargs
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


def openai_llm(result: Any) -> tuple[OpenAILLM, Recorder]:
    recorder = Recorder(result)
    client = SimpleNamespace(chat=SimpleNamespace(completions=recorder))
    llm = OpenAILLM(
        model="gpt-test",
        api_key="",
        timeout_seconds=1,
        max_retries=0,
        max_output_tokens=500,
        client=client,
    )
    return llm, recorder


def openai_response(content: str | None = '{"a": 1}', finish: str = "stop", refusal=None) -> Any:
    message = SimpleNamespace(content=content, refusal=refusal)
    return SimpleNamespace(
        model="gpt-test-2026",
        choices=[SimpleNamespace(message=message, finish_reason=finish)],
        usage=SimpleNamespace(prompt_tokens=120, completion_tokens=30),
    )


def anthropic_llm(result: Any) -> tuple[AnthropicLLM, Recorder]:
    recorder = Recorder(result)
    llm = AnthropicLLM(
        model="claude-test",
        api_key="",
        timeout_seconds=1,
        max_retries=0,
        max_output_tokens=500,
        client=SimpleNamespace(messages=recorder),
    )
    return llm, recorder


def anthropic_response(text: str = '{"a": 1}', stop: str = "end_turn") -> Any:
    return SimpleNamespace(
        model="claude-test",
        stop_reason=stop,
        content=[
            SimpleNamespace(type="thinking", thinking=""),
            SimpleNamespace(type="text", text=text),
        ],
        usage=SimpleNamespace(input_tokens=200, output_tokens=40),
    )


def ask(llm: Any) -> Any:
    return llm.generate_json(system="sys", user=USER, schema=SCHEMA, schema_name="ticket")


# --- OpenAI ---


def test_openai_sends_masked_text_and_a_strict_schema() -> None:
    llm, recorder = openai_llm(openai_response())

    response = ask(llm)

    sent = recorder.kwargs
    assert sent["model"] == "gpt-test"
    assert sent["messages"] == [
        {"role": "system", "content": "sys"},
        {"role": "user", "content": USER.text},
    ]
    assert "jane@corp.com" not in str(sent)
    assert sent["response_format"]["json_schema"] == {
        "name": "ticket",
        "schema": SCHEMA,
        "strict": True,
    }
    assert sent["max_completion_tokens"] == 500
    assert (response.text, response.input_tokens, response.output_tokens) == ('{"a": 1}', 120, 30)
    assert response.model == "gpt-test-2026"


@pytest.mark.parametrize(
    "result",
    [
        openai_response(finish="length"),
        openai_response(content=None, refusal="I can't help with that"),
        openai.APIConnectionError(request=REQUEST),
        openai.APITimeoutError(request=REQUEST),
    ],
)
def test_openai_failures_become_llm_errors(result: Any) -> None:
    llm, _ = openai_llm(result)
    with pytest.raises(LLMError):
        ask(llm)


# --- Anthropic ---


def test_anthropic_sends_masked_text_and_a_schema() -> None:
    llm, recorder = anthropic_llm(anthropic_response())

    response = ask(llm)

    sent = recorder.kwargs
    assert sent["model"] == "claude-test"
    assert sent["system"] == "sys"
    assert sent["messages"] == [{"role": "user", "content": USER.text}]
    assert sent["output_config"] == {
        "format": {"type": "json_schema", "schema": SCHEMA},
        "effort": "low",
    }
    assert sent["max_tokens"] == 500
    assert "temperature" not in sent  # rejected by current Claude models
    # The thinking block is skipped; only the text block is the answer.
    assert (response.text, response.input_tokens, response.output_tokens) == ('{"a": 1}', 200, 40)


@pytest.mark.parametrize(
    "result",
    [
        anthropic_response(stop="max_tokens"),
        anthropic_response(stop="refusal"),
        anthropic_response(text=""),
        anthropic.APIConnectionError(request=REQUEST),
        anthropic.APITimeoutError(request=REQUEST),
    ],
)
def test_anthropic_failures_become_llm_errors(result: Any) -> None:
    llm, _ = anthropic_llm(result)
    with pytest.raises(LLMError):
        ask(llm)


# --- Factory ---


def settings(**values: Any) -> Settings:
    # _env_file=None: ignore the developer's .env, which may hold a real key.
    return Settings(_env_file=None, **values)


def test_default_provider_is_the_fake() -> None:
    llm = get_classify_llm(settings())
    assert isinstance(llm, FakeLLM)


def test_openai_provider_uses_the_configured_model() -> None:
    llm = get_classify_llm(
        settings(llm_provider="openai", openai_api_key="sk-test", llm_model_classify="gpt-x")
    )
    assert isinstance(llm, OpenAILLM) and llm.model == "gpt-x"


def test_anthropic_provider_defaults_to_haiku() -> None:
    llm = get_classify_llm(settings(llm_provider="Anthropic", anthropic_api_key="sk-ant-test"))
    assert isinstance(llm, AnthropicLLM) and llm.model == "claude-haiku-5-5"


@pytest.mark.parametrize("provider", ["openai", "anthropic"])
def test_missing_key_is_a_clear_error(provider: str) -> None:
    with pytest.raises(ValueError, match="API_KEY is not set"):
        get_classify_llm(settings(llm_provider=provider))


def test_unknown_provider_is_rejected() -> None:
    with pytest.raises(ValueError, match="Unknown LLM_PROVIDER"):
        get_classify_llm(settings(llm_provider="gemini"))

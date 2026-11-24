"""OpenAI adapter (Chat Completions with a strict JSON schema). Used for local development."""

import time
from typing import Any

import openai

from app.ai.llm.base import LLMError, LLMResponse
from app.pii import MaskedText


class OpenAILLM:
    def __init__(
        self,
        *,
        model: str,
        api_key: str,
        timeout_seconds: float,
        max_retries: int,
        max_output_tokens: int,
        client: Any = None,
    ) -> None:
        if not api_key and client is None:
            raise ValueError("OPENAI_API_KEY is not set")
        self._model = model
        self._max_output_tokens = max_output_tokens
        # The SDK retries connection errors, 408, 409, 429 and 5xx with exponential backoff.
        self._client = client or openai.OpenAI(
            api_key=api_key, timeout=timeout_seconds, max_retries=max_retries
        )

    @property
    def model(self) -> str:
        return self._model

    def generate_json(
        self, *, system: str, user: MaskedText, schema: dict[str, Any], schema_name: str
    ) -> LLMResponse:
        started = time.perf_counter()
        try:
            response = self._client.chat.completions.create(
                model=self._model,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": user.text},
                ],
                response_format={
                    "type": "json_schema",
                    "json_schema": {"name": schema_name, "schema": schema, "strict": True},
                },
                max_completion_tokens=self._max_output_tokens,
            )
        except openai.APIError as exc:
            raise LLMError(f"OpenAI request failed: {type(exc).__name__}") from exc
        latency_ms = (time.perf_counter() - started) * 1000

        choice = response.choices[0]
        if getattr(choice.message, "refusal", None):
            raise LLMError("OpenAI refused the request")
        if choice.finish_reason != "stop" or not choice.message.content:
            raise LLMError(f"OpenAI answer incomplete (finish_reason={choice.finish_reason})")
        usage = response.usage
        return LLMResponse(
            text=choice.message.content,
            model=response.model or self._model,
            input_tokens=usage.prompt_tokens if usage else 0,
            output_tokens=usage.completion_tokens if usage else 0,
            latency_ms=latency_ms,
        )

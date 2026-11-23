"""Anthropic (Claude) adapter (Messages API with a JSON schema output). Used for eval and demo."""

import time
from typing import Any

import anthropic

from app.ai.llm.base import LLMError, LLMResponse
from app.pii import MaskedText


class AnthropicLLM:
    def __init__(
        self,
        *,
        model: str,
        api_key: str,
        timeout_seconds: float,
        max_retries: int,
        max_output_tokens: int,
        effort: str = "low",
        client: Any = None,
    ) -> None:
        if not api_key and client is None:
            raise ValueError("ANTHROPIC_API_KEY is not set")
        self._model = model
        self._max_output_tokens = max_output_tokens
        # Short structured tasks (classification) don't need deep thinking; low keeps cost down.
        self._effort = effort
        # The SDK retries connection errors, 408, 409, 429 and 5xx with exponential backoff.
        self._client = client or anthropic.Anthropic(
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
            response = self._client.messages.create(
                model=self._model,
                max_tokens=self._max_output_tokens,
                system=system,
                messages=[{"role": "user", "content": user.text}],
                output_config={
                    "format": {"type": "json_schema", "schema": schema},
                    "effort": self._effort,
                },
            )
        except anthropic.APIError as exc:
            raise LLMError(f"Anthropic request failed: {type(exc).__name__}") from exc
        latency_ms = (time.perf_counter() - started) * 1000

        if response.stop_reason != "end_turn":
            raise LLMError(f"Claude answer incomplete (stop_reason={response.stop_reason})")
        text = next((block.text for block in response.content if block.type == "text"), "")
        if not text:
            raise LLMError("Claude returned no text")
        return LLMResponse(
            text=text,
            model=response.model or self._model,
            input_tokens=response.usage.input_tokens,
            output_tokens=response.usage.output_tokens,
            latency_ms=latency_ms,
        )

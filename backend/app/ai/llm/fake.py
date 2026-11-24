"""A fake LLM for tests and CI: no network, no key, no cost."""

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Any

from app.ai.llm.base import LLMError, LLMResponse
from app.pii import MaskedText

# A reply is JSON text, an LLMError to raise, or a function that builds either from the prompt.
Reply = str | LLMError | Callable[[str, MaskedText], str]


@dataclass(frozen=True)
class FakeCall:
    system: str
    user: MaskedText
    schema: dict[str, Any]
    schema_name: str


class FakeLLM:
    """Returns the given replies in order (the last one repeats) and records every call."""

    def __init__(self, replies: Iterable[Reply], model: str = "fake-llm") -> None:
        self._replies = list(replies)
        if not self._replies:
            raise ValueError("FakeLLM needs at least one reply")
        self._model = model
        self.calls: list[FakeCall] = []

    @property
    def model(self) -> str:
        return self._model

    def generate_json(
        self, *, system: str, user: MaskedText, schema: dict[str, Any], schema_name: str
    ) -> LLMResponse:
        self.calls.append(FakeCall(system, user, schema, schema_name))
        reply = self._replies[min(len(self.calls), len(self._replies)) - 1]
        if isinstance(reply, LLMError):
            raise reply
        text = reply(system, user) if callable(reply) else reply
        return LLMResponse(
            text=text, model=self._model, input_tokens=0, output_tokens=0, latency_ms=0.0
        )

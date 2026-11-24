"""The interface every LLM provider adapter implements.

The AI features (classify, RAG) only use ``LLM.generate_json()``, so the provider can be
switched with the ``LLM_PROVIDER`` setting without changing them.
"""

from dataclasses import dataclass
from typing import Any, Protocol

from app.pii import MaskedText


class LLMError(Exception):
    """The provider failed: network, timeout, auth, rate limit, refusal or a cut-off answer.

    The message never contains ticket text, so it is safe to log.
    """


@dataclass(frozen=True)
class LLMResponse:
    """The model's raw answer (a JSON string) plus what it cost."""

    text: str
    model: str
    input_tokens: int
    output_tokens: int
    latency_ms: float


class LLM(Protocol):
    """A chat model that answers with JSON matching a schema."""

    @property
    def model(self) -> str:
        """The model id sent to the provider, e.g. ``claude-haiku-5-5``."""
        ...

    def generate_json(
        self, *, system: str, user: MaskedText, schema: dict[str, Any], schema_name: str
    ) -> LLMResponse:
        """Ask the model and return its answer as JSON text matching ``schema``.

        ``user`` is ``MaskedText`` so unmasked ticket text can't reach a provider.
        The caller still validates the answer; providers can return JSON that matches the
        schema's shape but breaks rules the schema can't express (e.g. 0 <= confidence <= 1).

        Raises:
            LLMError: if the provider fails or the answer was refused or cut off.
        """
        ...

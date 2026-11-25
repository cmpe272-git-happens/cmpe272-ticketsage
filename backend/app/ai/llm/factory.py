"""Pick the LLM adapter from the settings (LLM_PROVIDER), so code never names a provider."""

from collections.abc import Callable

from app.ai.llm.base import LLM
from app.config import Settings, get_settings
from app.pii import MaskedText

# Used when LLM_MODEL_CLASSIFY / LLM_MODEL_RAG is empty.
DEFAULT_MODELS = {"openai": "gpt-5-mini", "anthropic": "claude-haiku-5-5", "fake": "fake-llm"}
PROVIDERS = tuple(DEFAULT_MODELS)


def get_classify_llm(settings: Settings | None = None) -> LLM:
    """The LLM used for ticket classification.

    Raises:
        ValueError: if LLM_PROVIDER is unknown or the provider's API key is missing.
    """
    from app.ai.classify import fake_classification_reply

    settings = settings or get_settings()
    return _build(settings, settings.llm_model_classify, fake_classification_reply)


def get_rag_llm(settings: Settings | None = None) -> LLM:
    """The LLM used for RAG answers (app.ai.rag).

    Raises:
        ValueError: if LLM_PROVIDER is unknown or the provider's API key is missing.
    """
    from app.ai.rag import fake_rag_reply

    settings = settings or get_settings()
    return _build(settings, settings.llm_model_rag, fake_rag_reply)


def _build(
    settings: Settings, model_setting: str, fake_reply: Callable[[str, MaskedText], str]
) -> LLM:
    provider = settings.llm_provider.strip().lower()
    if provider not in DEFAULT_MODELS:
        raise ValueError(f"Unknown LLM_PROVIDER {provider!r}; expected one of {PROVIDERS}")
    model = model_setting or DEFAULT_MODELS[provider]
    common = {
        "model": model,
        "timeout_seconds": settings.llm_timeout_seconds,
        "max_retries": settings.llm_max_retries,
        "max_output_tokens": settings.llm_max_output_tokens,
    }

    # Imported here so a provider's SDK is only loaded when that provider is used.
    if provider == "openai":
        from app.ai.llm.openai_llm import OpenAILLM

        return OpenAILLM(api_key=settings.openai_api_key, **common)
    if provider == "anthropic":
        from app.ai.llm.anthropic_llm import AnthropicLLM

        return AnthropicLLM(api_key=settings.anthropic_api_key, **common)

    from app.ai.llm.fake import FakeLLM

    return FakeLLM([fake_reply], model=model)

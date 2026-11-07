"""Turn text into embedding vectors.

``Embedder`` is a small interface so tests can use a fake embedder and the real
model is only loaded when it's actually needed.
"""

from collections.abc import Sequence
from typing import Any, Protocol

from app.config import get_settings


class Embedder(Protocol):
    """Anything that turns a list of texts into a list of vectors."""

    def embed(self, texts: Sequence[str]) -> list[list[float]]: ...


class SentenceTransformerEmbedder:
    """Embeds text locally with a sentence-transformers model (default all-MiniLM-L6-v2).

    Vectors are normalized, so cosine similarity works as expected.
    """

    def __init__(self, model_name: str | None = None) -> None:
        self.model_name = model_name or get_settings().embedding_model
        self._model: Any = None

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        if not texts:
            return []
        if self._model is None:
            # Imported here because loading torch is slow; only pay for it when embedding.
            from sentence_transformers import SentenceTransformer

            self._model = SentenceTransformer(self.model_name)
        vectors = self._model.encode(list(texts), normalize_embeddings=True)
        return [vector.tolist() for vector in vectors]

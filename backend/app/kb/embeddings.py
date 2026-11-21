"""Turn text into embedding vectors.

``Embedder`` is a small interface so tests can use a fake embedder and the real
model is only loaded when it's actually needed.
"""

from collections.abc import Sequence
from typing import Any, Protocol

from app.config import get_settings


class Embedder(Protocol):
    """Anything that turns a list of texts into a list of vectors."""

    @property
    def model_id(self) -> str:
        """Identifies the exact model and version, e.g. "name@revision"."""
        ...

    def embed(self, texts: Sequence[str]) -> list[list[float]]: ...


class SentenceTransformerEmbedder:
    """Embeds text locally with a pinned sentence-transformers model (all-MiniLM-L6-v2).

    The model is loaded at the exact revision from settings, never "latest", so results
    are reproducible. Vectors are normalized, so cosine similarity works as expected.
    """

    def __init__(self, model_name: str | None = None, revision: str | None = None) -> None:
        settings = get_settings()
        self.model_name = model_name or settings.embedding_model
        self.revision = revision or settings.embedding_model_revision
        self._model: Any = None

    @property
    def model_id(self) -> str:
        return f"{self.model_name}@{self.revision}"

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        if not texts:
            return []
        if self._model is None:
            # Imported here because loading torch is slow; only pay for it when embedding.
            from sentence_transformers import SentenceTransformer

            self._model = SentenceTransformer(self.model_name, revision=self.revision)
        vectors = self._model.encode(list(texts), normalize_embeddings=True)
        return [vector.tolist() for vector in vectors]

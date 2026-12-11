from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class EmbeddingConfig:
    """Provider-agnostic configuration for instantiating an embedding adapter."""

    provider: str
    model: str
    base_url: str | None = None
    api_key: str | None = None
    cache_dir: str | None = None


class EmbeddingProvider(Protocol):
    """Common interface implemented by every embedding model adapter."""

    @property
    def model_name(self) -> str: ...

    def embed_documents(self, texts: list[str]) -> list[list[float]]: ...

    def embed_query(self, query: str) -> list[float]: ...

    def health_check(self) -> bool: ...

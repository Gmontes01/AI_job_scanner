from __future__ import annotations

import threading
from pathlib import Path

from .base import EmbeddingConfig

_MXBAI_QUERY_PREFIX = "Represent this sentence for searching relevant passages: "


class FastEmbedder:
    """Self-contained local ONNX embedding adapter via fastembed (no Ollama required)."""

    def __init__(self, config: EmbeddingConfig) -> None:
        self._model = config.model
        self._cache_dir = config.cache_dir
        self._lock = threading.Lock()
        self._embedder = None
        if self._cache_dir:
            Path(self._cache_dir).mkdir(parents=True, exist_ok=True)

    @property
    def model_name(self) -> str:
        return self._model

    def _get_embedder(self):
        if self._embedder is not None:
            return self._embedder
        with self._lock:
            if self._embedder is None:
                from fastembed import TextEmbedding

                if self._cache_dir:
                    Path(self._cache_dir).mkdir(parents=True, exist_ok=True)
                self._embedder = TextEmbedding(
                    model_name=self._model,
                    cache_dir=self._cache_dir,
                )
        return self._embedder

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        model = self._get_embedder()
        return [vec.tolist() for vec in model.embed(texts)]

    def embed_query(self, query: str) -> list[float]:
        model = self._get_embedder()
        cleaned = query.strip()
        if "mxbai-embed" in self._model.lower():
            cleaned = f"{_MXBAI_QUERY_PREFIX}{cleaned}"
            return next(model.embed([cleaned])).tolist()
        return next(model.query_embed(cleaned)).tolist()

    def health_check(self) -> bool:
        try:
            import fastembed  # noqa: F401

            return True
        except ImportError:
            return False

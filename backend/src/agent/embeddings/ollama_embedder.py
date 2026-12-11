from __future__ import annotations

import httpx

from .base import EmbeddingConfig

_MXBAI_QUERY_PREFIX = "Represent this sentence for searching relevant passages: "


class OllamaEmbedder:
    """Local Ollama embedding adapter (defaults to mxbai-embed-large)."""

    def __init__(self, config: EmbeddingConfig) -> None:
        self._model = config.model
        self._base_url = (config.base_url or "http://localhost:11434").rstrip("/")

    @property
    def model_name(self) -> str:
        return self._model

    def _request_embeddings(self, inputs: list[str]) -> list[list[float]]:
        if not inputs:
            return []
        url = f"{self._base_url}/api/embed"
        try:
            with httpx.Client(timeout=60.0) as client:
                resp = client.post(
                    url,
                    json={"model": self._model, "input": inputs},
                )
                resp.raise_for_status()
                data = resp.json()
        except httpx.HTTPError as exc:
            raise RuntimeError(
                f"Failed to reach Ollama at {self._base_url} for model '{self._model}'. "
                f"Ensure Ollama is running and run `ollama pull {self._model}`. Details: {exc}"
            ) from exc

        embeddings = data.get("embeddings")
        if not isinstance(embeddings, list) or len(embeddings) != len(inputs):
            raise RuntimeError(
                f"Unexpected embedding response from Ollama for model '{self._model}'."
            )
        return embeddings

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self._request_embeddings(texts)

    def embed_query(self, query: str) -> list[float]:
        formatted = query.strip()
        if self._model.lower().startswith("mxbai-embed"):
            formatted = f"{_MXBAI_QUERY_PREFIX}{formatted}"
        return self._request_embeddings([formatted])[0]

    def health_check(self) -> bool:
        try:
            with httpx.Client(timeout=2.5) as client:
                resp = client.get(f"{self._base_url}/api/tags")
                return resp.status_code == 200
        except httpx.HTTPError:
            return False

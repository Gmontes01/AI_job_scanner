from __future__ import annotations

from typing import Callable

from .base import EmbeddingConfig, EmbeddingProvider
from .fastembed_provider import FastEmbedder
from .ollama_embedder import OllamaEmbedder

EmbedderFactory = Callable[[EmbeddingConfig], EmbeddingProvider]

_EMBEDDER_REGISTRY: dict[str, EmbedderFactory] = {
    "fastembed": FastEmbedder,
    "ollama": OllamaEmbedder,
}


def register_embedder(name: str, factory: EmbedderFactory) -> None:
    """Register an additional embedding adapter (e.g., gemini, openai)."""
    _EMBEDDER_REGISTRY[name.strip().lower()] = factory


def list_supported_embedders() -> list[str]:
    return sorted(_EMBEDDER_REGISTRY.keys())


def create_embedder(config: EmbeddingConfig) -> EmbeddingProvider:
    key = config.provider.strip().lower()
    factory = _EMBEDDER_REGISTRY.get(key)
    if factory is None:
        supported = ", ".join(list_supported_embedders())
        raise ValueError(
            f"Unsupported embedding provider '{config.provider}'. Supported: {supported}"
        )
    return factory(config)

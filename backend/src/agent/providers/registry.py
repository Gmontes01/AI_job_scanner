from __future__ import annotations

from typing import Callable

from .base import LLMProvider, ProviderConfig
from .gemini_provider import GeminiProvider

ProviderFactory = Callable[[ProviderConfig], LLMProvider]

_REGISTRY: dict[str, ProviderFactory] = {
    "gemini": GeminiProvider,
}


def register_provider(name: str, factory: ProviderFactory) -> None:
    """Register an additional LLM provider adapter (e.g., openai, anthropic, ollama)."""
    _REGISTRY[name.strip().lower()] = factory


def list_supported_providers() -> list[str]:
    return sorted(_REGISTRY.keys())


def create_provider(config: ProviderConfig) -> LLMProvider:
    key = config.provider.strip().lower()
    factory = _REGISTRY.get(key)
    if factory is None:
        supported = ", ".join(list_supported_providers())
        raise ValueError(
            f"Unsupported AI provider '{config.provider}'. Supported: {supported}"
        )
    return factory(config)

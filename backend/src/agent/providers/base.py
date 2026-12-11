from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol, TypeVar

from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


@dataclass(frozen=True)
class ProviderConfig:
    """Provider-agnostic configuration for instantiating an LLM adapter."""

    provider: str
    model: str
    api_key: str | None = None
    base_url: str | None = None


class LLMProvider(Protocol):
    """Common interface implemented by every AI model provider adapter."""

    def generate_structured(
        self,
        *,
        system_instruction: str,
        prompt: str,
        response_model: type[T],
    ) -> T: ...

    def generate_text(
        self,
        *,
        system_instruction: str,
        prompt: str,
    ) -> str: ...

    def health_check(self) -> bool: ...

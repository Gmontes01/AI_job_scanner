from __future__ import annotations

from typing import TypeVar

from google import genai
from pydantic import BaseModel

from .base import ProviderConfig

T = TypeVar("T", bound=BaseModel)


class GeminiProvider:
    """Google Gemini adapter using the Interactions API (google-genai)."""

    def __init__(self, config: ProviderConfig) -> None:
        self._config = config
        self._client: genai.Client | None = None

    def _get_client(self) -> genai.Client:
        if not self._config.api_key:
            raise RuntimeError(
                "Gemini API key is not configured. Set GEMINI_API_KEY in .env."
            )
        if self._client is None:
            self._client = genai.Client(api_key=self._config.api_key)
        return self._client

    def generate_structured(
        self,
        *,
        system_instruction: str,
        prompt: str,
        response_model: type[T],
    ) -> T:
        client = self._get_client()
        interaction = client.interactions.create(
            model=self._config.model,
            system_instruction=system_instruction,
            input=prompt,
            response_format={
                "type": "text",
                "mime_type": "application/json",
                "schema_": response_model.model_json_schema(),
            },
            store=False,
        )
        if not interaction.output_text:
            return response_model()
        return response_model.model_validate_json(interaction.output_text)

    def generate_text(
        self,
        *,
        system_instruction: str,
        prompt: str,
    ) -> str:
        client = self._get_client()
        interaction = client.interactions.create(
            model=self._config.model,
            system_instruction=system_instruction,
            input=prompt,
            store=False,
        )
        return interaction.output_text or ""

    def health_check(self) -> bool:
        return bool(self._config.api_key)

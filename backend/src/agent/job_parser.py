from __future__ import annotations

from google import genai

from ..models import ParsedJobPosting

SYSTEM_INSTRUCTION = (
    "You extract structured job application fields from raw job posting text. "
    "Return concise, accurate values. Leave a field as an empty string if it is "
    "not stated in the posting."
)


class JobPostingAgent:
    """Isolated AI agent layer powered by the Gemini Interactions API."""

    def __init__(self, api_key: str | None, model: str = "gemini-4-hydrogen") -> None:
        self._api_key = api_key
        self._model = model
        self._client: genai.Client | None = None

    def _get_client(self) -> genai.Client:
        if not self._api_key:
            raise RuntimeError(
                "GEMINI_API_KEY is not configured. Add it to your .env file."
            )
        if self._client is None:
            self._client = genai.Client(api_key=self._api_key)
        return self._client

    def parse_job_posting(self, raw_text: str) -> ParsedJobPosting:
        client = self._get_client()
        interaction = client.interactions.create(
            model=self._model,
            system_instruction=SYSTEM_INSTRUCTION,
            input=f"Extract job details from this posting:\n\n{raw_text}",
            response_format={
                "type": "text",
                "mime_type": "application/json",
                "schema_": ParsedJobPosting.model_json_schema(),
            },
            store=False,
        )
        if not interaction.output_text:
            return ParsedJobPosting()
        return ParsedJobPosting.model_validate_json(interaction.output_text)

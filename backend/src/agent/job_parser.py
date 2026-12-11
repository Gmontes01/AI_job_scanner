from __future__ import annotations

from ..models import ParsedJobPosting
from .providers import LLMProvider

SYSTEM_INSTRUCTION = (
    "You extract structured job application fields from raw job posting text. "
    "Return concise, accurate values. Leave a field as an empty string if it is "
    "not stated in the posting."
)


class JobPostingAgent:
    """Provider-agnostic AI agent for extracting job details."""

    def __init__(self, provider: LLMProvider) -> None:
        self._provider = provider

    def parse_job_posting(self, raw_text: str) -> ParsedJobPosting:
        return self._provider.generate_structured(
            system_instruction=SYSTEM_INSTRUCTION,
            prompt=f"Extract job details from this posting:\n\n{raw_text}",
            response_model=ParsedJobPosting,
        )

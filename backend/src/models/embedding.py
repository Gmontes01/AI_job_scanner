from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel, Field, field_serializer, field_validator

from .application import JobApplication, parse_locations


class JobEmbeddingDocument(BaseModel):
    """Structured fields combined into the overall text embedded for a job."""

    company: Optional[str] = Field(default=None, description="Company name")
    role: Optional[str] = Field(default=None, description="Job title / role")
    short_role_description: Optional[str] = Field(
        default=None, description="Brief description or notes about the role"
    )
    short_company_description: Optional[str] = Field(
        default=None, description="Brief summary of the company and its domain"
    )
    city: Optional[set[str]] = Field(
        default=None, description="Set of cities / locations"
    )
    work_type: Optional[str] = Field(
        default=None, description="Work arrangement (Hybrid, Remote, In Office)"
    )

    @field_validator("city", mode="before")
    @classmethod
    def _validate_city(cls, value: Any) -> Optional[set[str]]:
        if value is None:
            return None
        parsed = parse_locations(value)
        return parsed or None

    @field_serializer("city")
    def _serialize_city(self, value: Optional[set[str]]) -> Optional[list[str]]:
        return sorted(value) if value else None

    def to_embedding_text(self) -> str:
        """Assemble the complete overall description string used to generate the vector."""
        city_text = "; ".join(sorted(self.city)) if self.city else None
        fields = [
            ("Company", self.company),
            ("Role", self.role),
            ("Role Description", self.short_role_description),
            ("Company Description", self.short_company_description),
            ("City", city_text),
            ("Work Type", self.work_type),
        ]
        parts = [
            f"{label}: {value.strip()}"
            for label, value in fields
            if value and value.strip()
        ]
        return " | ".join(parts)

    @classmethod
    def from_application(
        cls,
        app: JobApplication,
        *,
        short_company_description: Optional[str] = None,
        short_role_description: Optional[str] = None,
    ) -> JobEmbeddingDocument:
        return cls(
            company=app.company or None,
            role=app.role or None,
            short_role_description=(
                short_role_description
                if short_role_description is not None
                else (app.notes or None)
            ),
            short_company_description=short_company_description or None,
            city=set(app.location) if app.location else None,
            work_type=app.work_mode or None,
        )

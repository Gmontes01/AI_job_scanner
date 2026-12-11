from __future__ import annotations

from datetime import date, datetime, timezone
from enum import Enum
import re
from typing import Any, Optional
from uuid import uuid4

from pydantic import BaseModel, Field, field_serializer, field_validator


_LOCATION_SPLIT_RE = re.compile(r"\s*(?:;|\s/\s)\s*")


def parse_locations(value: Any) -> set[str]:
    if value is None:
        return set()
    if isinstance(value, str):
        parts = _LOCATION_SPLIT_RE.split(value.strip()) if value.strip() else []
        return {p.strip() for p in parts if p.strip()}
    if isinstance(value, (set, list, tuple)):
        result: set[str] = set()
        for item in value:
            if item is None:
                continue
            for part in _LOCATION_SPLIT_RE.split(str(item).strip()):
                if part.strip():
                    result.add(part.strip())
        return result
    raise ValueError("location must be a string or collection of strings")


class ApplicationStatus(str, Enum):
    SAVED = "saved"
    APPLIED = "applied"
    INTERVIEWING = "interviewing"
    OFFER = "offer"
    REJECTED = "rejected"
    WITHDRAWN = "withdrawn"


class JobApplicationBase(BaseModel):
    company: str = Field(..., min_length=1, max_length=200)
    role: str = Field(..., min_length=1, max_length=200)
    status: ApplicationStatus = ApplicationStatus.APPLIED
    date_applied: date = Field(default_factory=date.today)
    location: set[str] = Field(default_factory=set)
    work_mode: str = ""
    salary_range: str = ""
    job_url: str = ""
    source: str = ""
    notes: str = ""

    @field_validator("location", mode="before")
    @classmethod
    def _validate_location(cls, value: Any) -> set[str]:
        return parse_locations(value)

    @field_serializer("location")
    def _serialize_location(self, value: set[str]) -> list[str]:
        return sorted(value)


class JobApplicationCreate(JobApplicationBase):
    pass


class JobApplicationUpdate(BaseModel):
    company: Optional[str] = Field(default=None, min_length=1, max_length=200)
    role: Optional[str] = Field(default=None, min_length=1, max_length=200)
    status: Optional[ApplicationStatus] = None
    date_applied: Optional[date] = None
    location: Optional[set[str]] = None
    work_mode: Optional[str] = None
    salary_range: Optional[str] = None
    job_url: Optional[str] = None
    source: Optional[str] = None
    notes: Optional[str] = None

    @field_validator("location", mode="before")
    @classmethod
    def _validate_location(cls, value: Any) -> Optional[set[str]]:
        if value is None:
            return None
        return parse_locations(value)


class JobApplication(JobApplicationBase):
    id: str = Field(default_factory=lambda: str(uuid4()))
    created_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    updated_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )


class ParseJobRequest(BaseModel):
    raw_text: str = Field(..., min_length=10, description="Pasted job posting text")
    job_url: str = ""


class ParsedJobPosting(BaseModel):
    company: str = Field(default="", description="Hiring company name")
    role: str = Field(default="", description="Job title / role name")
    location: list[str] = Field(
        default_factory=list,
        description="List of cities/locations where the role is available",
    )
    work_mode: str = Field(default="", description="Remote, Hybrid, or On-site")
    salary_range: str = Field(default="", description="Compensation range if listed")
    source: str = Field(default="", description="Job board or source if mentioned")
    notes: str = Field(
        default="",
        description="Concise 1-2 sentence summary of key requirements or highlights",
    )


class DashboardStats(BaseModel):
    total: int
    by_status: dict[str, int]
    recent_7_days: int


class ImportedFileInfo(BaseModel):
    filename: str
    extension: str
    size_bytes: int
    uploaded_at: str


class CompanySummary(BaseModel):
    company_name: str
    summary: str = ""
    updated_at: str = ""


class CompanySummaryUpdate(BaseModel):
    summary: str = Field(default="", max_length=1000)


class SemanticSearchHit(BaseModel):
    application: JobApplication
    score: float
    company_summary: str = ""
    overall_description: str = ""


class SemanticSyncResult(BaseModel):
    embedded: int
    skipped: int
    removed: int
    total_indexed: int
    model: str


class SemanticStatus(BaseModel):
    provider: str
    model: str
    provider_reachable: bool
    indexed_count: int
    total_applications: int
    companies_with_summary: int
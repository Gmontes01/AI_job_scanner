from __future__ import annotations

from datetime import date, datetime, timezone
from enum import Enum
from typing import Optional
from uuid import uuid4

from pydantic import BaseModel, Field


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
    location: str = ""
    work_mode: str = ""
    salary_range: str = ""
    job_url: str = ""
    source: str = ""
    notes: str = ""


class JobApplicationCreate(JobApplicationBase):
    pass


class JobApplicationUpdate(BaseModel):
    company: Optional[str] = Field(default=None, min_length=1, max_length=200)
    role: Optional[str] = Field(default=None, min_length=1, max_length=200)
    status: Optional[ApplicationStatus] = None
    date_applied: Optional[date] = None
    location: Optional[str] = None
    work_mode: Optional[str] = None
    salary_range: Optional[str] = None
    job_url: Optional[str] = None
    source: Optional[str] = None
    notes: Optional[str] = None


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
    location: str = Field(default="", description="City/State/Country or Remote")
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
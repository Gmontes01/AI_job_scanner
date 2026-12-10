from __future__ import annotations

from datetime import date, timedelta
from typing import Optional

from ..agent import JobPostingAgent
from ..data import JobRepository
from ..models import (
    ApplicationStatus,
    DashboardStats,
    JobApplication,
    JobApplicationCreate,
    JobApplicationUpdate,
    ParsedJobPosting,
)


class ApplicationService:
    """Coordinates data storage and AI agent capabilities."""

    def __init__(self, repository: JobRepository, agent: JobPostingAgent) -> None:
        self._repo = repository
        self._agent = agent

    def list_applications(self) -> list[JobApplication]:
        return self._repo.list_all()

    def get_application(self, app_id: str) -> Optional[JobApplication]:
        return self._repo.get_by_id(app_id)

    def create_application(self, payload: JobApplicationCreate) -> JobApplication:
        return self._repo.create(payload)

    def update_application(
        self, app_id: str, payload: JobApplicationUpdate
    ) -> Optional[JobApplication]:
        return self._repo.update(app_id, payload)

    def delete_application(self, app_id: str) -> bool:
        return self._repo.delete(app_id)

    def parse_job_posting(self, raw_text: str) -> ParsedJobPosting:
        return self._agent.parse_job_posting(raw_text)

    def get_stats(self) -> DashboardStats:
        apps = self._repo.list_all()
        counts = {status.value: 0 for status in ApplicationStatus}
        cutoff = date.today() - timedelta(days=7)
        recent = 0

        for app in apps:
            counts[app.status.value] = counts.get(app.status.value, 0) + 1
            if app.date_applied >= cutoff:
                recent += 1

        return DashboardStats(
            total=len(apps),
            by_status=counts,
            recent_7_days=recent,
        )

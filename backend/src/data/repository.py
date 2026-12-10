from __future__ import annotations

from typing import Optional, Protocol

from ..models import JobApplication, JobApplicationCreate, JobApplicationUpdate


class JobRepository(Protocol):
    """Storage interface so CSV can later be swapped for SQLite/Postgres."""

    def list_all(self) -> list[JobApplication]: ...

    def get_by_id(self, app_id: str) -> Optional[JobApplication]: ...

    def create(self, payload: JobApplicationCreate) -> JobApplication: ...

    def update(
        self, app_id: str, payload: JobApplicationUpdate
    ) -> Optional[JobApplication]: ...

    def delete(self, app_id: str) -> bool: ...

from __future__ import annotations

import csv
import os
import shutil
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from ..models import JobApplication, JobApplicationCreate, JobApplicationUpdate

CSV_COLUMNS = [
    "id",
    "company",
    "role",
    "status",
    "date_applied",
    "location",
    "work_mode",
    "salary_range",
    "job_url",
    "source",
    "notes",
    "created_at",
    "updated_at",
]


class CsvJobRepository:
    """Thread-safe local CSV repository with atomic writes."""

    def __init__(self, csv_path: Path) -> None:
        self.csv_path = csv_path
        self._lock = threading.Lock()
        self._ensure_file()

    def _ensure_file(self) -> None:
        self.csv_path.parent.mkdir(parents=True, exist_ok=True)
        if not self.csv_path.exists():
            with self.csv_path.open("w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=CSV_COLUMNS)
                writer.writeheader()

    def _read_rows(self) -> list[JobApplication]:
        self._ensure_file()
        applications: list[JobApplication] = []
        with self.csv_path.open("r", newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                if not row or not row.get("id"):
                    continue
                applications.append(JobApplication.model_validate(row))
        return applications

    def _write_rows(self, applications: list[JobApplication]) -> None:
        self.csv_path.parent.mkdir(parents=True, exist_ok=True)
        if self.csv_path.exists():
            backup_path = self.csv_path.with_suffix(self.csv_path.suffix + ".bak")
            shutil.copy2(self.csv_path, backup_path)

        tmp_path = self.csv_path.with_suffix(self.csv_path.suffix + ".tmp")
        with tmp_path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=CSV_COLUMNS)
            writer.writeheader()
            for app in applications:
                row = app.model_dump(mode="json")
                writer.writerow({col: row.get(col, "") for col in CSV_COLUMNS})
        os.replace(tmp_path, self.csv_path)

    def list_all(self) -> list[JobApplication]:
        with self._lock:
            rows = self._read_rows()
        return sorted(rows, key=lambda a: (a.date_applied, a.created_at), reverse=True)

    def get_by_id(self, app_id: str) -> Optional[JobApplication]:
        with self._lock:
            for app in self._read_rows():
                if app.id == app_id:
                    return app
        return None

    def create(self, payload: JobApplicationCreate) -> JobApplication:
        with self._lock:
            rows = self._read_rows()
            new_app = JobApplication(**payload.model_dump())
            rows.append(new_app)
            self._write_rows(rows)
            return new_app

    def update(
        self, app_id: str, payload: JobApplicationUpdate
    ) -> Optional[JobApplication]:
        updates = payload.model_dump(exclude_unset=True)
        with self._lock:
            rows = self._read_rows()
            for idx, existing in enumerate(rows):
                if existing.id == app_id:
                    merged = existing.model_dump()
                    merged.update(updates)
                    merged["updated_at"] = datetime.now(timezone.utc).isoformat()
                    updated = JobApplication.model_validate(merged)
                    rows[idx] = updated
                    self._write_rows(rows)
                    return updated
        return None

    def delete(self, app_id: str) -> bool:
        with self._lock:
            rows = self._read_rows()
            filtered = [app for app in rows if app.id != app_id]
            if len(filtered) == len(rows):
                return False
            self._write_rows(filtered)
            return True

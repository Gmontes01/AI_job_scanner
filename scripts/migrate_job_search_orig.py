"""Migrate rows from local_data/job_search_orig.csv into local_data/applications.csv.

Usage:
    python scripts/migrate_job_search_orig.py
    python scripts/migrate_job_search_orig.py --replace
    python scripts/migrate_job_search_orig.py --source path/to/source.csv --target path/to/applications.csv
"""

from __future__ import annotations

import argparse
import csv
import sys
from datetime import date, datetime
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "backend"))

from src.data import CsvJobRepository  # noqa: E402
from src.models import ApplicationStatus, JobApplicationCreate  # noqa: E402

STAGE_MAP: dict[str, ApplicationStatus] = {
    "applied": ApplicationStatus.APPLIED,
    "rejected": ApplicationStatus.REJECTED,
    "screening": ApplicationStatus.INTERVIEWING,
    "interview": ApplicationStatus.INTERVIEWING,
    "interviewing": ApplicationStatus.INTERVIEWING,
    "offer": ApplicationStatus.OFFER,
    "withdrawn": ApplicationStatus.WITHDRAWN,
    "wishlist": ApplicationStatus.SAVED,
    "saved": ApplicationStatus.SAVED,
    "waitlisted": ApplicationStatus.APPLIED,
}

WORK_MODE_NORMALIZE: dict[str, str] = {
    "onsite": "On-site",
    "on-site": "On-site",
    "on site": "On-site",
    "hybrid": "Hybrid",
    "remote": "Remote",
}


def parse_date(raw: str) -> tuple[date, bool]:
    cleaned = raw.strip()
    if not cleaned:
        return date.today(), False
    for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%m/%d/%y"):
        try:
            return datetime.strptime(cleaned, fmt).date(), True
        except ValueError:
            continue
    return date.today(), False


def normalize_work_mode(raw: str) -> str:
    cleaned = raw.strip()
    if not cleaned:
        return ""
    return WORK_MODE_NORMALIZE.get(cleaned.lower(), cleaned)


def map_stage(raw: str) -> tuple[ApplicationStatus, str]:
    cleaned = raw.strip()
    if not cleaned:
        return ApplicationStatus.APPLIED, ""
    lowered = cleaned.lower()
    mapped = STAGE_MAP.get(lowered, ApplicationStatus.APPLIED)
    extra_note = (
        f"Original stage: {cleaned}"
        if lowered in {"screening", "waitlisted"} or lowered not in STAGE_MAP
        else ""
    )
    return mapped, extra_note


def infer_source(job_url: str, notes: str) -> str:
    url_lower = job_url.lower()
    notes_lower = notes.lower()
    if "linkedin.com" in url_lower or "linkedin" in notes_lower:
        return "LinkedIn"
    if "greenhouse.io" in url_lower:
        return "Greenhouse"
    if "ashbyhq.com" in url_lower:
        return "Ashby"
    if "myworkdayjobs.com" in url_lower:
        return "Workday"
    if "handshake" in notes_lower:
        return "Handshake"
    return ""


def build_notes(
    base_notes: str,
    next_action: str,
    contact: str,
    stage_note: str,
    had_date: bool,
) -> str:
    parts: list[str] = []
    if base_notes.strip():
        parts.append(base_notes.strip())
    if next_action.strip():
        parts.append(f"Next action: {next_action.strip()}")
    if contact.strip():
        parts.append(f"Contact: {contact.strip()}")
    if stage_note:
        parts.append(stage_note)
    if not had_date:
        parts.append("Date applied was blank in original sheet")
    return " | ".join(parts)


def migrate(source: Path, target: Path, replace: bool = False) -> None:
    if not source.exists():
        raise FileNotFoundError(f"Source CSV not found: {source}")

    if replace and target.exists():
        target.unlink()

    repo = CsvJobRepository(target)
    existing_keys = {
        (app.company.strip().lower(), app.role.strip().lower(), app.date_applied)
        for app in repo.list_all()
    }

    added = 0
    skipped = 0

    with source.open("r", newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            company = (row.get("Company") or "").strip()
            role = (row.get("Role Title") or "").strip()
            if not company and not role:
                skipped += 1
                continue

            company = company or "(Unspecified Company)"
            role = role or "(Unspecified Role)"
            date_applied, had_date = parse_date(row.get("Date Applied") or "")

            dedupe_key = (company.lower(), role.lower(), date_applied)
            if dedupe_key in existing_keys:
                skipped += 1
                continue

            status, stage_note = map_stage(row.get("Stage") or "")
            job_url = (row.get("Job Posting URL") or "").strip()
            raw_notes = row.get("Notes") or ""

            payload = JobApplicationCreate(
                company=company,
                role=role,
                status=status,
                date_applied=date_applied,
                location=(row.get("City") or "").strip(),
                work_mode=normalize_work_mode(row.get("Work Type") or ""),
                salary_range=(row.get("Target Salary") or "").strip(),
                job_url=job_url,
                source=infer_source(job_url, raw_notes),
                notes=build_notes(
                    base_notes=raw_notes,
                    next_action=row.get("Next Action Date") or "",
                    contact=row.get("Contact") or "",
                    stage_note=stage_note,
                    had_date=had_date,
                ),
            )
            repo.create(payload)
            existing_keys.add(dedupe_key)
            added += 1

    print(f"Migration complete: {added} added, {skipped} skipped -> {target}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Migrate job_search_orig.csv into applications.csv"
    )
    parser.add_argument(
        "--source",
        type=Path,
        default=REPO_ROOT / "local_data" / "job_search_orig.csv",
        help="Path to the original CSV file",
    )
    parser.add_argument(
        "--target",
        type=Path,
        default=REPO_ROOT / "local_data" / "applications.csv",
        help="Path to the standardized applications.csv file",
    )
    parser.add_argument(
        "--replace",
        action="store_true",
        help="Overwrite target applications.csv instead of appending/deduplicating",
    )
    args = parser.parse_args()
    migrate(args.source, args.target, replace=args.replace)


if __name__ == "__main__":
    main()

from __future__ import annotations

from fastapi import APIRouter, HTTPException, status

from ..agent import JobPostingAgent
from ..config import settings
from ..data import CsvJobRepository
from ..models import (
    DashboardStats,
    JobApplication,
    JobApplicationCreate,
    JobApplicationUpdate,
    ParsedJobPosting,
    ParseJobRequest,
)
from ..services import ApplicationService

router = APIRouter(prefix="/api", tags=["applications"])

_repository = CsvJobRepository(settings.csv_path)
_agent = JobPostingAgent(
    api_key=settings.gemini_api_key,
    model=settings.gemini_model,
)
_service = ApplicationService(repository=_repository, agent=_agent)


@router.get("/health")
def health() -> dict[str, object]:
    return {
        "status": "ok",
        "runtime_mode": settings.runtime_mode,
        "csv_path": str(settings.csv_path),
        "ai_enabled": settings.ai_enabled,
        "ai_configured": bool(settings.gemini_api_key),
        "gemini_model": settings.gemini_model,
    }


@router.get("/stats", response_model=DashboardStats)
def get_stats() -> DashboardStats:
    return _service.get_stats()


@router.get("/applications", response_model=list[JobApplication])
def list_applications() -> list[JobApplication]:
    return _service.list_applications()


@router.post(
    "/applications",
    response_model=JobApplication,
    status_code=status.HTTP_201_CREATED,
)
def create_application(payload: JobApplicationCreate) -> JobApplication:
    return _service.create_application(payload)


@router.patch("/applications/{app_id}", response_model=JobApplication)
def update_application(app_id: str, payload: JobApplicationUpdate) -> JobApplication:
    updated = _service.update_application(app_id, payload)
    if updated is None:
        raise HTTPException(status_code=404, detail="Application not found")
    return updated


@router.delete("/applications/{app_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_application(app_id: str) -> None:
    if not _service.delete_application(app_id):
        raise HTTPException(status_code=404, detail="Application not found")


@router.post("/agent/parse", response_model=ParsedJobPosting)
def parse_job_posting(payload: ParseJobRequest) -> ParsedJobPosting:
    if not settings.ai_enabled:
        raise HTTPException(
            status_code=503,
            detail="AI capabilities are currently disabled (set ENABLE_AI=true in .env to re-enable).",
        )
    try:
        return _service.parse_job_posting(payload.raw_text)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Gemini agent failed to parse posting: {exc}",
        ) from exc

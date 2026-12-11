from __future__ import annotations

from functools import lru_cache
from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status

from ..agent import (
    EmbeddingConfig,
    EmbeddingProvider,
    JobPostingAgent,
    LLMProvider,
    ProviderConfig,
    create_embedder,
    create_provider,
    list_supported_providers,
)
from ..config import settings
from ..data import CsvJobRepository, ImportFileStorage, SemanticStore
from ..models import (
    CompanySummary,
    CompanySummaryUpdate,
    DashboardStats,
    ImportedFileInfo,
    JobApplication,
    JobApplicationCreate,
    JobApplicationUpdate,
    ParsedJobPosting,
    ParseJobRequest,
    SemanticSearchHit,
    SemanticStatus,
    SemanticSyncResult,
)
from ..services import ApplicationService, SemanticSearchService

router = APIRouter(prefix="/api", tags=["applications"])

_repository = CsvJobRepository(settings.csv_path)
_import_storage = ImportFileStorage(settings.import_dir)
_semantic_store = SemanticStore(settings.semantic_db_path)


def get_llm_provider() -> LLMProvider:
    """Resolve the active LLM provider (later extendable to per-user credentials)."""
    config = ProviderConfig(
        provider=settings.ai_provider,
        model=settings.ai_model,
        api_key=settings.ai_api_key,
        base_url=settings.ai_base_url,
    )
    return create_provider(config)


@lru_cache(maxsize=1)
def get_embedder() -> EmbeddingProvider:
    config = EmbeddingConfig(
        provider=settings.embedding_provider,
        model=settings.embedding_model,
        base_url=settings.ollama_base_url,
        cache_dir=str(settings.model_cache_dir),
    )
    return create_embedder(config)


def get_application_service(
    provider: LLMProvider = Depends(get_llm_provider),
) -> ApplicationService:
    return ApplicationService(
        repository=_repository,
        agent=JobPostingAgent(provider=provider),
    )


def get_semantic_service(
    embedder: EmbeddingProvider = Depends(get_embedder),
) -> SemanticSearchService:
    return SemanticSearchService(
        repository=_repository,
        store=_semantic_store,
        embedder=embedder,
        provider_name=settings.embedding_provider,
    )


@router.get("/health")
def health(provider: LLMProvider = Depends(get_llm_provider)) -> dict[str, object]:
    return {
        "status": "ok",
        "ai_enabled": settings.ai_enabled,
        "ai_provider": settings.ai_provider,
        "ai_model": settings.ai_model,
        "ai_configured": provider.health_check(),
        "supported_providers": list_supported_providers(),
    }


@router.get("/stats", response_model=DashboardStats)
def get_stats(
    service: ApplicationService = Depends(get_application_service),
) -> DashboardStats:
    return service.get_stats()


@router.get("/applications", response_model=list[JobApplication])
def list_applications(
    service: ApplicationService = Depends(get_application_service),
) -> list[JobApplication]:
    return service.list_applications()


@router.post(
    "/applications",
    response_model=JobApplication,
    status_code=status.HTTP_201_CREATED,
)
def create_application(
    payload: JobApplicationCreate,
    service: ApplicationService = Depends(get_application_service),
) -> JobApplication:
    return service.create_application(payload)


@router.patch("/applications/{app_id}", response_model=JobApplication)
def update_application(
    app_id: str,
    payload: JobApplicationUpdate,
    service: ApplicationService = Depends(get_application_service),
) -> JobApplication:
    updated = service.update_application(app_id, payload)
    if updated is None:
        raise HTTPException(status_code=404, detail="Application not found")
    return updated


@router.delete("/applications/{app_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_application(
    app_id: str,
    service: ApplicationService = Depends(get_application_service),
    semantic_service: SemanticSearchService = Depends(get_semantic_service),
) -> None:
    if not service.delete_application(app_id):
        raise HTTPException(status_code=404, detail="Application not found")
    semantic_service.remove_application(app_id)


@router.get("/semantic/status", response_model=SemanticStatus)
def semantic_status(
    semantic_service: SemanticSearchService = Depends(get_semantic_service),
) -> SemanticStatus:
    return semantic_service.get_status()


@router.post("/semantic/sync", response_model=SemanticSyncResult)
def semantic_sync(
    semantic_service: SemanticSearchService = Depends(get_semantic_service),
) -> SemanticSyncResult:
    try:
        return semantic_service.sync_embeddings()
    except (RuntimeError, ValueError) as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.get("/semantic/search", response_model=list[SemanticSearchHit])
def semantic_search(
    q: str = Query(..., min_length=1, description="Semantic role/domain query"),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    company: Optional[str] = Query(default=None),
    limit: Optional[int] = Query(default=None, ge=1, le=5000),
    semantic_service: SemanticSearchService = Depends(get_semantic_service),
) -> list[SemanticSearchHit]:
    try:
        return semantic_service.search(
            q,
            status=status_filter,
            company=company,
            limit=limit,
        )
    except (RuntimeError, ValueError) as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.get("/companies", response_model=list[CompanySummary])
def list_companies(
    semantic_service: SemanticSearchService = Depends(get_semantic_service),
) -> list[CompanySummary]:
    return semantic_service.list_companies()


@router.put("/companies/{company_name:path}", response_model=CompanySummary)
def update_company_summary(
    company_name: str,
    payload: CompanySummaryUpdate,
    semantic_service: SemanticSearchService = Depends(get_semantic_service),
) -> CompanySummary:
    return semantic_service.update_company_summary(company_name, payload.summary)


@router.get("/imports", response_model=list[ImportedFileInfo])
def list_imports() -> list[ImportedFileInfo]:
    return _import_storage.list_files()


@router.post(
    "/imports",
    response_model=ImportedFileInfo,
    status_code=status.HTTP_201_CREATED,
)
async def upload_import(file: UploadFile = File(...)) -> ImportedFileInfo:
    if not file.filename:
        raise HTTPException(status_code=400, detail="Missing filename.")
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    try:
        return _import_storage.save_upload(file.filename, content)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.delete("/imports/{filename}", status_code=status.HTTP_204_NO_CONTENT)
def delete_import(filename: str) -> None:
    if not _import_storage.delete_file(filename):
        raise HTTPException(status_code=404, detail="Imported file not found")


@router.post("/agent/parse", response_model=ParsedJobPosting)
def parse_job_posting(
    payload: ParseJobRequest,
    service: ApplicationService = Depends(get_application_service),
) -> ParsedJobPosting:
    if not settings.ai_enabled:
        raise HTTPException(
            status_code=503,
            detail="AI capabilities are currently disabled (set ENABLE_AI=true in .env to re-enable).",
        )
    try:
        return service.parse_job_posting(payload.raw_text)
    except (RuntimeError, ValueError) as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=f"AI agent failed to parse posting: {exc}",
        ) from exc

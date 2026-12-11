from __future__ import annotations

import hashlib

from ..agent import EmbeddingProvider
from ..data import JobRepository, SemanticStore
from ..models import (
    CompanySummary,
    JobApplication,
    JobEmbeddingDocument,
    SemanticSearchHit,
    SemanticStatus,
    SemanticSyncResult,
)


def _company_key(company_name: str) -> str:
    return company_name.strip().lower()


def build_embedding_text(
    app: JobApplication,
    company_summary: str = "",
    short_role_description: str | None = None,
) -> str:
    doc = JobEmbeddingDocument.from_application(
        app,
        short_company_description=company_summary or None,
        short_role_description=short_role_description,
    )
    return doc.to_embedding_text()


def _hash_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class SemanticSearchService:
    """Coordinates CSV applications, company summaries, Ollama embeddings, and SQLite search."""

    def __init__(
        self,
        repository: JobRepository,
        store: SemanticStore,
        embedder: EmbeddingProvider,
        provider_name: str,
    ) -> None:
        self._repo = repository
        self._store = store
        self._embedder = embedder
        self._provider_name = provider_name

    def get_status(self) -> SemanticStatus:
        apps = self._repo.list_all()
        return SemanticStatus(
            provider=self._provider_name,
            model=self._embedder.model_name,
            provider_reachable=self._embedder.health_check(),
            indexed_count=self._store.count_embeddings(model=self._embedder.model_name),
            total_applications=len(apps),
            companies_with_summary=self._store.count_companies_with_summary(),
        )

    def list_companies(self) -> list[CompanySummary]:
        apps = self._repo.list_all()
        stored = self._store.get_company_summaries()
        seen: dict[str, CompanySummary] = {}

        for app in apps:
            key = _company_key(app.company)
            if key in seen:
                continue
            if key in stored:
                seen[key] = stored[key]
            else:
                seen[key] = CompanySummary(
                    company_name=app.company.strip(),
                    summary="",
                    updated_at="",
                )

        return sorted(seen.values(), key=lambda c: c.company_name.lower())

    def update_company_summary(
        self, company_name: str, summary: str
    ) -> CompanySummary:
        saved = self._store.upsert_company_summary(company_name, summary)
        # Re-embed affected applications automatically if Ollama is reachable
        if self._embedder.health_check():
            self.sync_embeddings()
        return saved

    def sync_embeddings(self, batch_size: int = 24) -> SemanticSyncResult:
        apps = self._repo.list_all()
        summaries = self._store.get_company_summaries()
        indexed = self._store.get_indexed_metadata()
        model = self._embedder.model_name

        current_ids = {app.id for app in apps}
        stale_ids = [app_id for app_id in indexed if app_id not in current_ids]
        removed = self._store.delete_embeddings(stale_ids)

        to_embed: list[tuple[str, str, str]] = []
        skipped = 0

        for app in apps:
            summary_obj = summaries.get(_company_key(app.company))
            summary_text = summary_obj.summary if summary_obj else ""
            doc_text = build_embedding_text(app, summary_text)
            text_hash = _hash_text(doc_text)

            existing = indexed.get(app.id)
            if existing and existing == (text_hash, model, doc_text):
                skipped += 1
                continue
            to_embed.append((app.id, text_hash, doc_text))

        embedded = 0
        for start in range(0, len(to_embed), batch_size):
            batch = to_embed[start : start + batch_size]
            vectors = self._embedder.embed_documents([item[2] for item in batch])
            records = [
                (app_id, doc_text, text_hash, model, vec)
                for (app_id, text_hash, doc_text), vec in zip(batch, vectors)
            ]
            self._store.upsert_embeddings(records)
            embedded += len(records)

        return SemanticSyncResult(
            embedded=embedded,
            skipped=skipped,
            removed=removed,
            total_indexed=self._store.count_embeddings(model=model),
            model=model,
        )

    def search(
        self,
        query: str,
        *,
        status: str | None = None,
        company: str | None = None,
        limit: int | None = None,
    ) -> list[SemanticSearchHit]:
        cleaned_query = query.strip()
        if not cleaned_query:
            return []

        # Keep index fresh (fast no-op when all hashes already match)
        self.sync_embeddings()

        apps = self._repo.list_all()
        summaries = self._store.get_company_summaries()
        app_by_id: dict[str, JobApplication] = {}
        company_q = (company or "").strip().lower()

        for app in apps:
            if status and status != "all" and app.status.value != status:
                continue
            if company_q and company_q not in app.company.lower():
                continue
            app_by_id[app.id] = app

        if not app_by_id:
            return []

        query_vec = self._embedder.embed_query(cleaned_query)
        ranked = self._store.search(
            query_vec,
            model=self._embedder.model_name,
            allowed_ids=set(app_by_id.keys()),
            top_k=limit,
        )

        hits: list[SemanticSearchHit] = []
        for app_id, score in ranked:
            app = app_by_id.get(app_id)
            if app is None:
                continue
            summary_obj = summaries.get(_company_key(app.company))
            summary_text = summary_obj.summary if summary_obj else ""
            hits.append(
                SemanticSearchHit(
                    application=app,
                    score=round(score, 4),
                    company_summary=summary_text,
                    overall_description=build_embedding_text(app, summary_text),
                )
            )
        return hits

    def remove_application(self, app_id: str) -> None:
        self._store.delete_embeddings([app_id])

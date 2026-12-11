from __future__ import annotations

import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

import numpy as np

from ..models import CompanySummary


def _normalize_vector(values: list[float]) -> np.ndarray:
    arr = np.asarray(values, dtype=np.float32)
    norm = float(np.linalg.norm(arr))
    if norm > 0.0:
        arr = arr / norm
    return arr


def _company_key(company_name: str) -> str:
    return company_name.strip().lower()


class SemanticStore:
    """SQLite + NumPy local vector store for job embeddings and company summaries."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self._lock = threading.Lock()
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._lock, self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS companies (
                    company_key TEXT PRIMARY KEY,
                    company_name TEXT NOT NULL,
                    summary TEXT NOT NULL DEFAULT '',
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS job_embeddings (
                    app_id TEXT PRIMARY KEY,
                    overall_description TEXT NOT NULL DEFAULT '',
                    text_hash TEXT NOT NULL,
                    model TEXT NOT NULL,
                    dim INTEGER NOT NULL,
                    vector BLOB NOT NULL,
                    updated_at TEXT NOT NULL
                );
                """
            )
            cols = {
                row["name"]
                for row in conn.execute("PRAGMA table_info(job_embeddings)").fetchall()
            }
            if "overall_description" not in cols:
                conn.execute(
                    "ALTER TABLE job_embeddings "
                    "ADD COLUMN overall_description TEXT NOT NULL DEFAULT ''"
                )

    def get_company_summaries(self) -> dict[str, CompanySummary]:
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                "SELECT company_key, company_name, summary, updated_at FROM companies"
            ).fetchall()
        return {
            row["company_key"]: CompanySummary(
                company_name=row["company_name"],
                summary=row["summary"],
                updated_at=row["updated_at"],
            )
            for row in rows
        }

    def upsert_company_summary(self, company_name: str, summary: str) -> CompanySummary:
        key = _company_key(company_name)
        cleaned_name = company_name.strip()
        cleaned_summary = summary.strip()
        now = datetime.now(timezone.utc).isoformat()
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO companies (company_key, company_name, summary, updated_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(company_key) DO UPDATE SET
                    company_name = excluded.company_name,
                    summary = excluded.summary,
                    updated_at = excluded.updated_at
                """,
                (key, cleaned_name, cleaned_summary, now),
            )
        return CompanySummary(
            company_name=cleaned_name,
            summary=cleaned_summary,
            updated_at=now,
        )

    def count_companies_with_summary(self) -> int:
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT COUNT(*) AS cnt FROM companies WHERE TRIM(summary) != ''"
            ).fetchone()
        return int(row["cnt"]) if row else 0

    def get_indexed_metadata(self) -> dict[str, tuple[str, str, str]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                "SELECT app_id, text_hash, model, overall_description FROM job_embeddings"
            ).fetchall()
        return {
            row["app_id"]: (
                row["text_hash"],
                row["model"],
                row["overall_description"] or "",
            )
            for row in rows
        }

    def upsert_embeddings(
        self,
        records: list[tuple[str, str, str, str, list[float]]],
    ) -> None:
        if not records:
            return
        now = datetime.now(timezone.utc).isoformat()
        payload = []
        for app_id, overall_description, text_hash, model, values in records:
            norm_vec = _normalize_vector(values)
            payload.append(
                (
                    app_id,
                    overall_description,
                    text_hash,
                    model,
                    int(norm_vec.shape[0]),
                    norm_vec.tobytes(),
                    now,
                )
            )
        with self._lock, self._connect() as conn:
            conn.executemany(
                """
                INSERT INTO job_embeddings (
                    app_id, overall_description, text_hash, model, dim, vector, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(app_id) DO UPDATE SET
                    overall_description = excluded.overall_description,
                    text_hash = excluded.text_hash,
                    model = excluded.model,
                    dim = excluded.dim,
                    vector = excluded.vector,
                    updated_at = excluded.updated_at
                """,
                payload,
            )

    def delete_embeddings(self, app_ids: Iterable[str]) -> int:
        ids = list(app_ids)
        if not ids:
            return 0
        placeholders = ",".join("?" for _ in ids)
        with self._lock, self._connect() as conn:
            cur = conn.execute(
                f"DELETE FROM job_embeddings WHERE app_id IN ({placeholders})",
                ids,
            )
            return cur.rowcount

    def count_embeddings(self, model: str | None = None) -> int:
        with self._lock, self._connect() as conn:
            if model:
                row = conn.execute(
                    "SELECT COUNT(*) AS cnt FROM job_embeddings WHERE model = ?",
                    (model,),
                ).fetchone()
            else:
                row = conn.execute(
                    "SELECT COUNT(*) AS cnt FROM job_embeddings"
                ).fetchone()
        return int(row["cnt"]) if row else 0

    def sort_by_similarity(
        self,
        query_vector: list[float],
        *,
        model: str,
        allowed_ids: set[str] | None = None,
    ) -> list[tuple[str, float]]:
        """Sort all indexed applications in descending cosine similarity order."""
        q_vec = _normalize_vector(query_vector)
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                "SELECT app_id, dim, vector FROM job_embeddings WHERE model = ?",
                (model,),
            ).fetchall()

        ids: list[str] = []
        vectors: list[np.ndarray] = []
        q_dim = int(q_vec.shape[0])

        for row in rows:
            app_id = row["app_id"]
            if allowed_ids is not None and app_id not in allowed_ids:
                continue
            if int(row["dim"]) != q_dim:
                continue
            ids.append(app_id)
            vectors.append(np.frombuffer(row["vector"], dtype=np.float32))

        if not vectors:
            return []

        matrix = np.vstack(vectors)
        scores = matrix @ q_vec  # Exact cosine similarity (pre-normalized float32)
        order = np.argsort(-scores)
        return [(ids[int(i)], float(scores[int(i)])) for i in order]

    def search(
        self,
        query_vector: list[float],
        *,
        model: str,
        allowed_ids: set[str] | None = None,
        top_k: int | None = None,
    ) -> list[tuple[str, float]]:
        ranked = self.sort_by_similarity(
            query_vector,
            model=model,
            allowed_ids=allowed_ids,
        )
        return ranked[:top_k] if top_k is not None else ranked

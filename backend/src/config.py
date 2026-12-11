from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(REPO_ROOT / ".env")


@dataclass(frozen=True)
class Settings:
    runtime_mode: str
    csv_path: Path
    import_dir: Path
    semantic_db_path: Path
    model_cache_dir: Path
    ai_enabled: bool
    ai_provider: str
    ai_model: str
    ai_api_key: str | None
    ai_base_url: str | None
    embedding_provider: str
    embedding_model: str
    ollama_base_url: str
    frontend_dist_dir: Path

    @classmethod
    def from_env(cls) -> Settings:
        runtime_mode = os.getenv("APP_RUNTIME", "local").strip().lower()
        csv_filename = os.getenv("CSV_FILENAME", "applications.csv").strip() or "applications.csv"
        ai_enabled = os.getenv("ENABLE_AI", "false").strip().lower() in {
            "1",
            "true",
            "yes",
            "on",
        }

        if runtime_mode == "docker" or os.getenv("CONTAINER_DATA_DIR"):
            data_dir = Path(os.getenv("CONTAINER_DATA_DIR", "/data"))
            runtime_mode = "docker"
        else:
            raw_host_dir = os.getenv("HOST_DATA_DIR", "./local_data").strip()
            candidate = Path(raw_host_dir).expanduser()
            data_dir = candidate if candidate.is_absolute() else (REPO_ROOT / candidate)

        csv_path = data_dir / csv_filename

        ai_provider = os.getenv("AI_PROVIDER", "gemini").strip().lower()
        ai_model = (
            os.getenv("AI_MODEL")
            or os.getenv("GEMINI_MODEL")
            or "gemini-4-hydrogen"
        ).strip()
        ai_api_key = os.getenv("AI_API_KEY") or os.getenv("GEMINI_API_KEY") or None
        ai_base_url = os.getenv("AI_BASE_URL") or None

        embedding_provider = os.getenv("EMBEDDING_PROVIDER", "fastembed").strip().lower()
        embedding_model = os.getenv(
            "EMBEDDING_MODEL", "mixedbread-ai/mxbai-embed-large-v1"
        ).strip()
        default_ollama_url = (
            "http://host.docker.internal:11434"
            if runtime_mode == "docker"
            else "http://localhost:11434"
        )
        ollama_base_url = (
            os.getenv("OLLAMA_BASE_URL", "").strip() or default_ollama_url
        ).rstrip("/")
        semantic_db_filename = (
            os.getenv("SEMANTIC_DB_FILENAME", "applications_semantic.db").strip()
            or "applications_semantic.db"
        )

        dist_env = os.getenv("FRONTEND_DIST_DIR", "").strip()
        frontend_dist_dir = (
            Path(dist_env) if dist_env else (REPO_ROOT / "frontend" / "dist")
        )

        resolved_csv = csv_path.resolve()
        return cls(
            runtime_mode=runtime_mode,
            csv_path=resolved_csv,
            import_dir=resolved_csv.parent / "_imported_job_search_data",
            semantic_db_path=resolved_csv.parent / semantic_db_filename,
            model_cache_dir=resolved_csv.parent / "_model_cache",
            ai_enabled=ai_enabled,
            ai_provider=ai_provider,
            ai_model=ai_model,
            ai_api_key=ai_api_key,
            ai_base_url=ai_base_url,
            embedding_provider=embedding_provider,
            embedding_model=embedding_model,
            ollama_base_url=ollama_base_url,
            frontend_dist_dir=frontend_dist_dir,
        )


settings = Settings.from_env()

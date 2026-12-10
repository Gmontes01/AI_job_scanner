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
    ai_enabled: bool
    gemini_api_key: str | None
    gemini_model: str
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

        dist_env = os.getenv("FRONTEND_DIST_DIR", "").strip()
        frontend_dist_dir = (
            Path(dist_env) if dist_env else (REPO_ROOT / "frontend" / "dist")
        )

        return cls(
            runtime_mode=runtime_mode,
            csv_path=csv_path.resolve(),
            ai_enabled=ai_enabled,
            gemini_api_key=os.getenv("GEMINI_API_KEY") or None,
            gemini_model=os.getenv("GEMINI_MODEL", "gemini-4-hydrogen").strip(),
            frontend_dist_dir=frontend_dist_dir,
        )


settings = Settings.from_env()

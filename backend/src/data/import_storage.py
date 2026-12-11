from __future__ import annotations

import os
import re
from datetime import datetime, timezone
from pathlib import Path

from ..models import ImportedFileInfo

ALLOWED_EXTENSIONS = {".csv", ".xlsx"}
_SAFE_NAME_RE = re.compile(r"[^A-Za-z0-9._-]+")


class ImportFileStorage:
    """Manages raw .csv and .xlsx files staged in _imported_job_search_data."""

    def __init__(self, import_dir: Path) -> None:
        self.import_dir = import_dir
        self.import_dir.mkdir(parents=True, exist_ok=True)

    def _sanitize_filename(self, raw_filename: str) -> str:
        base = Path(raw_filename).name.strip()
        if not base:
            raise ValueError("Filename cannot be empty.")
        ext = Path(base).suffix.lower()
        if ext not in ALLOWED_EXTENSIONS:
            raise ValueError("Only .csv and .xlsx files are supported.")
        stem = _SAFE_NAME_RE.sub("_", Path(base).stem).strip("._") or "import"
        return f"{stem}{ext}"

    def _file_info(self, path: Path) -> ImportedFileInfo:
        stat = path.stat()
        uploaded_at = datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc).isoformat()
        return ImportedFileInfo(
            filename=path.name,
            extension=path.suffix.lower(),
            size_bytes=stat.st_size,
            uploaded_at=uploaded_at,
        )

    def save_upload(self, raw_filename: str, content: bytes) -> ImportedFileInfo:
        self.import_dir.mkdir(parents=True, exist_ok=True)
        safe_name = self._sanitize_filename(raw_filename)
        target = self.import_dir / safe_name

        if target.exists():
            stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
            target = self.import_dir / f"{target.stem}_{stamp}{target.suffix}"

        tmp_path = target.with_suffix(target.suffix + ".tmp")
        tmp_path.write_bytes(content)
        os.replace(tmp_path, target)
        return self._file_info(target)

    def list_files(self) -> list[ImportedFileInfo]:
        self.import_dir.mkdir(parents=True, exist_ok=True)
        files = [
            p
            for p in self.import_dir.iterdir()
            if p.is_file() and p.suffix.lower() in ALLOWED_EXTENSIONS
        ]
        files.sort(key=lambda p: p.stat().st_mtime, reverse=True)
        return [self._file_info(p) for p in files]

    def delete_file(self, filename: str) -> bool:
        safe_name = Path(filename).name
        target = (self.import_dir / safe_name).resolve()
        if target.parent != self.import_dir.resolve() or not target.is_file():
            return False
        target.unlink()
        return True

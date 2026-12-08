"""File type detection, streaming upload, safety limits, and SHA-256 deduplication."""

from __future__ import annotations

import csv
import hashlib
import os
import zipfile
from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4

import magic
from charset_normalizer import from_bytes
from fastapi import UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings
from app.models import Document

MIME_TO_TYPE: dict[str, tuple[str, str]] = {
    "application/pdf": ("pdf", ".pdf"),
    "image/jpeg": ("jpeg", ".jpg"),
    "image/png": ("png", ".png"),
    "image/tiff": ("tiff", ".tiff"),
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": ("xlsx", ".xlsx"),
    "application/vnd.ms-excel": ("xls", ".xls"),
    "text/csv": ("csv", ".csv"),
    "application/csv": ("csv", ".csv"),
}


class IngestionError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass
class DetectedFile:
    file_type: str
    mime_type: str
    safe_ext: str
    csv_encoding: str | None = None
    csv_delimiter: str | None = None


def _sniff_csv(sample: bytes) -> tuple[str, str] | None:
    if not sample.strip():
        return None
    best = from_bytes(sample).best()
    if best is None:
        return None
    encoding = best.encoding or "utf-8"
    try:
        text = sample.decode(encoding, errors="replace")
    except Exception:
        return None
    lines = [ln for ln in text.splitlines() if ln.strip()]
    if len(lines) < 1:
        return None
    # Must contain at least one common CSV delimiter and pass csv.Sniffer
    if not any(d in lines[0] for d in (",", ";", "\t", "|")):
        return None
    try:
        dialect = csv.Sniffer().sniff("\n".join(lines[:10]), delimiters=",;\t|")
        return encoding, dialect.delimiter
    except csv.Error:
        return None


def _check_xlsx_zip_safety(path: Path, settings: Settings) -> None:
    try:
        with zipfile.ZipFile(path, "r") as zf:
            total_uncompressed = sum(info.file_size for info in zf.infolist())
    except zipfile.BadZipFile as exc:
        raise IngestionError("CORRUPT_FILE", f"Corrupt xlsx archive: {exc}") from exc

    compressed_size = max(path.stat().st_size, 1)
    ratio = total_uncompressed / compressed_size
    max_bytes = settings.max_xlsx_uncompressed_mb * 1024 * 1024
    if ratio > settings.max_xlsx_uncompressed_ratio or total_uncompressed > max_bytes:
        raise IngestionError(
            "ZIP_BOMB_REJECTED",
            f"Uncompressed size {total_uncompressed} bytes (ratio {ratio:.1f}x) exceeds limit",
        )


def detect_file_type(path: Path, settings: Settings) -> DetectedFile:
    if not path.exists() or path.stat().st_size == 0:
        raise IngestionError("EMPTY_FILE", "File is empty")

    mime = magic.from_file(str(path), mime=True)

    # Zip containers can be xlsx if they contain [Content_Types].xml and xl/
    if mime == "application/zip":
        _check_xlsx_zip_safety(path, settings)
        with zipfile.ZipFile(path, "r") as zf:
            names = set(zf.namelist())
            if "[Content_Types].xml" in names and any(n.startswith("xl/") for n in names):
                return DetectedFile(
                    file_type="xlsx",
                    mime_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    safe_ext=".xlsx",
                )
        raise IngestionError("UNSUPPORTED_TYPE", "ZIP archive is not a valid XLSX file")

    if mime in MIME_TO_TYPE:
        ftype, ext = MIME_TO_TYPE[mime]
        if ftype == "xlsx":
            _check_xlsx_zip_safety(path, settings)
        if ftype == "csv":
            with open(path, "rb") as f:
                sniffed = _sniff_csv(f.read(65536))
            if not sniffed:
                raise IngestionError("CORRUPT_FILE", "CSV failed sniffer validation")
            return DetectedFile(
                file_type="csv",
                mime_type="text/csv",
                safe_ext=".csv",
                csv_encoding=sniffed[0],
                csv_delimiter=sniffed[1],
            )
        return DetectedFile(file_type=ftype, mime_type=mime, safe_ext=ext)

    # Plain text might be CSV
    if mime.startswith("text/"):
        with open(path, "rb") as f:
            sniffed = _sniff_csv(f.read(65536))
        if sniffed:
            return DetectedFile(
                file_type="csv",
                mime_type="text/csv",
                safe_ext=".csv",
                csv_encoding=sniffed[0],
                csv_delimiter=sniffed[1],
            )

    raise IngestionError("UNSUPPORTED_TYPE", f"Unsupported MIME type: {mime}")


async def stream_and_register_upload(
    upload: UploadFile,
    db: Session,
    settings: Settings,
) -> tuple[Document | None, str | None, str | None]:
    """Stream upload to disk, validate size/type, dedup by SHA-256.

    Returns: (document, duplicate_of_id, error_code)
    """
    upload_dir = Path(settings.upload_dir)
    upload_dir.mkdir(parents=True, exist_ok=True)

    original_name = Path(upload.filename or "unnamed").name[:512]
    tmp_path = upload_dir / f".tmp_{uuid4()}"
    max_bytes = settings.max_upload_mb * 1024 * 1024
    hasher = hashlib.sha256()
    total_size = 0

    try:
        with open(tmp_path, "wb") as out:
            while True:
                chunk = await upload.read(1024 * 1024)
                if not chunk:
                    break
                total_size += len(chunk)
                if total_size > max_bytes:
                    raise IngestionError(
                        "FILE_TOO_LARGE",
                        f"File exceeds MAX_UPLOAD_MB={settings.max_upload_mb}",
                    )
                hasher.update(chunk)
                out.write(chunk)

        if total_size == 0:
            raise IngestionError("EMPTY_FILE", "Uploaded file is empty")

        detected = detect_file_type(tmp_path, settings)
        file_hash = hasher.hexdigest()

        existing = db.scalars(
            select(Document).where(
                Document.file_hash == file_hash,
                Document.status != "failed",
            )
        ).first()
        if existing is not None:
            tmp_path.unlink(missing_ok=True)
            return existing, existing.id, None

        final_path = upload_dir / f"{uuid4()}{detected.safe_ext}"
        os.replace(tmp_path, final_path)

        doc = Document(
            filename=original_name,
            stored_path=str(final_path),
            mime_type=detected.mime_type,
            file_type=detected.file_type,
            file_hash=file_hash,
            file_size=total_size,
            status="queued",
            stage="uploaded",
        )
        db.add(doc)
        db.commit()
        db.refresh(doc)
        return doc, None, None
    except IngestionError as exc:
        tmp_path.unlink(missing_ok=True)
        return None, None, exc.code
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise

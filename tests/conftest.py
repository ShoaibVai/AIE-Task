"""Pytest fixtures: isolated SQLite DB, temp upload dir, eager Celery, TestClient."""

from __future__ import annotations

import io
from collections.abc import Generator
from pathlib import Path

import openpyxl
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.config import get_settings
from app.db import Base, get_engine, reset_engine
from app.main import app
from app.security import rate_limiter


@pytest.fixture()
def test_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Generator[Path, None, None]:
    db_path = tmp_path / "test.db"
    upload_dir = tmp_path / "uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)

    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_path}")
    monkeypatch.setenv("UPLOAD_DIR", str(upload_dir))
    monkeypatch.setenv("API_KEY", "test-api-key")
    monkeypatch.setenv("CELERY_TASK_ALWAYS_EAGER", "true")
    monkeypatch.setenv("LLM_MODE", "fake")
    monkeypatch.setenv("OCR_ENGINE", "tesseract")
    monkeypatch.setenv("OCR_SPACE_API_KEY", "")
    monkeypatch.setenv("RATE_LIMIT_GENERAL_PER_MIN", "600")
    monkeypatch.setenv("RATE_LIMIT_UPLOAD_PER_MIN", "30")

    get_settings.cache_clear()
    rate_limiter.reset()
    reset_engine(f"sqlite:///{db_path}")

    # Re-apply eager setting to celery_app
    from app.worker import celery_app

    celery_app.conf.task_always_eager = True
    Base.metadata.create_all(bind=get_engine())

    yield tmp_path

    get_settings.cache_clear()


@pytest.fixture()
def client(test_env: Path) -> Generator[TestClient, None, None]:
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def auth_headers() -> dict[str, str]:
    return {"X-API-Key": "test-api-key"}


def make_minimal_pdf(text: str = "INVOICE #INV-001\nSupplier: Acme Corp\nTotal: 100.00") -> bytes:
    import fitz  # PyMuPDF

    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), text)
    data = doc.tobytes()
    doc.close()
    return data


def make_minimal_png() -> bytes:
    buf = io.BytesIO()
    img = Image.new("RGB", (200, 80), color=(255, 255, 255))
    img.save(buf, format="PNG")
    return buf.getvalue()


def make_minimal_xlsx() -> bytes:
    buf = io.BytesIO()
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["invoice_number", "supplier", "total"])
    ws.append(["INV-001", "Acme Corp", "100.00"])
    wb.save(buf)
    return buf.getvalue()

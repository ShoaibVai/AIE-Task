"""Phase 7 tests: failure scenarios (LLM timeout->retry->fail, OCR crash, reprocess after fail)."""

from __future__ import annotations

import fitz
import pytest
from fastapi.testclient import TestClient

from app.llm import FakeLlmClient, TransientLlmError
from app.ocr import OcrEngine
from tests.conftest import make_minimal_png


def _make_pdf() -> bytes:
    doc = fitz.open()
    p = doc.new_page()
    p.insert_text(
        (72, 72),
        "INVOICE\nInvoice Number: INV-RETRY1\nDate: 2026-11-01\n"
        "Supplier: Retry Corp\nSubtotal: 50.00\nTax: 0.00\nTotal: 50.00 USD\n",
    )
    data = doc.tobytes()
    doc.close()
    return data


def test_llm_timeout_causes_failure_and_reprocess_succeeds(
    client: TestClient, auth_headers: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    class FailingLlm(FakeLlmClient):
        def extract_invoice(self, text: str) -> dict:
            raise TransientLlmError("Ollama timeout after 120s")

    import app.worker as worker_mod

    monkeypatch.setattr(worker_mod, "get_llm_client", lambda _cfg: FailingLlm())

    up = client.post(
        "/documents",
        files=[("files", ("timeout.pdf", _make_pdf(), "application/pdf"))],
        headers=auth_headers,
    )
    assert up.status_code == 202
    doc_id = up.json()["results"][0]["document_id"]

    st = client.get(f"/documents/{doc_id}/status", headers=auth_headers).json()
    assert st["status"] == "failed"
    assert "timeout" in (st["error"] or "").lower()

    # Restore working LLM and reprocess after fail
    monkeypatch.setattr(worker_mod, "get_llm_client", lambda _cfg: FakeLlmClient())
    rep = client.post(f"/documents/{doc_id}/reprocess", headers=auth_headers)
    assert rep.status_code == 200
    assert rep.json()["status"] == "completed"


def test_ocr_crash_marks_document_failed(
    client: TestClient, auth_headers: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    class CrashingOcr(OcrEngine):
        def recognize(self, image, timeout_sec: int = 60):  # type: ignore[override]
            raise RuntimeError("OCR engine segfaulted")

    import app.worker as worker_mod

    monkeypatch.setattr(worker_mod, "get_ocr_engine", lambda _pref: CrashingOcr())

    up = client.post(
        "/documents",
        files=[("files", ("crash.png", make_minimal_png(), "image/png"))],
        headers=auth_headers,
    )
    assert up.status_code == 202
    doc_id = up.json()["results"][0]["document_id"]
    st = client.get(f"/documents/{doc_id}/status", headers=auth_headers).json()
    assert st["status"] == "failed"
    assert "OCR engine segfaulted" in (st["error"] or "")

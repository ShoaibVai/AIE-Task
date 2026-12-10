"""Regression tests for OCR efficiency, neural preprocessing, span confidence, incremental cross-check, and cascade escalation."""

from __future__ import annotations

import datetime as dt
from decimal import Decimal
from typing import Any

import numpy as np
import pytest

import app.ocr as ocr_mod
import app.worker as worker_mod
from app.config import Settings, get_settings
from app.crosscheck import run_cross_checks_all, run_cross_checks_for_document
from app.db import get_session_factory
from app.grounding import ground_extraction
from app.llm import OllamaLlmClient, _choose_num_ctx
from app.models import CrossCheck, Document, Invoice, Page, SpreadsheetRow
from app.ocr import RapidOcrEngine, TesseractOcrEngine, get_ocr_engine, preprocess_image_for_ocr


def test_tesseract_single_pass_and_words(monkeypatch: pytest.MonkeyPatch) -> None:
    import pytesseract

    def _fail_image_to_string(*_a: Any, **_kw: Any) -> str:
        raise AssertionError("image_to_string should not be called twice")

    def _fake_image_to_data(*_a: Any, **_kw: Any) -> dict[str, list[Any]]:
        return {
            "text": ["Invoice", "INV-100", "Total", "42.50"],
            "conf": ["98", "96", "95", "45"],
            "block_num": [1, 1, 1, 1],
            "par_num": [1, 1, 1, 1],
            "line_num": [1, 1, 2, 2],
        }

    monkeypatch.setattr(pytesseract, "image_to_string", _fail_image_to_string)
    monkeypatch.setattr(pytesseract, "image_to_data", _fake_image_to_data)

    eng = TesseractOcrEngine()
    res = eng.recognize(np.full((40, 120), 255, dtype=np.uint8))
    assert res.text == "Invoice INV-100\nTotal 42.50"
    assert len(res.words) == 4
    assert res.words[3] == ("42.50", 0.45)


def test_preprocess_neural_vs_tesseract() -> None:
    # Anti-aliased gradient image
    img = np.tile(np.linspace(60, 240, 160, dtype=np.uint8), (80, 1))
    rgb = np.stack([img, img, img], axis=-1)

    neural_out = preprocess_image_for_ocr(rgb, upscale=False, mode="neural")
    tess_out = preprocess_image_for_ocr(rgb, upscale=False, mode="tesseract")

    # Neural mode preserves mid-tone anti-aliasing; Tesseract mode binarizes to {0, 255}
    unique_neural = set(np.unique(neural_out).tolist())
    unique_tess = set(np.unique(tess_out).tolist())
    assert len(unique_neural) > 2
    assert unique_tess.issubset({0, 255})


def test_rapidocr_engine_and_factory(monkeypatch: pytest.MonkeyPatch) -> None:
    eng = RapidOcrEngine()
    img = np.full((64, 160, 3), 255, dtype=np.uint8)
    res = eng.recognize(img)
    assert res.text == ""
    assert res.confidence == 0.0

    monkeypatch.setattr(ocr_mod, "_cached_engine", None)
    monkeypatch.setattr(ocr_mod, "_cached_preferred", None)
    selected = get_ocr_engine("rapidocr")
    assert isinstance(selected, RapidOcrEngine)
    monkeypatch.setattr(ocr_mod, "_cached_engine", None)
    monkeypatch.setattr(ocr_mod, "_cached_preferred", None)
    paddle_selected = get_ocr_engine("paddle")
    assert isinstance(paddle_selected, (ocr_mod.PaddleOcrEngine, RapidOcrEngine))
    monkeypatch.setattr(ocr_mod, "_cached_engine", None)
    monkeypatch.setattr(ocr_mod, "_cached_preferred", None)


def test_span_ocr_confidence_localizes_low_conf_word() -> None:
    page = Page(
        document_id="doc-1",
        page_no=1,
        text="Invoice Number: INV-2026-0001\nTotal: 199.99",
        ocr_used=True,
        ocr_confidence=0.90,
        ocr_words=[
            {"t": "Invoice", "c": 0.99},
            {"t": "Number:", "c": 0.98},
            {"t": "INV-2026-0001", "c": 0.97},
            {"t": "Total:", "c": 0.95},
            {"t": "199.99", "c": 0.42},
        ],
    )
    raw = {
        "invoice_number": "INV-2026-0001",
        "invoice_date": None,
        "supplier_name": None,
        "customer_name": None,
        "subtotal": None,
        "tax": None,
        "total": "199.99",
        "currency": None,
        "line_items": [],
    }
    grounded = ground_extraction(raw, [page])
    assert grounded["confidence"]["invoice_number"] == 0.97
    assert grounded["confidence"]["total"] == 0.42


def test_incremental_crosscheck_matches_full(test_env: Any) -> None:
    cfg = get_settings()
    db_session = get_session_factory()()
    try:
        d1 = Document(
            id="d1",
            filename="inv1.pdf",
            stored_path="inv1.pdf",
            mime_type="application/pdf",
            file_type="pdf",
            file_hash="h1",
            file_size=10,
            status="completed",
            stage="completed",
        )
        d2 = Document(
            id="d2",
            filename="sheet.csv",
            stored_path="sheet.csv",
            mime_type="text/csv",
            file_type="csv",
            file_hash="h2",
            file_size=10,
            status="completed",
            stage="completed",
        )
        db_session.add_all([d1, d2])
        db_session.flush()

        inv = Invoice(
            id="inv1",
            document_id="d1",
            doc_kind="invoice",
            segment_start_page=1,
            segment_end_page=1,
            invoice_number="INV-1",
            invoice_date=dt.date(2026, 1, 10),
            supplier_name="Acme Corp",
            total=Decimal("100.00"),
        )
        row = SpreadsheetRow(
            id="row1",
            document_id="d2",
            sheet_name="csv",
            row_index=2,
            invoice_number="INV-1",
            supplier="Acme Corp",
            invoice_date=dt.date(2026, 1, 10),
            total=Decimal("100.00"),
        )
        db_session.add_all([inv, row])
        db_session.commit()

        run_cross_checks_for_document(db_session, "d1", cfg)
        inc_rows = [
            (c.pair_type, c.status, c.match_key)
            for c in db_session.query(CrossCheck).all()
        ]

        run_cross_checks_all(db_session, cfg)
        full_rows = [
            (c.pair_type, c.status, c.match_key)
            for c in db_session.query(CrossCheck).all()
        ]
        assert sorted(inc_rows) == sorted(full_rows)
    finally:
        db_session.close()


def test_llm_dynamic_num_ctx_and_embed_batch(monkeypatch: pytest.MonkeyPatch) -> None:
    assert _choose_num_ctx([{"role": "user", "content": "short"}]) == 2048
    assert _choose_num_ctx([{"role": "user", "content": "x" * 5000}]) == 4096
    assert _choose_num_ctx([{"role": "user", "content": "x" * 12000}]) == 8192

    client = OllamaLlmClient(Settings(llm_mode="ollama"))
    calls: list[dict[str, Any]] = []

    class _Resp:
        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict[str, Any]:
            return {"embeddings": [[0.1, 0.2], [0.3, 0.4]]}

    def _fake_post(path: str, json: dict[str, Any], timeout: float) -> _Resp:
        calls.append({"path": path, "json": json, "timeout": timeout})
        return _Resp()

    monkeypatch.setattr(client._client, "post", _fake_post)
    out = client.embed_batch(["page one", "page two"])
    assert len(calls) == 1
    assert calls[0]["path"] == "/api/embed"
    assert len(out) == 2
    assert len(out[0]) == 768
    assert out[0][0] == 0.1


def test_worker_cascade_skips_when_clean_and_escalates_on_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Verify _validation_score prefers fewer errors then higher confidence
    from app.validation import ValidationIssue

    s_clean = worker_mod._validation_score([], {"invoice_number": 0.9, "invoice_date": 0.9, "supplier_name": 0.9, "total": 0.9})
    s_err = worker_mod._validation_score(
        [ValidationIssue(rule="V5", severity="error", field="total", message="bad")],
        {"invoice_number": 0.9, "invoice_date": 0.9, "supplier_name": 0.9, "total": 0.9},
    )
    assert s_clean < s_err
    # Escalation candidate with 0 line items must NOT beat a candidate with line items just by silencing V4
    assert worker_mod._is_better_candidate(s_clean, s_err, orig_item_count=3, alt_item_count=0) is False
    assert worker_mod._is_better_candidate(s_clean, s_err, orig_item_count=3, alt_item_count=4) is True

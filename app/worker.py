"""Celery worker configuration and document processing pipeline skeleton."""

from __future__ import annotations

import time
from typing import Any

from celery import Celery
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.crosscheck import run_cross_checks_all
from app.db import get_session_factory
from app.grounding import ground_extraction
from app.llm import TransientLlmError, get_llm_client
from app.models import Document, Invoice, LineItem, Page, ProcessingHistory
from app.ocr import get_ocr_engine
from app.pipelines import (
    PermanentPipelineError,
    parse_image_document,
    parse_pdf_document,
    parse_spreadsheet_document,
)
from app.segmentation import segment_pages
from app.validation import persist_validation

settings = get_settings()

celery_app = Celery(
    "doc_intel",
    broker=settings.redis_url,
    backend=settings.redis_url,
)

celery_app.conf.update(
    task_always_eager=settings.celery_task_always_eager,
    task_eager_propagates=False,
    task_default_queue="default",
    task_routes={
        "app.worker.run_ocr_page": {"queue": "ocr"},
        "app.worker.run_llm_stage": {"queue": "llm"},
    },
    broker_connection_retry_on_startup=True,
)


class PermanentProcessingError(Exception):
    """Non-retryable document error (corrupt, password-protected, oversize, etc.)."""


class TransientProcessingError(Exception):
    """Retryable error (network timeout, temporary service unavailability)."""


def record_history(
    db: Session,
    document_id: str,
    stage: str,
    status: str,
    duration_ms: int,
    attempt: int = 1,
    error: str | None = None,
) -> None:
    entry = ProcessingHistory(
        document_id=document_id,
        stage=stage,
        status=status,
        duration_ms=duration_ms,
        attempt=attempt,
        error=error,
    )
    db.add(entry)
    db.commit()


def _extract_segment_chunked(pages: list[Page], llm: Any, max_chars: int = 20_000) -> dict[str, Any]:
    """Join pages with --- PAGE n --- markers; chunk if over ~6k tokens (~20k chars)."""
    chunks: list[list[Page]] = []
    cur: list[Page] = []
    cur_len = 0
    for p in pages:
        part_len = len(p.text) + 32
        if cur and cur_len + part_len > max_chars:
            chunks.append(cur)
            cur = [p]
            cur_len = part_len
        else:
            cur.append(p)
            cur_len += part_len
    if cur:
        chunks.append(cur)

    merged: dict[str, Any] = {}
    all_items: list[dict[str, Any]] = []
    seen_items: set[tuple[str, str]] = set()
    for ch in chunks:
        joined = "\n".join(f"--- PAGE {p.page_no} ---\n{p.text}" for p in ch)
        res = llm.extract_invoice(joined)
        for k in (
            "invoice_number",
            "invoice_date",
            "supplier_name",
            "customer_name",
            "subtotal",
            "tax",
            "total",
            "currency",
        ):
            if not merged.get(k) and res.get(k) is not None:
                merged[k] = res[k]
        for li in res.get("line_items") or []:
            key = (str(li.get("description", "")), str(li.get("amount", "")))
            if key not in seen_items:
                seen_items.add(key)
                all_items.append(li)
    merged["line_items"] = all_items
    return merged


@celery_app.task(
    name="app.worker.process_document",
    bind=True,
    max_retries=3,
    default_retry_delay=10,
)
def process_document(self: Any, document_id: str) -> dict[str, Any]:
    """Entrypoint task for processing an uploaded document."""
    cfg = get_settings()
    session_factory = get_session_factory()
    db = session_factory()
    attempt = (self.request.retries or 0) + 1
    t0 = time.perf_counter()

    try:
        doc = db.get(Document, document_id)
        if doc is None:
            return {"status": "not_found"}

        if doc.status == "completed" and doc.stage == "completed":
            return {"status": "already_completed"}

        doc.status = "processing"
        db.commit()

        # Stage 1: Parse (PDF / Image / Spreadsheet)
        if doc.stage in ("uploaded", "failed"):
            stage_t0 = time.perf_counter()
            try:
                if doc.file_type == "pdf":
                    parse_pdf_document(doc, db, cfg, get_ocr_engine(cfg.ocr_engine))
                elif doc.file_type in ("jpeg", "png", "tiff"):
                    parse_image_document(doc, db, cfg, get_ocr_engine(cfg.ocr_engine))
                elif doc.file_type in ("xlsx", "xls", "csv"):
                    parse_spreadsheet_document(doc, db, cfg)
                else:
                    raise PermanentProcessingError(f"Unsupported file_type: {doc.file_type}")
            except PermanentPipelineError as exc:
                raise PermanentProcessingError(str(exc)) from exc

            doc.stage = "parsed"
            db.commit()
            record_history(
                db,
                document_id,
                "parsed",
                "ok",
                int((time.perf_counter() - stage_t0) * 1000),
                attempt=attempt,
            )

        # Stage 2: Segment + Extract + Ground + Validate (for non-spreadsheet docs)
        if doc.stage == "parsed" and doc.file_type not in ("xlsx", "xls", "csv"):
            stage_t0 = time.perf_counter()
            llm = get_llm_client(cfg)
            pages = list(
                db.scalars(
                    select(Page).where(Page.document_id == doc.id).order_by(Page.page_no)
                ).all()
            )
            segments = segment_pages(pages, llm)
            doc.stage = "segmented"
            db.commit()
            record_history(
                db,
                document_id,
                "segmented",
                "ok",
                int((time.perf_counter() - stage_t0) * 1000),
                attempt=attempt,
            )

            ext_t0 = time.perf_counter()
            any_review = False
            for seg in segments:
                if seg.doc_kind not in ("invoice", "receipt"):
                    continue
                try:
                    raw_llm = _extract_segment_chunked(seg.pages, llm)
                except TransientLlmError as exc:
                    raise TransientProcessingError(str(exc)) from exc

                grounded = ground_extraction(raw_llm, seg.pages)

                existing_inv = db.scalars(
                    select(Invoice).where(
                        Invoice.document_id == doc.id,
                        Invoice.segment_start_page == seg.start_page,
                    )
                ).first()

                if existing_inv is not None:
                    inv = existing_inv
                    inv.doc_kind = seg.doc_kind
                    inv.segment_end_page = seg.end_page
                    inv.invoice_number = grounded["invoice_number"]
                    inv.invoice_date = grounded["invoice_date"]
                    inv.supplier_name = grounded["supplier_name"]
                    inv.customer_name = grounded["customer_name"]
                    inv.subtotal = grounded["subtotal"]
                    inv.tax = grounded["tax"]
                    inv.total = grounded["total"]
                    inv.currency = grounded["currency"]
                    inv.fields = grounded["fields"]
                    inv.confidence = grounded["confidence"]
                    inv.raw_llm = raw_llm
                    inv.warnings = grounded["warnings"]
                    # Re-apply manual overrides so edits survive reprocess
                    if inv.overrides:
                        updated_fields = dict(inv.fields)
                        for k, ovr_val in inv.overrides.items():
                            f_entry = dict(updated_fields.get(k) or {})
                            f_entry["value"] = ovr_val
                            f_entry["manually_corrected"] = True
                            updated_fields[k] = f_entry
                        inv.fields = updated_fields
                    db.query(LineItem).filter(LineItem.invoice_id == inv.id).delete()
                else:
                    inv = Invoice(
                        document_id=doc.id,
                        doc_kind=seg.doc_kind,
                        segment_start_page=seg.start_page,
                        segment_end_page=seg.end_page,
                        invoice_number=grounded["invoice_number"],
                        invoice_date=grounded["invoice_date"],
                        supplier_name=grounded["supplier_name"],
                        customer_name=grounded["customer_name"],
                        subtotal=grounded["subtotal"],
                        tax=grounded["tax"],
                        total=grounded["total"],
                        currency=grounded["currency"],
                        fields=grounded["fields"],
                        confidence=grounded["confidence"],
                        overrides={},
                        raw_llm=raw_llm,
                        warnings=grounded["warnings"],
                    )
                    db.add(inv)
                    db.flush()

                for idx, li in enumerate(grounded["line_items"], start=1):
                    db.add(
                        LineItem(
                            invoice_id=inv.id,
                            line_no=idx,
                            description=li["description"],
                            quantity=li["quantity"],
                            unit_price=li["unit_price"],
                            amount=li["amount"],
                        )
                    )
                db.commit()
                db.refresh(inv)
                if persist_validation(inv, db, cfg):
                    any_review = True

            doc.needs_review = any_review
            doc.stage = "validated"
            db.commit()
            record_history(
                db,
                document_id,
                "validated",
                "ok",
                int((time.perf_counter() - ext_t0) * 1000),
                attempt=attempt,
            )

        # Stage 3: Embeddings for semantic search
        if doc.stage == "validated" and doc.file_type not in ("xlsx", "xls", "csv"):
            emb_t0 = time.perf_counter()
            llm = get_llm_client(cfg)
            pages = list(
                db.scalars(
                    select(Page).where(Page.document_id == doc.id).order_by(Page.page_no)
                ).all()
            )
            try:
                for p in pages:
                    if p.text.strip():
                        p.embedding = llm.embed(p.text, is_query=False)
                doc.stage = "embedded"
                db.commit()
                record_history(
                    db,
                    document_id,
                    "embedded",
                    "ok",
                    int((time.perf_counter() - emb_t0) * 1000),
                    attempt=attempt,
                )
            except TransientLlmError as exc:
                raise TransientProcessingError(str(exc)) from exc

        # Stage 4: Auto cross-verification against existing data
        if doc.stage in ("parsed", "embedded"):
            cc_t0 = time.perf_counter()
            run_cross_checks_all(db, cfg)
            doc.stage = "cross_checked"
            db.commit()
            record_history(
                db,
                document_id,
                "cross_checked",
                "ok",
                int((time.perf_counter() - cc_t0) * 1000),
                attempt=attempt,
            )

        doc.status = "completed"
        doc.stage = "completed"
        db.commit()
        return {"status": "completed", "document_id": document_id}

    except PermanentProcessingError as exc:
        elapsed_ms = int((time.perf_counter() - t0) * 1000)
        doc = db.get(Document, document_id)
        if doc is not None:
            doc.status = "failed"
            doc.error = str(exc)
            db.commit()
        record_history(db, document_id, "failed", "error", elapsed_ms, attempt=attempt, error=str(exc))
        return {"status": "failed", "error": str(exc)}

    except TransientProcessingError as exc:
        elapsed_ms = int((time.perf_counter() - t0) * 1000)
        record_history(
            db, document_id, "retry", "error", elapsed_ms, attempt=attempt, error=str(exc)
        )
        backoffs = [10, 60, 300]
        delay = backoffs[min(self.request.retries or 0, len(backoffs) - 1)]
        if (self.request.retries or 0) < 3 and not cfg.celery_task_always_eager:
            raise self.retry(exc=exc, countdown=delay) from exc
        doc = db.get(Document, document_id)
        if doc is not None:
            doc.status = "failed"
            doc.error = str(exc)
            db.commit()
        return {"status": "failed", "error": str(exc)}

    except Exception as exc:
        elapsed_ms = int((time.perf_counter() - t0) * 1000)
        doc = db.get(Document, document_id)
        if doc is not None:
            doc.status = "failed"
            doc.error = str(exc)
            db.commit()
        record_history(db, document_id, "failed", "error", elapsed_ms, attempt=attempt, error=str(exc))
        return {"status": "failed", "error": str(exc)}

    finally:
        db.close()

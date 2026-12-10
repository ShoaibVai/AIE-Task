"""Celery worker configuration and document processing pipeline skeleton."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any, Literal

import fitz
import numpy as np
from celery import Celery
from PIL import Image, ImageSequence
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.crosscheck import run_cross_checks_for_document
from app.db import get_session_factory
from app.grounding import ground_extraction
from app.llm import TransientLlmError, get_llm_client
from app.models import Document, Invoice, LineItem, Page, ProcessingHistory
from app.ocr import TesseractOcrEngine, get_ocr_engine, preprocess_image_for_ocr
from app.pipelines import (
    PermanentPipelineError,
    parse_image_document,
    parse_pdf_document,
    parse_spreadsheet_document,
)
from app.segmentation import segment_pages
from app.validation import persist_validation, run_validation_rules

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
    multi_chunk = len(chunks) > 1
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
        chunk_keys: list[tuple[str, str]] = []
        for li in res.get("line_items") or []:
            key = (str(li.get("description", "")), str(li.get("amount", "")))
            if not multi_chunk or key not in seen_items:
                all_items.append(li)
                chunk_keys.append(key)
        seen_items.update(chunk_keys)
    merged["line_items"] = all_items
    return merged


def _validation_score(
    issues: list[Any], confidence: dict[str, Any]
) -> tuple[int, int, float]:
    """Lower tuple is better: (error_count, warning_count, -mean_required_conf)."""
    errors = sum(1 for i in issues if i.severity == "error")
    warnings = sum(1 for i in issues if i.severity == "warning")
    req_confs = [
        float(confidence.get(f, 0.0))
        for f in ("invoice_number", "invoice_date", "supplier_name", "total")
    ]
    mean_conf = sum(req_confs) / len(req_confs) if req_confs else 0.0
    return (errors, warnings, -mean_conf)


def _is_better_candidate(
    alt_score: tuple[int, int, float],
    cur_score: tuple[int, int, float],
    orig_item_count: int,
    alt_item_count: int,
) -> bool:
    """Reject candidates that silence V4 by dropping all previously extracted line items."""
    if orig_item_count > 0 and alt_item_count == 0:
        return False
    return alt_score < cur_score


def _reocr_pages_variant(
    doc: Document, seg_pages: list[Page], cfg: Settings
) -> list[Page]:
    """Re-OCR only OCR'd pages in a failing segment using Tier 3 engine or CLAHE variant."""
    engine_name = cfg.ocr_escalation_engine.strip() or cfg.ocr_engine
    ocr_engine = get_ocr_engine(engine_name)
    ocr_mode: Literal["tesseract", "neural"] = (
        "tesseract" if isinstance(ocr_engine, TesseractOcrEngine) else "neural"
    )
    variant = "default" if cfg.ocr_escalation_engine.strip() else "clahe"
    path = Path(doc.stored_path)

    page_map: dict[int, Page] = {}
    if doc.file_type == "pdf":
        pdf = fitz.open(str(path))
        try:
            matrix = fitz.Matrix(200.0 / 72.0, 200.0 / 72.0)
            for p in seg_pages:
                if not p.ocr_used:
                    page_map[p.page_no] = p
                    continue
                pix = pdf[p.page_no - 1].get_pixmap(matrix=matrix, colorspace=fitz.csGRAY, alpha=False)
                img = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width)
                pre = preprocess_image_for_ocr(img, upscale=True, mode=ocr_mode, variant=variant)
                res = ocr_engine.recognize(pre, timeout_sec=cfg.ocr_timeout_sec)
                words_payload = [{"t": w, "c": c} for w, c in res.words] if res.words else None
                page_map[p.page_no] = Page(
                    document_id=p.document_id,
                    page_no=p.page_no,
                    text=res.text,
                    ocr_used=True,
                    ocr_confidence=res.confidence,
                    ocr_words=words_payload,
                )
        finally:
            pdf.close()
    elif doc.file_type in ("jpeg", "png", "tiff"):
        img_pil = Image.open(path)
        try:
            frames = [frame.copy() for frame in ImageSequence.Iterator(img_pil)]
        finally:
            img_pil.close()
        for p in seg_pages:
            if not p.ocr_used or p.page_no - 1 >= len(frames):
                page_map[p.page_no] = p
                continue
            arr = np.array(frames[p.page_no - 1].convert("RGB"))
            pre = preprocess_image_for_ocr(arr, upscale=True, mode=ocr_mode, variant=variant)
            res = ocr_engine.recognize(pre, timeout_sec=cfg.ocr_timeout_sec)
            words_payload = [{"t": w, "c": c} for w, c in res.words] if res.words else None
            page_map[p.page_no] = Page(
                document_id=p.document_id,
                page_no=p.page_no,
                text=res.text,
                ocr_used=True,
                ocr_confidence=res.confidence,
                ocr_words=words_payload,
            )
    else:
        return seg_pages

    return [page_map.get(p.page_no, p) for p in seg_pages]


def _apply_grounded_to_invoice(
    inv: Invoice,
    grounded: dict[str, Any],
    raw_llm: dict[str, Any],
    db: Session,
) -> None:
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
    if inv.overrides:
        updated_fields = dict(inv.fields)
        for k, ovr_val in inv.overrides.items():
            f_entry = dict(updated_fields.get(k) or {})
            f_entry["value"] = ovr_val
            f_entry["manually_corrected"] = True
            updated_fields[k] = f_entry
        inv.fields = updated_fields
    db.query(LineItem).filter(LineItem.invoice_id == inv.id).delete()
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


def _score_candidate(
    grounded: dict[str, Any],
    base_inv: Invoice,
    db: Session,
    cfg: Settings,
) -> tuple[int, int, float]:
    cand = Invoice(
        document_id=base_inv.document_id,
        doc_kind=base_inv.doc_kind,
        segment_start_page=base_inv.segment_start_page,
        segment_end_page=base_inv.segment_end_page,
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
        overrides=base_inv.overrides or {},
        warnings=grounded["warnings"],
        line_items=[
            LineItem(
                invoice_id=base_inv.id,
                line_no=idx,
                description=li["description"],
                quantity=li["quantity"],
                unit_price=li["unit_price"],
                amount=li["amount"],
            )
            for idx, li in enumerate(grounded["line_items"], start=1)
        ],
    )
    issues, _ = run_validation_rules(cand, db, cfg)
    return _validation_score(issues, grounded["confidence"])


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
        # A transient failure during extraction leaves stage="segmented" (committed
        # before the LLM call); re-run this stage on retry instead of skipping it.
        if doc.stage in ("parsed", "segmented") and doc.file_type not in ("xlsx", "xls", "csv"):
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
                needs_rev = persist_validation(inv, db, cfg)

                # Tier 3 validation-gated escalation (at most 1 retry per failing segment)
                if needs_rev and cfg.ocr_escalation_enabled:
                    cur_issues, _ = run_validation_rules(inv, db, cfg)
                    cur_score = _validation_score(cur_issues, inv.confidence or {})
                    if any(p.ocr_used for p in seg.pages):
                        try:
                            alt_pages = _reocr_pages_variant(doc, seg.pages, cfg)
                            alt_raw = _extract_segment_chunked(alt_pages, llm)
                            alt_grounded = ground_extraction(alt_raw, alt_pages)
                            alt_score = _score_candidate(alt_grounded, inv, db, cfg)
                            if _is_better_candidate(
                                alt_score,
                                cur_score,
                                len(inv.line_items),
                                len(alt_grounded["line_items"]),
                            ):
                                for orig_p, alt_p in zip(seg.pages, alt_pages, strict=False):
                                    if orig_p.ocr_used:
                                        orig_p.text = alt_p.text
                                        orig_p.ocr_confidence = alt_p.ocr_confidence
                                        orig_p.ocr_words = alt_p.ocr_words
                                _apply_grounded_to_invoice(inv, alt_grounded, alt_raw, db)
                                needs_rev = persist_validation(inv, db, cfg)
                                cur_issues, _ = run_validation_rules(inv, db, cfg)
                                cur_score = alt_score
                                raw_llm = alt_raw
                        except Exception:
                            pass

                    if (
                        needs_rev
                        and cfg.llm_mode == "ollama"
                        and all(p.ocr_confidence >= 0.90 for p in seg.pages)
                        and any(i.rule in ("V4", "V5") for i in cur_issues)
                    ):
                        try:
                            joined_txt = "\n".join(
                                f"--- PAGE {p.page_no} ---\n{p.text}" for p in seg.pages
                            )
                            rep_raw = llm.repair_invoice(
                                joined_txt,
                                raw_llm,
                                [f"{i.rule}: {i.message}" for i in cur_issues],
                            )
                            rep_grounded = ground_extraction(rep_raw, seg.pages)
                            rep_score = _score_candidate(rep_grounded, inv, db, cfg)
                            if _is_better_candidate(
                                rep_score,
                                cur_score,
                                len(inv.line_items),
                                len(rep_grounded["line_items"]),
                            ):
                                _apply_grounded_to_invoice(inv, rep_grounded, rep_raw, db)
                                needs_rev = persist_validation(inv, db, cfg)
                        except TransientLlmError:
                            pass

                if needs_rev:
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
                non_empty_pages = [p for p in pages if p.text.strip()]
                if non_empty_pages:
                    embs = llm.embed_batch(
                        [p.text for p in non_empty_pages], is_query=False
                    )
                    for p, emb in zip(non_empty_pages, embs, strict=False):
                        p.embedding = emb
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
            run_cross_checks_for_document(db, doc.id, cfg)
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

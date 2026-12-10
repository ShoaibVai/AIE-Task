"""FastAPI application entrypoint and Phase 1 API endpoints."""

from __future__ import annotations

import math
import urllib.request
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path
from typing import Any

import redis as redis_lib
from fastapi import Depends, FastAPI, File, HTTPException, Query, Request, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session, selectinload

from app.config import Settings, get_settings
from app.crosscheck import run_cross_checks_all
from app.db import Base, get_db, get_engine
from app.ingestion import stream_and_register_upload
from app.models import Correction, CrossCheck, Document, Invoice, ProcessingHistory, SpreadsheetRow
from app.schemas import (
    BatchStatusResponse,
    CorrectionOut,
    CrossCheckOut,
    DocumentListResponse,
    DocumentResultResponse,
    DocumentStatusResponse,
    DocumentSummary,
    InvoiceOut,
    InvoicePatchRequest,
    LineItemOut,
    ProcessingHistoryItem,
    SpreadsheetRowOut,
    UploadFileResult,
    UploadResponse,
    ValidationErrorOut,
)
from app.search import search_documents
from app.security import require_api_key, require_upload_rate_limit
from app.validation import effective_invoice_values, persist_validation
from app.worker import process_document


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    Path(settings.upload_dir).mkdir(parents=True, exist_ok=True)
    Base.metadata.create_all(bind=get_engine())
    yield


app = FastAPI(title="Document Intelligence System", version="0.1.0", lifespan=lifespan)

_settings = get_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=_settings.cors_origin_list,
    allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(HTTPException)
async def http_exception_handler(_request: Request, exc: HTTPException) -> JSONResponse:
    if isinstance(exc.detail, dict) and "code" in exc.detail:
        payload = {"error": exc.detail}
    else:
        payload = {
            "error": {
                "code": f"HTTP_{exc.status_code}",
                "message": str(exc.detail),
                "details": None,
            }
        }
    return JSONResponse(status_code=exc.status_code, content=payload)


@app.get("/health")
def health(db: Session = Depends(get_db), settings: Settings = Depends(get_settings)) -> dict[str, Any]:
    db_ok = False
    redis_ok = False
    ollama_ok = False

    try:
        db.execute(text("SELECT 1"))
        db_ok = True
    except Exception:
        db_ok = False

    try:
        r = redis_lib.from_url(settings.redis_url, socket_connect_timeout=1)
        redis_ok = bool(r.ping())
    except Exception:
        redis_ok = False

    try:
        with urllib.request.urlopen(f"{settings.ollama_url.rstrip('/')}/api/tags", timeout=1) as resp:
            ollama_ok = resp.status == 200
    except Exception:
        ollama_ok = False

    overall = "ok" if db_ok else "degraded"
    return {
        "status": overall,
        "services": {
            "db": "ok" if db_ok else "unavailable",
            "redis": "ok" if redis_ok else "unavailable",
            "ollama": "ok" if ollama_ok else "unavailable",
        },
    }


@app.get("/metrics")
def metrics(
    _api_key: str = Depends(require_api_key),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    doc_counts = dict(
        db.execute(select(Document.status, func.count(Document.id)).group_by(Document.status)).all()
    )
    history_rows = db.scalars(select(ProcessingHistory)).all()
    by_stage: dict[str, list[int]] = {}
    for row in history_rows:
        by_stage.setdefault(row.stage, []).append(row.duration_ms)

    stage_stats: dict[str, dict[str, float | int]] = {}
    for stage, durations in by_stage.items():
        sorted_d = sorted(durations)
        n = len(sorted_d)
        p95_idx = min(n - 1, max(0, math.ceil(0.95 * n) - 1))
        stage_stats[stage] = {
            "count": n,
            "avg_ms": round(sum(sorted_d) / n, 2),
            "p95_ms": sorted_d[p95_idx],
        }

    return {
        "documents": {
            "total": sum(doc_counts.values()),
            "by_status": doc_counts,
        },
        "stages": stage_stats,
    }


@app.post("/documents", status_code=status.HTTP_202_ACCEPTED, response_model=UploadResponse)
async def upload_documents(
    files: list[UploadFile] = File(...),
    _api_key: str = Depends(require_upload_rate_limit),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> UploadResponse:
    if not files:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": "NO_FILES", "message": "At least one file is required", "details": None},
        )
    if len(files) > settings.max_upload_files:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "code": "TOO_MANY_FILES",
                "message": f"Maximum {settings.max_upload_files} files per request",
                "details": None,
            },
        )

    results: list[UploadFileResult] = []
    for upload in files:
        filename = Path(upload.filename or "unnamed").name[:512]
        doc, duplicate_of, error_code = await stream_and_register_upload(upload, db, settings)
        if error_code is not None:
            results.append(
                UploadFileResult(
                    filename=filename,
                    document_id=None,
                    status="rejected",
                    error_code=error_code,
                    duplicate_of=None,
                )
            )
        elif duplicate_of is not None and doc is not None:
            results.append(
                UploadFileResult(
                    filename=filename,
                    document_id=doc.id,
                    status=doc.status,
                    error_code=None,
                    duplicate_of=duplicate_of,
                )
            )
        elif doc is not None:
            process_document.delay(doc.id)
            db.refresh(doc)
            results.append(
                UploadFileResult(
                    filename=filename,
                    document_id=doc.id,
                    status=doc.status,
                    error_code=None,
                    duplicate_of=None,
                )
            )

    return UploadResponse(results=results)


@app.get("/documents", response_model=DocumentListResponse)
def list_documents(
    supplier: str | None = None,
    invoice_number: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    status_filter: str | None = Query(default=None, alias="status"),
    total_min: float | None = None,
    total_max: float | None = None,
    needs_review: bool | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=200),
    _api_key: str = Depends(require_api_key),
    db: Session = Depends(get_db),
) -> DocumentListResponse:
    stmt = select(Document)
    if status_filter:
        stmt = stmt.where(Document.status == status_filter)
    if needs_review is not None:
        stmt = stmt.where(Document.needs_review == needs_review)

    if any(x is not None for x in (supplier, invoice_number, date_from, date_to, total_min, total_max)):
        inv_sub = select(Invoice.document_id)
        if supplier:
            inv_sub = inv_sub.where(Invoice.supplier_name.ilike(f"%{supplier}%"))
        if invoice_number:
            inv_sub = inv_sub.where(Invoice.invoice_number == invoice_number)
        if date_from:
            inv_sub = inv_sub.where(Invoice.invoice_date >= date_from)
        if date_to:
            inv_sub = inv_sub.where(Invoice.invoice_date <= date_to)
        if total_min is not None:
            inv_sub = inv_sub.where(Invoice.total >= total_min)
        if total_max is not None:
            inv_sub = inv_sub.where(Invoice.total <= total_max)
        stmt = stmt.where(Document.id.in_(inv_sub))

    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    docs = db.scalars(
        stmt.order_by(Document.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
    ).all()

    return DocumentListResponse(
        items=[DocumentSummary.model_validate(d) for d in docs],
        total=total,
        page=page,
        page_size=page_size,
    )


@app.get("/documents/status", response_model=BatchStatusResponse)
def batch_document_status(
    ids: str = Query(..., description="Comma-separated document IDs"),
    _api_key: str = Depends(require_api_key),
    db: Session = Depends(get_db),
) -> BatchStatusResponse:
    id_list = [i.strip() for i in ids.split(",") if i.strip()]
    if not id_list:
        return BatchStatusResponse(items=[])
    docs = db.scalars(select(Document).where(Document.id.in_(id_list))).all()
    return BatchStatusResponse(
        items=[
            DocumentStatusResponse(
                id=d.id,
                filename=d.filename,
                status=d.status,
                stage=d.stage,
                needs_review=d.needs_review,
                pages_total=d.pages_total,
                pages_done=d.pages_done,
                error=d.error,
                updated_at=d.updated_at,
            )
            for d in docs
        ]
    )


@app.get("/documents/{document_id}/status", response_model=DocumentStatusResponse)
def document_status(
    document_id: str,
    _api_key: str = Depends(require_api_key),
    db: Session = Depends(get_db),
) -> DocumentStatusResponse:
    doc = db.get(Document, document_id)
    if doc is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "NOT_FOUND", "message": "Document not found", "details": None},
        )
    return DocumentStatusResponse(
        id=doc.id,
        filename=doc.filename,
        status=doc.status,
        stage=doc.stage,
        needs_review=doc.needs_review,
        pages_total=doc.pages_total,
        pages_done=doc.pages_done,
        error=doc.error,
        updated_at=doc.updated_at,
    )


def _money_str(val: Any) -> str | None:
    if val is None:
        return None
    return f"{val:.2f}" if hasattr(val, "__float__") else str(val)


def _invoice_to_out(inv: Invoice) -> InvoiceOut:
    eff = effective_invoice_values(inv)
    return InvoiceOut(
        id=inv.id,
        doc_kind=inv.doc_kind,
        segment_start_page=inv.segment_start_page,
        segment_end_page=inv.segment_end_page,
        invoice_number=eff["invoice_number"],
        invoice_date=eff["invoice_date"],
        supplier_name=eff["supplier_name"],
        customer_name=eff["customer_name"],
        subtotal=_money_str(eff["subtotal"]),
        tax=_money_str(eff["tax"]),
        total=_money_str(eff["total"]),
        currency=eff["currency"],
        fields=inv.fields,
        confidence=inv.confidence,
        overrides=inv.overrides,
        warnings=inv.warnings,
        needs_review=inv.needs_review,
        line_items=[
            LineItemOut(
                id=li.id,
                line_no=li.line_no,
                description=li.description,
                quantity=str(li.quantity) if li.quantity is not None else None,
                unit_price=_money_str(li.unit_price),
                amount=_money_str(li.amount),
            )
            for li in sorted(inv.line_items, key=lambda x: x.line_no)
        ],
        validation_errors=[ValidationErrorOut.model_validate(ve) for ve in inv.validation_errors],
        corrections=[CorrectionOut.model_validate(c) for c in inv.corrections],
    )


@app.get("/documents/{document_id}/result", response_model=DocumentResultResponse)
def document_result(
    document_id: str,
    _api_key: str = Depends(require_api_key),
    db: Session = Depends(get_db),
) -> DocumentResultResponse:
    doc = db.get(Document, document_id)
    if doc is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "NOT_FOUND", "message": "Document not found", "details": None},
        )
    if doc.status in ("queued", "processing"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": "PROCESSING_IN_PROGRESS",
                "message": f"Document is still {doc.status} (stage={doc.stage})",
                "details": {"status": doc.status, "stage": doc.stage},
            },
        )

    invoices = db.scalars(
        select(Invoice)
        .where(Invoice.document_id == document_id)
        .options(
            selectinload(Invoice.line_items),
            selectinload(Invoice.validation_errors),
            selectinload(Invoice.corrections),
        )
        .order_by(Invoice.segment_start_page)
    ).all()

    rows = db.scalars(
        select(SpreadsheetRow)
        .where(SpreadsheetRow.document_id == document_id)
        .order_by(SpreadsheetRow.sheet_name, SpreadsheetRow.row_index)
    ).all()

    history = db.scalars(
        select(ProcessingHistory)
        .where(ProcessingHistory.document_id == document_id)
        .order_by(ProcessingHistory.created_at)
    ).all()

    return DocumentResultResponse(
        document=DocumentSummary.model_validate(doc),
        invoices=[_invoice_to_out(inv) for inv in invoices],
        spreadsheet_rows=[
            SpreadsheetRowOut(
                id=r.id,
                sheet_name=r.sheet_name,
                row_index=r.row_index,
                invoice_number=r.invoice_number,
                supplier=r.supplier,
                invoice_date=r.invoice_date,
                total=_money_str(r.total),
                currency=r.currency,
                raw_json=r.raw_json,
            )
            for r in rows
        ],
        history=[ProcessingHistoryItem.model_validate(h) for h in history],
    )


@app.get("/documents/{document_id}/file")
def document_file(
    document_id: str,
    _api_key: str = Depends(require_api_key),
    db: Session = Depends(get_db),
) -> FileResponse:
    doc = db.get(Document, document_id)
    if doc is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "NOT_FOUND", "message": "Document not found", "details": None},
        )
    path = Path(doc.stored_path)
    if not path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "FILE_MISSING", "message": "Stored file not found", "details": None},
        )
    return FileResponse(path=path, media_type=doc.mime_type, filename=doc.filename)


PATCHABLE_INVOICE_FIELDS = (
    "invoice_number",
    "invoice_date",
    "supplier_name",
    "customer_name",
    "subtotal",
    "tax",
    "total",
    "currency",
)


@app.patch("/invoices/{invoice_id}", response_model=InvoiceOut)
def patch_invoice(
    invoice_id: str,
    payload: InvoicePatchRequest,
    _api_key: str = Depends(require_api_key),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> InvoiceOut:
    inv = db.scalars(
        select(Invoice)
        .where(Invoice.id == invoice_id)
        .options(
            selectinload(Invoice.line_items),
            selectinload(Invoice.validation_errors),
            selectinload(Invoice.corrections),
        )
    ).first()
    if inv is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "NOT_FOUND", "message": "Invoice not found", "details": None},
        )

    updates = payload.model_dump(exclude_unset=True, exclude={"corrected_by"})
    overrides = dict(inv.overrides or {})
    fields = dict(inv.fields or {})
    eff = effective_invoice_values(inv)

    for field_name, new_val in updates.items():
        if field_name not in PATCHABLE_INVOICE_FIELDS:
            continue
        old_val = eff.get(field_name)
        old_str = str(old_val) if old_val is not None else None
        new_str = str(new_val) if new_val is not None else None
        if old_str != new_str:
            db.add(
                Correction(
                    invoice_id=inv.id,
                    field=field_name,
                    old_value=old_str,
                    new_value=new_str,
                    corrected_by=payload.corrected_by,
                )
            )
        overrides[field_name] = new_val
        f_entry = dict(fields.get(field_name) or {})
        f_entry["value"] = new_val
        f_entry["manually_corrected"] = True
        fields[field_name] = f_entry

    inv.overrides = overrides
    inv.fields = fields
    db.commit()
    db.refresh(inv)

    persist_validation(inv, db, settings)
    doc = db.get(Document, inv.document_id)
    if doc is not None:
        all_invs = db.scalars(select(Invoice).where(Invoice.document_id == doc.id)).all()
        doc.needs_review = any(i.needs_review for i in all_invs)
        db.commit()

    inv_refreshed = db.scalars(
        select(Invoice)
        .where(Invoice.id == invoice_id)
        .options(
            selectinload(Invoice.line_items),
            selectinload(Invoice.validation_errors),
            selectinload(Invoice.corrections),
        )
    ).one()
    return _invoice_to_out(inv_refreshed)


@app.post("/documents/{document_id}/reprocess", response_model=DocumentStatusResponse)
def reprocess_document(
    document_id: str,
    discard_corrections: bool = Query(default=False),
    _api_key: str = Depends(require_api_key),
    db: Session = Depends(get_db),
) -> DocumentStatusResponse:
    doc = db.get(Document, document_id)
    if doc is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "NOT_FOUND", "message": "Document not found", "details": None},
        )
    if discard_corrections:
        invs = db.scalars(select(Invoice).where(Invoice.document_id == doc.id)).all()
        for inv in invs:
            inv.overrides = {}

    doc.status = "queued"
    doc.stage = "uploaded"
    doc.error = None
    doc.reprocess_count += 1
    db.commit()

    process_document.delay(doc.id)
    db.refresh(doc)
    return DocumentStatusResponse(
        id=doc.id,
        filename=doc.filename,
        status=doc.status,
        stage=doc.stage,
        needs_review=doc.needs_review,
        pages_total=doc.pages_total,
        pages_done=doc.pages_done,
        error=doc.error,
        updated_at=doc.updated_at,
    )


@app.get("/search")
def search(
    q: str = Query(..., min_length=1),
    semantic: bool = Query(default=False),
    supplier: str | None = None,
    invoice_number: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    status_filter: str | None = Query(default=None, alias="status"),
    total_min: float | None = None,
    total_max: float | None = None,
    _api_key: str = Depends(require_api_key),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    results = search_documents(
        db=db,
        settings=settings,
        q=q,
        semantic=semantic,
        supplier=supplier,
        invoice_number=invoice_number,
        date_from=date_from,
        date_to=date_to,
        status_filter=status_filter,
        total_min=total_min,
        total_max=total_max,
    )
    return {"query": q, "semantic": semantic, "items": results}


@app.get("/cross-checks")
def list_cross_checks(
    status_filter: str | None = Query(default=None, alias="status"),
    _api_key: str = Depends(require_api_key),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    stmt = select(CrossCheck)
    if status_filter:
        stmt = stmt.where(CrossCheck.status == status_filter)
    rows = db.scalars(stmt.order_by(CrossCheck.created_at.desc())).all()
    return {
        "items": [
            CrossCheckOut(
                id=r.id,
                pair_type=r.pair_type,
                left_document_id=r.left_document_id,
                left_invoice_id=r.left_invoice_id,
                right_document_id=r.right_document_id,
                right_invoice_id=r.right_invoice_id,
                right_row_id=r.right_row_id,
                match_key=r.match_key,
                status=r.status,
                diffs=r.diffs,
                created_at=r.created_at,
            )
            for r in rows
        ]
    }


@app.post("/cross-checks/run")
def trigger_cross_checks(
    _api_key: str = Depends(require_api_key),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    rows = run_cross_checks_all(db, settings)
    return {
        "count": len(rows),
        "matched": sum(1 for r in rows if r.status == "matched"),
        "mismatched": sum(1 for r in rows if r.status == "mismatched"),
        "unmatched": sum(1 for r in rows if r.status == "unmatched"),
    }

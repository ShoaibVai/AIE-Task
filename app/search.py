"""Keyword and semantic search across documents, pages, invoices, and spreadsheet rows."""

from __future__ import annotations

import math
from datetime import date
from typing import Any

from pgvector.sqlalchemy import Vector
from sqlalchemy import cast, or_, select
from sqlalchemy.orm import Session

from app.config import Settings
from app.llm import get_llm_client
from app.models import Document, Invoice, Page, SpreadsheetRow


def _cosine_similarity(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b, strict=False))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0.0 or nb == 0.0:
        return 0.0
    return dot / (na * nb)


def _filtered_doc_ids(
    db: Session,
    supplier: str | None,
    invoice_number: str | None,
    date_from: date | None,
    date_to: date | None,
    status_filter: str | None,
    total_min: float | None,
    total_max: float | None,
) -> set[str] | None:
    has_filters = any(
        x is not None
        for x in (supplier, invoice_number, date_from, date_to, status_filter, total_min, total_max)
    )
    if not has_filters:
        return None

    stmt = select(Document.id)
    if status_filter:
        stmt = stmt.where(Document.status == status_filter)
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

    return set(db.scalars(stmt).all())


def search_documents(
    db: Session,
    settings: Settings,
    q: str,
    semantic: bool = False,
    supplier: str | None = None,
    invoice_number: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    status_filter: str | None = None,
    total_min: float | None = None,
    total_max: float | None = None,
) -> list[dict[str, Any]]:
    allowed_ids = _filtered_doc_ids(
        db, supplier, invoice_number, date_from, date_to, status_filter, total_min, total_max
    )
    if allowed_ids is not None and not allowed_ids:
        return []

    if semantic:
        llm = get_llm_client(settings)
        q_vec = llm.embed(q, is_query=True)
        dialect = db.bind.dialect.name if db.bind is not None else "sqlite"

        scored_pages: list[tuple[Page, float]] = []
        if dialect == "postgresql":
            # Page.embedding is a TypeDecorator (Vector768), so pgvector's comparator
            # is not on the mapped attribute; cast to Vector to expose cosine_distance.
            emb = cast(Page.embedding, Vector(768))
            stmt = select(
                Page,
                (1.0 - emb.cosine_distance(q_vec)).label("score"),
            ).where(Page.embedding.is_not(None))
            if allowed_ids is not None:
                stmt = stmt.where(Page.document_id.in_(allowed_ids))
            rows = db.execute(
                stmt.order_by(emb.cosine_distance(q_vec)).limit(10)
            ).all()
            scored_pages = [(r[0], float(r[1])) for r in rows]
        else:
            stmt_p = select(Page).where(Page.embedding.is_not(None))
            if allowed_ids is not None:
                stmt_p = stmt_p.where(Page.document_id.in_(allowed_ids))
            all_pages = db.scalars(stmt_p).all()
            for p in all_pages:
                if p.embedding:
                    scored_pages.append((p, _cosine_similarity(q_vec, p.embedding)))
            scored_pages.sort(key=lambda x: x[1], reverse=True)
            scored_pages = scored_pages[:10]

        grouped: dict[str, dict[str, Any]] = {}
        for p, score in scored_pages:
            doc = db.get(Document, p.document_id)
            if doc is None:
                continue
            entry = grouped.get(doc.id)
            snippet = p.text.replace("\n", " ")[:200]
            if entry is None or score > entry["score"]:
                grouped[doc.id] = {
                    "document_id": doc.id,
                    "filename": doc.filename,
                    "status": doc.status,
                    "score": round(score, 4),
                    "matched_page": p.page_no,
                    "snippet": snippet,
                }
        return sorted(grouped.values(), key=lambda x: x["score"], reverse=True)

    # Keyword search
    pat = f"%{q}%"
    page_stmt = select(Page).where(Page.text.ilike(pat))
    if allowed_ids is not None:
        page_stmt = page_stmt.where(Page.document_id.in_(allowed_ids))
    matched_pages = db.scalars(page_stmt.limit(50)).all()

    doc_stmt = select(Document).where(Document.filename.ilike(pat))
    if allowed_ids is not None:
        doc_stmt = doc_stmt.where(Document.id.in_(allowed_ids))
    matched_docs = db.scalars(doc_stmt.limit(50)).all()

    inv_stmt = select(Invoice).where(
        or_(
            Invoice.supplier_name.ilike(pat),
            Invoice.invoice_number.ilike(pat),
            Invoice.customer_name.ilike(pat),
        )
    )
    if allowed_ids is not None:
        inv_stmt = inv_stmt.where(Invoice.document_id.in_(allowed_ids))
    matched_invs = db.scalars(inv_stmt.limit(50)).all()

    row_stmt = select(SpreadsheetRow).where(
        or_(
            SpreadsheetRow.supplier.ilike(pat),
            SpreadsheetRow.invoice_number.ilike(pat),
        )
    )
    if allowed_ids is not None:
        row_stmt = row_stmt.where(SpreadsheetRow.document_id.in_(allowed_ids))
    matched_rows = db.scalars(row_stmt.limit(50)).all()

    grouped_kw: dict[str, dict[str, Any]] = {}
    for p in matched_pages:
        if p.document_id not in grouped_kw:
            doc = db.get(Document, p.document_id)
            if doc:
                grouped_kw[doc.id] = {
                    "document_id": doc.id,
                    "filename": doc.filename,
                    "status": doc.status,
                    "score": 1.0,
                    "matched_page": p.page_no,
                    "snippet": p.text.replace("\n", " ")[:200],
                }
    for inv in matched_invs:
        if inv.document_id not in grouped_kw:
            doc = db.get(Document, inv.document_id)
            if doc:
                grouped_kw[doc.id] = {
                    "document_id": doc.id,
                    "filename": doc.filename,
                    "status": doc.status,
                    "score": 0.9,
                    "matched_page": inv.segment_start_page,
                    "snippet": f"{inv.supplier_name or ''} {inv.invoice_number or ''}".strip(),
                }
    for r in matched_rows:
        if r.document_id not in grouped_kw:
            doc = db.get(Document, r.document_id)
            if doc:
                grouped_kw[doc.id] = {
                    "document_id": doc.id,
                    "filename": doc.filename,
                    "status": doc.status,
                    "score": 0.85,
                    "matched_page": None,
                    "snippet": f"{r.supplier or ''} {r.invoice_number or ''}".strip(),
                }
    for d in matched_docs:
        if d.id not in grouped_kw:
            grouped_kw[d.id] = {
                "document_id": d.id,
                "filename": d.filename,
                "status": d.status,
                "score": 0.8,
                "matched_page": None,
                "snippet": d.filename,
            }
    return list(grouped_kw.values())

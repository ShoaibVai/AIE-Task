"""Pydantic v2 request and response schemas."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict


class ErrorDetail(BaseModel):
    code: str
    message: str
    details: Any = None


class ErrorEnvelope(BaseModel):
    error: ErrorDetail


class UploadFileResult(BaseModel):
    filename: str
    document_id: str | None = None
    status: str
    error_code: str | None = None
    duplicate_of: str | None = None


class UploadResponse(BaseModel):
    results: list[UploadFileResult]


class DocumentSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    filename: str
    file_type: str
    file_size: int
    status: str
    stage: str
    needs_review: bool
    pages_total: int
    pages_done: int
    reprocess_count: int
    error: str | None = None
    created_at: datetime
    updated_at: datetime


class DocumentListResponse(BaseModel):
    items: list[DocumentSummary]
    total: int
    page: int
    page_size: int


class DocumentStatusResponse(BaseModel):
    id: str
    filename: str
    status: str
    stage: str
    needs_review: bool
    pages_total: int
    pages_done: int
    error: str | None = None
    updated_at: datetime


class BatchStatusResponse(BaseModel):
    items: list[DocumentStatusResponse]


class ProcessingHistoryItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    stage: str
    status: str
    duration_ms: int
    attempt: int
    error: str | None = None
    created_at: datetime


class LineItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    line_no: int
    description: str
    quantity: str | None = None
    unit_price: str | None = None
    amount: str | None = None


class ValidationErrorOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    rule: str
    severity: str
    field: str | None = None
    message: str


class CorrectionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    field: str
    old_value: str | None = None
    new_value: str | None = None
    corrected_by: str
    created_at: datetime


class InvoiceOut(BaseModel):
    id: str
    doc_kind: str
    segment_start_page: int
    segment_end_page: int
    invoice_number: str | None = None
    invoice_date: date | None = None
    supplier_name: str | None = None
    customer_name: str | None = None
    subtotal: str | None = None
    tax: str | None = None
    total: str | None = None
    currency: str | None = None
    fields: dict[str, Any]
    confidence: dict[str, Any]
    overrides: dict[str, Any]
    warnings: list[str]
    needs_review: bool
    line_items: list[LineItemOut]
    validation_errors: list[ValidationErrorOut]
    corrections: list[CorrectionOut]


class SpreadsheetRowOut(BaseModel):
    id: str
    sheet_name: str
    row_index: int
    invoice_number: str | None = None
    supplier: str | None = None
    invoice_date: date | None = None
    total: str | None = None
    currency: str | None = None
    raw_json: dict[str, Any]


class DocumentResultResponse(BaseModel):
    document: DocumentSummary
    invoices: list[InvoiceOut]
    spreadsheet_rows: list[SpreadsheetRowOut]
    history: list[ProcessingHistoryItem]


class InvoicePatchRequest(BaseModel):
    invoice_number: str | None = None
    invoice_date: str | None = None
    supplier_name: str | None = None
    customer_name: str | None = None
    subtotal: str | None = None
    tax: str | None = None
    total: str | None = None
    currency: str | None = None
    corrected_by: str = "reviewer"


class CrossCheckOut(BaseModel):
    id: str
    pair_type: str
    left_document_id: str
    left_invoice_id: str | None = None
    right_document_id: str | None = None
    right_invoice_id: str | None = None
    right_row_id: str | None = None
    match_key: str
    status: str
    diffs: list[dict[str, Any]]
    created_at: datetime

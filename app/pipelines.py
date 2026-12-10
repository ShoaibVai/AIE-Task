"""Document parsing pipelines: PDF, Image/TIFF, and Spreadsheets (XLSX/XLS/CSV)."""

from __future__ import annotations

import csv
import datetime as dt
import re
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Literal

import fitz
import numpy as np
import openpyxl
import pandas as pd
from charset_normalizer import from_bytes
from PIL import Image, ImageSequence
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings
from app.models import Document, Page, ProcessingHistory, SpreadsheetRow
from app.ocr import OcrEngine, TesseractOcrEngine, preprocess_image_for_ocr

# Column synonym mapping for spreadsheets
COLUMN_SYNONYMS: dict[str, str] = {
    "invoice_number": "invoice_number",
    "invoice no": "invoice_number",
    "inv no": "invoice_number",
    "inv #": "invoice_number",
    "invoice #": "invoice_number",
    "invoice_no": "invoice_number",
    "invoice id": "invoice_number",
    "supplier": "supplier",
    "supplier_name": "supplier",
    "vendor": "supplier",
    "vendor name": "supplier",
    "merchant": "supplier",
    "date": "invoice_date",
    "invoice_date": "invoice_date",
    "invoice date": "invoice_date",
    "inv date": "invoice_date",
    "total": "total",
    "amount": "total",
    "total amount": "total",
    "grand total": "total",
    "currency": "currency",
    "curr": "currency",
    "ccy": "currency",
}


class PermanentPipelineError(Exception):
    """Non-retryable parsing error."""


def _is_native_text_sufficient(text: str) -> bool:
    stripped = text.strip()
    if len(stripped) >= 100:
        return True
    alnum = sum(1 for ch in stripped if ch.isalnum())
    return alnum >= 20


def _upsert_page(
    db: Session,
    document_id: str,
    page_no: int,
    text: str,
    ocr_used: bool,
    ocr_confidence: float,
    ocr_words: list[dict[str, Any]] | None = None,
) -> None:
    existing = db.scalars(
        select(Page).where(Page.document_id == document_id, Page.page_no == page_no)
    ).first()
    if existing is not None:
        existing.text = text
        existing.ocr_used = ocr_used
        existing.ocr_confidence = ocr_confidence
        existing.ocr_words = ocr_words
    else:
        db.add(
            Page(
                document_id=document_id,
                page_no=page_no,
                text=text,
                ocr_used=ocr_used,
                ocr_confidence=ocr_confidence,
                ocr_words=ocr_words,
            )
        )


def parse_pdf_document(
    doc: Document, db: Session, settings: Settings, ocr_engine: OcrEngine
) -> None:
    path = Path(doc.stored_path)
    try:
        pdf = fitz.open(str(path))
    except Exception as exc:
        raise PermanentPipelineError(f"Corrupt or unreadable PDF: {exc}") from exc

    try:
        if pdf.needs_pass:
            raise PermanentPipelineError("Password-protected PDF is not supported")

        page_count = pdf.page_count
        if page_count == 0:
            raise PermanentPipelineError("PDF has 0 pages")
        if page_count > settings.max_pdf_pages:
            raise PermanentPipelineError(
                f"PDF has {page_count} pages, exceeding MAX_PDF_PAGES={settings.max_pdf_pages}"
            )

        doc.pages_total = page_count
        doc.pages_done = 0
        db.commit()

        dpi_scale = 200.0 / 72.0
        matrix = fitz.Matrix(dpi_scale, dpi_scale)
        ocr_mode: Literal["tesseract", "neural"] = (
            "tesseract" if isinstance(ocr_engine, TesseractOcrEngine) else "neural"
        )

        for idx in range(page_count):
            page = pdf[idx]
            native_text = page.get_text("text") or ""
            if _is_native_text_sufficient(native_text):
                _upsert_page(
                    db,
                    doc.id,
                    idx + 1,
                    native_text.strip(),
                    ocr_used=False,
                    ocr_confidence=0.99,
                )
            else:
                pix = page.get_pixmap(matrix=matrix, colorspace=fitz.csGRAY, alpha=False)
                img = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width)
                pre = preprocess_image_for_ocr(img, upscale=True, mode=ocr_mode)
                res = ocr_engine.recognize(pre, timeout_sec=settings.ocr_timeout_sec)
                words_payload = (
                    [{"t": w, "c": c} for w, c in res.words] if res.words else None
                )
                _upsert_page(
                    db,
                    doc.id,
                    idx + 1,
                    res.text,
                    ocr_used=True,
                    ocr_confidence=res.confidence,
                    ocr_words=words_payload,
                )
                del pix, img, pre
            del page

            doc.pages_done = idx + 1
            db.commit()
    finally:
        pdf.close()


def parse_image_document(
    doc: Document, db: Session, settings: Settings, ocr_engine: OcrEngine
) -> None:
    Image.MAX_IMAGE_PIXELS = settings.max_image_pixels
    path = Path(doc.stored_path)
    try:
        img = Image.open(path)
        frames = [frame.copy() for frame in ImageSequence.Iterator(img)]
        img.close()
    except Image.DecompressionBombError as exc:
        raise PermanentPipelineError(f"Image exceeds MAX_IMAGE_PIXELS: {exc}") from exc
    except Exception as exc:
        raise PermanentPipelineError(f"Corrupt or unreadable image: {exc}") from exc

    if not frames:
        raise PermanentPipelineError("Image has 0 frames")

    doc.pages_total = len(frames)
    doc.pages_done = 0
    db.commit()

    ocr_mode: Literal["tesseract", "neural"] = (
        "tesseract" if isinstance(ocr_engine, TesseractOcrEngine) else "neural"
    )
    for idx, frame in enumerate(frames):
        rgb = frame.convert("RGB")
        arr = np.array(rgb)
        pre = preprocess_image_for_ocr(arr, upscale=True, mode=ocr_mode)
        res = ocr_engine.recognize(pre, timeout_sec=settings.ocr_timeout_sec)
        words_payload = [{"t": w, "c": c} for w, c in res.words] if res.words else None
        _upsert_page(
            db,
            doc.id,
            idx + 1,
            res.text,
            ocr_used=True,
            ocr_confidence=res.confidence,
            ocr_words=words_payload,
        )
        doc.pages_done = idx + 1
        db.commit()


def _normalize_col(name: Any) -> str:
    s = re.sub(r"[\s_\-]+", " ", str(name or "").strip().casefold())
    return re.sub(r"[^a-z0-9# ]", "", s).strip()


def _map_headers(headers: list[Any]) -> dict[int, str]:
    mapping: dict[int, str] = {}
    for idx, h in enumerate(headers):
        norm = _normalize_col(h)
        if norm in COLUMN_SYNONYMS:
            mapping[idx] = COLUMN_SYNONYMS[norm]
        else:
            norm_under = norm.replace(" ", "_")
            if norm_under in COLUMN_SYNONYMS:
                mapping[idx] = COLUMN_SYNONYMS[norm_under]
    return mapping


def _find_header_row(rows: list[list[Any]]) -> int | None:
    for idx, row in enumerate(rows[:10]):
        non_empty = [c for c in row if c is not None and str(c).strip() != ""]
        if not row:
            continue
        str_cells = [c for c in non_empty if isinstance(c, str)]
        if len(non_empty) > 0 and (len(str_cells) / max(len(row), 1)) >= 0.6:
            return idx
    # Fallback: first non-empty row within first 10
    for idx, row in enumerate(rows[:10]):
        if any(c is not None and str(c).strip() != "" for c in row):
            return idx
    return None


def _parse_decimal(val: Any) -> Decimal | None:
    if val is None or str(val).strip() == "":
        return None
    s = re.sub(r"[^\d.\-]", "", str(val).replace(",", ""))
    if not s:
        return None
    try:
        return Decimal(s).quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError):
        return None


def _parse_date(val: Any) -> dt.date | None:
    if val is None or str(val).strip() == "":
        return None
    if isinstance(val, dt.datetime):
        return val.date()
    if isinstance(val, dt.date):
        return val
    try:
        parsed = pd.to_datetime(str(val).strip(), errors="coerce")
        if pd.isna(parsed):
            return None
        res_date = parsed.date()
        return res_date if isinstance(res_date, dt.date) else None
    except Exception:
        return None


def _ingest_sheet_rows(
    db: Session,
    doc_id: str,
    sheet_name: str,
    raw_rows: list[list[Any]],
) -> int:
    header_idx = _find_header_row(raw_rows)
    if header_idx is None:
        db.add(
            ProcessingHistory(
                document_id=doc_id,
                stage="parsed",
                status="skipped_empty_sheet",
                duration_ms=0,
                attempt=1,
                error=f"Empty sheet skipped: {sheet_name}",
            )
        )
        return 0

    headers = [str(c).strip() if c is not None else f"col_{i}" for i, c in enumerate(raw_rows[header_idx])]
    col_map = _map_headers(headers)
    count = 0

    for row_idx, row in enumerate(raw_rows[header_idx + 1 :], start=header_idx + 2):
        if not any(c is not None and str(c).strip() != "" for c in row):
            continue
        raw_dict: dict[str, Any] = {}
        mapped_vals: dict[str, Any] = {}
        for col_i, header in enumerate(headers):
            val = row[col_i] if col_i < len(row) else None
            if isinstance(val, (dt.date, dt.datetime)):
                raw_dict[header] = val.isoformat()
            elif val is not None:
                raw_dict[header] = str(val) if not isinstance(val, (int, float, bool)) else val
            else:
                raw_dict[header] = None

            if col_i in col_map:
                mapped_vals[col_map[col_i]] = val

        db.add(
            SpreadsheetRow(
                document_id=doc_id,
                sheet_name=sheet_name,
                row_index=row_idx,
                invoice_number=(
                    str(mapped_vals["invoice_number"]).strip()
                    if mapped_vals.get("invoice_number") is not None
                    else None
                ),
                supplier=(
                    str(mapped_vals["supplier"]).strip()
                    if mapped_vals.get("supplier") is not None
                    else None
                ),
                invoice_date=_parse_date(mapped_vals.get("invoice_date")),
                total=_parse_decimal(mapped_vals.get("total")),
                currency=(
                    str(mapped_vals["currency"]).strip().upper()[:8]
                    if mapped_vals.get("currency") is not None
                    else None
                ),
                raw_json=raw_dict,
            )
        )
        count += 1
    return count


def parse_spreadsheet_document(doc: Document, db: Session, _settings: Settings) -> None:
    path = Path(doc.stored_path)

    # Clear previous rows on reprocess
    db.query(SpreadsheetRow).filter(SpreadsheetRow.document_id == doc.id).delete()
    db.commit()

    if doc.file_type == "xlsx":
        try:
            wb = openpyxl.load_workbook(str(path), data_only=True)
        except Exception as exc:
            raise PermanentPipelineError(f"Corrupt XLSX file: {exc}") from exc

        sheet_names = wb.sheetnames
        doc.pages_total = len(sheet_names)
        doc.pages_done = 0
        db.commit()

        for s_idx, name in enumerate(sheet_names):
            ws = wb[name]
            # Forward-fill merged cells
            merged_ranges = list(ws.merged_cells.ranges)
            for m_range in merged_ranges:
                top_val = ws.cell(m_range.min_row, m_range.min_col).value
                ws.unmerge_cells(str(m_range))
                for r in range(m_range.min_row, m_range.max_row + 1):
                    for c in range(m_range.min_col, m_range.max_col + 1):
                        ws.cell(r, c).value = top_val

            raw_rows = [list(r) for r in ws.iter_rows(values_only=True)]
            _ingest_sheet_rows(db, doc.id, name, raw_rows)
            doc.pages_done = s_idx + 1
            db.commit()
        wb.close()

    elif doc.file_type == "xls":
        try:
            sheets = pd.read_excel(str(path), sheet_name=None, header=None, engine="xlrd")
        except Exception as exc:
            raise PermanentPipelineError(f"Corrupt XLS file: {exc}") from exc

        doc.pages_total = len(sheets)
        doc.pages_done = 0
        db.commit()
        for s_idx, (name, df) in enumerate(sheets.items()):
            raw_rows = df.where(pd.notnull(df), None).values.tolist()
            _ingest_sheet_rows(db, doc.id, str(name), raw_rows)
            doc.pages_done = s_idx + 1
            db.commit()

    elif doc.file_type == "csv":
        raw_bytes = path.read_bytes()
        best = from_bytes(raw_bytes).best()
        encoding = (best.encoding if best else None) or "utf-8"
        text = raw_bytes.decode(encoding, errors="replace")
        lines = [ln for ln in text.splitlines() if ln.strip()]
        try:
            dialect = csv.Sniffer().sniff("\n".join(lines[:10]), delimiters=",;\t|")
            delim = dialect.delimiter
        except csv.Error:
            delim = ","
        reader = csv.reader(lines, delimiter=delim)
        raw_rows = [list(r) for r in reader]
        doc.pages_total = 1
        doc.pages_done = 0
        db.commit()
        _ingest_sheet_rows(db, doc.id, "csv", raw_rows)
        doc.pages_done = 1
        db.commit()
    else:
        raise PermanentPipelineError(f"Unsupported spreadsheet type: {doc.file_type}")

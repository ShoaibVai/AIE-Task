"""Deterministic grounding (value-from-source) and confidence computation."""

from __future__ import annotations

import datetime as dt
import re
import unicodedata
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Any

import pandas as pd
from rapidfuzz import fuzz

from app.models import Page

CURRENCY_SYMBOLS_UNAMBIGUOUS = {
    "€": "EUR",
    "£": "GBP",
    "₹": "INR",
    "৳": "BDT",
}
ISO_CURRENCIES = {"USD", "EUR", "GBP", "INR", "BDT", "CAD", "AUD", "JPY", "CHF", "CNY"}

NUM_TOKEN_RE = re.compile(
    r"(?:(?<![A-Za-z0-9.\-])[-+]?|(?<=[A-Z]{3}))\d[\d,]*(?:\.\d+)?(?![0-9]|\.\d)"
    r"|(?<![0-9.\-])\d[\d,]*\.\d+(?![0-9]|\.\d)"
)
DATE_TOKEN_RE = re.compile(
    r"\b(?:\d{4}[-/]\d{1,2}[-/]\d{1,2}|\d{1,2}[-/]\d{1,2}[-/]\d{2,4}|[A-Za-z]{3,9}\s+\d{1,2},?\s+\d{4})\b"
)


@dataclass
class GroundedField:
    value: Any
    confidence: float
    source_page: int | None
    source_snippet: str | None


def normalize_unicode_digits(s: str) -> str:
    out: list[str] = []
    for ch in s:
        if ch.isdigit() and not ("0" <= ch <= "9"):
            try:
                out.append(str(unicodedata.digit(ch)))
                continue
            except ValueError:
                pass
        out.append(ch)
    return "".join(out)


def normalize_text(s: str) -> str:
    s = normalize_unicode_digits(s)
    s = re.sub(r"[\$€£₹৳¥]", "", s)
    s = re.sub(r"\s+", " ", s).strip().casefold()
    return s


def _parse_decimal_clean(raw: Any) -> Decimal | None:
    if raw is None:
        return None
    s = normalize_unicode_digits(str(raw))
    s = re.sub(r"[\$€£₹৳¥,\s]", "", s)
    # Strip trailing non-numeric currency codes like USD
    s = re.sub(r"[A-Za-z]+$", "", s).strip()
    if not s:
        return None
    try:
        return Decimal(s)
    except (InvalidOperation, ValueError):
        return None


def _snippet_around(text: str, start: int, end: int) -> str:
    lo = max(0, start - 40)
    hi = min(len(text), end + 40)
    return text[lo:hi].replace("\n", " ").strip()[:200]


def _extract_source_span(raw_target: str, source_line: str) -> str:
    """Extract the matched span directly from source_line per Rule R2."""
    norm_line = normalize_unicode_digits(source_line)
    norm_target = normalize_unicode_digits(raw_target.strip())
    aln = fuzz.partial_ratio_alignment(norm_target.casefold(), norm_line.casefold())
    if aln is not None and aln.dest_end > aln.dest_start:
        span = source_line[aln.dest_start : aln.dest_end].strip(" \t:;,.|")
        if span:
            return span[:200]
    return source_line.strip()[:200]


def _span_ocr_confidence(matched_text: str, page: Page, base_conf: float = 1.0) -> float:
    """Compute span-level OCR confidence using Page.ocr_words when available."""
    if not page.ocr_words:
        return round(min(page.ocr_confidence, base_conf), 4)

    tokens = [
        tok
        for tok in re.findall(r"[a-z0-9.]+", normalize_unicode_digits(matched_text).casefold())
        if tok
    ]
    if not tokens:
        return round(min(page.ocr_confidence, base_conf), 4)

    word_confs: dict[str, list[float]] = {}
    for entry in page.ocr_words:
        if not isinstance(entry, dict):
            continue
        raw_w = str(entry.get("t", "")).casefold()
        c = float(entry.get("c", page.ocr_confidence))
        for wt in re.findall(r"[a-z0-9.]+", normalize_unicode_digits(raw_w)):
            word_confs.setdefault(wt, []).append(c)

    matched_confs: list[float] = []
    for tok in tokens:
        if tok in word_confs:
            matched_confs.append(min(word_confs[tok]))
        else:
            # Substring fallback for punctuation-attached tokens (e.g. "$125.00" or "INV-2026:")
            for wt, cs in word_confs.items():
                if tok in wt or wt in tok:
                    matched_confs.append(min(cs))
                    break

    if not matched_confs:
        return round(min(page.ocr_confidence, base_conf), 4)
    return round(min(base_conf, min(matched_confs)), 4)


def ground_text_field(
    raw_val: Any, pages: list[Page], warnings: list[str], field_name: str
) -> GroundedField:
    if raw_val is None or str(raw_val).strip() == "":
        return GroundedField(value=None, confidence=0.0, source_page=None, source_snippet=None)

    raw_str = str(raw_val).strip()
    target_norm = normalize_text(raw_str)
    if not target_norm:
        return GroundedField(value=None, confidence=0.0, source_page=None, source_snippet=None)

    # 1. Exact normalized substring match across pages
    for p in pages:
        p_norm = normalize_text(p.text)
        if target_norm in p_norm:
            # Find original span in p.text
            for line in p.text.splitlines():
                if target_norm in normalize_text(line):
                    snippet = line.strip()[:200]
                    matched_span = _extract_source_span(raw_str, line)
                    return GroundedField(
                        value=matched_span,
                        confidence=_span_ocr_confidence(matched_span, p, 1.0),
                        source_page=p.page_no,
                        source_snippet=snippet,
                    )
            matched_span = _extract_source_span(raw_str, p.text)
            return GroundedField(
                value=matched_span,
                confidence=_span_ocr_confidence(matched_span, p, 1.0),
                source_page=p.page_no,
                source_snippet=p.text[:200],
            )

    # 2. Fuzzy line-level match >= 0.85
    best_ratio = 0.0
    best_page: Page | None = None
    best_line = ""
    for p in pages:
        for line in p.text.splitlines():
            ln_norm = normalize_text(line)
            if not ln_norm:
                continue
            ratio = fuzz.ratio(target_norm, ln_norm) / 100.0
            part_ratio = fuzz.partial_ratio(target_norm, ln_norm) / 100.0
            score = max(ratio, part_ratio if len(target_norm) >= 4 else 0.0)
            if score > best_ratio:
                best_ratio = score
                best_page = p
                best_line = line.strip()

    if best_page is not None and best_ratio >= 0.85:
        matched_span = _extract_source_span(raw_str, best_line)
        return GroundedField(
            value=matched_span,
            confidence=_span_ocr_confidence(matched_span, best_page, best_ratio),
            source_page=best_page.page_no,
            source_snippet=best_line[:200],
        )

    warnings.append(f"GROUNDING_FAILED:{field_name}")
    return GroundedField(value=None, confidence=0.0, source_page=None, source_snippet=None)


def ground_decimal_field(
    raw_val: Any, pages: list[Page], warnings: list[str], field_name: str, quantize_two: bool = True
) -> GroundedField:
    target = _parse_decimal_clean(raw_val)
    if target is None:
        return GroundedField(value=None, confidence=0.0, source_page=None, source_snippet=None)

    for p in pages:
        norm_text = normalize_unicode_digits(p.text)
        for m in NUM_TOKEN_RE.finditer(norm_text):
            cand = _parse_decimal_clean(m.group(0))
            if cand is not None and cand == target:
                stored = cand.quantize(Decimal("0.01")) if quantize_two else cand
                return GroundedField(
                    value=stored,
                    confidence=_span_ocr_confidence(m.group(0), p, 1.0),
                    source_page=p.page_no,
                    source_snippet=_snippet_around(p.text, m.start(), m.end()),
                )

    warnings.append(f"GROUNDING_FAILED:{field_name}")
    return GroundedField(value=None, confidence=0.0, source_page=None, source_snippet=None)


def _parse_iso_date(raw: Any) -> dt.date | None:
    if raw is None or str(raw).strip() == "":
        return None
    try:
        parsed = pd.to_datetime(str(raw).strip(), errors="coerce")
        if pd.isna(parsed):
            return None
        res_date = parsed.date()
        return res_date if isinstance(res_date, dt.date) else None
    except Exception:
        return None


def ground_date_field(
    raw_val: Any, pages: list[Page], warnings: list[str], field_name: str
) -> GroundedField:
    target_date = _parse_iso_date(raw_val)
    if target_date is None:
        return GroundedField(value=None, confidence=0.0, source_page=None, source_snippet=None)

    for p in pages:
        for m in DATE_TOKEN_RE.finditer(p.text):
            cand = _parse_iso_date(m.group(0))
            if cand is not None and cand == target_date:
                return GroundedField(
                    value=cand,
                    confidence=_span_ocr_confidence(m.group(0), p, 1.0),
                    source_page=p.page_no,
                    source_snippet=_snippet_around(p.text, m.start(), m.end()),
                )

    warnings.append(f"GROUNDING_FAILED:{field_name}")
    return GroundedField(value=None, confidence=0.0, source_page=None, source_snippet=None)


def resolve_currency(
    raw_currency: Any, pages: list[Page], warnings: list[str]
) -> GroundedField:
    full_text = "\n".join(p.text for p in pages)
    first_page = pages[0] if pages else None

    # Check explicit ISO code in segment text (allow digit-adjacent tokens like 82.35EUR)
    iso_matches = re.findall(
        r"(?<![A-Za-z])(USD|EUR|GBP|INR|BDT|CAD|AUD|JPY|CHF|CNY)(?![A-Za-z])", full_text
    )
    if raw_currency:
        rc = str(raw_currency).strip().upper()
        if rc in ISO_CURRENCIES and rc in full_text.upper():
            for p in pages:
                if rc in p.text.upper():
                    return GroundedField(
                        value=rc,
                        confidence=round(min(p.ocr_confidence, 1.0), 4),
                        source_page=p.page_no,
                        source_snippet=rc,
                    )
        if str(raw_currency).strip() in CURRENCY_SYMBOLS_UNAMBIGUOUS:
            sym = str(raw_currency).strip()
            if sym in full_text:
                code = CURRENCY_SYMBOLS_UNAMBIGUOUS[sym]
                return GroundedField(
                    value=code,
                    confidence=round(min(first_page.ocr_confidence, 1.0), 4) if first_page else 0.99,
                    source_page=first_page.page_no if first_page else 1,
                    source_snippet=sym,
                )

    # Check unambiguous symbols anywhere in segment
    for sym, code in CURRENCY_SYMBOLS_UNAMBIGUOUS.items():
        if sym in full_text:
            return GroundedField(
                value=code,
                confidence=round(min(first_page.ocr_confidence, 1.0), 4) if first_page else 0.99,
                source_page=first_page.page_no if first_page else 1,
                source_snippet=sym,
            )

    if iso_matches:
        code = iso_matches[0]
        return GroundedField(
            value=code,
            confidence=round(min(first_page.ocr_confidence, 1.0), 4) if first_page else 0.99,
            source_page=first_page.page_no if first_page else 1,
            source_snippet=code,
        )

    if "$" in full_text or "¥" in full_text or (raw_currency and str(raw_currency).strip() in ("$", "¥")):
        warnings.append("CURRENCY_AMBIGUOUS")

    return GroundedField(value=None, confidence=0.0, source_page=None, source_snippet=None)


def ground_extraction(
    raw_llm: dict[str, Any], pages: list[Page]
) -> dict[str, Any]:
    warnings: list[str] = []

    inv_no = ground_text_field(raw_llm.get("invoice_number"), pages, warnings, "invoice_number")
    inv_date = ground_date_field(raw_llm.get("invoice_date"), pages, warnings, "invoice_date")
    supplier = ground_text_field(raw_llm.get("supplier_name"), pages, warnings, "supplier_name")
    customer = ground_text_field(raw_llm.get("customer_name"), pages, warnings, "customer_name")
    subtotal = ground_decimal_field(raw_llm.get("subtotal"), pages, warnings, "subtotal")
    tax = ground_decimal_field(raw_llm.get("tax"), pages, warnings, "tax")
    total = ground_decimal_field(raw_llm.get("total"), pages, warnings, "total")
    currency = resolve_currency(raw_llm.get("currency"), pages, warnings)

    raw_items = raw_llm.get("line_items") or []
    if len(raw_items) > 200:
        warnings.append("LINE_ITEMS_TRUNCATED")
        raw_items = raw_items[:200]

    grounded_items: list[dict[str, Any]] = []
    for item in raw_items:
        if not isinstance(item, dict):
            continue
        desc_g = ground_text_field(item.get("description"), pages, warnings, "line_item.description")
        if desc_g.value is None:
            continue
        qty_g = ground_decimal_field(
            item.get("quantity"), pages, warnings, "line_item.quantity", quantize_two=False
        )
        up_g = ground_decimal_field(item.get("unit_price"), pages, warnings, "line_item.unit_price")
        amt_g = ground_decimal_field(item.get("amount"), pages, warnings, "line_item.amount")
        grounded_items.append(
            {
                "description": desc_g.value,
                "quantity": qty_g.value,
                "unit_price": up_g.value,
                "amount": amt_g.value,
            }
        )

    field_map = {
        "invoice_number": inv_no,
        "invoice_date": inv_date,
        "supplier_name": supplier,
        "customer_name": customer,
        "subtotal": subtotal,
        "tax": tax,
        "total": total,
        "currency": currency,
    }

    fields_json: dict[str, Any] = {}
    conf_json: dict[str, float] = {}
    for k, gf in field_map.items():
        val_ser = (
            gf.value.isoformat()
            if isinstance(gf.value, dt.date)
            else (f"{gf.value:.2f}" if isinstance(gf.value, Decimal) else gf.value)
        )
        fields_json[k] = {
            "value": val_ser,
            "confidence": gf.confidence,
            "source_page": gf.source_page,
            "source_snippet": gf.source_snippet,
        }
        conf_json[k] = gf.confidence

    return {
        "invoice_number": inv_no.value,
        "invoice_date": inv_date.value,
        "supplier_name": supplier.value,
        "customer_name": customer.value,
        "subtotal": subtotal.value,
        "tax": tax.value,
        "total": total.value,
        "currency": currency.value,
        "fields": fields_json,
        "confidence": conf_json,
        "line_items": grounded_items,
        "warnings": sorted(set(warnings)),
    }

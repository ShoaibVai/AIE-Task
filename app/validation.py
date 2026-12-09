"""Deterministic financial & business-rule validation (V1-V8) using Decimal."""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings
from app.models import Invoice, ValidationError


@dataclass
class ValidationIssue:
    rule: str
    severity: str  # error | warning
    field: str | None
    message: str


def _tolerance(expected: Decimal, pct: float) -> Decimal:
    t = abs(expected) * Decimal(str(pct))
    return max(Decimal("0.01"), t)


def _as_decimal(val: Any) -> Decimal | None:
    if val is None or val == "":
        return None
    if isinstance(val, Decimal):
        return val
    try:
        return Decimal(str(val))
    except (InvalidOperation, ValueError):
        return None


def _as_date(val: Any) -> dt.date | None:
    if val is None or val == "":
        return None
    if isinstance(val, dt.date):
        return val
    try:
        return dt.date.fromisoformat(str(val))
    except ValueError:
        return None


def effective_invoice_values(invoice: Invoice) -> dict[str, Any]:
    """Merge extracted fields with manual overrides (overrides win)."""
    ovr = invoice.overrides or {}
    return {
        "invoice_number": ovr.get("invoice_number", invoice.invoice_number),
        "invoice_date": _as_date(ovr.get("invoice_date", invoice.invoice_date)),
        "supplier_name": ovr.get("supplier_name", invoice.supplier_name),
        "customer_name": ovr.get("customer_name", invoice.customer_name),
        "subtotal": _as_decimal(ovr.get("subtotal", invoice.subtotal)),
        "tax": _as_decimal(ovr.get("tax", invoice.tax)),
        "total": _as_decimal(ovr.get("total", invoice.total)),
        "currency": ovr.get("currency", invoice.currency),
    }


def run_validation_rules(
    invoice: Invoice, db: Session, settings: Settings
) -> tuple[list[ValidationIssue], bool]:
    """Run V1-V8 on effective invoice values. Returns (issues, needs_review)."""
    issues: list[ValidationIssue] = []
    vals = effective_invoice_values(invoice)
    pct = settings.amount_tolerance_pct

    # V1: missing required fields (error)
    required = ("invoice_number", "invoice_date", "supplier_name", "total")
    for req_field in required:
        if vals.get(req_field) is None or str(vals.get(req_field)).strip() == "":
            issues.append(
                ValidationIssue(
                    rule="V1",
                    severity="error",
                    field=req_field,
                    message=f"Missing required field: {req_field}",
                )
            )

    # V2: non-numeric or negative amounts (error)
    for amt_field in ("subtotal", "tax", "total"):
        raw_ovr = (invoice.overrides or {}).get(amt_field)
        if raw_ovr is not None and _as_decimal(raw_ovr) is None:
            issues.append(
                ValidationIssue(
                    rule="V2",
                    severity="error",
                    field=amt_field,
                    message=f"Non-numeric amount for {amt_field}",
                )
            )
        dec_val = vals.get(amt_field)
        if isinstance(dec_val, Decimal) and dec_val < Decimal("0"):
            issues.append(
                ValidationIssue(
                    rule="V2",
                    severity="error",
                    field=amt_field,
                    message=f"Negative amount not allowed for {amt_field}: {dec_val}",
                )
            )

    # V3: invalid or future date (> 1 day ahead) (error)
    raw_date_ovr = (invoice.overrides or {}).get("invoice_date")
    if raw_date_ovr is not None and _as_date(raw_date_ovr) is None:
        issues.append(
            ValidationIssue(
                rule="V3",
                severity="error",
                field="invoice_date",
                message=f"Invalid date format: {raw_date_ovr}",
            )
        )
    inv_date = vals.get("invoice_date")
    if isinstance(inv_date, dt.date):
        max_allowed = dt.datetime.now(dt.UTC).date() + dt.timedelta(days=1)
        if inv_date > max_allowed:
            issues.append(
                ValidationIssue(
                    rule="V3",
                    severity="error",
                    field="invoice_date",
                    message=f"Invoice date {inv_date.isoformat()} is more than 1 day in the future",
                )
            )

    # V4: |sum(line_items) - subtotal| > tol (error)
    subtotal = vals.get("subtotal")
    if invoice.line_items and subtotal is not None:
        items_sum = sum(
            (li.amount for li in invoice.line_items if li.amount is not None),
            Decimal("0.00"),
        )
        tol = _tolerance(subtotal, pct)
        if abs(items_sum - subtotal) > tol:
            issues.append(
                ValidationIssue(
                    rule="V4",
                    severity="error",
                    field="subtotal",
                    message=f"Line items sum ({items_sum:.2f}) != subtotal ({subtotal:.2f})",
                )
            )

    # V5: |subtotal + tax - total| > tol (error)
    total = vals.get("total")
    tax = vals.get("tax") or Decimal("0.00")
    if subtotal is not None and total is not None:
        expected_total = subtotal + tax
        tol = _tolerance(total, pct)
        if abs(expected_total - total) > tol:
            issues.append(
                ValidationIssue(
                    rule="V5",
                    severity="error",
                    field="total",
                    message=f"Subtotal ({subtotal:.2f}) + tax ({tax:.2f}) != total ({total:.2f})",
                )
            )

    # V6: |qty * unit_price - amount| > tol per item (warning)
    for li in invoice.line_items:
        if li.quantity is not None and li.unit_price is not None and li.amount is not None:
            expected_amt = (li.quantity * li.unit_price).quantize(Decimal("0.01"))
            tol = _tolerance(li.amount, pct)
            if abs(expected_amt - li.amount) > tol:
                issues.append(
                    ValidationIssue(
                        rule="V6",
                        severity="warning",
                        field=f"line_items[{li.line_no}]",
                        message=(
                            f"Line {li.line_no}: qty*unit_price ({expected_amt:.2f}) "
                            f"!= amount ({li.amount:.2f})"
                        ),
                    )
                )

    # V7: duplicate across documents of the same doc_kind (warning)
    sup = vals.get("supplier_name")
    inv_no = vals.get("invoice_number")
    if sup and inv_no:
        dup = db.scalars(
            select(Invoice).where(
                Invoice.document_id != invoice.document_id,
                Invoice.doc_kind == invoice.doc_kind,
                Invoice.supplier_name == sup,
                Invoice.invoice_number == inv_no,
            )
        ).first()
        if dup is not None:
            issues.append(
                ValidationIssue(
                    rule="V7",
                    severity="warning",
                    field="invoice_number",
                    message=f"Duplicate {invoice.doc_kind} {inv_no} for {sup} (linked document {dup.document_id})",
                )
            )
    elif sup and inv_date and total is not None:
        dup2 = db.scalars(
            select(Invoice).where(
                Invoice.document_id != invoice.document_id,
                Invoice.doc_kind == invoice.doc_kind,
                Invoice.supplier_name == sup,
                Invoice.invoice_date == inv_date,
                Invoice.total == total,
            )
        ).first()
        if dup2 is not None:
            issues.append(
                ValidationIssue(
                    rule="V7",
                    severity="warning",
                    field="total",
                    message=f"Potential duplicate {invoice.doc_kind} for {sup} on {inv_date} (linked document {dup2.document_id})",
                )
            )

    # V8: any required field confidence < 0.6 => needs_review=true (warning)
    conf = invoice.confidence or {}
    ovr = invoice.overrides or {}
    low_conf = False
    for req_field in required:
        if req_field in ovr:
            continue  # manually corrected
        c = float(conf.get(req_field, 0.0))
        if c < 0.6:
            low_conf = True
            issues.append(
                ValidationIssue(
                    rule="V8",
                    severity="warning",
                    field=req_field,
                    message=f"Low confidence ({c:.2f}) for required field {req_field}",
                )
            )

    needs_review = low_conf or any(iss.severity == "error" for iss in issues)
    return issues, needs_review


def persist_validation(invoice: Invoice, db: Session, settings: Settings) -> bool:
    db.query(ValidationError).filter(ValidationError.invoice_id == invoice.id).delete()
    issues, needs_review = run_validation_rules(invoice, db, settings)
    for iss in issues:
        db.add(
            ValidationError(
                invoice_id=invoice.id,
                rule=iss.rule,
                severity=iss.severity,
                field=iss.field,
                message=iss.message,
            )
        )
    invoice.needs_review = needs_review
    db.commit()
    return needs_review

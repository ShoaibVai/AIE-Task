"""Cross-verification engine: invoice <-> receipt and invoice <-> spreadsheet_row."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from rapidfuzz import fuzz
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.config import Settings
from app.models import CrossCheck, Invoice, SpreadsheetRow
from app.validation import effective_invoice_values


def _norm_str(s: str | None) -> str:
    return (s or "").strip().casefold()


def _within_tol(a: Decimal | None, b: Decimal | None, pct: float) -> bool:
    if a is None or b is None:
        return False
    tol = max(Decimal("0.01"), abs(a) * Decimal(str(pct)))
    return abs(a - b) <= tol


def _fuzzy_supplier_match(a: str | None, b: str | None) -> bool:
    na, nb = _norm_str(a), _norm_str(b)
    if not na or not nb:
        return False
    if na == nb:
        return True
    return (fuzz.ratio(na, nb) / 100.0) >= 0.85


def _compare_fields(
    left: dict[str, Any],
    right_supplier: str | None,
    right_date: Any,
    right_total: Decimal | None,
    pct: float,
) -> list[dict[str, Any]]:
    diffs: list[dict[str, Any]] = []
    if left["total"] is not None and right_total is not None:
        if not _within_tol(left["total"], right_total, pct):
            diffs.append(
                {
                    "field": "total",
                    "left": f"{left['total']:.2f}",
                    "right": f"{right_total:.2f}",
                }
            )
    if left["invoice_date"] is not None and right_date is not None:
        if left["invoice_date"] != right_date:
            diffs.append(
                {
                    "field": "invoice_date",
                    "left": left["invoice_date"].isoformat(),
                    "right": right_date.isoformat(),
                }
            )
    if left["supplier_name"] and right_supplier:
        if not _fuzzy_supplier_match(left["supplier_name"], right_supplier):
            diffs.append(
                {
                    "field": "supplier_name",
                    "left": left["supplier_name"],
                    "right": right_supplier,
                }
            )
    return diffs


def _recompute_cross_checks(
    db: Session,
    settings: Settings,
    target_doc_id: str | None = None,
) -> list[CrossCheck]:
    if target_doc_id is None:
        db.query(CrossCheck).delete()
        db.flush()
    else:
        db.query(CrossCheck).filter(
            or_(
                CrossCheck.left_document_id == target_doc_id,
                CrossCheck.right_document_id == target_doc_id,
                CrossCheck.status == "unmatched",
            )
        ).delete(synchronize_session=False)
        db.flush()

    existing_ccs = (
        list(db.scalars(select(CrossCheck)).all()) if target_doc_id is not None else []
    )
    already_paired_inv_rec: set[tuple[str, str]] = {
        (cc.left_invoice_id, cc.right_invoice_id)
        for cc in existing_ccs
        if cc.pair_type == "invoice_vs_receipt" and cc.left_invoice_id and cc.right_invoice_id
    }
    already_paired_inv_row: set[tuple[str, str]] = {
        (cc.left_invoice_id, cc.right_row_id)
        for cc in existing_ccs
        if cc.pair_type == "invoice_vs_spreadsheet" and cc.left_invoice_id and cc.right_row_id
    }
    already_matched_rec_ids: set[str] = {
        cc.right_invoice_id
        for cc in existing_ccs
        if cc.pair_type == "invoice_vs_receipt" and cc.right_invoice_id
    }
    already_matched_row_ids: set[str] = {
        cc.right_row_id
        for cc in existing_ccs
        if cc.pair_type == "invoice_vs_spreadsheet" and cc.right_row_id
    }

    all_invs = list(db.scalars(select(Invoice)).all())
    invoices = [i for i in all_invs if i.doc_kind == "invoice"]
    receipts = [i for i in all_invs if i.doc_kind == "receipt"]
    rows = list(db.scalars(select(SpreadsheetRow)).all())
    pct = settings.amount_tolerance_pct

    # Build O(1) invoice_number indexes
    rec_by_num: dict[str, list[Invoice]] = {}
    for rec in receipts:
        r_num = _norm_str(effective_invoice_values(rec)["invoice_number"])
        if r_num:
            rec_by_num.setdefault(r_num, []).append(rec)

    results: list[CrossCheck] = []

    # 1. PDF vs PDF: invoice <-> receipt
    matched_receipt_ids: set[str] = set(already_matched_rec_ids)
    for inv in invoices:
        l_eff = effective_invoice_values(inv)
        l_num = _norm_str(l_eff["invoice_number"])
        matched_rec: Invoice | None = None
        match_key = ""

        if l_num and l_num in rec_by_num:
            matched_rec = rec_by_num[l_num][0]
            match_key = f"invoice_number:{l_eff['invoice_number']}"

        if matched_rec is None:
            for rec in receipts:
                r_eff = effective_invoice_values(rec)
                if _fuzzy_supplier_match(
                    l_eff["supplier_name"], r_eff["supplier_name"]
                ) and _within_tol(l_eff["total"], r_eff["total"], pct):
                    matched_rec = rec
                    match_key = f"supplier_total:{l_eff['supplier_name']}:{l_eff['total']}"
                    break

        if matched_rec is not None:
            matched_receipt_ids.add(matched_rec.id)
            if (inv.id, matched_rec.id) in already_paired_inv_rec:
                continue
            r_eff = effective_invoice_values(matched_rec)
            diffs = _compare_fields(
                l_eff, r_eff["supplier_name"], r_eff["invoice_date"], r_eff["total"], pct
            )
            cc = CrossCheck(
                pair_type="invoice_vs_receipt",
                left_document_id=inv.document_id,
                left_invoice_id=inv.id,
                right_document_id=matched_rec.document_id,
                right_invoice_id=matched_rec.id,
                match_key=match_key,
                status="mismatched" if diffs else "matched",
                diffs=diffs,
            )
            db.add(cc)
            results.append(cc)

    for rec in receipts:
        if rec.id not in matched_receipt_ids and invoices:
            r_eff = effective_invoice_values(rec)
            cc = CrossCheck(
                pair_type="invoice_vs_receipt",
                left_document_id=rec.document_id,
                left_invoice_id=rec.id,
                match_key=f"receipt:{r_eff['invoice_number'] or rec.id}",
                status="unmatched",
                diffs=[{"issue": "missing_invoice_for_receipt"}],
            )
            db.add(cc)
            results.append(cc)

    # 2. PDF vs Spreadsheet: invoice <-> spreadsheet_row (per spreadsheet document)
    if rows:
        rows_by_doc: dict[str, list[SpreadsheetRow]] = {}
        rows_by_doc_num: dict[str, dict[str, SpreadsheetRow]] = {}
        for row in rows:
            rows_by_doc.setdefault(row.document_id, []).append(row)
            r_num = _norm_str(row.invoice_number)
            if r_num:
                rows_by_doc_num.setdefault(row.document_id, {}).setdefault(r_num, row)

        matched_row_ids: set[str] = set(already_matched_row_ids)
        for inv in invoices:
            l_eff = effective_invoice_values(inv)
            l_num = _norm_str(l_eff["invoice_number"])
            matched_any_sheet = False

            for doc_id_key, doc_rows in rows_by_doc.items():
                matched_row: SpreadsheetRow | None = None
                match_key = ""

                if l_num:
                    matched_row = rows_by_doc_num.get(doc_id_key, {}).get(l_num)
                    if matched_row is not None:
                        match_key = f"invoice_number:{l_eff['invoice_number']}"

                if matched_row is None:
                    for row in doc_rows:
                        if row.id in matched_row_ids:
                            continue
                        if _fuzzy_supplier_match(
                            l_eff["supplier_name"], row.supplier
                        ) and _within_tol(l_eff["total"], row.total, pct):
                            matched_row = row
                            match_key = f"supplier_total:{l_eff['supplier_name']}:{l_eff['total']}"
                            break

                if matched_row is not None:
                    matched_any_sheet = True
                    matched_row_ids.add(matched_row.id)
                    if (inv.id, matched_row.id) in already_paired_inv_row:
                        continue
                    diffs = _compare_fields(
                        l_eff,
                        matched_row.supplier,
                        matched_row.invoice_date,
                        matched_row.total,
                        pct,
                    )
                    cc = CrossCheck(
                        pair_type="invoice_vs_spreadsheet",
                        left_document_id=inv.document_id,
                        left_invoice_id=inv.id,
                        right_document_id=matched_row.document_id,
                        right_row_id=matched_row.id,
                        match_key=match_key,
                        status="mismatched" if diffs else "matched",
                        diffs=diffs,
                    )
                    db.add(cc)
                    results.append(cc)

            if not matched_any_sheet:
                cc = CrossCheck(
                    pair_type="invoice_vs_spreadsheet",
                    left_document_id=inv.document_id,
                    left_invoice_id=inv.id,
                    match_key=f"invoice:{l_eff['invoice_number'] or inv.id}",
                    status="unmatched",
                    diffs=[
                        {
                            "issue": "missing_in_spreadsheet",
                            "invoice_number": l_eff["invoice_number"],
                        }
                    ],
                )
                db.add(cc)
                results.append(cc)

        for row in rows:
            if row.id not in matched_row_ids:
                cc = CrossCheck(
                    pair_type="invoice_vs_spreadsheet",
                    left_document_id=row.document_id,
                    right_document_id=row.document_id,
                    right_row_id=row.id,
                    match_key=f"spreadsheet_row:{row.invoice_number or row.id}",
                    status="unmatched",
                    diffs=[
                        {
                            "issue": "extra_row_in_spreadsheet",
                            "invoice_number": row.invoice_number,
                            "supplier": row.supplier,
                        }
                    ],
                )
                db.add(cc)
                results.append(cc)

    db.commit()
    return results


def run_cross_checks_all(db: Session, settings: Settings) -> list[CrossCheck]:
    return _recompute_cross_checks(db, settings, target_doc_id=None)


def run_cross_checks_for_document(
    db: Session, document_id: str, settings: Settings
) -> list[CrossCheck]:
    return _recompute_cross_checks(db, settings, target_doc_id=document_id)

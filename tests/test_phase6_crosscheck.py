"""Phase 6 tests: cross-verification between invoices, receipts, and spreadsheets."""

from __future__ import annotations

import io

import fitz
import openpyxl
from fastapi.testclient import TestClient


def _make_pdf(text: str) -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), text)
    data = doc.tobytes()
    doc.close()
    return data


def _make_ledger_xlsx() -> bytes:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["invoice_number", "supplier", "date", "total", "currency"])
    ws.append(["INV-M1", "Acme Corp", "2026-11-01", "100.00", "USD"])  # matches
    ws.append(["INV-M2", "Beta Ltd", "2026-11-02", "250.00", "USD"])  # amount mismatch vs 200.00
    ws.append(["INV-EXTRA", "Gamma Inc", "2026-11-03", "99.00", "USD"])  # extra row
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def test_cross_verification_invoice_receipt_and_spreadsheet(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    inv1 = _make_pdf(
        "INVOICE\nInvoice Number: INV-M1\nDate: 2026-11-01\n"
        "Supplier: Acme Corp\nSubtotal: 100.00\nTax: 0.00\nTotal: 100.00 USD\n"
    )
    inv2 = _make_pdf(
        "INVOICE\nInvoice Number: INV-M2\nDate: 2026-11-02\n"
        "Supplier: Beta Ltd\nSubtotal: 200.00\nTax: 0.00\nTotal: 200.00 USD\n"
    )
    inv3 = _make_pdf(
        "INVOICE\nInvoice Number: INV-MISS\nDate: 2026-11-04\n"
        "Supplier: Delta Co\nSubtotal: 50.00\nTax: 0.00\nTotal: 50.00 USD\n"
    )
    rec1 = _make_pdf(
        "RECEIPT\nReceipt #INV-M1\nDate: 2026-11-01\n"
        "Supplier: Acme Corp\nTotal: 100.00 USD\n"
    )

    up = client.post(
        "/documents",
        files=[
            ("files", ("inv1.pdf", inv1, "application/pdf")),
            ("files", ("inv2.pdf", inv2, "application/pdf")),
            ("files", ("inv3.pdf", inv3, "application/pdf")),
            ("files", ("rec1.pdf", rec1, "application/pdf")),
            ("files", ("ledger.xlsx", _make_ledger_xlsx(), "application/octet-stream")),
        ],
        headers=auth_headers,
    )
    assert up.status_code == 202

    run_resp = client.post("/cross-checks/run", headers=auth_headers)
    assert run_resp.status_code == 200
    summary = run_resp.json()
    assert summary["matched"] >= 2
    assert summary["mismatched"] >= 1
    assert summary["unmatched"] >= 2

    cc_list = client.get("/cross-checks", headers=auth_headers).json()["items"]
    statuses = {(c["pair_type"], c["match_key"]): c for c in cc_list}

    assert statuses[("invoice_vs_receipt", "invoice_number:INV-M1")]["status"] == "matched"
    assert statuses[("invoice_vs_spreadsheet", "invoice_number:INV-M1")]["status"] == "matched"
    assert statuses[("invoice_vs_spreadsheet", "invoice_number:INV-M2")]["status"] == "mismatched"
    assert statuses[("invoice_vs_spreadsheet", "invoice_number:INV-M2")]["diffs"][0]["field"] == "total"
    assert statuses[("invoice_vs_spreadsheet", "invoice:INV-MISS")]["status"] == "unmatched"
    assert statuses[("invoice_vs_spreadsheet", "spreadsheet_row:INV-EXTRA")]["status"] == "unmatched"

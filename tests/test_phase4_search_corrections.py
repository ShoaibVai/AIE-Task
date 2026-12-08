"""Phase 4 tests: corrections, reprocess preserving/discarding overrides, keyword & semantic search."""

from __future__ import annotations

import fitz
from fastapi.testclient import TestClient


def _make_pdf(text: str) -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), text)
    data = doc.tobytes()
    doc.close()
    return data


def test_patch_corrections_and_reprocess_preserves_and_discards(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    # Upload invoice with math mismatch (subtotal 100 + tax 10 != total 150)
    pdf = _make_pdf(
        "INVOICE\nInvoice Number: INV-FIX1\nDate: 2026-11-01\n"
        "Supplier: FixIt Corp\nSubtotal: 100.00\nTax: 10.00\nTotal: 150.00 USD\n"
    )
    up = client.post(
        "/documents",
        files=[("files", ("fixme.pdf", pdf, "application/pdf"))],
        headers=auth_headers,
    )
    assert up.status_code == 202
    doc_id = up.json()["results"][0]["document_id"]

    res1 = client.get(f"/documents/{doc_id}/result", headers=auth_headers).json()
    inv = res1["invoices"][0]
    assert inv["needs_review"] is True
    assert any(ve["rule"] == "V5" for ve in inv["validation_errors"])

    # Patch total to 110.00 -> V5 clears, needs_review becomes False
    patch_resp = client.patch(
        f"/invoices/{inv['id']}",
        json={"total": "110.00", "corrected_by": "alice"},
        headers=auth_headers,
    )
    assert patch_resp.status_code == 200
    patched = patch_resp.json()
    assert patched["total"] == "110.00"
    assert patched["needs_review"] is False
    assert patched["fields"]["total"]["manually_corrected"] is True
    assert len(patched["corrections"]) == 1
    assert patched["corrections"][0]["old_value"] == "150.00"
    assert patched["corrections"][0]["new_value"] == "110.00"

    # Reprocess WITHOUT discard_corrections -> override survives!
    rep1 = client.post(f"/documents/{doc_id}/reprocess", headers=auth_headers)
    assert rep1.status_code == 200
    res2 = client.get(f"/documents/{doc_id}/result", headers=auth_headers).json()
    assert res2["document"]["reprocess_count"] == 1
    assert res2["invoices"][0]["total"] == "110.00"
    assert res2["invoices"][0]["overrides"]["total"] == "110.00"
    assert res2["invoices"][0]["needs_review"] is False

    # Reprocess WITH discard_corrections=true -> reverts to machine-extracted 150.00
    rep2 = client.post(
        f"/documents/{doc_id}/reprocess?discard_corrections=true",
        headers=auth_headers,
    )
    assert rep2.status_code == 200
    res3 = client.get(f"/documents/{doc_id}/result", headers=auth_headers).json()
    assert res3["invoices"][0]["total"] == "150.00"
    assert res3["invoices"][0]["overrides"] == {}
    assert res3["invoices"][0]["needs_review"] is True


def test_keyword_and_semantic_search(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    pdf_cloud = _make_pdf(
        "INVOICE\nInvoice Number: INV-CLD\nDate: 2026-11-02\n"
        "Supplier: Nimbus Cloud Hosting\n"
        "Kubernetes cluster GPU compute nodes  1  500.00  500.00\n"
        "Subtotal: 500.00\nTax: 0.00\nTotal: 500.00 USD\n"
    )
    pdf_office = _make_pdf(
        "INVOICE\nInvoice Number: INV-OFF\nDate: 2026-11-03\n"
        "Supplier: Paper & Pens Depot\n"
        "Ergonomic office chairs and staplers  2  100.00  200.00\n"
        "Subtotal: 200.00\nTax: 0.00\nTotal: 200.00 USD\n"
    )
    up = client.post(
        "/documents",
        files=[
            ("files", ("cloud.pdf", pdf_cloud, "application/pdf")),
            ("files", ("office.pdf", pdf_office, "application/pdf")),
        ],
        headers=auth_headers,
    )
    assert up.status_code == 202
    cloud_id = up.json()["results"][0]["document_id"]

    # Keyword search
    kw = client.get("/search?q=Nimbus", headers=auth_headers)
    assert kw.status_code == 200
    assert kw.json()["items"][0]["document_id"] == cloud_id

    # Semantic search
    sem = client.get("/search?q=kubernetes+gpu+cloud&semantic=true", headers=auth_headers)
    assert sem.status_code == 200
    items = sem.json()["items"]
    assert len(items) >= 1
    assert items[0]["document_id"] == cloud_id
    assert items[0]["score"] > 0

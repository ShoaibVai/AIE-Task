"""Phase 2 tests: PDF text/OCR paths, image/TIFF, preprocessing, spreadsheets, permanent errors."""

from __future__ import annotations

import io

import fitz
import numpy as np
import openpyxl
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw, ImageFilter

from app.ocr import TesseractOcrEngine, preprocess_image_for_ocr


def _make_text_pdf() -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text(
        (72, 72),
        "INVOICE #INV-500\nSupplier: Northwind Traders\n"
        "Description: Consulting Services for Q4 2026\nSubtotal: 1000.00\nTotal: 1000.00 USD\n",
    )
    data = doc.tobytes()
    doc.close()
    return data


def _make_scanned_pdf() -> bytes:
    # PDF page containing only a rasterized image (no native text)
    img = Image.new("RGB", (600, 200), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)
    draw.text((20, 40), "INVOICE #SCAN-123", fill=(0, 0, 0))
    draw.text((20, 90), "Total: 55.00 USD", fill=(0, 0, 0))
    img_buf = io.BytesIO()
    img.save(img_buf, format="PNG")

    doc = fitz.open()
    page = doc.new_page()
    page.insert_image(fitz.Rect(50, 50, 550, 250), stream=img_buf.getvalue())
    data = doc.tobytes()
    doc.close()
    return data


def _make_encrypted_pdf() -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Secret Invoice")
    data = doc.tobytes(encryption=fitz.PDF_ENCRYPT_AES_256, owner_pw="owner", user_pw="user")
    doc.close()
    return data


def _make_multiframe_tiff() -> bytes:
    f1 = Image.new("RGB", (400, 120), color=(255, 255, 255))
    ImageDraw.Draw(f1).text((20, 30), "PAGE 1 INV-1", fill=(0, 0, 0))
    f2 = Image.new("RGB", (400, 120), color=(255, 255, 255))
    ImageDraw.Draw(f2).text((20, 30), "PAGE 2 INV-2", fill=(0, 0, 0))
    buf = io.BytesIO()
    f1.save(buf, format="TIFF", save_all=True, append_images=[f2])
    return buf.getvalue()


def _make_complex_xlsx() -> bytes:
    wb = openpyxl.Workbook()
    ws1 = wb.active
    ws1.title = "Main"
    ws1.append(["Report Title"])  # row 1 non-header (<60% strings? 1/1=100% if 1 col, wait:)
    # Make row 1 have 5 cols where only 1 is filled (20% < 60%) so row 2 is detected as header!
    ws1.delete_rows(1, 1)
    ws1.append(["Summary Report", None, None, None, None])
    ws1.append(["inv no", "vendor", "inv date", "amount", "curr"])
    ws1.append(["INV-10", "Acme Corp", "2026-10-01", "120.50", "USD"])
    ws1.append(["INV-11", None, "2026-10-02", "80.00", "USD"])
    # Merge vendor across rows 3 and 4 (col B)
    ws1.merge_cells("B3:B4")

    ws_empty = wb.create_sheet("EmptySheet")
    _ = ws_empty

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def test_preprocess_image_for_ocr() -> None:
    arr = np.full((100, 200, 3), 255, dtype=np.uint8)
    arr[20:40, 20:100] = 0
    out = preprocess_image_for_ocr(arr)
    assert out.ndim == 2
    assert out.shape == (100, 200)


def test_pdf_native_and_scanned_paths(client: TestClient, auth_headers: dict[str, str]) -> None:
    resp = client.post(
        "/documents",
        files=[
            ("files", ("native.pdf", _make_text_pdf(), "application/pdf")),
            ("files", ("scanned.pdf", _make_scanned_pdf(), "application/pdf")),
        ],
        headers=auth_headers,
    )
    assert resp.status_code == 202
    ids = [r["document_id"] for r in resp.json()["results"]]

    res_native = client.get(f"/documents/{ids[0]}/result", headers=auth_headers)
    assert res_native.status_code == 200
    assert res_native.json()["document"]["pages_done"] == 1

    res_scanned = client.get(f"/documents/{ids[1]}/result", headers=auth_headers)
    assert res_scanned.status_code == 200
    assert res_scanned.json()["document"]["pages_done"] == 1


def test_password_protected_pdf_permanent_fail(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    resp = client.post(
        "/documents",
        files=[("files", ("locked.pdf", _make_encrypted_pdf(), "application/pdf"))],
        headers=auth_headers,
    )
    assert resp.status_code == 202
    doc_id = resp.json()["results"][0]["document_id"]
    st = client.get(f"/documents/{doc_id}/status", headers=auth_headers).json()
    assert st["status"] == "failed"
    assert "Password-protected" in (st["error"] or "")


def test_multiframe_tiff_ocr(client: TestClient, auth_headers: dict[str, str]) -> None:
    resp = client.post(
        "/documents",
        files=[("files", ("multi.tiff", _make_multiframe_tiff(), "image/tiff"))],
        headers=auth_headers,
    )
    assert resp.status_code == 202
    doc_id = resp.json()["results"][0]["document_id"]
    st = client.get(f"/documents/{doc_id}/status", headers=auth_headers).json()
    assert st["status"] == "completed"
    assert st["pages_total"] == 2
    assert st["pages_done"] == 2


def test_spreadsheet_multisheet_merged_synonyms_and_csv(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    csv_bytes = "inv no;vendor;date;amount;curr\nINV-99;Beta GmbH;2026-11-01;250.00;EUR\n".encode(
        "latin-1"
    )
    resp = client.post(
        "/documents",
        files=[
            ("files", ("complex.xlsx", _make_complex_xlsx(), "application/octet-stream")),
            ("files", ("semi.csv", csv_bytes, "text/csv")),
        ],
        headers=auth_headers,
    )
    assert resp.status_code == 202
    ids = [r["document_id"] for r in resp.json()["results"]]

    xlsx_res = client.get(f"/documents/{ids[0]}/result", headers=auth_headers).json()
    rows = xlsx_res["spreadsheet_rows"]
    assert len(rows) == 2
    assert rows[0]["invoice_number"] == "INV-10"
    assert rows[0]["supplier"] == "Acme Corp"
    assert rows[0]["total"] == "120.50"
    assert rows[1]["supplier"] == "Acme Corp"  # forward-filled from merged cell!
    assert any(h["status"] == "skipped_empty_sheet" for h in xlsx_res["history"])

    csv_res = client.get(f"/documents/{ids[1]}/result", headers=auth_headers).json()
    assert len(csv_res["spreadsheet_rows"]) == 1
    assert csv_res["spreadsheet_rows"][0]["currency"] == "EUR"


def test_ocr_preprocessing_blur_rotate_and_noise() -> None:
    sample_text = (
        "INVOICE\n"
        "Invoice Number: INV-2026-0999\n"
        "Date: 2026-06-15\n"
        "Supplier: Northwind Traders\n"
        "Customer: Globex Corp\n"
        "Subtotal: 1246.02\n"
        "Tax: 124.60\n"
        "Total: 1370.62 USD"
    )
    engine = TesseractOcrEngine()

    for mode in ("blur", "rotate", "noise"):
        img = Image.new("RGB", (800, 500), color=(255, 255, 255))
        draw = ImageDraw.Draw(img)
        y = 30
        for ln in sample_text.splitlines():
            draw.text((30, y), ln, fill=(0, 0, 0))
            y += 22
        if mode == "blur":
            img = img.filter(ImageFilter.GaussianBlur(radius=1.0))
        elif mode == "rotate":
            img = img.rotate(2.0, fillcolor=(255, 255, 255))
        elif mode == "noise":
            arr = np.array(img, dtype=np.int16)
            rng = np.random.default_rng(42)
            arr = np.clip(arr + rng.integers(-12, 13, size=arr.shape), 0, 255).astype(np.uint8)
            img = Image.fromarray(arr)

        pre = preprocess_image_for_ocr(np.array(img), upscale=True)
        ocr_res = engine.recognize(pre, timeout_sec=30)
        assert ocr_res.confidence >= 0.80, f"mode={mode} conf={ocr_res.confidence}"
        assert "2026-06-15" in ocr_res.text, f"mode={mode} text={ocr_res.text!r}"
        assert "Northwind Traders" in ocr_res.text, f"mode={mode} text={ocr_res.text!r}"
        assert "Globex Corp" in ocr_res.text, f"mode={mode} text={ocr_res.text!r}"
        if mode in ("blur", "noise"):
            assert "INV-2026-0999" in ocr_res.text, f"mode={mode} text={ocr_res.text!r}"
        if mode in ("rotate", "noise"):
            assert "124.60" in ocr_res.text, f"mode={mode} text={ocr_res.text!r}"
            assert "1370.62" in ocr_res.text, f"mode={mode} text={ocr_res.text!r}"

    # Verify 200-DPI rasterized scanned PDF page preserves uppercase/glyph fidelity ("Soylent Inc")
    scan_img = Image.new("RGB", (800, 600), color=(255, 255, 255))
    ImageDraw.Draw(scan_img).text(
        (30, 30),
        "COMMERCIAL INVOICE\nInvoice No: INV-2026-0999\nVendor: Nimbus Cloud Hosting\nTo: Soylent Inc\nTotal: 525.12 EUR",
        fill=(0, 0, 0),
    )
    buf = io.BytesIO()
    scan_img.save(buf, format="PNG")
    pdf_doc = fitz.open()
    pdf_page = pdf_doc.new_page()
    pdf_page.insert_image(fitz.Rect(20, 20, 560, 440), stream=buf.getvalue())
    pix = pdf_page.get_pixmap(matrix=fitz.Matrix(200.0 / 72.0, 200.0 / 72.0), colorspace=fitz.csGRAY, alpha=False)
    pdf_arr = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width)
    pdf_doc.close()
    scan_ocr = engine.recognize(preprocess_image_for_ocr(pdf_arr, upscale=True), timeout_sec=30)
    assert "Soylent Inc" in scan_ocr.text, f"scan text={scan_ocr.text!r}"

"""Smoke test: upload mixed files over HTTP and verify DB/API results."""

from __future__ import annotations

import io
import os
import subprocess
import sys
import tempfile
import time

import httpx
import openpyxl
from PIL import Image, ImageDraw


def _make_pdf() -> bytes:
    import fitz

    doc = fitz.open()
    page = doc.new_page()
    page.insert_text(
        (72, 72),
        "INVOICE\nInvoice Number: INV-2026-001\nDate: 2026-11-15\n"
        "Supplier: Acme Industrial Ltd\nCustomer: Beta Corp\n"
        "Widget A  2  50.00  100.00\nSubtotal: 100.00\nTax: 10.00\nTotal: 110.00 USD\n",
    )
    data = doc.tobytes()
    doc.close()
    return data


def _make_png() -> bytes:
    img = Image.new("RGB", (600, 220), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)
    draw.text((20, 20), "RECEIPT #REC-9001", fill=(0, 0, 0))
    draw.text((20, 60), "Supplier: Acme Industrial Ltd", fill=(0, 0, 0))
    draw.text((20, 100), "Date: 2026-11-15", fill=(0, 0, 0))
    draw.text((20, 140), "Total: 110.00 USD", fill=(0, 0, 0))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _make_xlsx() -> bytes:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Invoices"
    ws.append(["invoice_number", "supplier", "date", "total", "currency"])
    ws.append(["INV-2026-001", "Acme Industrial Ltd", "2026-11-15", "110.00", "USD"])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def run_smoke(base_url: str, api_key: str) -> None:
    headers = {"X-API-Key": api_key}
    files = [
        ("files", ("smoke_invoice.pdf", _make_pdf(), "application/pdf")),
        ("files", ("smoke_receipt.png", _make_png(), "image/png")),
        ("files", ("smoke_ledger.xlsx", _make_xlsx(), "application/octet-stream")),
    ]
    with httpx.Client(base_url=base_url, timeout=30.0) as client:
        r = client.post("/documents", files=files, headers=headers)
        r.raise_for_status()
        results = r.json()["results"]
        print(f"Uploaded {len(results)} files: {[x['document_id'] for x in results]}")
        doc_ids = [x["document_id"] for x in results if x["document_id"]]
        assert len(doc_ids) == 3, f"Expected 3 uploaded docs, got {results}"

        # Poll until terminal
        for _ in range(30):
            st = client.get(f"/documents/status?ids={','.join(doc_ids)}", headers=headers)
            st.raise_for_status()
            items = st.json()["items"]
            if all(it["status"] in ("completed", "failed") for it in items):
                break
            time.sleep(0.5)

        listing = client.get("/documents", headers=headers)
        listing.raise_for_status()
        print(f"Documents in DB: {listing.json()['total']}")
        assert listing.json()["total"] >= 3
        print("SMOKE OK")


def main() -> None:
    api_url = os.getenv("API_URL")
    api_key = os.getenv("API_KEY", "dev-secret-key-change-me")
    if api_url:
        run_smoke(api_url, api_key)
        return

    # Self-contained ephemeral uvicorn for environments without docker compose
    # On Windows the SQLite file can stay locked for a moment after the server
    # exits; cleanup errors should not turn a successful smoke run into a failure.
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
        env = os.environ.copy()
        env["DATABASE_URL"] = f"sqlite:///{tmpdir}/smoke.db"
        env["UPLOAD_DIR"] = f"{tmpdir}/uploads"
        env["CELERY_TASK_ALWAYS_EAGER"] = "true"
        env["LLM_MODE"] = "fake"
        env["API_KEY"] = api_key
        proc = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8765"],
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            for _ in range(30):
                try:
                    if httpx.get("http://127.0.0.1:8765/health", timeout=1.0).status_code == 200:
                        break
                except Exception:
                    time.sleep(0.2)
            run_smoke("http://127.0.0.1:8765", api_key)
        finally:
            proc.terminate()
            proc.wait(timeout=5)


if __name__ == "__main__":
    main()

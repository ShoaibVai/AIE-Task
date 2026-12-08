"""Phase 1 tests: upload, detection, dedup, limits, auth, rate limit, status, metrics."""

from __future__ import annotations

import io
import zipfile

import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.security import rate_limiter
from tests.conftest import make_minimal_pdf, make_minimal_png, make_minimal_xlsx


def test_auth_required(client: TestClient) -> None:
    resp = client.get("/documents")
    assert resp.status_code == 401
    assert resp.json()["error"]["code"] == "UNAUTHORIZED"

    resp2 = client.get("/documents", headers={"X-API-Key": "wrong"})
    assert resp2.status_code == 401


def test_health_endpoint(client: TestClient) -> None:
    resp = client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["services"]["db"] == "ok"


def test_upload_three_mixed_files_and_dedup(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    pdf_bytes = make_minimal_pdf()
    files = [
        ("files", ("invoice.pdf", pdf_bytes, "application/pdf")),
        ("files", ("scan.png", make_minimal_png(), "image/png")),
        ("files", ("ledger.xlsx", make_minimal_xlsx(), "application/octet-stream")),
    ]
    resp = client.post("/documents", files=files, headers=auth_headers)
    assert resp.status_code == 202
    results = resp.json()["results"]
    assert len(results) == 3
    for r in results:
        assert r["document_id"] is not None
        assert r["error_code"] is None
        assert r["duplicate_of"] is None

    # List documents
    list_resp = client.get("/documents", headers=auth_headers)
    assert list_resp.status_code == 200
    assert list_resp.json()["total"] == 3

    # Dedup: upload same PDF again
    dup_resp = client.post(
        "/documents",
        files=[("files", ("invoice_copy.pdf", pdf_bytes, "application/pdf"))],
        headers=auth_headers,
    )
    assert dup_resp.status_code == 202
    dup_res = dup_resp.json()["results"][0]
    assert dup_res["duplicate_of"] == results[0]["document_id"]

    # Batch status
    ids = ",".join(r["document_id"] for r in results)
    batch_resp = client.get(f"/documents/status?ids={ids}", headers=auth_headers)
    assert batch_resp.status_code == 200
    assert len(batch_resp.json()["items"]) == 3

    # Single status & result & file
    doc_id = results[0]["document_id"]
    st = client.get(f"/documents/{doc_id}/status", headers=auth_headers)
    assert st.status_code == 200
    assert st.json()["status"] == "completed"

    res = client.get(f"/documents/{doc_id}/result", headers=auth_headers)
    assert res.status_code == 200
    assert len(res.json()["history"]) >= 1

    fresp = client.get(f"/documents/{doc_id}/file", headers=auth_headers)
    assert fresp.status_code == 200

    # Metrics
    mresp = client.get("/metrics", headers=auth_headers)
    assert mresp.status_code == 200
    assert mresp.json()["documents"]["total"] == 3


def test_bad_file_in_batch_does_not_fail_batch(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    files = [
        ("files", ("good.csv", b"invoice_number,supplier,total\nINV-1,Acme,10.00\n", "text/csv")),
        ("files", ("bad.exe", b"\x00\x01\x02\x03binarygarbage", "application/octet-stream")),
        ("files", ("empty.pdf", b"", "application/pdf")),
    ]
    resp = client.post("/documents", files=files, headers=auth_headers)
    assert resp.status_code == 202
    results = resp.json()["results"]
    assert results[0]["document_id"] is not None
    assert results[0]["error_code"] is None
    assert results[1]["error_code"] == "UNSUPPORTED_TYPE"
    assert results[2]["error_code"] == "EMPTY_FILE"


def test_zip_bomb_rejected(client: TestClient, auth_headers: dict[str, str]) -> None:
    # Create a tiny zip whose uncompressed content exceeds MAX_xlsx_uncompressed_ratio (100x)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", "<Types></Types>")
        zf.writestr("xl/workbook.xml", "A" * 500_000)
    resp = client.post(
        "/documents",
        files=[("files", ("bomb.xlsx", buf.getvalue(), "application/octet-stream"))],
        headers=auth_headers,
    )
    assert resp.status_code == 202
    assert resp.json()["results"][0]["error_code"] == "ZIP_BOMB_REJECTED"


def test_oversize_file_rejected(
    client: TestClient, auth_headers: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("MAX_UPLOAD_MB", "1")
    get_settings.cache_clear()
    big_data = b"x" * (1024 * 1024 + 10)
    resp = client.post(
        "/documents",
        files=[("files", ("big.csv", big_data, "text/csv"))],
        headers=auth_headers,
    )
    assert resp.status_code == 202
    assert resp.json()["results"][0]["error_code"] == "FILE_TOO_LARGE"


def test_rate_limit_enforced(
    client: TestClient, auth_headers: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("RATE_LIMIT_GENERAL_PER_MIN", "3")
    get_settings.cache_clear()
    rate_limiter.reset()

    for _ in range(3):
        assert client.get("/documents", headers=auth_headers).status_code == 200
    resp = client.get("/documents", headers=auth_headers)
    assert resp.status_code == 429
    assert resp.json()["error"]["code"] == "RATE_LIMITED"

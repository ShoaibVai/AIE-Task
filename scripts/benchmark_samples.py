"""Benchmark the Document Intelligence pipeline on real sampled datasets (PDF, TIFF, XLSX, CSV, PNG, JPG)."""

from __future__ import annotations

import argparse
import collections
import datetime as dt
import json
import math
import os
import platform
import statistics
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient

import app.ocr as ocr_mod
from app.config import get_settings
from app.db import Base, get_engine, get_session_factory, reset_engine
from app.main import app
from app.models import Page
from app.security import rate_limiter

SUPPORTED_EXTS = {".pdf", ".tif", ".tiff", ".png", ".jpg", ".jpeg", ".xlsx", ".xls", ".csv"}


def _p95(vals: list[float]) -> float:
    if not vals:
        return 0.0
    s = sorted(vals)
    idx = min(len(s) - 1, max(0, math.ceil(0.95 * len(s)) - 1))
    return s[idx]


def _classify_sample(path: Path, root: Path) -> tuple[str, str, str]:
    rel = path.relative_to(root)
    parts = rel.parts
    ext = path.suffix.lower()
    ftype = {".tif": "tiff", ".tiff": "tiff", ".jpeg": "jpg"}.get(ext, ext.lstrip("."))

    if parts[0] == "pdf_samples":
        dataset = "pdf.zip"
        # e.g. pdf_samples/docs/chart/...
        data_type = parts[2] if len(parts) > 3 and parts[1] == "docs" else "other"
    elif parts[0] == "tiff_samples":
        dataset = "tiff.zip"
        # e.g. tiff_samples/test/invoice/...
        data_type = parts[2] if len(parts) > 3 and parts[1] == "test" else "other"
    else:
        dataset = "xlxs_csv_png.zip"
        if ftype in ("xlsx", "xls", "csv"):
            data_type = "spreadsheet"
        elif ftype == "pdf":
            data_type = "report_pdf"
        else:
            data_type = "dashboard_image"
    return dataset, ftype, data_type


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--samples-dir", default="data/real_samples")
    parser.add_argument("--out", default="docs/BENCHMARK_SAMPLES.md")
    parser.add_argument("--diag", default="data/benchmark_samples_diag.json")
    parser.add_argument("--llm-mode", default="fake")
    parser.add_argument("--ocr-engine", default="rapidocr")
    args = parser.parse_args()

    samples_root = Path(args.samples_dir)
    files = sorted(
        p for p in samples_root.rglob("*")
        if p.is_file() and p.suffix.lower() in SUPPORTED_EXTS
    )
    assert files, f"No supported files found in {samples_root}"
    print(f"Found {len(files)} supported sample files. Starting benchmark (LLM={args.llm_mode}, OCR={args.ocr_engine})...")

    records: list[dict[str, Any]] = []

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
        db_path = Path(tmpdir) / "bench.db"
        up_dir = Path(tmpdir) / "uploads"
        up_dir.mkdir(parents=True, exist_ok=True)

        os.environ["DATABASE_URL"] = f"sqlite:///{db_path}"
        os.environ["UPLOAD_DIR"] = str(up_dir)
        os.environ["API_KEY"] = "bench-key"
        os.environ["CELERY_TASK_ALWAYS_EAGER"] = "true"
        os.environ["LLM_MODE"] = args.llm_mode
        os.environ["OCR_ENGINE"] = args.ocr_engine
        os.environ["RATE_LIMIT_GENERAL_PER_MIN"] = "100000"
        os.environ["RATE_LIMIT_UPLOAD_PER_MIN"] = "100000"

        get_settings.cache_clear()
        ocr_mod._cached_engine = None
        ocr_mod._cached_preferred = None
        rate_limiter.reset()
        reset_engine(f"sqlite:///{db_path}")

        from app.worker import celery_app

        celery_app.conf.task_always_eager = True
        Base.metadata.create_all(bind=get_engine())
        headers = {"X-API-Key": "bench-key"}

        t_suite_start = time.perf_counter()
        with TestClient(app) as client:
            for idx, path in enumerate(files, 1):
                dataset, ftype, data_type = _classify_sample(path, samples_root)
                size_kb = path.stat().st_size / 1024.0
                t0 = time.perf_counter()
                try:
                    with open(path, "rb") as fh:
                        up = client.post(
                            "/documents",
                            files={"files": (path.name, fh, "application/octet-stream")},
                            headers=headers,
                        )
                    elapsed = time.perf_counter() - t0
                    up_json = up.json()
                    res0 = up_json["results"][0]
                except Exception as exc:
                    elapsed = time.perf_counter() - t0
                    records.append({
                        "file": str(path.relative_to(samples_root)),
                        "dataset": dataset,
                        "file_type": ftype,
                        "data_type": data_type,
                        "size_kb": round(size_kb, 2),
                        "status": "client_error",
                        "error": str(exc),
                        "elapsed_s": round(elapsed, 4),
                    })
                    continue

                if res0.get("error_code") is not None:
                    records.append({
                        "file": str(path.relative_to(samples_root)),
                        "dataset": dataset,
                        "file_type": ftype,
                        "data_type": data_type,
                        "size_kb": round(size_kb, 2),
                        "status": "rejected",
                        "error": f"{res0['error_code']}: {res0.get('error_message')}",
                        "elapsed_s": round(elapsed, 4),
                    })
                    continue

                doc_id = res0["document_id"]
                st = client.get(f"/documents/{doc_id}/status", headers=headers).json()
                status = st["status"]
                pages_total = st.get("pages_total", 0)
                error_msg = st.get("error")

                ocr_pages = 0
                native_pages = 0
                confs: list[float] = []
                total_chars = 0
                non_empty_pages = 0
                invoices_count = 0
                needs_review_count = 0
                val_errors_count = 0
                rows_count = 0

                if status == "completed":
                    doc_res = client.get(f"/documents/{doc_id}/result", headers=headers).json()
                    invs = doc_res.get("invoices", [])
                    invoices_count = len(invs)
                    needs_review_count = sum(1 for inv in invs if inv.get("needs_review"))
                    val_errors_count = sum(len(inv.get("validation_errors", [])) for inv in invs)
                    rows_count = len(doc_res.get("spreadsheet_rows", []))

                    with get_session_factory()() as sdb:
                        pgs = sdb.query(Page).filter(Page.document_id == doc_id).all()
                        for pg in pgs:
                            if pg.ocr_used:
                                ocr_pages += 1
                            else:
                                native_pages += 1
                            if pg.ocr_confidence is not None:
                                confs.append(float(pg.ocr_confidence))
                            txt = (pg.text or "").strip()
                            total_chars += len(txt)
                            if txt:
                                non_empty_pages += 1

                records.append({
                    "file": str(path.relative_to(samples_root)),
                    "dataset": dataset,
                    "file_type": ftype,
                    "data_type": data_type,
                    "size_kb": round(size_kb, 2),
                    "status": status,
                    "duplicate": bool(res0.get("duplicate", False)),
                    "error": error_msg,
                    "elapsed_s": round(elapsed, 4),
                    "pages_total": pages_total,
                    "ocr_pages": ocr_pages,
                    "native_pages": native_pages,
                    "avg_ocr_conf": round(statistics.mean(confs), 4) if confs else None,
                    "total_chars": total_chars,
                    "non_empty_pages": non_empty_pages,
                    "invoices_extracted": invoices_count,
                    "needs_review": needs_review_count,
                    "validation_errors": val_errors_count,
                    "spreadsheet_rows": rows_count,
                })

                if idx % 25 == 0 or idx == len(files):
                    print(f"  Processed {idx}/{len(files)} ({time.perf_counter() - t_suite_start:.1f}s elapsed)")

        total_wall = time.perf_counter() - t_suite_start
        get_engine().dispose()

    # Aggregate statistics
    def _summarize(group_recs: list[dict[str, Any]]) -> dict[str, Any]:
        n = len(group_recs)
        comp = [r for r in group_recs if r["status"] == "completed"]
        fail = [r for r in group_recs if r["status"] not in ("completed",)]
        latencies = [r["elapsed_s"] for r in group_recs]
        pages = sum(r.get("pages_total", 0) for r in comp)
        ocr_pgs = sum(r.get("ocr_pages", 0) for r in comp)
        confs = [r["avg_ocr_conf"] for r in comp if r.get("avg_ocr_conf") is not None]
        non_empty = sum(1 for r in comp if r.get("total_chars", 0) > 0 or r.get("spreadsheet_rows", 0) > 0)
        invs = sum(r.get("invoices_extracted", 0) for r in comp)
        rows = sum(r.get("spreadsheet_rows", 0) for r in comp)
        return {
            "count": n,
            "completed": len(comp),
            "failed": len(fail),
            "success_rate": (len(comp) / n * 100.0) if n else 0.0,
            "pages": pages,
            "ocr_pages": ocr_pgs,
            "avg_conf": statistics.mean(confs) if confs else None,
            "non_empty_rate": (non_empty / len(comp) * 100.0) if comp else 0.0,
            "invoices": invs,
            "rows": rows,
            "avg_s": statistics.mean(latencies) if latencies else 0.0,
            "p50_s": statistics.median(latencies) if latencies else 0.0,
            "p95_s": _p95(latencies),
            "total_s": sum(latencies),
        }

    by_ftype: dict[str, list[dict[str, Any]]] = collections.defaultdict(list)
    by_dtype: dict[tuple[str, str], list[dict[str, Any]]] = collections.defaultdict(list)
    for r in records:
        by_ftype[r["file_type"]].append(r)
        by_dtype[(r["dataset"], r["data_type"])].append(r)

    overall = _summarize(records)
    failures = [r for r in records if r["status"] != "completed"]

    # Write markdown report
    lines = [
        "# Sample Dataset Evaluation & Benchmark Report",
        "",
        f"- **Timestamp (UTC)**: {dt.datetime.now(dt.timezone.utc).isoformat()}",
        f"- **LLM Mode**: `{args.llm_mode}`",
        f"- **OCR Engine**: `{args.ocr_engine}`",
        f"- **Hardware**: `{platform.machine()}` / `{platform.processor()}` / Python `{platform.python_version()}` / `{os.cpu_count()}` CPUs",
        f"- **Total Sampled Files**: **{overall['count']}** (Completed: **{overall['completed']}**, Failed/Rejected: **{overall['failed']}**, Success Rate: **{overall['success_rate']:.1f}%**)",
        f"- **Total Wall Time**: **{total_wall:.2f}s** | **Total Pages Processed**: **{overall['pages']}** (OCR pages: **{overall['ocr_pages']}**)",
        f"- **Throughput**: **{overall['count'] / total_wall:.2f} docs/s** | **{overall['pages'] / total_wall:.2f} pages/s**",
        "",
        "## Benchmark by File Type",
        "| File Type | Files | Completed | Success % | Pages | OCR Pages | Non-Empty % | Avg OCR Conf | Avg (s) | P50 (s) | P95 (s) |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for ft in sorted(by_ftype):
        s = _summarize(by_ftype[ft])
        conf_str = f"{s['avg_conf']:.3f}" if s["avg_conf"] is not None else "-"
        lines.append(
            f"| `{ft}` | {s['count']} | {s['completed']} | {s['success_rate']:.1f}% | "
            f"{s['pages']} | {s['ocr_pages']} | {s['non_empty_rate']:.1f}% | {conf_str} | "
            f"{s['avg_s']:.3f} | {s['p50_s']:.3f} | {s['p95_s']:.3f} |"
        )

    lines.extend([
        "",
        "## Benchmark by Dataset & Data Type",
        "| Dataset | Data Type | Files | Completed | Success % | Pages | Non-Empty % | Avg OCR Conf | Invoices | Rows | Avg (s) | P95 (s) |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ])
    for (ds, dt_name) in sorted(by_dtype):
        s = _summarize(by_dtype[(ds, dt_name)])
        conf_str = f"{s['avg_conf']:.3f}" if s["avg_conf"] is not None else "-"
        lines.append(
            f"| `{ds}` | `{dt_name}` | {s['count']} | {s['completed']} | {s['success_rate']:.1f}% | "
            f"{s['pages']} | {s['non_empty_rate']:.1f}% | {conf_str} | {s['invoices']} | {s['rows']} | "
            f"{s['avg_s']:.3f} | {s['p95_s']:.3f} |"
        )

    lines.extend([
        "",
        "## Failures & Rejections",
        "| File | File Type | Data Type | Status | Error |",
        "|---|---|---|---|---|",
    ])
    if failures:
        for f in failures[:50]:
            lines.append(f"| `{f['file']}` | `{f['file_type']}` | `{f['data_type']}` | `{f['status']}` | {f.get('error')} |")
    else:
        lines.append("| *(none)* | - | - | - | - |")

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    diag_path = Path(args.diag)
    diag_path.parent.mkdir(parents=True, exist_ok=True)
    diag_path.write_text(json.dumps({"overall": overall, "records": records}, indent=2), encoding="utf-8")

    print(f"\nDone! Wrote {out_path} and {diag_path}")
    print(f"Overall: {overall['completed']}/{overall['count']} completed ({overall['success_rate']:.1f}%), {overall['pages']} pages in {total_wall:.2f}s")


if __name__ == "__main__":
    main()

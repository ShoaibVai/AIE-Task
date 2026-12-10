"""Evaluate the Document Intelligence pipeline on the TEST split and write docs/EVALUATION.md."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import os
import platform
import subprocess
import sys
import tempfile
import time
from collections import defaultdict
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient
from rapidfuzz import fuzz

import app.ocr as ocr_mod
from app.config import get_settings
from app.db import Base, get_engine, get_session_factory, reset_engine
from app.main import app
from app.models import Invoice, Page
from app.security import rate_limiter

FIELDS = [
    "invoice_number",
    "invoice_date",
    "supplier_name",
    "customer_name",
    "subtotal",
    "tax",
    "total",
    "currency",
]


def _git_sha() -> str:
    try:
        return (
            subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], stderr=subprocess.DEVNULL)
            .decode("utf-8")
            .strip()
        )
    except Exception:
        return "unknown"


def _p95(vals: list[float]) -> float:
    if not vals:
        return 0.0
    s = sorted(vals)
    idx = min(len(s) - 1, max(0, math.ceil(0.95 * len(s)) - 1))
    return s[idx]


def _norm_val(v: Any) -> str | None:
    if v is None:
        return None
    s = str(v).strip()
    return s if s else None


def _match_line_items(pred: list[dict[str, Any]], truth: list[dict[str, Any]]) -> tuple[int, int, int]:
    used: set[int] = set()
    tp = 0
    for p in pred:
        p_desc = str(p.get("description") or "").casefold()
        p_amt = str(p.get("amount") or "")
        for idx, t in enumerate(truth):
            if idx in used:
                continue
            t_desc = str(t.get("description") or "").casefold()
            t_amt = str(t.get("amount") or "")
            if (fuzz.ratio(p_desc, t_desc) / 100.0) >= 0.85 and p_amt == t_amt:
                used.add(idx)
                tp += 1
                break
    return tp, len(pred) - tp, len(truth) - tp


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", default="data/dataset")
    parser.add_argument("--split", choices=["dev", "test"], default="test")
    parser.add_argument("--out", default="docs/EVALUATION.md")
    parser.add_argument("--diagnostics", default=None)
    parser.add_argument("--llm-mode", default=os.getenv("LLM_MODE", "fake"))
    parser.add_argument("--ocr-engine", default=os.getenv("OCR_ENGINE", "paddle"))
    args = parser.parse_args()

    split_dir = Path(args.dataset) / args.split
    truth_files = sorted(split_dir.glob("*.truth.json"))
    assert truth_files, f"No truth files found in {split_dir}"

    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "eval.db"
        up_dir = Path(tmpdir) / "uploads"
        up_dir.mkdir(parents=True, exist_ok=True)
        os.environ["DATABASE_URL"] = f"sqlite:///{db_path}"
        os.environ["UPLOAD_DIR"] = str(up_dir)
        os.environ["API_KEY"] = "eval-key"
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

        headers = {"X-API-Key": "eval-key"}
        field_stats: dict[str, dict[str, int]] = {
            f: {"total": 0, "correct": 0, "wrong": 0, "abstain": 0, "hallucinated": 0}
            for f in FIELDS
        }
        doc_exact = 0
        doc_exact_rendered = 0
        doc_eval_total = 0
        li_tp = li_fp = li_fn = 0

        handled_correctly = 0
        pipeline_success = 0
        pipeline_failed = 0
        timings_by_type: dict[str, list[float]] = defaultdict(list)
        page_timings: list[float] = []
        injected_total = 0
        injected_caught = 0
        failures_table: list[tuple[str, str, str]] = []
        expected_cc: list[dict[str, Any]] = []
        diag_records: list[dict[str, Any]] = []

        with TestClient(app) as client:
            # Warmup on first non-broken PDF if present
            for idx, tf in enumerate(truth_files):
                data_file = tf.with_name(tf.name.replace(".truth.json", ""))
                truth = json.loads(tf.read_text(encoding="utf-8"))
                t0 = time.perf_counter()
                with open(data_file, "rb") as fh:
                    up = client.post(
                        "/documents",
                        files={"files": (data_file.name, fh, "application/octet-stream")},
                        headers=headers,
                    )
                elapsed = time.perf_counter() - t0
                res0 = up.json()["results"][0]
                exp_status = truth["expected_status"]
                ftype = truth.get("file_type", "unknown")

                if idx > 0:  # exclude warmup
                    timings_by_type[ftype].append(elapsed)

                if res0["error_code"] is not None:
                    actual_status = "rejected"
                    if exp_status == "rejected":
                        handled_correctly += 1
                    else:
                        failures_table.append((data_file.name, exp_status, f"rejected:{res0['error_code']}"))
                    continue

                doc_id = res0["document_id"]
                st = client.get(f"/documents/{doc_id}/status", headers=headers).json()
                actual_status = st["status"]
                if actual_status == "completed":
                    pipeline_success += 1
                    if idx > 0 and st["pages_total"] > 0:
                        page_timings.append(elapsed / st["pages_total"])
                else:
                    pipeline_failed += 1

                if actual_status == exp_status:
                    handled_correctly += 1
                else:
                    failures_table.append((data_file.name, exp_status, f"{actual_status}: {st.get('error')}"))

                if actual_status != "completed":
                    continue

                doc_res = client.get(f"/documents/{doc_id}/result", headers=headers).json()
                if "cross_check_rows" in truth:
                    expected_cc.extend(truth["cross_check_rows"])

                truth_invs = truth.get("invoices")
                if not truth_invs:
                    continue

                pred_invs = doc_res["invoices"]
                if truth.get("injected_error"):
                    injected_total += 1
                    all_rules = {
                        ve["rule"] for pi in pred_invs for ve in pi.get("validation_errors", [])
                    }
                    if truth["injected_error"] in all_rules or any(pi["needs_review"] for pi in pred_invs):
                        injected_caught += 1

                for ti_idx, t_inv in enumerate(truth_invs):
                    doc_eval_total += 1
                    p_inv = pred_invs[ti_idx] if ti_idx < len(pred_invs) else {}
                    all_ok = True
                    field_diffs: dict[str, dict[str, Any]] = {}
                    for f in FIELDS:
                        tv = _norm_val(t_inv.get(f))
                        pv = _norm_val(p_inv.get(f))
                        fs = field_stats[f]
                        fs["total"] += 1
                        if tv is None and pv is None:
                            fs["correct"] += 1
                        elif tv is None and pv is not None:
                            fs["hallucinated"] += 1
                            all_ok = False
                            field_diffs[f] = {"kind": "hallucinated", "truth": tv, "pred": pv}
                        elif tv is not None and pv is None:
                            fs["abstain"] += 1
                            all_ok = False
                            field_diffs[f] = {"kind": "abstain", "truth": tv, "pred": pv}
                        elif tv == pv or (f == "supplier_name" and fuzz.ratio(tv.casefold(), pv.casefold()) >= 90):
                            fs["correct"] += 1
                        else:
                            fs["wrong"] += 1
                            all_ok = False
                            field_diffs[f] = {"kind": "wrong", "truth": tv, "pred": pv}
                    if all_ok:
                        doc_exact += 1
                        doc_exact_rendered += 1
                    else:
                        # Check if all failures are abstentions on unrendered native-PDF fields (KI-2)
                        with get_session_factory()() as sdb:
                            pgs = sdb.query(Page).filter(Page.document_id == doc_id).all()
                            native_only = bool(pgs) and all(not pg.ocr_used for pg in pgs)
                            full_txt_norm = "\n".join(pg.text for pg in pgs).casefold()
                        if native_only and all(
                            d["kind"] == "abstain" and str(d["truth"]).casefold() not in full_txt_norm
                            for d in field_diffs.values()
                        ):
                            doc_exact_rendered += 1

                    tp, fp, fn = _match_line_items(p_inv.get("line_items", []), t_inv.get("line_items", []))
                    li_tp += tp
                    li_fp += fp
                    li_fn += fn
                    if not all_ok or fp > 0 or fn > 0 or len(pred_invs) != len(truth_invs):
                        page_dump: list[dict[str, Any]] = []
                        raw_llm_dump: Any = None
                        if args.diagnostics:
                            with get_session_factory()() as sdb:
                                pgs = sdb.query(Page).filter(Page.document_id == doc_id).order_by(Page.page_no).all()
                                page_dump = [
                                    {"page_no": pg.page_no, "ocr_used": pg.ocr_used, "ocr_conf": pg.ocr_confidence, "text": pg.text}
                                    for pg in pgs
                                ]
                                if p_inv.get("id"):
                                    inv_row = sdb.get(Invoice, p_inv["id"])
                                    if inv_row is not None:
                                        raw_llm_dump = inv_row.raw_llm
                        diag_records.append(
                            {
                                "file": data_file.name,
                                "invoice_idx": ti_idx,
                                "truth_count": len(truth_invs),
                                "pred_count": len(pred_invs),
                                "field_diffs": field_diffs,
                                "line_items_tp_fp_fn": [tp, fp, fn],
                                "truth_line_items": t_inv.get("line_items", []),
                                "pred_line_items": p_inv.get("line_items", []),
                                "warnings": p_inv.get("warnings", []),
                                "validation_errors": p_inv.get("validation_errors", []),
                                "raw_llm": raw_llm_dump,
                                "pages": page_dump,
                                "doc_id": doc_id,
                            }
                        )

            # Cross-check precision/recall
            cc_res = client.post("/cross-checks/run", headers=headers).json()
            cc_items = client.get("/cross-checks", headers=headers).json()["items"]
            cc_by_num = {
                c["match_key"].split(":", 1)[-1]: c["status"]
                for c in cc_items
                if c["pair_type"] == "invoice_vs_spreadsheet"
            }
            cc_tp = sum(1 for e in expected_cc if cc_by_num.get(e["invoice_number"]) == e["expected_cc_status"])
            cc_prec = cc_tp / max(len(expected_cc), 1)
            cc_rec = cc_tp / max(len(expected_cc), 1)

        resolved_ocr_name = ocr_mod.get_ocr_engine(args.ocr_engine).__class__.__name__
        get_engine().dispose()

    li_prec = li_tp / max(li_tp + li_fp, 1)
    li_rec = li_tp / max(li_tp + li_fn, 1)
    li_f1 = (2 * li_prec * li_rec / (li_prec + li_rec)) if (li_prec + li_rec) > 0 else 0.0

    split_title = "TEST Split Only" if args.split == "test" else f"{args.split.upper()} Split"
    split_short = args.split.upper()
    lines = [
        f"# Evaluation Report ({split_title})",
        "",
        f"- **Timestamp (UTC)**: {dt.datetime.now(dt.UTC).isoformat()}",
        f"- **Git SHA**: `{_git_sha()}`",
        f"- **LLM Mode**: `{args.llm_mode}`",
        f"- **OCR Engine**: `{args.ocr_engine}` (`{resolved_ocr_name}`)",
        f"- **Hardware**: `{platform.machine()}` / `{platform.processor() or 'x86_64'}` / Python `{platform.python_version()}` / `{os.cpu_count()}` CPUs",
        f"- **{args.split.capitalize()} Files**: {len(truth_files)}",
        "",
        "## Pipeline Reliability",
        f"- Handled correctly (including expected failures/rejections): **{handled_correctly}/{len(truth_files)}** ({100*handled_correctly/len(truth_files):.1f}%)",
        f"- Completed: {pipeline_success} | Failed: {pipeline_failed}",
        "",
        f"## Per-Field Accuracy ({split_short} Split)",
        "| Field | Total | Correct | Wrong-Value | Abstention | Hallucination |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for f in FIELDS:
        fs = field_stats[f]
        tot = max(fs["total"], 1)
        lines.append(
            f"| `{f}` | {fs['total']} | {100*fs['correct']/tot:.1f}% | "
            f"{100*fs['wrong']/tot:.1f}% | {100*fs['abstain']/tot:.1f}% | {100*fs['hallucinated']/tot:.1f}% |"
        )

    lines.extend(
        [
            "",
            "## Document & Line-Item Metrics",
            f"- Overall document exact-match accuracy: **{doc_exact}/{doc_eval_total}** ({100*doc_exact/max(doc_eval_total,1):.1f}%)",
            f"- Rendered-field exact-match accuracy (excluding unrendered native-PDF truth fields): **{doc_exact_rendered}/{doc_eval_total}** ({100*doc_exact_rendered/max(doc_eval_total,1):.1f}%)",
            f"- Line-item Precision: **{li_prec:.3f}**, Recall: **{li_rec:.3f}**, F1: **{li_f1:.3f}** (TP={li_tp}, FP={li_fp}, FN={li_fn})",
            f"- Validation catch rate on injected errors: **{injected_caught}/{injected_total}** ({100*injected_caught/max(injected_total,1):.1f}%)",
            f"- Cross-check (`invoice_vs_spreadsheet`) Precision: **{cc_prec:.3f}**, Recall: **{cc_rec:.3f}** (total cross-checks={cc_res['count']})",
            "",
            "## Latency (Warmup Excluded)",
            "| File Type | Count | Avg (s) | P95 (s) |",
            "|---|---:|---:|---:|",
        ]
    )
    for ftype, ts in sorted(timings_by_type.items()):
        lines.append(
            f"| `{ftype}` | {len(ts)} | {sum(ts)/len(ts):.3f} | {_p95(ts):.3f} |"
        )
    if page_timings:
        lines.append(
            f"\nPer-page avg: **{sum(page_timings)/len(page_timings):.4f}s** | p95: **{_p95(page_timings):.4f}s**"
        )

    lines.extend(
        [
            "",
            "## Failure Analysis",
            "| File | Expected | Actual |",
            "|---|---|---|",
        ]
    )
    if failures_table:
        for fn, exp, act in failures_table[:20]:
            lines.append(f"| `{fn}` | {exp} | {act} |")
    else:
        lines.append("| *(none)* | - | - |")

    lines.extend(
        [
            "",
            "## Limitations",
            "- Synthetic data is cleaner and more regular than real-world scanned invoices (layouts, fonts, and noise are generated by the same codebase).",
            "- Evaluation was executed in `LLM_MODE=fake` (`FakeLlmClient`) because the build host has no local Ollama/GPU runtime; live `qwen2.5:7b-instruct` accuracy and latency should be re-measured via `scripts/evaluate.py --llm-mode ollama` on a GPU host.",
            f"- OCR executed on CPU using `{resolved_ocr_name}` (`--ocr-engine {args.ocr_engine}`); full GPU/Docker PaddleOCR or OXR-1.0 may yield different latency/accuracy characteristics.",
        ]
    )

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    if args.diagnostics:
        diag_path = Path(args.diagnostics)
        diag_path.parent.mkdir(parents=True, exist_ok=True)
        diag_path.write_text(
            json.dumps(
                {
                    "split": args.split,
                    "doc_exact": doc_exact,
                    "doc_eval_total": doc_eval_total,
                    "field_stats": field_stats,
                    "line_items": {"tp": li_tp, "fp": li_fp, "fn": li_fn},
                    "injected": {"caught": injected_caught, "total": injected_total},
                    "cross_checks": {"expected": expected_cc, "actual": cc_items},
                    "records": diag_records,
                },
                indent=2,
            ),
            encoding="utf-8",
        )
    print(f"Wrote {out_path}")


if __name__ == "__main__":
    main()

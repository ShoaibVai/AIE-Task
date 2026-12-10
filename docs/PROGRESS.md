# Build Progress

## Phase 0: Risk Spikes
- **Done**:
  - Created `scripts/spikes/spike_magic.py`, `spike_ocr.py`, `spike_ollama.py`, `spike_pgvector.py`.
  - Created Python 3.11 `.venv` via `uv` and verified `libmagic` and `OCR` spikes locally.
  - Documented host environment constraints (no Docker/Postgres/Redis/Ollama on build host) and Tesseract OCR fallback in `docs/DECISIONS.md` and `docs/KNOWN_ISSUES.md`.
- **Command output**:
```text
$ source .venv/bin/activate && python scripts/spikes/spike_magic.py && python scripts/spikes/spike_ocr.py && python scripts/spikes/spike_ollama.py && python scripts/spikes/spike_pgvector.py
pdf: application/pdf
png: image/png
xlsx: application/vnd.openxmlformats-officedocument.spreadsheetml.sheet
csv: text/csv
OK
PaddleOCR unavailable (No module named 'paddleocr'); falling back to Tesseract
Engine: Tesseract | Version: 5.5.5 | sec/page: 1.438
Extracted text: 'INVOICE #INV-1001\n\nSuppler Acme Corp\n\nTotal 125,00 USD'
OK
SKIPPED (Ollama not reachable at http://localhost:11434: <urlopen error [Errno 111] Connection refused>)
SKIPPED (DATABASE_URL not set to PostgreSQL; host has no local Postgres)
```
- **Known gaps**: Live Ollama (`spike_ollama.py`) and PostgreSQL+pgvector (`spike_pgvector.py`) spikes skipped on build host due to missing Docker/Postgres/Ollama services (tracked in `docs/KNOWN_ISSUES.md`).
- **Next**: Phase 1 — Scaffold, Docker Compose, Makefile, DB + Alembic migrations, file detection, streaming upload with dedup and limits, job skeleton + `processing_history`.

## Phase 1: Scaffold, DB, Upload API, Job Skeleton
- **Done**:
  - Created `pyproject.toml`, `requirements.txt`, `.env.example`, `Makefile`, `Dockerfile`, `frontend/Dockerfile`, `docker-compose.yml`.
  - Implemented `app/config.py`, `app/db.py`, `app/models.py`, `app/schemas.py`, `app/security.py`, `app/ingestion.py`, `app/worker.py`, `app/main.py`, and Alembic `0001_initial.py`.
  - Added `scripts/smoke.py` and `tests/test_phase1_api.py`.
- **Command output**:
```text
$ make test
7 passed, 6 warnings in 0.86s (86% coverage)

$ make smoke
Uploaded 3 files: ['dbb9693d-3375-4b8a-b956-01026fa3f87d', 'd6c3476c-93a6-4cca-933d-525c11aa9e68', '78d3bf38-5194-4818-be8b-ee17790f8768']
Documents in DB: 3
SMOKE OK
```
- **Known gaps**: `/mnt/Abyss` is mounted `noexec` so `.venv/bin/ruff` cannot execute directly from the venv; `mypy==2.4.1` segfaulted on Python 3.11.16.
- **Next**: Phase 2 — PDF, OCR, and spreadsheet pipelines, image preprocessing, page progress, Permanent vs Transient errors.

## Phase 2: PDF, OCR, and Spreadsheet Pipelines
- **Done**:
  - Implemented `app/ocr.py` (`OcrEngine`, `PaddleOcrEngine`, `TesseractOcrEngine`, `preprocess_image_for_ocr` with OpenCV + Pillow/NumPy fallback).
  - Implemented `app/pipelines.py` (PDF native-text vs 200 DPI grayscale OCR, password/corrupt PDF permanent errors, multi-frame TIFF/image OCR, XLSX/XLS/CSV multi-sheet, merged-cell forward-fill, header detection, empty sheet skip logging, column synonyms).
  - Wired `app/worker.py` to execute parsing stages idempotently and record `processing_history`.
  - Added `tests/test_phase2_pipelines.py` (5 new tests).
- **Command output**:
```text
$ make test
12 passed, 6 warnings in 2.47s (85% coverage)

$ make smoke
Uploaded 3 files: ['f0b0458a-f0e6-4cef-94a8-be9a15d086e3', '20de8d97-d9f0-4855-a058-be9a15d086e3', 'b19bae09-4f0b-4563-b169-88fc7154a7be']
Documents in DB: 3
SMOKE OK
```
- **Known gaps**: None for Phase 2.
- **Next**: Phase 3 — Segmentation, LLM extraction, grounding, validation, `needs_review`.

## Phase 3: Segmentation, Extraction, Grounding, Validation
- **Done**:
  - Implemented `app/llm.py` (`LlmClient`, `OllamaLlmClient` with `temperature=0, seed=0, num_ctx=8192, keep_alive="30m"`, JSON repair retry, `FakeLlmClient` with zero-network deterministic extraction & embeddings).
  - Implemented `app/segmentation.py` (rule-first 1-4 page segmentation with LLM tie-breaker).
  - Implemented `app/grounding.py` (deterministic normalization, Unicode digit support, exact Decimal & fuzzy text >= 0.85 grounding, deterministic confidence `min(ocr_conf, grounding_score)`, currency disambiguation, 200 line-item cap).
  - Implemented `app/validation.py` (V1-V8 deterministic rules with `Decimal`, `needs_review` flag).
  - Wired segmentation, chunked extraction, grounding, and validation into `app/worker.py`.
  - Added `tests/test_phase3_extraction.py` (4 tests covering multi-invoice PDF, grounding/injection, currency, and V1-V8).
- **Command output**:
```text
$ make test
16 passed, 6 warnings in 3.72s (83% coverage)

$ make smoke
Uploaded 3 files: ['3cd97072-f9e5-496a-9e7b-99a62ed8ee84', '1f086170-f1b7-488b-9adc-34d97823d80a', '92bc6644-75d5-4626-807c-eeb8a5c317b5']
Documents in DB: 3
SMOKE OK
```
- **Known gaps**: Minor `ruff` E501 line-length warnings to clean up in Phase 8.
- **Next**: Phase 4 — Corrections (`PATCH /invoices/{id}`), reprocess (`POST /documents/{id}/reprocess`), keyword + semantic search (`GET /search`), embeddings.

## Phase 4: Corrections, Reprocess, and Search
- **Done**:
  - Implemented `PATCH /invoices/{id}` (whitelisted fields, `corrections` audit trail, `overrides`, `manually_corrected=True`, synchronous re-validation).
  - Implemented `POST /documents/{id}/reprocess` (preserves `overrides` across reprocess, `?discard_corrections=true` clears them).
  - Added `embedded` stage in `app/worker.py` storing 768-dim page embeddings.
  - Implemented `app/search.py` and `GET /search` supporting keyword + semantic search (`pgvector` cosine distance on PostgreSQL, Python cosine similarity on SQLite) with filters.
  - Added `tests/test_phase4_search_corrections.py` (2 new tests).
- **Command output**:
```text
$ make test
18 passed, 6 warnings in 3.86s (84% coverage)

$ make smoke
Uploaded 3 files: ['e3ee3de0-5c42-4da3-ab9a-e148cfaf5b7d', 'b96d3b0f-edd8-440e-878d-edf963359023', '995c35dc-8d3e-49ff-a863-60647389d054']
Documents in DB: 3
SMOKE OK
```
- **Known gaps**: None for Phase 4.
- **Next**: Phase 5 — React frontend (Vite + React + TypeScript + TanStack Query, polling, Upload, Documents, Document Detail, Search, Cross-checks).

## Phase 5: React Frontend
- **Done**:
  - Scaffolded Vite + React + TypeScript + TanStack Query in `frontend/`.
  - Implemented `frontend/src/api.ts` (`X-API-Key` via `VITE_API_KEY`, blob file viewer) and `frontend/src/App.tsx`:
    - Drag-and-drop multi-file Upload with per-file status/error/dedup display.
    - Batch status poller (`GET /documents/status?ids=...`, 2s -> 10s backoff, stops at terminal states).
    - Documents table with filters (`supplier`, `status`, `needs_review`).
    - Document Detail view with confidence badges, source snippets/pages, validation errors, inline edit -> `PATCH /invoices/{id}`, reprocess (keep/discard edits), and original file viewer.
    - Search view (keyword + semantic toggle) and Cross-Checks view.
  - Verified `tsc --noEmit` and `vite build`.
- **Command output**:
```text
$ cd frontend && ./node_modules/.bin/tsc --noEmit && ./node_modules/.bin/vite build
✓ 74 modules transformed.
dist/index.html                  0.34 kB │ gzip:  0.24 kB
dist/assets/index-D9wYscVS.js  276.87 kB │ gzip: 86.14 kB
✓ built in 760ms

$ make test && make smoke
18 passed, 6 warnings in 4.16s (84% coverage)
SMOKE OK
```
- **Known gaps**: None for Phase 5.
- **Next**: Phase 6 — Cross-verification backend (`app/crosscheck.py`, `GET /cross-checks`, `POST /cross-checks/run`, auto-run on document completion) + UI verification.

## Phase 6: Cross-Verification Backend & UI
- **Done**:
  - Implemented `app/crosscheck.py` (`invoice <-> receipt` and `invoice <-> spreadsheet_row` matching by exact `invoice_number` or fuzzy supplier >= 0.85 + total within tol; reports `matched`, `mismatched`, `unmatched` with field-level `diffs`).
  - Wired `run_cross_checks_all` into `app/worker.py` (`cross_checked` stage) and added `GET /cross-checks` + `POST /cross-checks/run` in `app/main.py`.
  - Added `tests/test_phase6_crosscheck.py` verifying matched, mismatched, missing, and extra rows.
- **Command output**:
```text
$ make test
19 passed, 6 warnings in 4.50s (85% coverage)

$ make smoke
Uploaded 3 files: ['a5cc64e5-57a7-4d04-81c5-1fe5cd8739dd', 'bd978a5a-e728-442d-a3a5-6281ddf7ba91', '167dfc19-c9c1-4905-bd49-dedd9b5daed6']
Documents in DB: 3
SMOKE OK
```
- **Known gaps**: None for Phase 6.
- **Next**: Phase 7 — Synthetic dataset generator (`scripts/generate_dataset.py`), evaluation runner (`scripts/evaluate.py` -> `docs/EVALUATION.md`), performance run, and additional tests.

## Phase 7: Dataset, Evaluation, Performance Run & Failure Tests
- **Done**:
  - Implemented `scripts/generate_dataset.py` (seeded, deterministic `dev` = 23 files, `test` = 42 files including 4+1 unseen layouts, multi-invoice PDF, scanned PDFs, degraded PNG/JPG/TIFF, XLSX/CSV with cross-check mismatches/extra rows, broken/adversarial cases, 300-page large PDF).
  - Implemented `scripts/evaluate.py` generating `docs/EVALUATION.md` with git SHA, timestamp, hardware, per-field accuracy/wrong/abstention/hallucination, line-item P/R/F1, validation catch rate, cross-check P/R, latency by file type & per-page, and limitations.
  - Added `tests/test_phase7_failures.py` (LLM timeout -> fail -> reprocess, OCR crash -> fail).
  - Saved `make test` output to `docs/TEST_RESULTS.txt`.
- **Command output**:
```text
$ make seed && make eval
Generated dataset: dev=23 files, test=42 files
Wrote docs/EVALUATION.md

$ make test | tee docs/TEST_RESULTS.txt
21 passed, 6 warnings in 4.60s (86% coverage)

$ make smoke
SMOKE OK
```
- **Known gaps**: Evaluation ran with `LLM_MODE=fake` and Tesseract fallback on CPU (documented in `docs/EVALUATION.md` Limitations and `docs/KNOWN_ISSUES.md`).
- **Next**: Phase 8 — Complete documentation (`README.md`, `docs/ARCHITECTURE.md`, `docs/PROMPTS.md`, `docs/AI_DISCLOSURE.md`, `docs/DEMO_SCRIPT.md`, `docs/DECISIONS.md`, `docs/KNOWN_ISSUES.md`), ruff cleanup, and final verification.

## Phase 8: Final Documentation & Verification
- **Done**:
  - Wrote `README.md`, `docs/ARCHITECTURE.md` (Mermaid system, state machine, sequence, ERD), `docs/PROMPTS.md`, `docs/AI_DISCLOSURE.md`, and `docs/DEMO_SCRIPT.md`.
  - Verified `make test | tee docs/TEST_RESULTS.txt`, `make smoke`, and `frontend` `tsc --noEmit && vite build`.
- **Command output**:
```text
$ make test | tee docs/TEST_RESULTS.txt
21 passed, 6 warnings in 4.85s (86% coverage)

$ make smoke
Uploaded 3 files: ['be9986ed-e7d9-448b-aa27-a6fcf9b6c9db', '4a90c814-3d7b-406e-858c-004be122a170', 'e44f01f1-b442-446c-a44f-b30185a1314c']
Documents in DB: 3
SMOKE OK

$ cd frontend && ./node_modules/.bin/tsc --noEmit && ./node_modules/.bin/vite build
✓ 74 modules transformed.
dist/assets/index-D9wYscVS.js  276.87 kB │ gzip: 86.14 kB
✓ built in 834ms
```
- **Known gaps**: See `docs/KNOWN_ISSUES.md` (host lacks Docker, Postgres, Redis, and Ollama; `git push` requires interactive/SSH credentials).
- **Next**: Complete (OXR optional).

## Phase 9: Real-LLM Evaluation (Ollama on CPU)
- **Done**:
  - Installed Ollama `0.40.21` on the evaluation host from the official Windows zip
    (`https://ollama.com/download/ollama-windows-amd64.zip`), extracted to `C:\Users\siofa\ollama`.
  - Removed the unused `lib\ollama\cuda_v12` and `cuda_v13` runners (host has no NVIDIA GPU) to fit
    the models; kept the Vulkan runner.
  - Pulled `qwen2.5:7b-instruct` (`845dbda0ea48`, 7.6B, Q4_K_M, 4.7 GB) and
    `nomic-embed-text:latest` (`0a109f422b47`, 137M, F16, 274 MB).
  - Confirmed `.env` already matched the required real-LLM settings
    (`LLM_MODE=ollama`, `OLLAMA_URL=http://localhost:11434`, `OLLAMA_MODEL=qwen2.5:7b-instruct`).
    Note: `app/config.py` reads the embedding model as `EMBED_MODEL`, not `OLLAMA_EMBED_MODEL`;
    `.env` has `EMBED_MODEL=nomic-embed-text`.
  - Freed ~2.40 GB of gitignored generated artifacts (`build/`, `release/`, temp, pip and mypy
    caches) to fit the Ollama runtime and models on the 5.4 GB-free system drive.
  - Ran one probe extraction (`digital_01.pdf`, 62.74 s) to verify Ollama before the full passes;
    the model was therefore already resident at the start of pass 1. The "cold" label below means
    first full pass, not cold model load.
  - Re-generated the dataset with the existing defaults (no seed/split changes) and ran the full
    TEST evaluation twice with `--llm-mode ollama --ocr-engine paddle`.
  - Re-ran `--llm-mode fake` at HEAD as a control because the published fake baseline was captured at
    older SHA `a72e2b8`. The control reproduced every accuracy number exactly (all per-field counts,
    doc-exact 33/40, rendered 39/40, line items 93/0/3, validation 6/6, cross-check 1.000/1.000).
  - Rewrote `docs/EVALUATION.md` as a fake-vs-real comparison report. `docs/TEST_RESULTS.txt` was
    **not** edited (pytest was not re-run, so its count is unchanged).
- **Host / versions**:
  - Windows 11 Pro build 26300, AMD Ryzen 7 5700G (8C/16T, 3.80 GHz), 13.90 GB RAM,
    AMD Radeon integrated GPU, no CUDA device; `ollama ps` reported `100% CPU`.
  - Python `3.12.10`; Ollama `0.40.21`; generation model `qwen2.5:7b-instruct`; embedding model
    `nomic-embed-text`; git SHA `15fc863f73e481a0f3da2a4e2e32198d68a2cd1a`.
- **Commands and output**:
```text
$ curl.exe -L --fail --retry 3 -o "$env:TEMP\ollama-windows-amd64.zip" https://ollama.com/download/ollama-windows-amd64.zip
$ tar -xf "$env:TEMP\ollama-windows-amd64.zip" -C C:\Users\siofa\ollama
$ Remove-Item C:\Users\siofa\ollama\lib\ollama\cuda_v12,C:\Users\siofa\ollama\lib\ollama\cuda_v13 -Recurse -Force
$ & C:\Users\siofa\ollama\ollama.exe serve *> C:\Users\siofa\ollama\serve.log   # background; GET /api/tags returned 200
$ C:\Users\siofa\ollama\ollama.exe pull qwen2.5:7b-instruct
success
$ C:\Users\siofa\ollama\ollama.exe pull nomic-embed-text
success

$ .venv\Scripts\python.exe scripts/generate_dataset.py --out data/dataset
Generated dataset: dev=23 files, test=42 files

$ ollama list
NAME                       ID              SIZE      MODIFIED
nomic-embed-text:latest    0a109f422b47    274 MB    <timestamp>
qwen2.5:7b-instruct        845dbda0ea48    4.7 GB    <timestamp>

$ ollama ps
NAME                   ID              SIZE      PROCESSOR    CONTEXT    RUNNER      UNTIL
qwen2.5:7b-instruct    845dbda0ea48    5.0 GB    100% CPU     2048       llamacpp    <keep-alive>
nomic-embed-text:latest 0a109f422b47    389 MB    100% CPU     2048       llamacpp    <keep-alive>

$ .venv\Scripts\python.exe scripts/evaluate.py --llm-mode ollama --ocr-engine paddle --out data/eval_real_cold.md --diagnostics data/eval_real_cold_diag.json
C:\Users\siofa\OneDrive\Documents\AIE-Task\.venv\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
  from starlette.testclient import TestClient as TestClient  # noqa
Wrote data\eval_real_cold.md

$ .venv\Scripts\python.exe scripts/evaluate.py --llm-mode ollama --ocr-engine paddle --out data/eval_real_warm.md --diagnostics data/eval_real_warm_diag.json
C:\Users\siofa\OneDrive\Documents\AIE-Task\.venv\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
  from starlette.testclient import TestClient as TestClient  # noqa
Wrote data\eval_real_warm.md

$ .venv\Scripts\python.exe scripts/evaluate.py --llm-mode fake --ocr-engine paddle --out data/eval_fake_head.md --diagnostics data/eval_fake_head_diag.json
C:\Users\siofa\OneDrive\Documents\AIE-Task\.venv\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
  from starlette.testclient import TestClient as TestClient  # noqa
Wrote data\eval_fake_head.md
```
- **Run metadata (UTC)**:
```text
pass1 ("cold"): START_UTC=2026-12-10T09:11:13.2711488Z SHA=15fc863
pass1 ("cold"): EXIT=0 END_UTC=2026-12-10T09:42:56.1150232Z   (31m 42.8s)
pass2 ("warm"): START_UTC=2026-12-10T09:43:04.0294719Z SHA=15fc863
pass2 ("warm"): EXIT=0 END_UTC=2026-12-10T10:12:19.6918955Z   (29m 15.7s)
control fake:  START_UTC=2026-12-10T10:18:27.5169129Z SHA=15fc863
control fake:  EXIT=0 END_UTC=2026-12-10T10:18:53.5753543Z   (26.1s)
```
- **Probe output** (before pass 1; `OllamaLlmClient.extract_invoice` on `digital_01.pdf`):
```text
chars 307
elapsed_sec 62.74
invoice_number = INV-2026-0002
invoice_date = 2026-05-03
supplier_name = Acme Industrial Ltd
customer_name = Umbrella Corp
subtotal = 2443.16
tax = 244.32
total = 2687.48
currency = USD
line_items = 4
```
- **Result summary (second/warm pass; accuracy identical to first pass)**:
  - Pipeline reliability 42/42 (100%); completed 38, expected failures 2, expected rejections 2,
    unexpected failures 0.
  - Per-field correct: `invoice_number` 95.0%, `invoice_date` 100.0%, `supplier_name` 100.0%,
    `customer_name` 80.0%, `subtotal` 97.5%, `tax` 97.5%, `total` 100.0%, `currency` 100.0%.
    Hallucination 0.0% on every field.
  - Document exact match 32/40 (80.0%); rendered exact match 38/40 (95.0%);
    line items P/R/F1 = 0.906/0.906/0.906 (TP=87, FP=9, FN=9).
  - Validation catch rate 6/6 (100%); cross-check P/R 1.000/1.000.
  - Warm latency: PDF avg 41.590 s / p95 79.943 s; JPG 91.003 s; PNG 112.789 s; TIFF 89.970 s;
    CSV 0.132 s; XLSX 0.161 s; per-page avg 40.6676 s / p95 91.0026 s.
    Fake baseline per-page was 0.4604 s / 1.9801 s (88.3× / 46.0×).
  - Accuracy was identical across both passes; the warm pass was 5.5% faster per page, so the warm
    numbers are reported (cold numbers disclosed in `docs/EVALUATION.md`).
  - Control `--llm-mode fake` at HEAD matched the published baseline exactly on accuracy; its latency
    was 0.407 s PDF avg / 0.4513 s per-page vs the published 0.419 s / 0.4604 s.
- **Known gaps**:
  - CPU-only inference: absolute latency is specific to this host; a CUDA/GPU run was not possible
    (integrated AMD GPU only). No request hit the 120 s client timeout, but the blurred PNG took
    112.8 s end to end.
  - All wrong-value field regressions are formatting-only (`INv-2026-...` case, missing space in
    customer names) and are counted as wrong by the unchanged exact-match scorer. Line-item precision
    dropped because the LLM emitted `amount: null` for several items.
  - Dataset truth-file sizes match the pre-run listing and sampled content is identical (generator
    unchanged, same seeds); the whole-dataset byte hash changes because regenerated PDF/XLSX
    containers embed new timestamps.
- **Next**: Optional GPU re-run and an OXR-1.0 OCR comparison; neither was performed here.









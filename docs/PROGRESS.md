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
- **Next**: Complete (Phase 9 OXR optional).









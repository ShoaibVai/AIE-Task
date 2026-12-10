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









## Phase 10: Final verification & Docker/pgvector production run
- **Date**: 2026-12-10
- **Context**: a previous attempt recorded a blocked Docker pull
  (`x509: certificate signed by unknown authority`) and no execution of the stack. On retry the same
  host pulled `docker.io/library/python:3.11-slim` successfully, so the failure was transient
  (Docker Desktop/registry proxy), not a repo defect. This section supersedes that blocked note with
  an actual end-to-end run.
- **Environment**: Windows 11, Docker Desktop `29.8.2` (WSL2), Docker Compose `v5.5.1`; host Ollama
  `0.40.21` serving `qwen2.5:7b-instruct` and `nomic-embed-text`; models reused from Phase 9.

### Part 1 — Test suite regeneration (`docs/TEST_RESULTS.txt`)
- **Command** (exact, PowerShell; `Tee-Object` writes UTF-8):
  ```powershell
  .venv\Scripts\python.exe -m pytest -q --cov=app | Tee-Object -FilePath docs/TEST_RESULTS.txt
  ```
- **Output (tail)**:
  ```text
  TOTAL                  2437    400    84%
  33 passed, 1 skipped, 6 warnings in 18.29s
  ```
- **Consistency checks**:
  - `33 passed + 1 skipped = 34`, matching `pytest --collect-only -q` → `34 tests collected in 0.48s`
    and 34 `def test_*` functions across 8 files (`accuracy_efficiency 7, ocr_oxr 3, phase1 7,
    phase2 6, phase3 5, phase4 2, phase6 2, phase7 2`).
  - The coverage table lists all 17 modules under `app/` (`__init__`, `config`, `crosscheck`, `db`,
    `grounding`, `ingestion`, `llm`, `main`, `models`, `ocr`, `pipelines`, `schemas`, `search`,
    `security`, `segmentation`, `validation`, `worker`).
- **Smoke (ephemeral local API, `SQLite` + `CELERY_TASK_ALWAYS_EAGER=true` + `LLM_MODE=fake`)**:
  ```text
  $ .venv\Scripts\python.exe scripts\smoke.py
  Uploaded 3 files: ['0da76667-d858-4e6f-b7dd-20d0ebcf4e20', '5a035167-988a-47b9-af2f-95c42263248f', '9721ffeb-21c8-49a5-b4f0-726a58800ee7']
  Documents in DB: 3
  SMOKE OK
  EXITCODE=0
  ```
- **Fix made (smoke script only)**: the first run printed `SMOKE OK` and then exited `1` because
  `TemporaryDirectory` cleanup hit `PermissionError: [WinError 32] ... smoke.db` while Windows still
  held the SQLite handle. One-line change: `TemporaryDirectory(ignore_cleanup_errors=True)`. The
  smoke assertions themselves were not changed.

### Part 2 — Docker/pgvector production stack
**Configuration changes made before/after the first start (all logged, no business logic):**

| File | Change | Why |
| --- | --- | --- |
| `.dockerignore` (new) | exclude `.venv`, `data/`, `models/`, `frontend/node_modules`, caches, `.env`, `.git` | Without it the build context was ~760 MB and `COPY . .` overwrote the image's Linux `node_modules` with Windows binaries |
| `frontend/.dockerignore` (new) | exclude `node_modules/`, `dist/` | Keep the Vite image's own `npm ci` output |
| `docker-compose.yml` | `api` command = `sh -c "alembic upgrade head && uvicorn ..."` | The image CMD ran only uvicorn; `Base.metadata.create_all()` needs the `vector` extension that only `alembic/versions/0001_initial.py` creates |
| `docker-compose.yml` | healthchecks for `worker-default`, `worker-ocr`, `worker-llm` (`celery ... inspect ping \| grep -q pong`) | Acceptance requires observable worker health |
| `docker-compose.yml` | healthcheck for `frontend` (`wget --spider -q http://127.0.0.1:5173/`) | `localhost` resolves to `::1` in the Alpine image and was refused; Vite listens on IPv4 |
| `scripts/smoke.py` | already supported `API_URL`; no change needed | Reused unchanged against the Docker API |

Reviewed and confirmed unchanged: `postgres` uses `pgvector/pgvector:pg16`; `api`, `worker-default`
and `worker-llm` set `OLLAMA_URL=http://host.docker.internal:11434` with
`extra_hosts: host.docker.internal:host-gateway`; all three workers use
`redis://redis:6379/0` from `.env` (`REDIS_URL`). `.env` was created from `.env.example` with
`LLM_MODE=ollama` and `OLLAMA_URL=http://host.docker.internal:11434`.
Host Ollama was started with `OLLAMA_HOST=0.0.0.0:11434` so containers could reach it; without that
it binds `127.0.0.1` only and `/health` reported `ollama: unavailable`.

**Bring-up**:
```text
$ docker compose up -d --build
...
 Container aie-task-api-1 Healthy
 Container aie-task-frontend-1 Started
EXIT=0
```
```text
$ docker compose ps
NAME                        IMAGE                     COMMAND                  SERVICE          STATUS
aie-task-api-1              aie-task-api              "sh -c 'alembic upgr…"   api              Up 4 minutes (healthy)
aie-task-frontend-1         aie-task-frontend         "docker-entrypoint.s…"   frontend         Up 12 minutes (healthy)
aie-task-postgres-1         pgvector/pgvector:pg16    "docker-entrypoint.s…"   postgres         Up 5 hours (healthy)
aie-task-redis-1            redis:7-alpine            "docker-entrypoint.s…"   redis            Up 5 hours (healthy)
aie-task-worker-default-1   aie-task-worker-default   "celery -A app.worke…"   worker-default   Up 4 minutes (healthy)
aie-task-worker-llm-1       aie-task-worker-llm       "celery -A app.worke…"   worker-llm       Up 4 minutes (healthy)
aie-task-worker-ocr-1       aie-task-worker-ocr       "celery -A app.worke…"   worker-ocr       Up 4 minutes (healthy)
```
API log confirms the migrations applied before serving:
```text
api-1  | INFO  [alembic.runtime.migration] Running upgrade  -> 0001_initial, Initial schema with pgvector support.
api-1  | INFO  [alembic.runtime.migration] Running upgrade 0001_initial -> 0002_add_page_ocr_words, Add ocr_words JSON column to pages table.
api-1  | INFO:     Application startup complete.
```
**pgvector schema (PostgreSQL)**:
```text
$ docker compose exec -T postgres psql -U docintel -d docintel \
    -c "SELECT extname, extversion FROM pg_extension WHERE extname='vector';" \
    -c "SELECT indexname FROM pg_indexes WHERE tablename='pages';" \
    -c "SELECT column_name, udt_name FROM information_schema.columns WHERE table_name='pages' AND column_name='embedding';"
 extname | extversion
---------+------------
 vector  | 1.0.0

        indexname
-------------------------
 pages_pkey
 uq_pages_doc_page
 ix_pages_embedding_hnsw

 column_name | udt_name
-------------+----------
 embedding   | vector
```
**Health (a)**:
```json
{"status":"ok","services":{"db":"ok","redis":"ok","ollama":"ok"}}
```
**Upload (b)** — 7 files (digital PDFs, degraded PNG, XLSX, CSV), all accepted with `202`:
```text
digital_00.pdf  ed1f1c0e-f2aa-42b1-a4d8-199d4db39ed5  queued
digital_01.pdf  04593290-25b9-4e4e-9b85-9b233722afab  queued
digital_02.pdf  a88980d6-9cc7-4cf2-95a9-635346f37bb2  queued
digital_03.pdf  c03423cc-c42d-4297-b8fc-a1e816fd75c4  queued
img_blur.png    e9fd2044-c728-412e-8371-2c446904693b  queued
ledger.xlsx     dc382df0-4bb7-4086-ac51-bf48944c1a19  queued
ledger.csv      aa525402-f375-47a7-9a0a-571f13ea6af5  queued
```
**Real workers (c)** — no eager mode; tasks were received by a live Celery worker:
```text
worker-default-1  | [2026-12-10 10:59:35,360: INFO/MainProcess] celery@2ef53d436453 ready.
worker-default-1  | [2026-12-10 11:01:51,687: INFO/MainProcess] Task app.worker.process_document[9ae4ba85-...] received
worker-default-1  | [2026-12-10 11:01:51,693: INFO/MainProcess] Task app.worker.process_document[a02bdf25-...] received
worker-default-1  | [2026-12-10 11:01:51,702: INFO/MainProcess] Task app.worker.process_document[323b0775-...] received
worker-default-1  | [2026-12-10 11:01:51,710: INFO/MainProcess] Task app.worker.process_document[166926cf-...] received
worker-default-1  | [2026-12-10 11:01:51,720: INFO/MainProcess] Task app.worker.process_document[979cdecf-...] received
worker-default-1  | [2026-12-10 11:01:51,740: INFO/MainProcess] Task app.worker.process_document[86dc24a8-...] received
worker-default-1  | [2026-12-10 11:01:51,752: INFO/MainProcess] Task app.worker.process_document[c668812c-...] received
```
`docker compose exec -T api printenv CELERY_TASK_ALWAYS_EAGER` (and the same in `worker-llm`) printed
nothing — the variable is unset, so tasks went through Redis/Celery.
**Status polling (excerpt of 28 polls, 10 s apart)**:
```text
17:02:07  img_blur.png=queued/uploaded  ledger.xlsx=queued/uploaded  ledger.csv=queued/uploaded  digital_02.pdf=processing/segmented  digital_00.pdf=processing/segmented  digital_03.pdf=processing/segmented  digital_01.pdf=processing/segmented
17:03:18  ledger.xlsx=queued/uploaded  ledger.csv=queued/uploaded  digital_02.pdf=processing/segmented  digital_01.pdf=completed/completed  img_blur.png=processing/uploaded  digital_00.pdf=processing/segmented  digital_03.pdf=processing/segmented
17:03:48  digital_01.pdf=completed/completed  ledger.xlsx=completed/completed  digital_00.pdf=processing/segmented  digital_03.pdf=processing/segmented  img_blur.png=processing/parsed  digital_02.pdf=completed/completed  ledger.csv=completed/completed
17:04:38  digital_01.pdf=completed/completed  digital_00.pdf=completed/completed  img_blur.png=processing/segmented  ledger.xlsx=completed/completed  digital_02.pdf=completed/completed  ledger.csv=completed/completed  digital_03.pdf=completed/completed
17:06:09  img_blur.png=completed/completed  digital_01.pdf=completed/completed  digital_00.pdf=completed/completed  ledger.xlsx=completed/completed  digital_02.pdf=completed/completed  ledger.csv=completed/completed  digital_03.pdf=completed/completed
```
All seven reached a terminal state; `digital_03` first completed with **zero invoices** (see Bug B)
and was later reprocessed successfully.
**Stored result + validation errors (d)** — `GET /documents/ed1f1c0e.../result` (excerpt; full payload
also contains `fields`, `confidence`, line items and history):
```json
{
  "document": {"filename": "digital_00.pdf", "status": "completed", "stage": "completed", "needs_review": true},
  "invoices": [{
    "invoice_number": null,
    "invoice_date": "2026-07-04",
    "supplier_name": "Delta Office Supplies",
    "customer_name": "Initech LLC",
    "subtotal": "1665.11",
    "tax": "166.51",
    "total": "1856.62",
    "currency": "GBP",
    "needs_review": true,
    "validation_errors": [
      {"rule": "V1", "severity": "error", "field": "invoice_number", "message": "Missing required field: invoice_number"},
      {"rule": "V5", "severity": "error", "field": "total", "message": "Subtotal (1665.11) + tax (166.51) != total (1856.62)"},
      {"rule": "V8", "severity": "warning", "field": "invoice_number", "message": "Low confidence (0.00) for required field invoice_number"}
    ]
  }]
}
```
The injected `V5` error from the dataset truth file was caught, and the error rows persisted in
PostgreSQL.
**pgvector semantic search (e)** — `GET /search?q=cloud%20compute%20hours%20consulting%20retainer&semantic=true`:
```json
{
  "query": "cloud compute hours consulting retainer",
  "semantic": true,
  "items": [
    {"filename": "digital_00.pdf", "score": 0.6975, "matched_page": 1, "snippet": "INVOICE Date: 2026-07-04 Supplier: Delta Office Supplies ... Cloud Compute Hours  5  69.34  346.70 Consulting Retainer  3  131.6"},
    {"filename": "digital_03.pdf", "score": 0.5315, "matched_page": 1, "snippet": "BILL OF SALE / INVOICE Merchant: Vertex Consulting Group ..."},
    {"filename": "digital_01.pdf", "score": 0.4562, "matched_page": 1, "snippet": "TAX INVOICE From: Acme Industrial Ltd ..."},
    {"filename": "smoke_invoice.pdf", "score": 0.443, "matched_page": 1, "snippet": "INVOICE Invoice Number: INV-2026-001 ..."},
    {"filename": "digital_02.pdf", "score": 0.434, "matched_page": 1, "snippet": "COMMERCIAL INVOICE Invoice No: INV-2026-0003 ..."},
    {"filename": "img_blur.png", "score": 0.4324, "matched_page": 1, "snippet": "INVOICE Invoice Number INV-2026-00 16 ..."},
    {"filename": "smoke_receipt.png", "score": 0.4187, "matched_page": 1, "snippet": "RECEIPT #REC-9001 ..."}
  ]
}
```
Keyword control: `GET /search?q=INV-2026-0004` returned `digital_03.pdf` (`score 1.0`) and
`ledger.xlsx` (`score 0.85`).
**Cross-checks (f)**:
```text
$ POST /cross-checks/run
{"count":9,"matched":5,"mismatched":1,"unmatched":3}

$ GET /cross-checks (status summary)
matched     5
mismatched  1
unmatched   3
```
The invoice↔spreadsheet pairs agree with the dataset truth: `INV-2026-0002` matched,
`INV-2026-0003` mismatched (`total` 970.37 vs 985.37 in the ledger), `INV-2026-0004` matched after
the reprocess.
**Smoke against the Docker API (g)**:
```text
$ $env:API_URL="http://localhost:8000"; .venv\Scripts\python.exe scripts\smoke.py
Uploaded 3 files: ['fcffa3ff-51d8-415c-a266-af188c5be31a', '7d4b754a-fdaa-4626-85f1-cb40b77d66db', '2e123612-b3ba-4f06-a2cf-c58806ae4b8e']
Documents in DB: 13
SMOKE OK
EXIT=0
```

### Bugs found by this run (both blocked acceptance and were fixed)
- **Bug A — semantic search crashed on PostgreSQL only.** `app/search.py` used
  `Page.embedding.cosine_distance(...)`, but `Page.embedding` is the `Vector768` `TypeDecorator`, so
  pgvector's comparator is not attached to the mapped attribute:
  ```text
  File "/app/app/search.py", line 93, in search_documents
      (1.0 - Page.embedding.cosine_distance(q_vec)).label("score"),
  AttributeError: Neither 'InstrumentedAttribute' object nor 'Comparator' object
  associated with Page.embedding has an attribute 'cosine_distance'
  ```
  SQLite unit tests use the Python-cosine branch and never exercised this. Fix: cast the column to
  `Vector(768)` in the PostgreSQL branch. The captured semantic results above are from the fixed code.
- **Bug B — a transient LLM timeout silently lost extraction.** `app/worker.py` gated Stage 2 on
  `doc.stage == "parsed"`, but the stage is committed as `"segmented"` *before* the extraction call.
  When Ollama timed out (120 s client timeout) and Celery retried, the retry skipped Stage 2, then
  marked the document `completed` with no invoice, no embedding and no cross-check. Evidence before
  the fix:
  ```text
  digital_03.pdf | completed | completed |
  history: parsed ok / segmented ok / retry error (Ollama request failed: timed out)
  invoices: 0
  ```
  Fix: gate Stage 2 on `doc.stage in ("parsed", "segmented")`. Reprocessing `digital_03.pdf` then
  produced `INV-2026-0004`, `validated`/`embedded`/`cross_checked`, and a `matched` cross-check.
  The resume path was also forced deterministically on `digital_05.pdf` (stage reset to `segmented`,
  invoice removed, task re-enqueued); history shows a second
  `segmented → validated → embedded → cross_checked` block **with no re-parse** and invoice
  `INV-2026-0007`:
  ```text
  11:12:24  segmented ok
  11:12:58  validated ok
  11:12:58  embedded ok
  11:12:58  cross_checked ok
  ```
- **No test, prompt, scoring, seed or evaluation-script changes** were made. Local suite after the
  fixes: `33 passed, 1 skipped` (same 34 tests).

### Remaining gaps
- The container resolves `OCR_ENGINE=ocrspace` with an empty API key to **Tesseract** (no
  `paddleocr`/`torch` in the image). OCR quality therefore differs from the RapidOCR baseline used in
  `docs/EVALUATION.md`; the degraded PNG shows a misread (`INV-2026-00 16`) and an extra split.
- One real 120 s LLM timeout occurred on CPU (Bug B's trigger). The retry fix recovers it, but the
  absolute latency remains host-specific and GPU-less.
- `docs/EVALUATION.md` numbers were **not** re-measured through the Docker stack; this phase verifies
  the production path, not the evaluation scores.

- **Next**: Optional re-run of the full evaluation through Docker/PostgreSQL, and a GPU latency pass.

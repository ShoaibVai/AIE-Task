# Known Issues & Honest Remaining Failures

## KI-1: Remaining OCR Spacing & Character Artifacts on Low-Resolution Blurred & Rotated Raster Images (TEST Split)
In the final held-out TEST evaluation (`docs/EVALUATION.md`, **33/40 = 82.5%** overall document exact-match, **39/40 = 97.5%** rendered-field exact-match, **0.0%** hallucination rate across all fields, **1.000** line-item precision / **0.984** F1, **0.31%** overall wrong-value rate across 320 field slots):
- **`img_rotate.jpg`** (1 wrong header field + 2 missed line items): Nearest-neighbor `2.0°` rotation at 800x500 introduces 1-pixel staircase artifacts before deskewing, causing `RapidOcrEngine` (PaddleOCR ONNX CPU) to misread `INV-2026-0038` as `1Nv-2026-0038` (1 wrong value on `invoice_number`) and drop column spaces between quantity, unit price, and amount on both line items (`Industrial Bearings 4125.25501.00`, `Industrial Bearings5237.581187.90`), leaving `line_items` empty while extracting all 7 other header fields (`invoice_date`, `supplier_name`, `customer_name`, `subtotal`, `tax`, `total`, `currency`) with 100% accuracy. Because `line_items` is empty and all summary math (`subtotal + tax == total`) passes, `V4` does not fire on `img_rotate.jpg`.
- **`img_blur.png`** (0 header field errors + 1 missed line item): All 8 header fields are extracted with **100% accuracy** (`INV-2026-0037`, `2026-03-18`, `Delta Office Supplies`, `Soylent Inc`, `1561.01`, `156.10`, `1717.11`, `GBP`). Gaussian blur (`radius=1.0`) at 800x500 merges spaces on line item 3 (`Cloud ComputeHours5127.87 639.35`), causing 1 missed line item (`2/3` TP, `0` FP). Deterministic validation rule **`V4`** catches the line-item sum mismatch (`921.66 != 1561.01`) and automatically flags `needs_review=true`.

## KI-2: Unrendered Fields in Synthetic Layout 3 and Receipt Ground-Truth JSON (TEST Split: 6/40 Documents)
- Six of the seven non-exact documents on the TEST split (`digital_03.pdf`, `digital_08.pdf`, `digital_13.pdf`, `digital_18.pdf`, `digital_23.pdf`, and `receipt_00.pdf`) are **100% exact on every field actually rendered in the document**, and account for all remaining abstentions on `customer_name` (`6/40 = 15.0%`) as well as the `2.5%` (`1/40`) abstentions on `subtotal` and `tax`:
  - `scripts/generate_dataset.py` Layout 3 (`BILL OF SALE / INVOICE`) does not render `customer_name` in the PDF text while retaining `customer_name` in `.truth.json`.
  - `receipt_00.pdf` renders only `Receipt #`, `Date`, `Supplier`, `Total`, and `Currency` while copying `customer_name`, `subtotal`, and `tax` from the source invoice into `.truth.json`.
- Per **Rule R1** (*"Never invent values. Missing or unreadable => null, confidence 0"*), the pipeline deliberately abstains (`null`) rather than hallucinating unrendered values, keeping the hallucination rate at **0.0%** across every field.

## KI-3: Local Host Runtime Services (`Docker`, `PostgreSQL+pgvector`, `Redis`, `Ollama`, Full `PaddleOCR` / `OXR-1.0`)
- **Docker/pgvector path: RESOLVED (verified 2026-12-10).** The full Compose stack
  (`postgres`, `redis`, `api`, `worker-default`, `worker-ocr`, `worker-llm`, `frontend`) was built and
  executed on this Windows host with Docker Desktop `29.8.2` (WSL2) and host Ollama `0.40.21`
  (`qwen2.5:7b-instruct` + `nomic-embed-text`). Evidence is recorded verbatim in
  `docs/PROGRESS.md` → **Phase 10**:
  - `docker compose ps` reports all seven services **healthy**.
  - `alembic upgrade head` runs in the `api` service; PostgreSQL has `vector 1.0.0`, the `pages.embedding`
    column is `udt_name=vector`, and `ix_pages_embedding_hnsw` exists.
  - Seven files (digital PDFs, degraded PNG, XLSX, CSV) were processed by the three real Celery
    workers over Redis (`CELERY_TASK_ALWAYS_EAGER` unset), reaching terminal states.
  - `GET /documents/{id}/result` returned invoice fields and persisted V1/V5/V8 validation errors.
  - `GET /search?...&semantic=true` returned pgvector cosine results with scores (top hit
    `digital_00.pdf`, score `0.6975`); keyword search also returned results.
  - `POST /cross-checks/run` produced matched/mismatched/unmatched pairs against the spreadsheet, and
    `scripts/smoke.py` passed against the Docker API.
  Two real defects were exposed and fixed during this verification: the missing pgvector comparator
  for semantic search (`app/search.py`) and a retry path that skipped extraction after a transient LLM
  timeout (`app/worker.py`). Both are documented in Phase 10.
- **Previously**: the host had no active Docker, PostgreSQL+pgvector, Redis, or Ollama, so standalone
  evaluation ran in self-contained mode (`SQLite`, `CELERY_TASK_ALWAYS_EAGER=true`, `LLM_MODE=fake`,
  and `OCR_ENGINE=paddle` resolving to `RapidOcrEngine` CPU ONNX). `PaddleOcrEngine`, `RapidOcrEngine`,
  and optional `OxrOcrEngine` remain unit-tested but are not installed in the Docker image.
- **Still untested**: GPU/CUDA latency; full PaddleOCR/OXR-1.0 inside the container (the Compose stack
  falls back to Tesseract when `OCR_SPACE_API_KEY` is empty and `paddleocr`/`torch` are absent); and a
  full `scripts/evaluate.py --split test --llm-mode ollama` accuracy pass through Docker/PostgreSQL.
  The scores in `docs/EVALUATION.md` were not re-measured by Phase 10.

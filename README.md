# AI-Powered Document Intelligence System

End-to-end document intelligence platform to ingest, parse, OCR, extract, ground, validate, cross-verify, and search business documents (PDF, PNG/JPG/TIFF, XLSX/XLS/CSV) with a FastAPI backend, Celery/Redis workers, PostgreSQL + pgvector, Ollama LLM/embeddings, and a React + TypeScript + TanStack Query UI.

## Quickstart (Docker Compose)

```bash
cp .env.example .env
# Ensure Ollama is running on the host with qwen2.5:7b-instruct and nomic-embed-text:
#   ollama pull qwen2.5:7b-instruct
#   ollama pull nomic-embed-text
make up
```

Services:
- API: `http://localhost:8000` (Swagger: `/docs`)
- Frontend UI: `http://localhost:5173`
- PostgreSQL + pgvector: `localhost:5432`
- Redis: `localhost:6379`

## Local Development & Testing (No Docker / No GPU Required)

```bash
# Run full unit & integration test suite (uses FakeLlmClient + SQLite + eager Celery)
make test

# Run lint (ruff)
.venv/bin/ruff check app tests scripts

# Run end-to-end HTTP smoke test
make smoke

# Generate deterministic dataset & run evaluation
make seed
make eval
```

## Key Features
- **CareDoc Frontend ("Humanized Operational Trust" UI)**: Complete responsive React + Tailwind CSS v4 application (`frontend/`) combining the 10-section CareDoc landing experience with a live connected Document Intelligence Workspace (Upload & Polling, Grounded Field Inspector, Semantic Search, Cross-Verification, and Backend Telemetry/Settings).
- **Desktop Builds (Windows `.exe` & Linux `.AppImage`)**: Packaged via Electron (`desktop/`) into `release/`:
  - Windows Installer: `release/CareDoc-Setup-1.0.0.exe`
  - Windows Portable: `release/CareDoc-Portable-1.0.0.exe`
  - Linux AppImage: `release/CareDoc-1.0.0-x86_64.AppImage` (`chmod +x CareDoc-1.0.0-x86_64.AppImage && ./CareDoc-1.0.0-x86_64.AppImage`)
- **Safe Ingestion**: Magic-byte detection (`libmagic`), streaming upload with SHA-256 deduplication, ZIP-bomb & page-cap guards, `X-API-Key` auth, and sliding-window rate limits.
- **Multi-Format Pipelines**: Native PDF text vs lazy 200 DPI grayscale OCR (`OcrEngine` with PaddleOCR + Tesseract fallback), OpenCV preprocessing, multi-frame TIFF, multi-sheet XLSX/XLS/CSV with merged-cell forward-fill and column synonyms.
- **Grounded LLM Extraction**: Untrusted-data delimiters, schema-constrained JSON output (`temperature=0`, `seed=0`, `num_ctx=8192`), deterministic value-from-source grounding, and deterministic confidence `min(ocr_confidence, grounding_score)`.
- **Deterministic Validation & Corrections**: Rules `V1–V8` using `Decimal`, `PATCH /invoices/{id}` audit trail with `overrides` surviving reprocess.
- **Semantic Search & Cross-Verification**: 768-dim `pgvector` HNSW cosine search and automated `invoice <-> receipt` / `invoice <-> spreadsheet_row` cross-checks.

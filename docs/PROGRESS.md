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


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

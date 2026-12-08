# Architectural & Engineering Decisions

## D1: Host environment lacks Docker, PostgreSQL, Redis, and Ollama
- **Context**: `SPEC.md` specifies Docker Compose (`postgres`, `redis`, `api`, `worker-default`, `worker-ocr`, `worker-llm`, `frontend`) and host Ollama (`qwen2.5:7b-instruct`, `nomic-embed-text`). On the build host, `docker`, `podman`, `psql`, `redis-server`, and `ollama` are not installed.
- **Decision**: Build the full Docker Compose + Dockerfile + Alembic + PostgreSQL/pgvector + Celery/Redis + Ollama stack as specified so it runs in any standard Docker + Ollama environment. Simultaneously, support a self-contained local/test execution mode (`DATABASE_URL=sqlite:///...`, `CELERY_TASK_ALWAYS_EAGER=true`, `FakeLlmClient` / `LocalFallbackEmbedder`) so `make test`, `scripts/generate_dataset.py`, `scripts/evaluate.py`, and local API+UI verification run end-to-end without Docker or Ollama.
- **Alternative rejected**: Failing immediately or stubbing out Postgres/pgvector/Celery/Ollama entirely.

## D2: Frontend API key via `VITE_API_KEY`
- **Context**: `SPEC.md` specifies `X-API-Key` auth on the backend and `VITE_API_KEY` in the frontend.
- **Decision**: Read `VITE_API_KEY` in the frontend Vite bundle as a demo simplification. In production, a BFF or session/OAuth flow would be used instead of embedding an API key in client JS.
- **Alternative rejected**: Implementing a full user login/JWT system not requested by the spec.

## D3: OCR Engine fallback to Tesseract when PaddleOCR is unavailable
- **Context**: `SPEC.md` specifies `OcrEngine` interface with default PaddleOCR on CPU and explicitly permits fallback (e.g. Tesseract) recorded in `DECISIONS.md` if PaddleOCR is unavailable.
- **Decision**: Implement `OcrEngine` with `PaddleOcrEngine` and `TesseractOcrEngine` (auto-selecting PaddleOCR when installed and `OCR_ENGINE=paddle`, falling back to `TesseractOcrEngine` when PaddleOCR is not installed or `OCR_ENGINE=tesseract`).
- **Alternative rejected**: Hard-requiring `paddlepaddle` on the host, which is heavy and fails on some newer Linux/Python environments.


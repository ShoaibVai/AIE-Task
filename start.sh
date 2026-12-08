#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

export PATH="$HOME/.local/bin:$PATH"

if command -v docker >/dev/null 2>&1 && docker info >/dev/null 2>&1; then
    if [[ ! -f ".env" && -f ".env.example" ]]; then
        echo "[DocIntel] Creating .env from .env.example..."
        cp ".env.example" ".env"
    fi
    echo "[DocIntel] Starting services via Docker Compose..."
    docker compose up -d --build
    echo ""
    echo "[DocIntel] Services started:"
    echo "  Frontend: http://localhost:5173"
    echo "  API Docs: http://localhost:8000/docs"
    exit 0
fi

echo "[DocIntel] Docker not available; starting local development processes..."

if [[ ! -f ".env" ]]; then
    echo "[DocIntel] Creating local .env (SQLite + eager Celery + OXR OCR)..."
    cat >".env" <<'EOF'
DATABASE_URL=sqlite:///./data/docintel.db
REDIS_URL=redis://localhost:6379/0
OLLAMA_URL=http://localhost:11434
OLLAMA_MODEL=qwen2.5:7b-instruct
EMBED_MODEL=nomic-embed-text
LLM_MODE=ollama
OCR_ENGINE=oxr
OXR_MODEL_PATH=./models/OXR-1.0
API_KEY=dev-secret-key-change-me
CORS_ORIGINS=http://localhost:5173,http://localhost:3000
MAX_UPLOAD_MB=200
MAX_UPLOAD_FILES=200
MAX_PDF_PAGES=2000
OCR_TIMEOUT_SEC=60
UPLOAD_DIR=./data/uploads
AMOUNT_TOLERANCE_PCT=0.005
CELERY_TASK_ALWAYS_EAGER=true
VITE_API_KEY=dev-secret-key-change-me
VITE_API_URL=http://localhost:8000
EOF
fi

mkdir -p "$ROOT_DIR/data/uploads"
RUN_DIR="$ROOT_DIR/.run"
mkdir -p "$RUN_DIR"

PYTHON_EXE="$ROOT_DIR/.venv/bin/python"
if [[ ! -x "$PYTHON_EXE" ]]; then
    PYTHON_EXE="$(command -v python3)"
fi

if command -v ollama >/dev/null 2>&1; then
    if ! ss -ltn 2>/dev/null | grep -q ":11434 "; then
        echo "[DocIntel] Starting Ollama server..."
        nohup ollama serve >"$RUN_DIR/ollama.log" 2>&1 &
        echo $! >"$RUN_DIR/ollama.pid"
    fi
fi

echo "[DocIntel] Running database migrations..."
"$PYTHON_EXE" -m alembic upgrade head

echo "[DocIntel] Starting FastAPI backend on http://localhost:8000 ..."
nohup "$PYTHON_EXE" -m uvicorn app.main:app --host 0.0.0.0 --port 8000 >"$RUN_DIR/api.log" 2>&1 &
echo $! >"$RUN_DIR/api.pid"

if ss -ltn 2>/dev/null | grep -q ":6379 "; then
    echo "[DocIntel] Redis detected; starting Celery worker..."
    nohup "$PYTHON_EXE" -m celery -A app.worker.celery_app worker -Q default,ocr,llm --loglevel=info >"$RUN_DIR/worker.log" 2>&1 &
    echo $! >"$RUN_DIR/worker.pid"
else
    echo "[DocIntel] Redis not running on :6379; using CELERY_TASK_ALWAYS_EAGER=true (in-process tasks)."
fi

if [[ -f "frontend/package.json" ]]; then
    if [[ ! -d "frontend/node_modules" ]]; then
        echo "[DocIntel] Installing frontend dependencies..."
        (cd frontend && npm install)
    fi
    echo "[DocIntel] Starting Frontend on http://localhost:5173 ..."
    nohup bash -c 'cd "$1/frontend" && exec npm run dev' _ "$ROOT_DIR" >"$RUN_DIR/frontend.log" 2>&1 &
    echo $! >"$RUN_DIR/frontend.pid"
fi

echo ""
echo "[DocIntel] Local services launched (logs in .run/):"
echo "  Frontend: http://localhost:5173"
echo "  API Docs: http://localhost:8000/docs"

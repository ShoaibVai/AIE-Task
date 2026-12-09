@echo off
setlocal enabledelayedexpansion

cd /d "%~dp0"

where docker >nul 2>&1
if %errorlevel%==0 (
    docker info >nul 2>&1
    if !errorlevel!==0 (
        if not exist ".env" if exist ".env.example" (
            echo [DocIntel] Creating .env from .env.example...
            copy /Y ".env.example" ".env" >nul
        )
        echo [DocIntel] Starting services via Docker Compose...
        docker compose up -d --build
        if !errorlevel! neq 0 (
            echo [DocIntel] Failed to start Docker Compose stack.
            exit /b 1
        )
        echo.
        echo [DocIntel] Services started:
        echo   Frontend: http://localhost:5173
        echo   API Docs: http://localhost:8000/docs
        exit /b 0
    )
)

echo [DocIntel] Docker not available; starting local development processes...

if not exist ".env" (
    echo [DocIntel] Creating local .env (SQLite + eager Celery + OXR OCR^)...
    (
        echo DATABASE_URL=sqlite:///./data/docintel.db
        echo REDIS_URL=redis://localhost:6379/0
        echo OLLAMA_URL=http://localhost:11434
        echo OLLAMA_MODEL=qwen2.5:7b-instruct
        echo EMBED_MODEL=nomic-embed-text
        echo LLM_MODE=ollama
        echo OCR_ENGINE=oxr
        echo OXR_MODEL_PATH=./models/OXR-1.0
        echo API_KEY=dev-secret-key-change-me
        echo CORS_ORIGINS=http://localhost:5173,http://localhost:3000
        echo MAX_UPLOAD_MB=200
        echo MAX_UPLOAD_FILES=200
        echo MAX_PDF_PAGES=2000
        echo OCR_TIMEOUT_SEC=60
        echo UPLOAD_DIR=./data/uploads
        echo AMOUNT_TOLERANCE_PCT=0.005
        echo CELERY_TASK_ALWAYS_EAGER=true
        echo VITE_API_KEY=dev-secret-key-change-me
        echo VITE_API_URL=http://localhost:8000
    ) > ".env"
)

if not exist "data\uploads" mkdir "data\uploads"

set "PYTHON_EXE=.venv\Scripts\python.exe"
set "ALEMBIC_EXE=.venv\Scripts\alembic.exe"
if not exist "%PYTHON_EXE%" (
    echo [DocIntel] Creating Python virtual environment in .venv...
    python -m venv .venv
    if !errorlevel! neq 0 (
        echo [DocIntel] Failed to create virtual environment.
        exit /b 1
    )
    echo [DocIntel] Installing Python dependencies from requirements.txt...
    "%PYTHON_EXE%" -m pip install -r requirements.txt
    if !errorlevel! neq 0 (
        echo [DocIntel] Failed to install Python dependencies.
        exit /b 1
    )
)

where ollama >nul 2>&1
if %errorlevel%==0 (
    netstat -ano | findstr ":11434 " | findstr "LISTENING" >nul 2>&1
    if !errorlevel! neq 0 (
        echo [DocIntel] Starting Ollama server...
        start "DocIntel Ollama" /min cmd /c "ollama serve"
    )
)

echo [DocIntel] Running database migrations...
"%ALEMBIC_EXE%" upgrade head
if !errorlevel! neq 0 (
    echo [DocIntel] Database migration failed.
    exit /b 1
)

echo [DocIntel] Starting FastAPI backend on http://localhost:8000 ...
start "DocIntel API" cmd /k ""%PYTHON_EXE%" -m uvicorn app.main:app --host 0.0.0.0 --port 8000"

netstat -ano | findstr ":6379 " | findstr "LISTENING" >nul 2>&1
if %errorlevel%==0 (
    echo [DocIntel] Redis detected; starting Celery worker...
    start "DocIntel Worker" cmd /k ""%PYTHON_EXE%" -m celery -A app.worker.celery_app worker -Q default,ocr,llm --pool=solo --loglevel=info"
) else (
    echo [DocIntel] Redis not running on :6379; using CELERY_TASK_ALWAYS_EAGER=true (in-process tasks^).
)

if exist "frontend\package.json" (
    if not exist "frontend\node_modules" (
        echo [DocIntel] Installing frontend dependencies...
        pushd frontend
        call npm install
        popd
    )
    echo [DocIntel] Starting Frontend on http://localhost:5173 ...
    start "DocIntel Frontend" cmd /k "cd /d "%~dp0frontend" && npm run dev"
)

echo.
echo [DocIntel] Local services launched:
echo   Frontend: http://localhost:5173
echo   API Docs: http://localhost:8000/docs
exit /b 0

# CareDoc — AI-Powered Document Intelligence System

End-to-end clinical and business document intelligence platform to ingest, parse, OCR, extract, ground, validate, cross-verify, and search documents (`PDF`, `PNG`/`JPG`/`TIFF`, `XLSX`/`XLS`/`CSV`). Built with a **FastAPI** backend, **Celery/Redis** workers, **PostgreSQL + pgvector** (or **SQLite** for local mode), **Ollama** LLM/embeddings, a **React + TypeScript + Tailwind CSS v4** UI, and **Electron** desktop builds for Windows (`.exe`), macOS (`.dmg`), and Linux (`.AppImage`).

---

## End users: install and run

1. **Install the AI models** (Ollama + `qwen2.5:7b-instruct` + `nomic-embed-text`) with the setup script:
   - **Windows (PowerShell):** `powershell -ExecutionPolicy Bypass -File scripts\setup-models.ps1`
   - **Linux / macOS:** `bash scripts/setup-models.sh`
2. **Run the desktop app** (installers are in `release/`, or on the GitHub Releases page):
   - **Windows:** `CareDoc-Setup-<version>.exe` installer, or the portable `.exe`
   - **Linux:** `chmod +x CareDoc-*.AppImage && ./CareDoc-*.AppImage`
   - **macOS:** open the `.dmg` and drag CareDoc to Applications

The desktop app starts its own bundled document engine; no URL or API key needs to be entered. To connect to a custom or remote backend, click the **API Live / API Offline** pill in the top bar and enter the **Backend API URL** and **`X-API-Key`**.

---

## How to Use CareDoc

1. **Overview & Workspace Navigation:**
   - The application opens on the **CareDoc** overview page. Click **Open Workspace** in the header (or **Launch Document Workspace** in the hero) to enter the live Document Intelligence Hub.
   - The top utility bar displays a live **API Live / API Offline** indicator. Click it anytime to inspect Database, Redis, and Ollama health, view pipeline stage latencies, or update your API URL / `X-API-Key`.

2. **Upload & Process Documents (`Documents & Upload` tab):**
   - Drag and drop (or click **Select Files**) to upload `PDF`, `PNG`, `JPG`, `TIFF`, `XLSX`, `XLS`, or `CSV` files.
   - Uploads are verified via magic bytes, deduplicated via SHA-256, and tracked automatically via background polling.
   - Filter documents by **supplier**, **status** (`queued`, `processing`, `completed`, `failed`), or **Needs review only**.

3. **Inspect, Verify & Correct (`Inspect` button):**
   - Click **Inspect** on any document to view extracted segments, line items, parsed spreadsheet rows, `V1–V8` validation alerts, confidence scores, and verbatim source page snippets.
   - Click **View Original** to preview the source PDF or image inline.
   - Edit any extracted field and click **Save Corrections** — manual overrides are recorded in the audit trail and preserved even if you click **Reprocess (Keep Edits)**.

4. **Search (`Semantic Search` tab):**
   - Search across invoices, suppliers, and line items using keyword matching, or enable **Semantic Vector (pgvector)** for conceptual similarity search.

5. **Cross-Verification (`Cross-Verification` tab):**
   - Click **Run Cross-Verification** to automatically reconcile invoices against receipts and spreadsheet ledger rows and inspect any `matched`, `mismatched`, or `unmatched` diffs.

---

## Key Features

- **CareDoc Frontend ("Humanized Operational Trust" UI)**: Complete responsive React + Tailwind CSS v4 application (`frontend/`) combining the 10-section CareDoc landing experience with a live connected Document Intelligence Workspace.
- **Desktop Builds (Windows `.exe`, macOS `.dmg`, & Linux `.AppImage`)**: Packaged via Electron (`desktop/`) with an embedded PyInstaller backend (`backend_entry.py`) that starts automatically.
- **Safe Ingestion**: Magic-byte detection (`libmagic`), streaming upload with SHA-256 deduplication, ZIP-bomb & page-cap guards, `X-API-Key` auth, and sliding-window rate limits.
- **Multi-Format Pipelines**: Native PDF text vs lazy 200 DPI grayscale OCR (`OcrEngine` with PaddleOCR + Tesseract fallback), OpenCV preprocessing, multi-frame TIFF, multi-sheet XLSX/XLS/CSV with merged-cell forward-fill and column synonyms.
- **Grounded LLM Extraction**: Untrusted-data delimiters, schema-constrained JSON output (`temperature=0`, `seed=0`, `num_ctx=8192`), deterministic value-from-source grounding, and deterministic confidence `min(ocr_confidence, grounding_score)`.
- **Deterministic Validation & Corrections**: Rules `V1–V8` using `Decimal`, `PATCH /invoices/{id}` audit trail with `overrides` surviving reprocess.
- **Semantic Search & Cross-Verification**: 768-dim `pgvector` HNSW cosine search and automated `invoice <-> receipt` / `invoice <-> spreadsheet_row` cross-checks.

---

## Advanced

> Docker, manual development setup, and building from source. Not needed for normal use.

### Prerequisites

- **For Desktop App (pre-built):**
  - Windows 10/11 (x64), macOS (x64 / arm64), or Linux (x86_64)
  - Optional: Ollama (`qwen2.5:7b-instruct` and `nomic-embed-text`) via `scripts/setup-models.sh` or `scripts/setup-models.ps1`
- **For Local Development / Running the Backend:**
  - **Python 3.12+**
  - **Node.js 20+** and **npm**
  - **Optional (Full Stack):** **Docker Desktop / Docker Compose**, **Ollama** (`qwen2.5:7b-instruct` and `nomic-embed-text`)

---

### Option 1: One-Command Local Startup (`start.bat` / `start.sh`)

The repository includes launcher scripts that automatically use Docker Compose if Docker is running, or fall back to local SQLite + in-process Celery (`CELERY_TASK_ALWAYS_EAGER=true`):

- **Windows:**
  ```bat
  start.bat
  ```
  To stop: `stop.bat`
- **Linux / macOS:**
  ```bash
  chmod +x start.sh stop.sh
  ./start.sh
  ```
  To stop: `./stop.sh`

Once started:
- **Frontend UI:** `http://localhost:5173`
- **Backend API & Swagger Docs:** `http://localhost:8000/docs`

---

### Option 2: Docker Compose (Full Stack with PostgreSQL + pgvector & Redis)

```bash
cp .env.example .env

# Ensure Ollama is running on the host with the required models:
ollama pull qwen2.5:7b-instruct
ollama pull nomic-embed-text

# Build and start all services
make up
```

Services:
- **Frontend UI:** `http://localhost:5173`
- **API:** `http://localhost:8000` (Swagger: `http://localhost:8000/docs`)
- **PostgreSQL + pgvector:** `localhost:5432`
- **Redis:** `localhost:6379`

To stop the stack:
```bash
make down
```

---

### Option 3: Manual Local Setup (No Docker Required)

#### 1. Backend Setup (FastAPI + SQLite)
```bash
# Create and activate virtual environment
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux/macOS:
# source .venv/bin/activate

# Install Python dependencies
pip install -r requirements.txt

# Configure local environment (SQLite + eager Celery)
cp .env.example .env
# In .env, set:
#   DATABASE_URL=sqlite:///./data/docintel.db
#   CELERY_TASK_ALWAYS_EAGER=true
#   OLLAMA_URL=http://localhost:11434

# Run database migrations
alembic upgrade head

# Start the FastAPI server
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

#### 2. Frontend Setup (React + Vite + Tailwind CSS v4)
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173` in your browser.

---

### Building Desktop Packages from Source

1. Build the production web bundle and copy it into `desktop/web/`:
   ```bash
   cd frontend
   npm install
   npm run build
   ```
   Copy `frontend/dist` to `desktop/web` (PowerShell: `Copy-Item -Path frontend\dist -Destination desktop\web -Recurse -Force`).

2. Install Electron dependencies and build installers in `desktop/` (runs `scripts/prepare-backend.js` to freeze and stage the backend automatically):
   ```bash
   cd desktop
   npm install

   # Build Windows NSIS installer & Portable .exe
   npm run build:win

   # Build macOS .dmg & .zip
   npm run build:mac

   # Build Linux x86_64 .AppImage
   npm run build:linux
   ```
   Outputs are written to `release/`.

---

### Testing, Linting & Evaluation

```bash
# Run full unit & integration test suite (uses FakeLlmClient + SQLite + eager Celery)
.venv/Scripts/python.exe -m pytest -q   # Windows
# .venv/bin/python -m pytest -q         # Linux/macOS

# Run lint & type checks
make lint

# Run end-to-end HTTP smoke test (against running API)
make smoke

# Generate deterministic dataset & run evaluation
make seed
make eval
```

---

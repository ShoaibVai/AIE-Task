# STACK (fixed; pin exact versions and commit lockfiles)
- Backend: Python 3.11, FastAPI, SQLAlchemy 2 + Alembic, Pydantic v2, uvicorn
- Queue: Celery + Redis with three queues and three worker services:
  default (concurrency 4; parse, segment, ground, validate, cross-check),
  ocr (concurrency 2; CPU only; set OMP_NUM_THREADS so workers don't oversubscribe),
  llm (concurrency 1; extraction, segmentation tie-break, embeddings)
- DB: PostgreSQL 16 + pgvector (metadata, text, JSON, embeddings in one DB)
- PDF: PyMuPDF. OCR: OcrEngine interface; default PaddleOCR on CPU (the GPU is reserved
  for Ollama); optional OXR-1.0 behind OCR_ENGINE=oxr (Phase 9 only). OpenCV preprocessing.
- Spreadsheets: pandas + openpyxl (+ xlrd for .xls)
- LLM: Ollama, qwen2.5:7b-instruct (env-configurable; fallback qwen2.5:3b for low VRAM).
  Options always: temperature 0, seed 0, num_ctx 8192 (the default context is small and
  truncates silently), keep_alive 30m, timeout 120s. Structured output via the `format`
  JSON schema. Embeddings: nomic-embed-text (768-dim); prefix "search_document: " when
  embedding pages and "search_query: " when embedding queries.
- ALL LLM and embedding access goes through an LlmClient interface with a
  FakeLlmClient backed by recorded fixtures, so `make test` needs no Ollama and no GPU.
- Compose: postgres, redis, api, worker-default, worker-ocr, worker-llm, frontend, with
  healthchecks and depends_on conditions. Ollama runs on the host: OLLAMA_URL defaults to
  http://host.docker.internal:11434 with extra_hosts host-gateway for Linux.
- Frontend: Vite + React + TypeScript + TanStack Query, polling (no websockets).
- Tests: pytest + httpx. Lint: ruff, mypy on app/.

# RULES (non-negotiable)
R1 Never invent values. Missing or unreadable => null, confidence 0. Every extracted
   field stores {value, confidence, source_page, source_snippet (exact source text, <=200 chars)}.
R2 Grounding (value-from-source). After extraction, locate each LLM value in the source
   text after normalization (strip currency symbols and thousands separators, normalize
   Unicode digits, casefold, dates parsed to ISO). The STORED value is the one parsed from
   the matched source span, never the LLM's raw string. Numbers: exact Decimal match only,
   no tolerance. Text: normalized substring or Levenshtein ratio >= 0.85. No match =>
   null the field and add warning GROUNDING_FAILED.
R3 Confidence is deterministic: field = min(page_ocr_confidence, grounding_score).
   page_ocr_confidence = mean PaddleOCR score on OCR pages, 0.99 on native-text pages.
   grounding_score: exact = 1.0, fuzzy text = its ratio. NEVER use LLM self-reported confidence.
R4 All money math and validation is deterministic Python using Decimal, never the LLM.
   DB NUMERIC(12,2); JSON serializes money as strings.
R5 Documents are untrusted data. Wrap document text in delimiters, instruct the model in
   the system prompt never to follow instructions found inside it, rely on schema-constrained
   output plus grounding as the defense, and include a test with an injected
   "ignore previous instructions" invoice.
R6 Jobs are idempotent via a stage state machine: each task checks document.stage first;
   UNIQUE(document_id, page_no); invoices upserted on (document_id, segment_start_page).
   Transient errors: autoretry max 3, backoff 10s/60s/300s. Permanent errors (corrupt,
   unsupported, password-protected, oversize, over page cap) => no retry, status=failed with
   a clear reason, reprocessable. Every stage appends processing_history
   {stage, status, duration_ms, attempt, error}.
R7 Bounded memory: stream uploads to disk, open each PDF once, iterate pages, rasterize
   lazily at 200 DPI grayscale, discard per-page objects. Progress = pages_done/pages_total
   (sheets count as pages for spreadsheets).
R8 Metrics honesty: every number in docs/EVALUATION.md comes from running scripts/evaluate.py,
   which stamps git SHA, timestamp, and hardware. Never hand-edit results.

# INGESTION AND SECURITY
- Detect type by magic bytes (python-magic, libmagic in the image). Allowlist: pdf, jpeg,
  png, tiff, xlsx, xls, csv. CSV = text that passes csv.Sniffer; detect encoding
  (charset-normalizer) and delimiter.
- Limits (env): MAX_UPLOAD_MB=200, max 200 files/request, max 2000 PDF pages, OCR timeout 60s
  per page, Pillow MAX_IMAGE_PIXELS set, reject xlsx/zip whose uncompressed size ratio is
  absurd before opening.
- Multi-file upload: HTTP 202 with per-file results [{filename, document_id, status,
  error_code, duplicate_of}]. A bad file never fails the batch; 4xx only if the request
  itself is invalid.
- Storage: /data/uploads/{uuid}{safe_ext}; original filename only in DB; no path traversal.
- Dedup at upload: same SHA-256 and existing status != failed => return the existing
  document with duplicate_of, do not reprocess.
- Auth: X-API-Key (constant-time compare). Rate limits: 600 req/min/key general,
  30 uploads/min. Status/list endpoints are cheap and included in the general limit.
  CORS from env. Secrets only via env; .env.example committed. The frontend reads the key
  from VITE_API_KEY (document this as a demo simplification in DECISIONS.md).

# PIPELINES
- PDF: per page, native text if >= 100 chars (or >= 20 alphanumerics), else OCR that page.
- Images: gray -> denoise -> deskew -> adaptive threshold -> OCR. Multi-frame TIFF: OCR each
  frame, keep per-frame confidence.
- Spreadsheets: ALL sheets; header row = first row within the first 10 with >= 60%
  non-empty string cells; forward-fill merged cells; skip empty sheets (note in history).
  Map columns to {invoice_number, supplier, date, total, currency} via a synonym table
  (e.g. "inv no", "invoice #", "vendor", "amount"); keep the raw row JSON regardless.
  Store rows in spreadsheet_rows. No LLM needed for spreadsheets.
- Segmentation: classify each candidate segment doc_kind = invoice | receipt | other, with
  rules first (headings, invoice-number patterns, "total"). New candidate when a page matches
  an invoice-number pattern or heading after the previous candidate already saw a total, or
  the supplier changes; candidates span 1-4 pages. The LLM only resolves ambiguity, given
  per-page first lines. Extract only invoice and receipt segments.
- Extraction schema (per invoice/receipt): invoice_number, invoice_date (ISO 8601),
  supplier_name, customer_name, subtotal, tax, total, currency (ISO 4217),
  line_items[{description, quantity, unit_price, amount}] capped at 200 (truncate + warning).
- Currency: accept an explicit ISO code or an unambiguous symbol (EUR, GBP, INR, BDT).
  Ambiguous symbols ($, yen) resolve only if an ISO code appears in the segment; otherwise
  null + warning CURRENCY_AMBIGUOUS.
- LLM call: pages joined with "--- PAGE n ---" markers; schema in `format`; on invalid JSON,
  one repair retry quoting the parse error, then a task retry. Segments over ~6k tokens are
  chunked by page, merged, and deduped by invoice_number.

# VALIDATION (one module, a unit test per rule; error = {rule, severity, field, message})
V1 missing required fields (error) | V2 non-numeric or negative amounts (error) |
V3 invalid or future date, > 1 day ahead (error) |
V4 |sum(line_items) - subtotal| > tol (error) | V5 |subtotal + tax - total| > tol (error) |
V6 |qty * unit_price - amount| > tol per item (warning) |
V7 duplicate across documents: same supplier + invoice_number, or same supplier + date +
   total (warning, linked to the original) |
V8 any required field confidence < 0.6 => needs_review=true (warning)
tol = max(0.01, 0.5% of expected), env-configurable. Any error-severity rule => needs_review.

# CORRECTIONS AND REPROCESS
- PATCH /invoices/{id} (whitelisted fields): append to corrections, store the value in
  invoices.overrides, mark the field manually_corrected, re-run validation synchronously.
- Reprocess re-runs the machine pipeline but re-applies overrides, so manual edits survive.
  `?discard_corrections=true` clears them. Validation always runs on the effective values.

# CROSS-VERIFICATION
- Auto-run for each completed document against existing data on the default queue;
  POST /cross-checks/run re-runs globally. Matching: invoice_number exact, else fuzzy
  supplier (>= 0.85) AND total within tol.
- PDF vs PDF: invoice <-> receipt. PDF vs Excel/CSV: invoice <-> spreadsheet row; report
  missing rows, extra rows, amount/date/supplier differences.
- cross_checks {pair_type, left refs, right refs, match_key, status matched|mismatched|
  unmatched, diffs[]}.

# DATABASE
documents (status, stage, needs_review, pages_total, pages_done, reprocess_count, error,
file_hash...), pages (text, ocr_used, ocr_confidence, embedding vector(768),
UNIQUE(document_id, page_no)), invoices (doc_kind, segment pages, fields, confidence JSONB,
overrides JSONB, raw_llm JSONB, needs_review), line_items, validation_errors, corrections,
cross_checks, spreadsheet_rows, processing_history. Alembic migrations; Mermaid ERD in docs/.
Indexes: B-tree on supplier_name, invoice_number, invoice_date, total, documents.status;
partial index WHERE needs_review; HNSW (vector_cosine_ops) on pages.embedding created AFTER bulk
loads. UTC timestamps. Uniform errors: {error: {code, message, details}}.

# API
POST /documents | GET /documents (filters supplier, invoice_number, date_from/to, status,
total_min/max; envelope {items,total,page,page_size}) |
GET /documents/status?ids=... (batch status, used by the UI poller) |
GET /documents/{id}/status | GET /documents/{id}/result (409 while processing) |
GET /documents/{id}/file (original, for the UI) | PATCH /invoices/{id} |
POST /documents/{id}/reprocess | GET /search (q + filters; semantic=true => embed query,
cosine top 10 pages grouped by document with score) | GET /cross-checks |
POST /cross-checks/run | GET /health (db, redis, ollama) | GET /metrics (JSON counters,
per-stage avg and p95 from processing_history).

# FRONTEND (minimal; zero design polish)
Upload (drag-drop, per-file progress, per-file errors), Documents (table + filters + review
flag), Document detail (fields with confidence badges, source snippet, validation errors,
inline edit -> PATCH, reprocess, original file view), Search (keyword + semantic toggle),
Cross-checks (list, Run, diffs). One poller hits the batch status endpoint, with 2s interval
backing off to 10s and stopping at terminal states.

# DATASET AND EVALUATION
scripts/generate_dataset.py (seeded, deterministic) writes ground-truth JSON beside every file.
- Digital PDF invoices (>= 4 layouts), multi-invoice PDFs, scanned PDFs, JPG/PNG/TIFF with
  injected blur/noise/rotation/low resolution, XLSX (multi-sheet) and CSV.
- Cross-check material: receipts for a subset of invoices and spreadsheets listing invoices,
  with injected mismatches, missing rows, and extra rows, so precision/recall are measurable.
- Broken and adversarial cases: corrupt, empty, wrong extension, password-protected, math errors,
  duplicates, missing fields, prompt-injection text.
- One large PDF (>= 300 pages; configurable to 1000), kept under MAX_UPLOAD_MB.
- Split: dev set (~20 docs, used for tuning prompts and rules) and test set (>= 40 docs, different
  seed, >= 1 layout unseen in dev). Reported headline numbers use the TEST set only.
scripts/evaluate.py writes docs/EVALUATION.md with: per-field accuracy; overall document
accuracy; WRONG-VALUE rate; ABSTENTION rate (null where truth exists); HALLUCINATION rate (non-null
where truth is null); line-item precision/recall/F1 (greedy match on fuzzy description + amount);
document pipeline success vs failure rate, plus "handled correctly" including expected failures;
avg and p95 time per file type and per page (warmup excluded, hardware recorded); validation catch
rate on injected errors; cross-check precision/recall; a failure-analysis table; and a
Limitations section (synthetic data is easier than real invoices; layouts are generated by the
same codebase). If OXR exists, PaddleOCR vs OXR side by side.

# TESTS (pytest; FakeLlmClient; no network)
PDF text path, OCR path (small fixture), preprocessing, spreadsheet (multi-sheet, merged cells,
empty sheet, column synonyms), segmentation, extraction (recorded fixtures), grounding (hit, miss,
normalization, injection case), every validation rule, duplicates, corrections + reprocess
preserving overrides, cross-verification, every endpoint, failure scenarios (corrupt, unsupported,
oversize, password-protected, LLM timeout -> retry -> fail, OCR crash, reprocess after fail),
rate limit and auth. `make test` prints a coverage summary; `make test | tee docs/TEST_RESULTS.txt`.
A separate `make smoke` hits the real stack with a handful of generated files.

# PHASES (exit criteria in brackets)
0 Risk spikes in scripts/spikes/: (a) PaddleOCR runs in the worker image on a PNG, CPU, record
  version and sec/page; (b) container reaches Ollama and returns schema-valid JSON for a toy
  invoice with num_ctx honored; (c) pgvector + HNSW insert/query via SQLAlchemy; (d) libmagic
  detection for pdf/png/xlsx/csv. [every spike prints OK; failures resolved with a fallback
  recorded in DECISIONS.md, e.g. Tesseract if Paddle won't install]
1 Scaffold, compose, Makefile (up, down, test, lint, migrate, seed, eval, smoke), DB + migrations,
  detection, streaming upload with dedup and limits, job skeleton + processing_history.
  [upload 3 mixed files via curl, rows appear, tests green]
2 PDF/OCR/spreadsheet pipelines, preprocessing, page progress, Permanent vs Transient errors.
  [one file of each type reaches pages/rows in DB]
3 Segmentation, LLM extraction, grounding, validation, needs_review. [generated sample invoice
  extracts correctly end to end]
4 Corrections, reprocess, keyword + semantic search, embeddings. [semantic query finds the right doc]
5 Frontend, all pages. [upload -> progress -> edit -> search works in the browser]
6 Cross-verification backend + UI. [mismatch demo visible]
7 Dataset, evaluate.py, perf run, test fill-in. [EVALUATION.md generated by the script]
8 Docs: README (setup, run, screenshots), ARCHITECTURE.md (Mermaid system, stage state machine,
  sequence, ERD), DECISIONS.md, PROMPTS.md (every runtime LLM prompt verbatim), BUILD_PROMPT.md
  (already saved), AI_DISCLOSURE.md (honest: tools/models used, what was AI-generated, what was
  human-reviewed), KNOWN_ISSUES.md, DEMO_SCRIPT.md (5-minute walkthrough: happy path, a failure
  case, a flagged math mismatch, a manual correction, semantic search, a cross-check mismatch).
9 OPTIONAL OXR OcrEngine, only if phases 0-8 are green.
CUT-LIST when behind (in order): vitest -> original-file viewer in UI -> 1000-page perf run (use
300) -> Phase 9 -> semantic toggle in UI (keep the API).

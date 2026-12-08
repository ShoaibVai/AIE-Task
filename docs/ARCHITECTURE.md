# Architecture

## System Overview
```mermaid
flowchart LR
    UI["React + TanStack Query UI"] -->|X-API-Key| API["FastAPI API"]
    API -->|Enqueue| Redis["Redis Broker"]
    API -->|Read/Write| PG[("PostgreSQL 16 + pgvector")]
    API -->|Stream| Disk["/data/uploads"]
    Redis --> WD["worker-default (c=4)"]
    Redis --> WO["worker-ocr (c=2, CPU)"]
    Redis --> WL["worker-llm (c=1)"]
    WD --> PG
    WO --> PG
    WL -->|HTTP| Ollama["Host Ollama (qwen2.5:7b-instruct, nomic-embed-text)"]
```

## Stage State Machine
```mermaid
stateDiagram-v2
    [*] --> uploaded
    uploaded --> parsed: PDF / Image / Spreadsheet
    parsed --> segmented: Rule-first + LLM tie-break
    segmented --> validated: Extract + Ground + V1..V8
    validated --> embedded: 768-dim page embeddings
    embedded --> cross_checked: Auto cross-verification
    parsed --> cross_checked: Spreadsheets
    cross_checked --> completed
    uploaded --> failed: Permanent error / max retries
    parsed --> failed: Permanent / Transient error
    validated --> failed: Transient LLM error
```

## Processing Sequence
```mermaid
sequenceDiagram
    participant C as Client/UI
    participant A as FastAPI
    participant W as Celery Worker
    participant L as LlmClient (Ollama/Fake)
    participant D as PostgreSQL
    C->>A: POST /documents (multipart)
    A->>D: Insert Document (status=queued, stage=uploaded)
    A-->>C: HTTP 202 {document_id, status}
    A->>W: process_document(document_id)
    W->>D: Parse pages / spreadsheet rows
    W->>L: Extract invoice JSON (delimited text + schema)
    L-->>W: JSON response
    W->>W: Ground values & compute deterministic confidence
    W->>W: Run V1-V8 Decimal validation
    W->>L: Embed pages (search_document:)
    W->>D: Save invoices, validation_errors, embeddings, cross_checks
    C->>A: GET /documents/status?ids=...
    A-->>C: status=completed
```

## Entity-Relationship Diagram (ERD)
```mermaid
erDiagram
    DOCUMENTS ||--o{ PAGES : has
    DOCUMENTS ||--o{ INVOICES : contains
    DOCUMENTS ||--o{ SPREADSHEET_ROWS : contains
    DOCUMENTS ||--o{ PROCESSING_HISTORY : logs
    INVOICES ||--o{ LINE_ITEMS : has
    INVOICES ||--o{ VALIDATION_ERRORS : flags
    INVOICES ||--o{ CORRECTIONS : tracks
    DOCUMENTS ||--o{ CROSS_CHECKS : participates
```

# Evaluation Report — Fake vs Real-LLM Comparison (TEST Split)

This report measures the **existing** pipeline and scoring code (`scripts/evaluate.py`) without
changing evaluation logic, formulas, prompts, or dataset seeds. It replaces the previous
fake-mode-only report while preserving that report's table as the baseline.

## Run Metadata

| Item | Value |
|---|---|
| Report timestamp (UTC) | `2026-12-10T10:12:18Z` (warm run) |
| Git SHA | `15fc863f73e481a0f3da2a4e2e32198d68a2cd1a` (`15fc863`) |
| Split / files | TEST / 42 files (40 invoices scored) |
| Dataset seeds | dev=101, test=202 (`scripts/generate_dataset.py` defaults) |
| Real LLM mode | `ollama` |
| Baseline LLM mode | `fake` (`FakeLlmClient`), captured `2026-12-09T10:31:13Z` at `a72e2b8` |
| Control fake run | `fake`, `2026-12-10T10:18:53Z` at `15fc863` (same code/dataset/OCR) |
| OCR engine | `paddle` → `RapidOcrEngine` (CPU) |
| Ollama | `0.40.21` |
| Generation model | `qwen2.5:7b-instruct` — ID `845dbda0ea48`, 7.6B, Q4_K_M, context 32768, 4.7 GB |
| Embedding model | `nomic-embed-text:latest` — ID `0a109f422b47`, 137M, F16, 768-dim, 274 MB |
| Host OS | Windows 11 Pro, build 26300, 64-bit |
| CPU | AMD Ryzen 7 5700G, 8 cores / 16 logical, 3.80 GHz |
| RAM | 13.90 GB |
| GPU | AMD Radeon(TM) Graphics (integrated, 2 GB); no NVIDIA/CUDA device |
| Inference | `ollama ps` reported `100% CPU` |

Execution settings were unchanged from the code defaults: `temperature=0`, `seed=0`,
`keep_alive=30m`, and `num_ctx` auto-selected per request (2048/4096/8192).

## Method and Warm-Run Disclosure

The evaluation was run **twice, back to back**, on the same host and dataset:

| Pass | Start (UTC) | End (UTC) | Wall clock | Result |
|---|---|---|---:|---|
| First ("cold") | `2026-12-10T09:11:13Z` | `2026-12-10T09:42:56Z` | 31m 43s | exit 0 |
| Second ("warm") | `2026-12-10T09:43:04Z` | `2026-12-10T10:12:19Z` | 29m 16s | exit 0 |

**Model-load disclosure:** before the first full pass, a single probe extraction
(`digital_01.pdf`, 62.74 s) was run to verify Ollama and estimate feasibility. The model was therefore
already resident when the first pass started. "Cold" in this report means the **first full pass**,
not a cold model load; the observed 5.5% difference is steady-state/cache warming, not model loading.
Accuracy was identical in both passes (same per-field stats, same 32/40 document exact match, same
line-item TP/FP/FN). The second pass is reported below, and first-pass latency is disclosed in the
latency section.

Commands (Windows host has no `make`; the documented Makefile targets were run directly):

```powershell
.venv\Scripts\python.exe scripts/generate_dataset.py --out data/dataset
.venv\Scripts\python.exe scripts/evaluate.py --llm-mode ollama --ocr-engine paddle --out data/eval_real_cold.md --diagnostics data/eval_real_cold_diag.json
.venv\Scripts\python.exe scripts/evaluate.py --llm-mode ollama --ocr-engine paddle --out data/eval_real_warm.md --diagnostics data/eval_real_warm_diag.json
.venv\Scripts\python.exe scripts/evaluate.py --llm-mode fake --ocr-engine paddle --out data/eval_fake_head.md --diagnostics data/eval_fake_head_diag.json
```

The dataset was regenerated with the same seeds/splits using an unchanged generator
(`scripts/generate_dataset.py` has no diff since the baseline). All 42 TEST truth-file sizes match the
pre-run listing and sampled truth content is identical; only binary containers (PDF/XLSX) differ
byte-wise because their serializers embed new timestamps. No prompt, temperature, seed, scoring rule,
or dataset-generation code was modified.

**Baseline-provenance control:** the published fake baseline was captured at `a72e2b8`, while the
pipeline code has changed since then. A control `--llm-mode fake` run was therefore executed at the
current SHA on the same dataset and host. It reproduced **every accuracy number exactly** — all eight
per-field rows, 33/40 document exact match, 39/40 rendered exact match, line items 93/0/3, validation
6/6, and cross-check 1.000/1.000. Its latency was also close (PDF avg 0.407 s vs 0.419 s published;
per-page 0.4513 s vs 0.4604 s; p95 1.9100 s vs 1.9801 s), so the code drift does not confound the
accuracy comparison and changes latency multipliers by ≲3%.

## Pipeline Reliability

| Metric | Fake baseline | Real LLM (warm) |
|---|---|---|
| Handled correctly (including expected failures/rejections) | 42/42 (100.0%) | 42/42 (100.0%) |
| Completed | 38 | 38 |
| Failed (expected) | 2 | 2 |
| Rejected in preflight (expected) | 2 | 2 |
| Unexpected failures | 0 | 0 |

- Document completion rate: **38/42 (90.5%)**.
- Expected failure/rejection rate: **4/42 (9.5%)** — all four matched their expected outcome.
- No LLM timeout or crash occurred in either pass; no transient retry path was triggered.
- The control fake run at HEAD also scored **42/42 handled, 38 completed, 2 expected failures**, so
  the reliability comparison is not affected by the baseline's older SHA.

### Pipeline outcome table (all non-completed files)

| File | Expected | Actual | Outcome |
|---|---|---|---|
| `corrupt.pdf` | failed | failed | correct |
| `locked.pdf` | failed | failed | correct |
| `empty.pdf` | rejected | rejected | correct |
| `wrong_ext.pdf` | rejected | rejected | correct |

## Per-Field Accuracy

### Baseline — `LLM_MODE=fake` (`FakeLlmClient`)

| Field | Total | Correct | Wrong-Value | Abstention | Hallucination |
|---|---:|---:|---:|---:|---:|
| `invoice_number` | 40 | 97.5% | 2.5% | 0.0% | 0.0% |
| `invoice_date` | 40 | 100.0% | 0.0% | 0.0% | 0.0% |
| `supplier_name` | 40 | 100.0% | 0.0% | 0.0% | 0.0% |
| `customer_name` | 40 | 85.0% | 0.0% | 15.0% | 0.0% |
| `subtotal` | 40 | 97.5% | 0.0% | 2.5% | 0.0% |
| `tax` | 40 | 97.5% | 0.0% | 2.5% | 0.0% |
| `total` | 40 | 100.0% | 0.0% | 0.0% | 0.0% |
| `currency` | 40 | 100.0% | 0.0% | 0.0% | 0.0% |

The control fake run at `15fc863` reproduced this table exactly (all 40-field counts identical).

### Real LLM — `qwen2.5:7b-instruct` (warm run)

| Field | Total | Correct | Wrong-Value | Abstention | Hallucination |
|---|---:|---:|---:|---:|---:|
| `invoice_number` | 40 | 95.0% | 5.0% | 0.0% | 0.0% |
| `invoice_date` | 40 | 100.0% | 0.0% | 0.0% | 0.0% |
| `supplier_name` | 40 | 100.0% | 0.0% | 0.0% | 0.0% |
| `customer_name` | 40 | 80.0% | 5.0% | 15.0% | 0.0% |
| `subtotal` | 40 | 97.5% | 0.0% | 2.5% | 0.0% |
| `tax` | 40 | 97.5% | 0.0% | 2.5% | 0.0% |
| `total` | 40 | 100.0% | 0.0% | 0.0% | 0.0% |
| `currency` | 40 | 100.0% | 0.0% | 0.0% | 0.0% |

### Delta (real − fake, percentage points)

| Field | Correct Δ | Wrong Δ | Abstention Δ | Hallucination (fake → real) |
|---|---:|---:|---:|---:|
| `invoice_number` | **−2.5** | **+2.5** | 0.0 | 0.0% → 0.0% |
| `invoice_date` | 0.0 | 0.0 | 0.0 | 0.0% → 0.0% |
| `supplier_name` | 0.0 | 0.0 | 0.0 | 0.0% → 0.0% |
| `customer_name` | **−5.0** | **+5.0** | 0.0 | 0.0% → 0.0% |
| `subtotal` | 0.0 | 0.0 | 0.0 | 0.0% → 0.0% |
| `tax` | 0.0 | 0.0 | 0.0 | 0.0% → 0.0% |
| `total` | 0.0 | 0.0 | 0.0 | 0.0% → 0.0% |
| `currency` | 0.0 | 0.0 | 0.0 | 0.0% → 0.0% |

**Field analysis**

- **Six of eight fields are unchanged.** `invoice_date`, `supplier_name`, `subtotal`, `tax`,
  `total`, and `currency` match the fake baseline exactly.
- **`invoice_number` degraded by 2.5 pp**, entirely from two degraded images whose digits are
  correct but letter case is not: `INv-2026-0037` vs `INV-2026-0037`, and `INv-2026-0038` vs
  `INV-2026-0038`. The scorer uses exact string equality here, so these are counted as wrong values.
- **`customer_name` degraded by 5.0 pp**, also from degraded images and whitespace only:
  `SoylentInc` vs `Soylent Inc`, `GlobexCorp` vs `Globex Corp`. Abstentions are unchanged at 15.0%
  (the same five native PDFs plus the receipt abstain in both modes).
- **Hallucination stayed at 0.0% for every field in both modes.** The deterministic grounding layer
  only accepts values found in the page text, so the real LLM's ungrounded guesses were discarded
  rather than emitted. Real LLM does **not** introduce hallucinated fields on this dataset.
- No field improved under the real LLM.

## Document and Line-Item Metrics

| Metric | Fake baseline | Real LLM (warm) | Delta |
|---|---:|---:|---:|
| Document exact-match accuracy | 33/40 (82.5%) | 32/40 (80.0%) | **−2.5 pp** |
| Rendered-field exact-match accuracy | 39/40 (97.5%) | 38/40 (95.0%) | **−2.5 pp** |
| Line-item Precision | 1.000 | 0.906 | **−0.094** |
| Line-item Recall | 0.969 | 0.906 | **−0.063** |
| Line-item F1 | 0.984 | 0.906 | **−0.078** |
| Line-item TP / FP / FN | 93 / 0 / 3 | 87 / 9 / 9 | FP +9, FN +6 |
| Validation catch rate (injected errors) | 6/6 (100.0%) | 6/6 (100.0%) | 0.0 |
| Cross-check `invoice_vs_spreadsheet` P / R | 1.000 / 1.000 | 1.000 / 1.000 | 0.0 |

**Line-item analysis.** The regression is driven by real-LLM output shape, not by a changed matcher:
the model returned `amount: null` for several line items (and concatenated some descriptions on
rotated/blurred images). The matcher requires an exact amount match, so each such item becomes one
false positive and one false negative. Fake mode's regex always captured an amount, so it scored
1.000 precision. Document exact match fell by **one** document (`img_blur.png`), from 33/40 to 32/40;
`img_rotate.jpg` was already non-exact in the fake baseline because its invoice number differed.

## Latency (Warmup Excluded)

### Warm run (reported)

| File Type | Count | Avg (s) | P95 (s) | Fake Avg (s) | Avg Multiplier | Fake P95 (s) | P95 Multiplier |
|---|---:|---:|---:|---:|---:|---:|---:|
| `csv` | 1 | 0.132 | 0.132 | 0.140 | 0.9× | 0.140 | 0.9× |
| `jpg` | 1 | 91.003 | 91.003 | 1.653 | 55.1× | 1.653 | 55.1× |
| `pdf` | 35 | 41.590 | 79.943 | 0.419 | **99.3×** | 1.980 | 40.4× |
| `png` | 1 | 112.789 | 112.789 | 3.710 | 30.4× | 3.710 | 30.4× |
| `tiff` | 1 | 89.970 | 89.970 | 1.613 | 55.8× | 1.613 | 55.8× |
| `unknown` | 1 | 0.013 | 0.013 | 0.006 | 2.2× | 0.006 | 2.2× |
| `xlsx` | 1 | 0.161 | 0.161 | 0.144 | 1.1× | 0.144 | 1.1× |

- **Per-page avg: 40.6676 s | p95: 91.0026 s** (fake: 0.4604 s / 1.9801 s → **88.3× / 46.0×**).
- The control fake@HEAD was slightly faster than the published baseline (PDF 0.407 s vs 0.419 s;
  per-page 0.4513 s vs 0.4604 s). Multipliers against the control would be ≲3% higher
  (PDF avg 102.2×, per-page 90.1×); the published baseline is used above for continuity.
- Non-LLM formats (`csv`, `xlsx`) are unchanged (~1×), confirming the added cost is LLM inference,
  not OCR or parsing.
- The slowest document was the blurred PNG at **112.8 s** (OCR + extraction + a validation-gated
  re-OCR/repair pass); the 99× PDF average is dominated by per-segment real extraction calls.

### First pass (disclosure)

| Metric | First pass | Second pass | First/Second |
|---|---:|---:|---:|
| PDF avg (s) | 45.106 | 41.590 | 1.085× |
| JPG avg (s) | 97.702 | 91.003 | 1.074× |
| PNG avg (s) | 122.715 | 112.789 | 1.088× |
| TIFF avg (s) | 92.236 | 89.970 | 1.025× |
| Per-page avg (s) | 42.9192 | 40.6676 | 1.055× |
| Per-page p95 (s) | 97.7023 | 91.0026 | 1.074× |

The first full pass is 2.5–8.8% slower per file type. Because accuracy is identical and the
difference is small, the report uses the second pass and discloses the first here rather than
presenting it as steady state. The script's existing warmup rule excludes only the first sorted file
(`corrupt.pdf`, rejected before OCR/LLM); the probe extraction described above is what actually kept
the model resident before pass 1.

## Failure Analysis (named)

No file was dropped or silently excluded. Eleven documents produced at least one accuracy failure
(field or line item); 32/40 invoices were exact on all eight fields. Pipeline-level failures were only
the four expected cases above.

| File | Category | Truth → Prediction | Detail |
|---|---|---|---|
| `digital_02.pdf` | Line items | 3 truth items; 2 predicted amounts `null` | TP/FP/FN = 1/2/2; validation V4 fired |
| `digital_03.pdf` | `customer_name` | `Globex Corp` → `null` | abstention |
| `digital_08.pdf` | `customer_name` | `Globex Corp` → `null` | abstention |
| `digital_13.pdf` | `customer_name` | `Initech LLC` → `null` | abstention |
| `digital_18.pdf` | `customer_name` | `Soylent Inc` → `null` | abstention; injected V5 error was still caught |
| `digital_23.pdf` | `customer_name` | `Umbrella Corp` → `null` | abstention |
| `img_blur.png` | `invoice_number`, `customer_name`, line items | `INV-2026-0037` → `INv-2026-0037`; `Soylent Inc` → `SoylentInc` | TP/FP/FN = 0/3/3; validation V4 fired |
| `img_noise.tiff` | Line items | 2 truth items; first amount `null` | TP/FP/FN = 1/1/1; validation V4 fired |
| `img_rotate.jpg` | `invoice_number`, `customer_name`, line items | `INV-2026-0038` → `INv-2026-0038`; `Globex Corp` → `GlobexCorp` | TP/FP/FN = 0/2/2; validation V4 fired |
| `multi_19.pdf` | Line items | 2 truth items; first amount `null` | TP/FP/FN = 1/1/1; validation V4 fired |
| `receipt_00.pdf` | `customer_name`, `subtotal`, `tax` | values → `null` | receipt text only prints supplier/total; truth contains the extra fields |

`digital_18.pdf`'s V5 injected arithmetic error was caught (validation 6/6 overall). The V4 line-item
sum warnings on the affected documents are genuine consequences of the missing amounts, not false alarms.

## Limitations

- **Synthetic data**: layouts, fonts, noise, and OCR challenges are generated by the same codebase.
  Results are not a substitute for a corpus of real scanned invoices.
- **OCR engine**: OCR ran on CPU with `RapidOcrEngine` (`--ocr-engine paddle`). GPU PaddleOCR,
  OXR-1.0, or a production OCR service may change both accuracy and latency. Degraded images are the
  source of every wrong-value field in this run.
- **CPU-only inference**: `qwen2.5:7b-instruct` Q4_K_M ran at `100% CPU` on an AMD Ryzen 7 5700G
  with no CUDA device. The 40.7 s/page average is host-specific; GPU latency would be materially lower.
  The 120 s per-request client timeout was not hit, but the blurred PNG took 112.8 s end to end.
- **Single deterministic configuration**: temperature 0 and seed 0 were used, and the two passes
  produced identical accuracy. No repeated sampling or confidence intervals were measured, so
  run-to-run variance under different sampling settings is unknown.
- **Strict string scoring**: the scorer counts case and whitespace differences as wrong values.
  Both `invoice_number` and `customer_name` regressions are formatting-only; semantic field accuracy
  is higher than the table shows. This scoring rule was intentionally left unchanged.
- **Grounding suppresses hallucination**: the 0.0% hallucination rate reflects the deterministic
  grounding filter rejecting ungrounded LLM output, not an absence of ungrounded model proposals.
- **Baseline provenance**: the published fake table was captured at `a72e2b8`, an older SHA. A control
  fake run at `15fc863` reproduced every accuracy number exactly and its latency within ~2%, so the
  fake-vs-real accuracy delta is attributable to LLM mode, not to code drift.
- **Fake baseline is not a learned model**: `FakeLlmClient` is a deterministic regex extractor tuned
  to the synthetic generator. It is a reproducibility baseline, not a human or production baseline.
- **Dataset regeneration**: the same seeds and unchanged generator were used; all 42 TEST truth-file
  sizes match the pre-run listing and sampled content is identical. PDF/XLSX container bytes differ
  only in embedded timestamps (the whole-dataset byte hash therefore changes).
- **Production path verified separately**: the Docker Compose stack (PostgreSQL + pgvector, Redis,
  real Celery workers, host Ollama) was executed end to end on 2026-12-10 — upload → real worker
  processing → stored invoice/validation rows → pgvector semantic search → cross-checks — and all
  seven services reported healthy (`docs/PROGRESS.md` → Phase 10). That run verifies the production
  path; it does not re-measure the accuracy or latency numbers in this report.
- **No tuning during evaluation**: prompts, temperatures, seeds, scoring formulas, and generation
  code were not altered to improve scores.

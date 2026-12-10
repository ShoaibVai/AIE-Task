# Sample Dataset Evaluation & Benchmark Report

- **Timestamp (UTC)**: 2026-12-10T05:34:11.160754+00:00
- **LLM Mode**: `fake` (`FakeLlmClient`)
- **OCR Engine**: `rapidocr` (`RapidOcrEngine` on CPU)
- **Hardware**: `AMD64` / `AMD64 Family 25 Model 80 Stepping 0, AuthenticAMD` / Python `3.12.10` / `16` CPUs
- **Total Sampled Files**: **279** (Unique: **279**, SHA-256 Duplicates: **0**)
- **Pipeline Reliability**: **274/279** unique files completed (**98.2%**), Failed/Rejected: **5**
- **Total Wall Time**: **874.6s** (14.6m) | **Total Pages Processed**: **277** (OCR pages: **169**)
- **Throughput**: **0.32 docs/s** | **0.32 pages/s**

## Benchmark by File Type
| File Type | Files | Unique | Completed | Success % | Pages | OCR Pages | Non-Empty % | Avg OCR Conf | Avg (s) | P50 (s) | P95 (s) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `csv` | 5 | 5 | 0 | 0.0% | 0 | 0 | 0.0% | - | 0.000 | 0.000 | 0.000 |
| `jpg` | 23 | 23 | 23 | 100.0% | 23 | 23 | 100.0% | 0.964 | 7.993 | 7.085 | 17.271 |
| `pdf` | 102 | 102 | 102 | 100.0% | 102 | 6 | 100.0% | 0.984 | 0.528 | 0.166 | 1.493 |
| `png` | 40 | 40 | 40 | 100.0% | 40 | 40 | 100.0% | 0.968 | 3.231 | 3.159 | 6.182 |
| `tiff` | 100 | 100 | 100 | 100.0% | 100 | 100 | 100.0% | 0.922 | 4.949 | 4.336 | 10.827 |
| `xlsx` | 9 | 9 | 9 | 100.0% | 12 | 0 | 100.0% | - | 0.135 | 0.123 | 0.210 |

## Benchmark by Dataset & Data Type
| Dataset | Data Type | Files | Unique | Completed | Success % | Pages | Non-Empty % | Avg OCR Conf | Invoices | Rows | Avg (s) | P95 (s) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `pdf.zip` | `chart` | 25 | 25 | 25 | 100.0% | 25 | 100.0% | 0.990 | 4 | 0 | 0.188 | 0.200 |
| `pdf.zip` | `layout` | 67 | 67 | 67 | 100.0% | 67 | 100.0% | 0.973 | 3 | 0 | 3.547 | 9.930 |
| `pdf.zip` | `table` | 25 | 25 | 25 | 100.0% | 25 | 100.0% | 0.990 | 1 | 0 | 0.166 | 0.172 |
| `pdf.zip` | `text` | 25 | 25 | 25 | 100.0% | 25 | 100.0% | 0.984 | 1 | 0 | 1.477 | 9.098 |
| `tiff.zip` | `advertisement` | 6 | 6 | 6 | 100.0% | 6 | 100.0% | 0.844 | 0 | 0 | 1.871 | 2.773 |
| `tiff.zip` | `budget` | 7 | 7 | 7 | 100.0% | 7 | 100.0% | 0.924 | 0 | 0 | 4.871 | 6.136 |
| `tiff.zip` | `email` | 6 | 6 | 6 | 100.0% | 6 | 100.0% | 0.958 | 0 | 0 | 4.166 | 6.089 |
| `tiff.zip` | `file_folder` | 6 | 6 | 6 | 100.0% | 6 | 100.0% | 0.950 | 0 | 0 | 1.304 | 1.444 |
| `tiff.zip` | `form` | 7 | 7 | 7 | 100.0% | 7 | 100.0% | 0.953 | 0 | 0 | 3.328 | 4.500 |
| `tiff.zip` | `handwritten` | 6 | 6 | 6 | 100.0% | 6 | 100.0% | 0.767 | 0 | 0 | 2.006 | 2.591 |
| `tiff.zip` | `invoice` | 7 | 7 | 7 | 100.0% | 7 | 100.0% | 0.898 | 2 | 0 | 4.337 | 5.793 |
| `tiff.zip` | `letter` | 7 | 7 | 7 | 100.0% | 7 | 100.0% | 0.902 | 0 | 0 | 6.875 | 12.373 |
| `tiff.zip` | `memo` | 6 | 6 | 6 | 100.0% | 6 | 100.0% | 0.941 | 0 | 0 | 6.874 | 12.137 |
| `tiff.zip` | `news_article` | 6 | 6 | 6 | 100.0% | 6 | 100.0% | 0.933 | 0 | 0 | 8.246 | 16.762 |
| `tiff.zip` | `presentation` | 6 | 6 | 6 | 100.0% | 6 | 100.0% | 0.983 | 0 | 0 | 3.484 | 9.112 |
| `tiff.zip` | `questionnaire` | 6 | 6 | 6 | 100.0% | 6 | 100.0% | 0.950 | 0 | 0 | 4.091 | 6.644 |
| `tiff.zip` | `resume` | 6 | 6 | 6 | 100.0% | 6 | 100.0% | 0.966 | 0 | 0 | 8.508 | 10.827 |
| `tiff.zip` | `scientific_publication` | 6 | 6 | 6 | 100.0% | 6 | 100.0% | 0.929 | 0 | 0 | 9.131 | 11.568 |
| `tiff.zip` | `scientific_report` | 6 | 6 | 6 | 100.0% | 6 | 100.0% | 0.949 | 0 | 0 | 5.253 | 8.168 |
| `tiff.zip` | `specification` | 6 | 6 | 6 | 100.0% | 6 | 100.0% | 0.909 | 0 | 0 | 4.898 | 6.677 |
| `xlxs_csv_png.zip` | `dashboard_image` | 21 | 21 | 21 | 100.0% | 21 | 100.0% | 0.954 | 4 | 0 | 3.958 | 6.182 |
| `xlxs_csv_png.zip` | `report_pdf` | 2 | 2 | 2 | 100.0% | 2 | 100.0% | 0.990 | 1 | 0 | 0.197 | 0.211 |
| `xlxs_csv_png.zip` | `spreadsheet` | 14 | 14 | 9 | 64.3% | 12 | 100.0% | - | 0 | 301 | 0.135 | 0.210 |

## Failures & Rejections
| File | File Type | Data Type | Status | Error |
|---|---|---|---|---|
| `xlxs_csv_png\Bank Transaction Analytics Dashboard\Advanced_Queries.csv` | `csv` | `spreadsheet` | `rejected` | Not in documents table (rejected at ingestion) |
| `xlxs_csv_png\Bank Transaction Analytics Dashboard\Bank Transaction Analytics.csv` | `csv` | `spreadsheet` | `rejected` | Not in documents table (rejected at ingestion) |
| `xlxs_csv_png\Bank Transaction Analytics Dashboard\Basic_Queries.csv` | `csv` | `spreadsheet` | `rejected` | Not in documents table (rejected at ingestion) |
| `xlxs_csv_png\Bank Transaction Analytics Dashboard\Create_Tables.csv` | `csv` | `spreadsheet` | `rejected` | Not in documents table (rejected at ingestion) |
| `xlxs_csv_png\Bank Transaction Analytics Dashboard\Insert_Table.csv` | `csv` | `spreadsheet` | `rejected` | Not in documents table (rejected at ingestion) |

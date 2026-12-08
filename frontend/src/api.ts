const API_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";
const API_KEY = import.meta.env.VITE_API_KEY || "dev-secret-key-change-me";

export async function apiFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers || {});
  headers.set("X-API-Key", API_KEY);
  const res = await fetch(`${API_URL}${path}`, { ...init, headers });
  if (!res.ok) {
    const errBody = await res.json().catch(() => ({}));
    throw new Error(errBody?.error?.message || `HTTP ${res.status}`);
  }
  return res.json() as Promise<T>;
}

export async function fetchDocumentBlobUrl(documentId: string): Promise<string> {
  const res = await fetch(`${API_URL}/documents/${documentId}/file`, {
    headers: { "X-API-Key": API_KEY },
  });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  const blob = await res.blob();
  return URL.createObjectURL(blob);
}

export interface DocumentSummary {
  id: string;
  filename: string;
  file_type: string;
  file_size: number;
  status: string;
  stage: string;
  needs_review: boolean;
  pages_total: number;
  pages_done: number;
  reprocess_count: number;
  error: string | null;
  created_at: string;
  updated_at: string;
}

export interface UploadResult {
  filename: string;
  document_id: string | null;
  status: string;
  error_code: string | null;
  duplicate_of: string | null;
}

export interface InvoiceOut {
  id: string;
  doc_kind: string;
  segment_start_page: number;
  segment_end_page: number;
  invoice_number: string | null;
  invoice_date: string | null;
  supplier_name: string | null;
  customer_name: string | null;
  subtotal: string | null;
  tax: string | null;
  total: string | null;
  currency: string | null;
  fields: Record<
    string,
    {
      value: string | null;
      confidence: number;
      source_page: number | null;
      source_snippet: string | null;
      manually_corrected?: boolean;
    }
  >;
  confidence: Record<string, number>;
  overrides: Record<string, string>;
  warnings: string[];
  needs_review: boolean;
  line_items: Array<{
    id: string;
    line_no: number;
    description: string;
    quantity: string | null;
    unit_price: string | null;
    amount: string | null;
  }>;
  validation_errors: Array<{
    id: string;
    rule: string;
    severity: string;
    field: string | null;
    message: string;
  }>;
  corrections: Array<{
    id: string;
    field: string;
    old_value: string | null;
    new_value: string | null;
    corrected_by: string;
    created_at: string;
  }>;
}

export interface DocumentResult {
  document: DocumentSummary;
  invoices: InvoiceOut[];
  spreadsheet_rows: Array<{
    id: string;
    sheet_name: string;
    row_index: number;
    invoice_number: string | null;
    supplier: string | null;
    invoice_date: string | null;
    total: string | null;
    currency: string | null;
  }>;
  history: Array<{
    stage: string;
    status: string;
    duration_ms: number;
    attempt: number;
    error: string | null;
    created_at: string;
  }>;
}

export interface CrossCheckOut {
  id: string;
  pair_type: string;
  left_document_id: string;
  left_invoice_id: string | null;
  right_document_id: string | null;
  right_invoice_id: string | null;
  right_row_id: string | null;
  match_key: string;
  status: string;
  diffs: Array<Record<string, unknown>>;
  created_at: string;
}

declare global {
  interface Window {
    caredocDesktop?: {
      apiUrl?: string;
      apiKey?: string;
      platform?: string;
      version?: string;
    };
  }
}

const STORAGE_URL_KEY = "caredoc_api_url";
const STORAGE_KEY_KEY = "caredoc_api_key";

export function getApiConfig(): { apiUrl: string; apiKey: string } {
  const defaultUrl =
    window.caredocDesktop?.apiUrl ||
    import.meta.env.VITE_API_URL ||
    "http://127.0.0.1:8000";
  const defaultKey =
    window.caredocDesktop?.apiKey ||
    import.meta.env.VITE_API_KEY ||
    "dev-secret-key-change-me";

  try {
    const savedUrl = localStorage.getItem(STORAGE_URL_KEY);
    const savedKey = localStorage.getItem(STORAGE_KEY_KEY);
    return {
      apiUrl: (savedUrl || defaultUrl).replace(/\/+$/, ""),
      apiKey: savedKey || defaultKey,
    };
  } catch {
    return {
      apiUrl: defaultUrl.replace(/\/+$/, ""),
      apiKey: defaultKey,
    };
  }
}

export function setApiConfig(apiUrl: string, apiKey: string): void {
  try {
    localStorage.setItem(STORAGE_URL_KEY, apiUrl.trim().replace(/\/+$/, ""));
    localStorage.setItem(STORAGE_KEY_KEY, apiKey.trim());
  } catch {
    // ignore storage errors
  }
}

export function resetApiConfig(): void {
  try {
    localStorage.removeItem(STORAGE_URL_KEY);
    localStorage.removeItem(STORAGE_KEY_KEY);
  } catch {
    // ignore
  }
}

export async function apiFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const { apiUrl, apiKey } = getApiConfig();
  const headers = new Headers(init.headers || {});
  headers.set("X-API-Key", apiKey);
  const res = await fetch(`${apiUrl}${path}`, { ...init, headers });
  if (!res.ok) {
    const errBody = await res.json().catch(() => ({}));
    throw new Error(errBody?.error?.message || `HTTP ${res.status}`);
  }
  return res.json() as Promise<T>;
}

export async function fetchDocumentBlobUrl(
  documentId: string
): Promise<{ url: string; contentType: string }> {
  const { apiUrl, apiKey } = getApiConfig();
  const res = await fetch(`${apiUrl}/documents/${documentId}/file`, {
    headers: { "X-API-Key": apiKey },
  });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  const contentType = res.headers.get("content-type") || "application/octet-stream";
  const blob = await res.blob();
  return { url: URL.createObjectURL(blob), contentType };
}

export interface HealthResponse {
  status: "ok" | "degraded";
  services: {
    db: string;
    redis: string;
    ollama: string;
  };
}

export interface MetricsResponse {
  documents: {
    total: number;
    by_status: Record<string, number>;
  };
  stages: Record<
    string,
    {
      count: number;
      avg_ms: number;
      p95_ms: number;
    }
  >;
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

export interface SearchHit {
  document_id: string;
  filename: string;
  status: string;
  score: number;
  matched_page: number | null;
  snippet: string;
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

export interface CrossCheckRunResponse {
  count: number;
  matched: number;
  mismatched: number;
  unmatched: number;
}

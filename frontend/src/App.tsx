import React, { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  apiFetch,
  CrossCheckOut,
  DocumentResult,
  DocumentSummary,
  fetchDocumentBlobUrl,
  InvoiceOut,
  UploadResult,
} from "./api";

type Tab = "documents" | "search" | "crosschecks";

const EDITABLE_FIELDS = [
  "invoice_number",
  "invoice_date",
  "supplier_name",
  "customer_name",
  "subtotal",
  "tax",
  "total",
  "currency",
] as const;

export default function App() {
  const qc = useQueryClient();
  const [tab, setTab] = useState<Tab>("documents");
  const [selectedDocId, setSelectedDocId] = useState<string | null>(null);
  const [uploadResults, setUploadResults] = useState<UploadResult[]>([]);
  const [trackedIds, setTrackedIds] = useState<string[]>([]);
  const [pollInterval, setPollInterval] = useState<number>(2000);

  // Filters
  const [supplierFilter, setSupplierFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [reviewOnly, setReviewOnly] = useState(false);

  // Search state
  const [searchQ, setSearchQ] = useState("");
  const [semantic, setSemantic] = useState(false);
  const [submittedQ, setSubmittedQ] = useState("");

  // Documents list
  const docsQuery = useQuery({
    queryKey: ["documents", supplierFilter, statusFilter, reviewOnly],
    queryFn: () => {
      const params = new URLSearchParams();
      if (supplierFilter) params.set("supplier", supplierFilter);
      if (statusFilter) params.set("status", statusFilter);
      if (reviewOnly) params.set("needs_review", "true");
      return apiFetch<{ items: DocumentSummary[]; total: number }>(
        `/documents?${params.toString()}`
      );
    },
  });

  // Batch status poller (2s -> 10s backoff, stops at terminal states)
  const batchStatusQuery = useQuery({
    queryKey: ["batch-status", trackedIds],
    queryFn: () =>
      apiFetch<{ items: DocumentSummary[] }>(
        `/documents/status?ids=${trackedIds.join(",")}`
      ),
    enabled: trackedIds.length > 0,
    refetchInterval: trackedIds.length > 0 ? pollInterval : false,
  });

  useEffect(() => {
    const items = batchStatusQuery.data?.items || [];
    if (trackedIds.length === 0 || items.length === 0) return;
    const active = items
      .filter((d) => d.status !== "completed" && d.status !== "failed")
      .map((d) => d.id);
    if (active.length === 0) {
      setTrackedIds([]);
      setPollInterval(2000);
      qc.invalidateQueries({ queryKey: ["documents"] });
      if (selectedDocId) {
        qc.invalidateQueries({ queryKey: ["document-result", selectedDocId] });
      }
    } else {
      setPollInterval((prev) => Math.min(10000, Math.round(prev * 1.5)));
    }
  }, [batchStatusQuery.data, trackedIds.length, qc, selectedDocId]);

  const uploadMutation = useMutation({
    mutationFn: async (files: FileList | File[]) => {
      const form = new FormData();
      Array.from(files).forEach((f) => form.append("files", f));
      return apiFetch<{ results: UploadResult[] }>("/documents", {
        method: "POST",
        body: form,
      });
    },
    onSuccess: (data) => {
      setUploadResults(data.results);
      const ids = data.results
        .map((r) => r.document_id)
        .filter((id): id is string => Boolean(id));
      if (ids.length > 0) {
        setPollInterval(2000);
        setTrackedIds((prev) => Array.from(new Set([...prev, ...ids])));
      }
      qc.invalidateQueries({ queryKey: ["documents"] });
    },
  });

  const searchQuery = useQuery({
    queryKey: ["search", submittedQ, semantic],
    queryFn: () =>
      apiFetch<{
        items: Array<{
          document_id: string;
          filename: string;
          status: string;
          score: number;
          matched_page: number | null;
          snippet: string;
        }>;
      }>(`/search?q=${encodeURIComponent(submittedQ)}&semantic=${semantic}`),
    enabled: submittedQ.length > 0,
  });

  const crossChecksQuery = useQuery({
    queryKey: ["crosschecks"],
    queryFn: () => apiFetch<{ items: CrossCheckOut[] }>("/cross-checks"),
    enabled: tab === "crosschecks",
  });

  const runCrossChecksMutation = useMutation({
    mutationFn: () => apiFetch("/cross-checks/run", { method: "POST" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["crosschecks"] }),
  });

  return (
    <div style={{ fontFamily: "system-ui, sans-serif", maxWidth: 1100, margin: "0 auto", padding: 16 }}>
      <h1>Document Intelligence System</h1>
      <nav style={{ display: "flex", gap: 8, marginBottom: 16 }}>
        <button onClick={() => setTab("documents")}>Documents & Upload</button>
        <button onClick={() => setTab("search")}>Search</button>
        <button onClick={() => setTab("crosschecks")}>Cross-Checks</button>
      </nav>

      {tab === "documents" && (
        <div>
          <section
            onDragOver={(e) => e.preventDefault()}
            onDrop={(e) => {
              e.preventDefault();
              if (e.dataTransfer.files.length) uploadMutation.mutate(e.dataTransfer.files);
            }}
            style={{ border: "2px dashed #888", padding: 16, marginBottom: 16 }}
          >
            <strong>Upload Documents</strong> (PDF, PNG/JPG/TIFF, XLSX/XLS/CSV):{" "}
            <input
              type="file"
              multiple
              onChange={(e) => {
                if (e.target.files?.length) uploadMutation.mutate(e.target.files);
              }}
            />
            {uploadResults.length > 0 && (
              <ul>
                {uploadResults.map((r, i) => (
                  <li key={i}>
                    {r.filename}: <strong>{r.status}</strong>
                    {r.error_code && ` (${r.error_code})`}
                    {r.duplicate_of && ` (duplicate of ${r.duplicate_of})`}
                  </li>
                ))}
              </ul>
            )}
          </section>

          <section style={{ display: "flex", gap: 8, marginBottom: 12 }}>
            <input
              placeholder="Filter supplier..."
              value={supplierFilter}
              onChange={(e) => setSupplierFilter(e.target.value)}
            />
            <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
              <option value="">All statuses</option>
              <option value="queued">queued</option>
              <option value="processing">processing</option>
              <option value="completed">completed</option>
              <option value="failed">failed</option>
            </select>
            <label>
              <input
                type="checkbox"
                checked={reviewOnly}
                onChange={(e) => setReviewOnly(e.target.checked)}
              />
              Needs review only
            </label>
          </section>

          <table border={1} cellPadding={6} style={{ width: "100%", borderCollapse: "collapse" }}>
            <thead>
              <tr>
                <th>Filename</th>
                <th>Type</th>
                <th>Status</th>
                <th>Stage</th>
                <th>Pages</th>
                <th>Review</th>
                <th>Action</th>
              </tr>
            </thead>
            <tbody>
              {(docsQuery.data?.items || []).map((d) => (
                <tr key={d.id}>
                  <td>{d.filename}</td>
                  <td>{d.file_type}</td>
                  <td>{d.status}</td>
                  <td>{d.stage}</td>
                  <td>
                    {d.pages_done}/{d.pages_total}
                  </td>
                  <td>{d.needs_review ? "NEEDS REVIEW" : "OK"}</td>
                  <td>
                    <button onClick={() => setSelectedDocId(d.id)}>Inspect</button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>

          {selectedDocId && (
            <DocumentDetail
              documentId={selectedDocId}
              onClose={() => setSelectedDocId(null)}
              onRequeued={(id) => {
                setPollInterval(2000);
                setTrackedIds((prev) => Array.from(new Set([...prev, id])));
              }}
            />
          )}
        </div>
      )}

      {tab === "search" && (
        <div>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              setSubmittedQ(searchQ.trim());
            }}
            style={{ display: "flex", gap: 8, marginBottom: 12 }}
          >
            <input
              style={{ flex: 1 }}
              placeholder="Search invoices, suppliers, line items..."
              value={searchQ}
              onChange={(e) => setSearchQ(e.target.value)}
            />
            <label>
              <input
                type="checkbox"
                checked={semantic}
                onChange={(e) => setSemantic(e.target.checked)}
              />
              Semantic
            </label>
            <button type="submit">Search</button>
          </form>

          {(searchQuery.data?.items || []).map((hit) => (
            <div
              key={hit.document_id}
              style={{ border: "1px solid #ccc", padding: 8, marginBottom: 8 }}
            >
              <div>
                <strong>{hit.filename}</strong> (score: {hit.score})
                {hit.matched_page && ` — page ${hit.matched_page}`}{" "}
                <button
                  onClick={() => {
                    setSelectedDocId(hit.document_id);
                    setTab("documents");
                  }}
                >
                  Open
                </button>
              </div>
              <div style={{ fontSize: 13, color: "#444" }}>{hit.snippet}</div>
            </div>
          ))}
        </div>
      )}

      {tab === "crosschecks" && (
        <div>
          <div style={{ marginBottom: 12 }}>
            <button onClick={() => runCrossChecksMutation.mutate()}>
              Run Cross-Verification
            </button>
          </div>
          <table border={1} cellPadding={6} style={{ width: "100%", borderCollapse: "collapse" }}>
            <thead>
              <tr>
                <th>Pair Type</th>
                <th>Match Key</th>
                <th>Status</th>
                <th>Diffs</th>
              </tr>
            </thead>
            <tbody>
              {(crossChecksQuery.data?.items || []).map((cc) => (
                <tr key={cc.id}>
                  <td>{cc.pair_type}</td>
                  <td>{cc.match_key}</td>
                  <td>{cc.status}</td>
                  <td>
                    <pre style={{ margin: 0, fontSize: 12 }}>
                      {JSON.stringify(cc.diffs, null, 2)}
                    </pre>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

function DocumentDetail({
  documentId,
  onClose,
  onRequeued,
}: {
  documentId: string;
  onClose: () => void;
  onRequeued: (id: string) => void;
}) {
  const qc = useQueryClient();
  const [fileUrl, setFileUrl] = useState<string | null>(null);

  const detailQuery = useQuery({
    queryKey: ["document-result", documentId],
    queryFn: () => apiFetch<DocumentResult>(`/documents/${documentId}/result`),
    retry: false,
  });

  const reprocessMutation = useMutation({
    mutationFn: (discard: boolean) =>
      apiFetch(`/documents/${documentId}/reprocess?discard_corrections=${discard}`, {
        method: "POST",
      }),
    onSuccess: () => {
      onRequeued(documentId);
      qc.invalidateQueries({ queryKey: ["document-result", documentId] });
      qc.invalidateQueries({ queryKey: ["documents"] });
    },
  });

  return (
    <div style={{ border: "2px solid #333", padding: 16, marginTop: 16 }}>
      <div style={{ display: "flex", justifyContent: "space-between" }}>
        <h3>Document Detail: {documentId}</h3>
        <button onClick={onClose}>Close</button>
      </div>

      <div style={{ display: "flex", gap: 8, marginBottom: 12 }}>
        <button onClick={() => reprocessMutation.mutate(false)}>Reprocess (keep edits)</button>
        <button onClick={() => reprocessMutation.mutate(true)}>
          Reprocess (discard edits)
        </button>
        <button
          onClick={async () => {
            const url = await fetchDocumentBlobUrl(documentId);
            setFileUrl(url);
          }}
        >
          View Original File
        </button>
      </div>

      {fileUrl && (
        <div style={{ marginBottom: 12 }}>
          <a href={fileUrl} target="_blank" rel="noreferrer">
            Open Original in New Tab
          </a>
        </div>
      )}

      {detailQuery.isError && <p>Document still processing or failed: {(detailQuery.error as Error).message}</p>}

      {detailQuery.data && (
        <div>
          <p>
            Status: <strong>{detailQuery.data.document.status}</strong> | Stage:{" "}
            {detailQuery.data.document.stage} | Error: {detailQuery.data.document.error || "none"}
          </p>

          {detailQuery.data.invoices.map((inv) => (
            <InvoiceEditor key={inv.id} invoice={inv} documentId={documentId} />
          ))}

          {detailQuery.data.spreadsheet_rows.length > 0 && (
            <div>
              <h4>Spreadsheet Rows ({detailQuery.data.spreadsheet_rows.length})</h4>
              <table border={1} cellPadding={4} style={{ width: "100%", borderCollapse: "collapse" }}>
                <thead>
                  <tr>
                    <th>Sheet</th>
                    <th>Row</th>
                    <th>Invoice #</th>
                    <th>Supplier</th>
                    <th>Date</th>
                    <th>Total</th>
                    <th>Currency</th>
                  </tr>
                </thead>
                <tbody>
                  {detailQuery.data.spreadsheet_rows.slice(0, 50).map((r) => (
                    <tr key={r.id}>
                      <td>{r.sheet_name}</td>
                      <td>{r.row_index}</td>
                      <td>{r.invoice_number}</td>
                      <td>{r.supplier}</td>
                      <td>{r.invoice_date}</td>
                      <td>{r.total}</td>
                      <td>{r.currency}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

function InvoiceEditor({ invoice, documentId }: { invoice: InvoiceOut; documentId: string }) {
  const qc = useQueryClient();
  const [draft, setDraft] = useState<Record<string, string>>({});

  const patchMutation = useMutation({
    mutationFn: (payload: Record<string, string>) =>
      apiFetch<InvoiceOut>(`/invoices/${invoice.id}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      }),
    onSuccess: () => {
      setDraft({});
      qc.invalidateQueries({ queryKey: ["document-result", documentId] });
      qc.invalidateQueries({ queryKey: ["documents"] });
    },
  });

  return (
    <div style={{ border: "1px solid #aaa", padding: 12, marginBottom: 12 }}>
      <strong>
        {invoice.doc_kind.toUpperCase()} (pages {invoice.segment_start_page}-{invoice.segment_end_page})
      </strong>{" "}
      {invoice.needs_review && <span style={{ color: "red" }}>[NEEDS REVIEW]</span>}

      {invoice.validation_errors.length > 0 && (
        <ul>
          {invoice.validation_errors.map((ve) => (
            <li key={ve.id} style={{ color: ve.severity === "error" ? "crimson" : "darkorange" }}>
              [{ve.rule}] {ve.message}
            </li>
          ))}
        </ul>
      )}

      <table border={1} cellPadding={4} style={{ width: "100%", borderCollapse: "collapse" }}>
        <thead>
          <tr>
            <th>Field</th>
            <th>Value</th>
            <th>Confidence</th>
            <th>Source Snippet</th>
          </tr>
        </thead>
        <tbody>
          {EDITABLE_FIELDS.map((f) => {
            const meta = invoice.fields[f];
            const currentVal = (invoice[f] as string | null) ?? "";
            const conf = invoice.confidence[f] ?? 0;
            return (
              <tr key={f}>
                <td>{f}</td>
                <td>
                  <input
                    value={draft[f] ?? currentVal}
                    onChange={(e) => setDraft({ ...draft, [f]: e.target.value })}
                  />
                  {meta?.manually_corrected && <span> (edited)</span>}
                </td>
                <td>{conf.toFixed(2)}</td>
                <td style={{ fontSize: 12 }}>
                  {meta?.source_page ? `p.${meta.source_page}: ` : ""}
                  {meta?.source_snippet || ""}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>

      <button
        style={{ marginTop: 8 }}
        disabled={Object.keys(draft).length === 0 || patchMutation.isPending}
        onClick={() => patchMutation.mutate(draft)}
      >
        Save Corrections
      </button>
    </div>
  );
}

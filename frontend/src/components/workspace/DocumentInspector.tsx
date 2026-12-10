import React, { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  ExternalLink,
  Eye,
  FileSpreadsheet,
  FileText,
  History,
  RefreshCw,
  Save,
  ShieldAlert,
  X,
} from "lucide-react";
import {
  apiFetch,
  DocumentResult,
  fetchDocumentBlobUrl,
  InvoiceOut,
} from "../../api";

const EDITABLE_FIELDS = [
  { key: "invoice_number", label: "Invoice / Reference #" },
  { key: "invoice_date", label: "Document Date" },
  { key: "supplier_name", label: "Supplier / Provider" },
  { key: "customer_name", label: "Customer / Patient" },
  { key: "subtotal", label: "Subtotal" },
  { key: "tax", label: "Tax" },
  { key: "total", label: "Total Amount" },
  { key: "currency", label: "Currency" },
] as const;

interface DocumentInspectorProps {
  documentId: string;
  onClose: () => void;
  onRequeued: (id: string) => void;
}

export const DocumentInspector: React.FC<DocumentInspectorProps> = ({
  documentId,
  onClose,
  onRequeued,
}) => {
  const qc = useQueryClient();
  const [preview, setPreview] = useState<{ url: string; contentType: string } | null>(
    null
  );
  const [previewError, setPreviewError] = useState<string | null>(null);
  const [loadingPreview, setLoadingPreview] = useState(false);

  useEffect(() => {
    return () => {
      if (preview?.url) URL.revokeObjectURL(preview.url);
    };
  }, [preview]);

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

  const handleLoadPreview = async () => {
    setLoadingPreview(true);
    setPreviewError(null);
    try {
      if (preview?.url) URL.revokeObjectURL(preview.url);
      const result = await fetchDocumentBlobUrl(documentId);
      setPreview(result);
    } catch (err) {
      setPreviewError((err as Error).message || "Unable to load original file");
    } finally {
      setLoadingPreview(false);
    }
  };

  const doc = detailQuery.data?.document;

  return (
    <div className="mt-8 rounded-2xl bg-white border border-[#E2E8F0] shadow-lg overflow-hidden">
      {/* Header Bar */}
      <div className="bg-[#0F2942] text-white px-6 py-4 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div className="flex items-center gap-3 min-w-0">
          <div className="w-10 h-10 rounded-xl bg-white/10 flex items-center justify-center shrink-0">
            <FileText className="w-5 h-5 text-[#5EEAD4]" aria-hidden="true" />
          </div>
          <div className="min-w-0">
            <h3 className="font-display font-bold text-lg truncate">
              {doc?.filename || `Document ${documentId.slice(0, 8)}`}
            </h3>
            <p className="text-xs text-white/70 font-mono truncate">ID: {documentId}</p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            disabled={reprocessMutation.isPending}
            onClick={() => reprocessMutation.mutate(false)}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl bg-white/10 hover:bg-white/20 text-xs font-semibold transition-colors cursor-pointer disabled:opacity-50"
          >
            <RefreshCw className="w-3.5 h-3.5" aria-hidden="true" />
            <span>Reprocess (Keep Edits)</span>
          </button>
          <button
            type="button"
            disabled={reprocessMutation.isPending}
            onClick={() => reprocessMutation.mutate(true)}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl bg-white/10 hover:bg-[#E05A47] text-xs font-semibold transition-colors cursor-pointer disabled:opacity-50"
          >
            <span>Discard Edits &amp; Reprocess</span>
          </button>
          <button
            type="button"
            disabled={loadingPreview}
            onClick={handleLoadPreview}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl bg-[#00A88F] hover:bg-[#008A75] text-xs font-semibold transition-colors cursor-pointer"
          >
            <Eye className="w-3.5 h-3.5" aria-hidden="true" />
            <span>{loadingPreview ? "Loading..." : "View Original"}</span>
          </button>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close document inspector"
            className="p-2 rounded-xl bg-white/10 hover:bg-white/20 transition-colors cursor-pointer"
          >
            <X className="w-4 h-4" aria-hidden="true" />
          </button>
        </div>
      </div>

      {/* Body */}
      <div className="p-6 space-y-6">
        {previewError && (
          <div className="rounded-xl bg-rose-50 border border-rose-200 px-4 py-3 text-xs text-rose-700 font-medium">
            {previewError}
          </div>
        )}

        {preview && (
          <div className="rounded-2xl bg-[#F8FAFC] border border-[#E2E8F0] p-4 space-y-3">
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold uppercase tracking-wider text-[#0F2942]">
                Original Document Preview ({preview.contentType})
              </span>
              <a
                href={preview.url}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1 text-xs font-bold text-[#00A88F] hover:underline"
              >
                <span>Open in New Tab</span>
                <ExternalLink className="w-3.5 h-3.5" aria-hidden="true" />
              </a>
            </div>
            {preview.contentType.startsWith("image/") ? (
              <img
                src={preview.url}
                alt={doc?.filename || "Uploaded document"}
                className="max-h-96 mx-auto rounded-xl border border-[#E2E8F0] shadow-xs"
              />
            ) : preview.contentType.includes("pdf") ? (
              <iframe
                src={preview.url}
                title="PDF Preview"
                className="w-full h-96 rounded-xl border border-[#E2E8F0] bg-white"
              />
            ) : (
              <p className="text-xs text-[#64748B]">
                Binary preview not available inline—use “Open in New Tab” to download or inspect.
              </p>
            )}
          </div>
        )}

        {detailQuery.isLoading && (
          <div className="py-12 text-center text-sm text-[#64748B]">
            Loading grounded extraction results...
          </div>
        )}

        {detailQuery.isError && (
          <div className="rounded-xl bg-amber-50 border border-amber-200 p-4 flex items-start gap-3 text-sm text-amber-900">
            <AlertTriangle className="w-5 h-5 text-amber-600 shrink-0 mt-0.5" />
            <div>
              <div className="font-bold">Document not ready or failed</div>
              <p className="text-xs mt-1">{(detailQuery.error as Error).message}</p>
            </div>
          </div>
        )}

        {detailQuery.data && (
          <>
            {/* Status Meta Strip */}
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
              <div className="rounded-xl bg-[#F8FAFC] border border-[#E2E8F0] p-3.5">
                <div className="text-xs text-[#64748B]">Status</div>
                <div className="font-display font-bold text-sm text-[#0F2942] mt-0.5 uppercase">
                  {detailQuery.data.document.status}
                </div>
              </div>
              <div className="rounded-xl bg-[#F8FAFC] border border-[#E2E8F0] p-3.5">
                <div className="text-xs text-[#64748B]">Current Stage</div>
                <div className="font-display font-bold text-sm text-[#00A88F] mt-0.5">
                  {detailQuery.data.document.stage}
                </div>
              </div>
              <div className="rounded-xl bg-[#F8FAFC] border border-[#E2E8F0] p-3.5">
                <div className="text-xs text-[#64748B]">Pages Processed</div>
                <div className="font-display font-bold text-sm text-[#0F2942] mt-0.5">
                  {detailQuery.data.document.pages_done} / {detailQuery.data.document.pages_total}
                </div>
              </div>
              <div className="rounded-xl bg-[#F8FAFC] border border-[#E2E8F0] p-3.5">
                <div className="text-xs text-[#64748B]">Audit State</div>
                <div className="font-display font-bold text-sm mt-0.5">
                  {detailQuery.data.document.needs_review ? (
                    <span className="text-[#E05A47]">Needs Review</span>
                  ) : (
                    <span className="text-[#008A75]">Verified OK</span>
                  )}
                </div>
              </div>
            </div>

            {detailQuery.data.document.error && (
              <div className="rounded-xl bg-rose-50 border border-rose-200 p-4 text-xs text-rose-800">
                <strong>Error:</strong> {detailQuery.data.document.error}
              </div>
            )}

            {/* Invoices / Extracted Segments */}
            {detailQuery.data.invoices.map((inv) => (
              <InvoiceEditor key={inv.id} invoice={inv} documentId={documentId} />
            ))}

            {/* Spreadsheet Rows */}
            {detailQuery.data.spreadsheet_rows.length > 0 && (
              <div className="space-y-3">
                <div className="flex items-center gap-2">
                  <FileSpreadsheet className="w-4 h-4 text-[#00A88F]" aria-hidden="true" />
                  <h4 className="font-display font-bold text-base text-[#0F2942]">
                    Parsed Spreadsheet Rows ({detailQuery.data.spreadsheet_rows.length})
                  </h4>
                </div>
                <div className="overflow-x-auto rounded-xl border border-[#E2E8F0]">
                  <table className="w-full text-left text-xs">
                    <thead className="bg-[#F8FAFC] text-[#64748B] border-b border-[#E2E8F0]">
                      <tr>
                        <th className="px-3.5 py-2.5 font-bold">Sheet</th>
                        <th className="px-3.5 py-2.5 font-bold">Row</th>
                        <th className="px-3.5 py-2.5 font-bold">Invoice #</th>
                        <th className="px-3.5 py-2.5 font-bold">Supplier</th>
                        <th className="px-3.5 py-2.5 font-bold">Date</th>
                        <th className="px-3.5 py-2.5 font-bold">Total</th>
                        <th className="px-3.5 py-2.5 font-bold">Currency</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[#F1F5F9]">
                      {detailQuery.data.spreadsheet_rows.slice(0, 50).map((r) => (
                        <tr key={r.id} className="hover:bg-[#F8FAFC]">
                          <td className="px-3.5 py-2.5 font-medium text-[#0F2942]">
                            {r.sheet_name}
                          </td>
                          <td className="px-3.5 py-2.5 text-[#64748B]">{r.row_index}</td>
                          <td className="px-3.5 py-2.5 font-mono">{r.invoice_number || "—"}</td>
                          <td className="px-3.5 py-2.5">{r.supplier || "—"}</td>
                          <td className="px-3.5 py-2.5">{r.invoice_date || "—"}</td>
                          <td className="px-3.5 py-2.5 font-semibold">{r.total || "—"}</td>
                          <td className="px-3.5 py-2.5">{r.currency || "—"}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}

            {/* Processing History */}
            {detailQuery.data.history.length > 0 && (
              <div className="space-y-3">
                <div className="flex items-center gap-2">
                  <History className="w-4 h-4 text-[#00A88F]" aria-hidden="true" />
                  <h4 className="font-display font-bold text-base text-[#0F2942]">
                    Processing Audit Timeline
                  </h4>
                </div>
                <div className="flex flex-wrap gap-2.5">
                  {detailQuery.data.history.map((h, i) => (
                    <div
                      key={`${h.stage}-${i}`}
                      className="rounded-xl bg-[#F8FAFC] border border-[#E2E8F0] px-3.5 py-2 text-xs flex items-center gap-2"
                    >
                      <Clock className="w-3.5 h-3.5 text-[#00A88F]" aria-hidden="true" />
                      <span className="font-bold text-[#0F2942] capitalize">{h.stage}</span>
                      <span className="text-[#64748B]">({h.duration_ms}ms)</span>
                      <span
                        className={`px-1.5 py-0.5 rounded text-[10px] font-bold uppercase ${
                          h.status === "ok" || h.status === "completed"
                            ? "bg-[#00A88F]/15 text-[#008A75]"
                            : "bg-amber-100 text-amber-800"
                        }`}
                      >
                        {h.status}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </>
        )}
      </div>
    </div>
  );
};

function InvoiceEditor({
  invoice,
  documentId,
}: {
  invoice: InvoiceOut;
  documentId: string;
}) {
  const qc = useQueryClient();
  const [draft, setDraft] = useState<Record<string, string>>({});
  const [savedToast, setSavedToast] = useState(false);

  const patchMutation = useMutation({
    mutationFn: (payload: Record<string, string>) =>
      apiFetch<InvoiceOut>(`/invoices/${invoice.id}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      }),
    onSuccess: () => {
      setDraft({});
      setSavedToast(true);
      setTimeout(() => setSavedToast(false), 2500);
      qc.invalidateQueries({ queryKey: ["document-result", documentId] });
      qc.invalidateQueries({ queryKey: ["documents"] });
    },
  });

  const hasChanges = Object.keys(draft).length > 0;

  return (
    <div className="rounded-2xl border border-[#E2E8F0] bg-[#F8FAFC]/60 p-5 space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2.5">
          <span className="px-3 py-1 rounded-lg bg-[#0F2942] text-white font-display font-bold text-xs uppercase">
            {invoice.doc_kind}
          </span>
          <span className="text-xs font-semibold text-[#64748B]">
            Pages {invoice.segment_start_page}–{invoice.segment_end_page}
          </span>
          {invoice.needs_review ? (
            <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full bg-[#E05A47]/15 text-[#E05A47] text-xs font-bold">
              <ShieldAlert className="w-3.5 h-3.5" aria-hidden="true" />
              Needs Review
            </span>
          ) : (
            <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full bg-[#00A88F]/15 text-[#008A75] text-xs font-bold">
              <CheckCircle2 className="w-3.5 h-3.5" aria-hidden="true" />
              Validated
            </span>
          )}
        </div>

        <button
          type="button"
          disabled={!hasChanges || patchMutation.isPending}
          onClick={() => patchMutation.mutate(draft)}
          className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-[#00A88F] hover:bg-[#008A75] disabled:bg-[#CBD5E1] text-white text-xs font-bold transition-colors cursor-pointer disabled:cursor-not-allowed"
        >
          <Save className="w-3.5 h-3.5" aria-hidden="true" />
          <span>
            {patchMutation.isPending
              ? "Saving..."
              : savedToast
              ? "Corrections Saved!"
              : "Save Corrections"}
          </span>
        </button>
      </div>

      {/* Validation Errors (V1-V8) */}
      {invoice.validation_errors.length > 0 && (
        <div className="space-y-2">
          {invoice.validation_errors.map((ve) => (
            <div
              key={ve.id}
              className={`rounded-xl px-3.5 py-2.5 text-xs flex items-start gap-2 border ${
                ve.severity === "error"
                  ? "bg-rose-50 border-rose-200 text-rose-800"
                  : "bg-amber-50 border-amber-200 text-amber-800"
              }`}
            >
              <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" aria-hidden="true" />
              <span>
                <strong className="font-mono">[{ve.rule}]</strong> {ve.message}
              </span>
            </div>
          ))}
        </div>
      )}

      {/* Grounded Fields Table */}
      <div className="overflow-x-auto rounded-xl border border-[#E2E8F0] bg-white">
        <table className="w-full text-left text-xs">
          <thead className="bg-[#F8FAFC] text-[#64748B] border-b border-[#E2E8F0]">
            <tr>
              <th className="px-4 py-3 font-bold">Field</th>
              <th className="px-4 py-3 font-bold">Extracted / Editable Value</th>
              <th className="px-4 py-3 font-bold">Confidence</th>
              <th className="px-4 py-3 font-bold">Source Grounding</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#F1F5F9]">
            {EDITABLE_FIELDS.map(({ key, label }) => {
              const meta = invoice.fields[key];
              const currentVal = (invoice[key] as string | null) ?? "";
              const conf = invoice.confidence[key] ?? 0;
              const pct = Math.round(conf * 100);
              return (
                <tr key={key} className="hover:bg-[#F8FAFC]/70">
                  <td className="px-4 py-2.5 font-semibold text-[#0F2942] whitespace-nowrap">
                    {label}
                  </td>
                  <td className="px-4 py-2.5">
                    <div className="flex items-center gap-2">
                      <input
                        value={draft[key] ?? currentVal}
                        onChange={(e) => setDraft({ ...draft, [key]: e.target.value })}
                        className="w-full min-w-[180px] px-3 py-1.5 rounded-lg border border-[#CBD5E1] text-xs text-[#1E293B] focus:outline-none focus:ring-2 focus:ring-[#00A88F]"
                      />
                      {meta?.manually_corrected && (
                        <span className="px-2 py-0.5 rounded bg-[#00A88F]/12 text-[#008A75] text-[10px] font-bold shrink-0">
                          Edited
                        </span>
                      )}
                    </div>
                  </td>
                  <td className="px-4 py-2.5 whitespace-nowrap">
                    <div className="flex items-center gap-2">
                      <div className="w-16 h-1.5 rounded-full bg-[#E2E8F0] overflow-hidden">
                        <div
                          className={`h-full rounded-full ${
                            pct >= 85
                              ? "bg-[#00A88F]"
                              : pct >= 60
                              ? "bg-amber-400"
                              : "bg-[#E05A47]"
                          }`}
                          style={{ width: `${Math.min(100, Math.max(0, pct))}%` }}
                        />
                      </div>
                      <span className="font-mono text-[11px] font-semibold text-[#64748B]">
                        {pct}%
                      </span>
                    </div>
                  </td>
                  <td className="px-4 py-2.5 text-[#64748B] max-w-xs truncate">
                    {meta?.source_page ? (
                      <span className="font-semibold text-[#0F2942] mr-1">
                        p.{meta.source_page}:
                      </span>
                    ) : null}
                    {meta?.source_snippet || "—"}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      {/* Line Items */}
      {invoice.line_items.length > 0 && (
        <div className="space-y-2">
          <h5 className="font-display font-bold text-xs uppercase tracking-wider text-[#64748B]">
            Line Items ({invoice.line_items.length})
          </h5>
          <div className="overflow-x-auto rounded-xl border border-[#E2E8F0] bg-white">
            <table className="w-full text-left text-xs">
              <thead className="bg-[#F8FAFC] text-[#64748B] border-b border-[#E2E8F0]">
                <tr>
                  <th className="px-3.5 py-2 font-bold">#</th>
                  <th className="px-3.5 py-2 font-bold">Description</th>
                  <th className="px-3.5 py-2 font-bold">Qty</th>
                  <th className="px-3.5 py-2 font-bold">Unit Price</th>
                  <th className="px-3.5 py-2 font-bold">Amount</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#F1F5F9]">
                {invoice.line_items.map((li) => (
                  <tr key={li.id}>
                    <td className="px-3.5 py-2 text-[#64748B]">{li.line_no}</td>
                    <td className="px-3.5 py-2 font-medium text-[#1E293B]">
                      {li.description}
                    </td>
                    <td className="px-3.5 py-2">{li.quantity ?? "—"}</td>
                    <td className="px-3.5 py-2">{li.unit_price ?? "—"}</td>
                    <td className="px-3.5 py-2 font-semibold text-[#0F2942]">
                      {li.amount ?? "—"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Corrections Audit Log */}
      {invoice.corrections.length > 0 && (
        <div className="text-xs text-[#64748B] space-y-1">
          <div className="font-bold text-[#0F2942]">Manual Correction Audit Trail:</div>
          {invoice.corrections.slice(0, 5).map((c) => (
            <div key={c.id}>
              • <span className="font-mono text-[#0F2942]">{c.field}</span>:{" "}
              <span className="line-through">{c.old_value || "empty"}</span> →{" "}
              <span className="font-semibold text-[#008A75]">{c.new_value}</span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

import React, { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertCircle,
  CheckCircle2,
  FileCheck2,
  FileUp,
  Filter,
  GitCompareArrows,
  Play,
  RefreshCw,
  Search,
  Settings,
  ShieldAlert,
  Sparkles,
} from "lucide-react";
import {
  apiFetch,
  CrossCheckOut,
  CrossCheckRunResponse,
  DocumentSummary,
  HealthResponse,
  MetricsResponse,
  SearchHit,
  UploadResult,
} from "../../api";
import { DocumentInspector } from "./DocumentInspector";

export type WorkspaceTab = "documents" | "search" | "crosschecks";

interface WorkspaceAppProps {
  initialTab?: WorkspaceTab;
  health?: HealthResponse;
  healthError?: boolean;
  metrics?: MetricsResponse;
  onOpenSettings: () => void;
}

export const WorkspaceApp: React.FC<WorkspaceAppProps> = ({
  initialTab = "documents",
  health,
  healthError,
  metrics,
  onOpenSettings,
}) => {
  const qc = useQueryClient();
  const [tab, setTab] = useState<WorkspaceTab>(initialTab);
  const [selectedDocId, setSelectedDocId] = useState<string | null>(null);
  const [uploadResults, setUploadResults] = useState<UploadResult[]>([]);
  const [trackedIds, setTrackedIds] = useState<string[]>([]);
  const [pollInterval, setPollInterval] = useState<number>(2000);
  const [dragActive, setDragActive] = useState(false);

  // Filters
  const [supplierFilter, setSupplierFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [reviewOnly, setReviewOnly] = useState(false);

  // Search state
  const [searchQ, setSearchQ] = useState("");
  const [semantic, setSemantic] = useState(false);
  const [submittedQ, setSubmittedQ] = useState("");

  // Cross-check filter
  const [ccStatusFilter, setCcStatusFilter] = useState("");

  useEffect(() => {
    setTab(initialTab);
  }, [initialTab]);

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

  // Batch status poller (2s -> 10s backoff)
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
      qc.invalidateQueries({ queryKey: ["metrics"] });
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
      qc.invalidateQueries({ queryKey: ["metrics"] });
    },
  });

  const searchQuery = useQuery({
    queryKey: ["search", submittedQ, semantic],
    queryFn: () =>
      apiFetch<{ items: SearchHit[] }>(
        `/search?q=${encodeURIComponent(submittedQ)}&semantic=${semantic}`
      ),
    enabled: submittedQ.length > 0,
  });

  const crossChecksQuery = useQuery({
    queryKey: ["crosschecks", ccStatusFilter],
    queryFn: () => {
      const qs = ccStatusFilter ? `?status=${encodeURIComponent(ccStatusFilter)}` : "";
      return apiFetch<{ items: CrossCheckOut[] }>(`/cross-checks${qs}`);
    },
    enabled: tab === "crosschecks",
  });

  const runCrossChecksMutation = useMutation({
    mutationFn: () =>
      apiFetch<CrossCheckRunResponse>("/cross-checks/run", { method: "POST" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["crosschecks"] }),
  });

  const docs = docsQuery.data?.items || [];
  const totalDocs = metrics?.documents?.total ?? docsQuery.data?.total ?? 0;
  const completedDocs = metrics?.documents?.by_status?.completed ?? 0;
  const reviewCount = docs.filter((d) => d.needs_review).length;

  const statusPill = (st: string) => {
    const styles: Record<string, string> = {
      completed: "bg-[#00A88F]/15 text-[#008A75]",
      processing: "bg-sky-100 text-sky-800",
      queued: "bg-slate-100 text-slate-700",
      failed: "bg-rose-100 text-rose-800",
      matched: "bg-[#00A88F]/15 text-[#008A75]",
      mismatched: "bg-[#E05A47]/15 text-[#E05A47]",
      unmatched: "bg-amber-100 text-amber-800",
    };
    return (
      <span
        className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-[11px] font-bold uppercase ${
          styles[st] || "bg-slate-100 text-slate-700"
        }`}
      >
        {st}
      </span>
    );
  };

  return (
    <section className="bg-[#F8FAFC] min-h-[calc(100vh-110px)] py-10">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 space-y-8">
        {/* Workspace Header + KPIs */}
        <div className="flex flex-col lg:flex-row lg:items-end justify-between gap-6">
          <div>
            <span className="inline-flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-[#00A88F]">
              <span className="w-6 h-0.5 bg-[#00A88F]" aria-hidden="true" />
              CareDoc Live Document Workspace
            </span>
            <h1 className="font-display text-3xl font-extrabold text-[#0F2942] mt-1.5">
              Ingestion, Extraction &amp; Verification Hub
            </h1>
            <p className="text-sm text-[#64748B] mt-1">
              Upload multi-format files, audit grounded fields with citations, run semantic search, and reconcile cross-checks.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <button
              type="button"
              onClick={() => {
                qc.invalidateQueries({ queryKey: ["documents"] });
                qc.invalidateQueries({ queryKey: ["health"] });
                qc.invalidateQueries({ queryKey: ["metrics"] });
              }}
              className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl bg-white border border-[#E2E8F0] hover:border-[#00A88F] text-xs font-bold text-[#0F2942] transition-colors cursor-pointer"
            >
              <RefreshCw className="w-3.5 h-3.5 text-[#00A88F]" aria-hidden="true" />
              Refresh Data
            </button>
            <button
              type="button"
              onClick={onOpenSettings}
              className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl bg-[#0F2942] hover:bg-[#00A88F] text-xs font-bold text-white transition-colors cursor-pointer"
            >
              <Settings className="w-3.5 h-3.5" aria-hidden="true" />
              Backend Settings
            </button>
          </div>
        </div>

        {/* Backend Offline Banner */}
        {healthError && (
          <div className="rounded-2xl bg-amber-50 border border-amber-200 p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div className="flex items-start gap-3">
              <AlertCircle className="w-5 h-5 text-amber-600 shrink-0 mt-0.5" />
              <div className="text-sm text-amber-900">
                <strong>CareDoc Backend API is currently unreachable.</strong> Start the FastAPI server (`uvicorn app.main:app --port 8000`) or configure a remote API URL in Settings.
              </div>
            </div>
            <button
              type="button"
              onClick={onOpenSettings}
              className="px-4 py-2 rounded-xl bg-amber-600 hover:bg-amber-700 text-white text-xs font-bold shrink-0 cursor-pointer"
            >
              Configure API
            </button>
          </div>
        )}

        {/* KPI Cards */}
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
          <div className="rounded-2xl bg-white border border-[#E2E8F0] p-5">
            <div className="text-xs font-semibold text-[#64748B]">Total Documents</div>
            <div className="font-display text-2xl font-extrabold text-[#0F2942] mt-1">
              {totalDocs}
            </div>
          </div>
          <div className="rounded-2xl bg-white border border-[#E2E8F0] p-5">
            <div className="text-xs font-semibold text-[#64748B]">Completed &amp; Grounded</div>
            <div className="font-display text-2xl font-extrabold text-[#00A88F] mt-1">
              {completedDocs}
            </div>
          </div>
          <div className="rounded-2xl bg-white border border-[#E2E8F0] p-5">
            <div className="text-xs font-semibold text-[#64748B]">Needs Review (Visible)</div>
            <div className="font-display text-2xl font-extrabold text-[#E05A47] mt-1">
              {reviewCount}
            </div>
          </div>
          <div className="rounded-2xl bg-white border border-[#E2E8F0] p-5">
            <div className="text-xs font-semibold text-[#64748B]">Backend Services</div>
            <div className="font-display text-lg font-extrabold text-[#0F2942] mt-1.5 flex items-center gap-2">
              <span
                className={`w-2.5 h-2.5 rounded-full ${
                  health?.status === "ok" && !healthError
                    ? "bg-[#00A88F]"
                    : "bg-amber-400"
                }`}
              />
              <span>
                {health?.status === "ok" && !healthError ? "Healthy (Online)" : "Offline"}
              </span>
            </div>
          </div>
        </div>

        {/* Workspace Tab Switcher */}
        <div className="inline-flex p-1.5 rounded-2xl bg-white border border-[#E2E8F0] shadow-xs">
          {[
            { id: "documents" as const, label: "Documents & Upload", icon: FileCheck2 },
            { id: "search" as const, label: "Semantic Search", icon: Search },
            { id: "crosschecks" as const, label: "Cross-Verification", icon: GitCompareArrows },
          ].map(({ id, label, icon: Icon }) => {
            const active = tab === id;
            return (
              <button
                key={id}
                type="button"
                onClick={() => setTab(id)}
                className={`inline-flex items-center gap-2 px-4 py-2.5 rounded-xl text-sm font-bold transition-all cursor-pointer ${
                  active
                    ? "bg-[#0F2942] text-white shadow-xs"
                    : "text-[#64748B] hover:text-[#0F2942]"
                }`}
              >
                <Icon className="w-4 h-4" aria-hidden="true" />
                <span>{label}</span>
              </button>
            );
          })}
        </div>

        {/* TAB 1: DOCUMENTS & UPLOAD */}
        {tab === "documents" && (
          <div className="space-y-6">
            {/* Drag & Drop Uploader */}
            <div
              onDragOver={(e) => {
                e.preventDefault();
                setDragActive(true);
              }}
              onDragLeave={() => setDragActive(false)}
              onDrop={(e) => {
                e.preventDefault();
                setDragActive(false);
                if (e.dataTransfer.files.length) uploadMutation.mutate(e.dataTransfer.files);
              }}
              className={`rounded-2xl border-2 border-dashed p-8 text-center transition-all ${
                dragActive
                  ? "border-[#00A88F] bg-[#00A88F]/5"
                  : "border-[#CBD5E1] bg-white hover:border-[#00A88F]/60"
              }`}
            >
              <div className="w-12 h-12 rounded-2xl bg-[#00A88F]/12 text-[#00A88F] flex items-center justify-center mx-auto">
                <FileUp className="w-6 h-6" aria-hidden="true" />
              </div>
              <h2 className="font-display font-bold text-lg text-[#0F2942] mt-3">
                Drop clinical or financial documents here
              </h2>
              <p className="text-xs text-[#64748B] mt-1">
                Supports PDF, PNG, JPG, multi-frame TIFF, XLSX, XLS, and CSV • SHA-256 deduplicated
              </p>

              <div className="mt-4">
                <label className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-[#0F2942] hover:bg-[#00A88F] text-white text-sm font-semibold transition-colors cursor-pointer">
                  <span>{uploadMutation.isPending ? "Uploading..." : "Select Files"}</span>
                  <input
                    type="file"
                    multiple
                    className="sr-only"
                    onChange={(e) => {
                      if (e.target.files?.length) uploadMutation.mutate(e.target.files);
                      e.target.value = "";
                    }}
                  />
                </label>
              </div>

              {uploadMutation.isError && (
                <div className="mt-4 text-xs font-semibold text-rose-600">
                  Upload failed: {(uploadMutation.error as Error).message}
                </div>
              )}

              {uploadResults.length > 0 && (
                <div className="mt-5 text-left max-w-2xl mx-auto rounded-xl bg-[#F8FAFC] border border-[#E2E8F0] p-3.5 space-y-1.5">
                  <div className="text-xs font-bold text-[#0F2942]">Latest Upload Batch:</div>
                  {uploadResults.map((r, i) => (
                    <div
                      key={`${r.filename}-${i}`}
                      className="flex items-center justify-between text-xs gap-2"
                    >
                      <span className="font-medium text-[#1E293B] truncate">{r.filename}</span>
                      <span className="shrink-0">
                        {statusPill(r.status)}
                        {r.error_code && (
                          <span className="ml-1.5 text-rose-600 font-mono">({r.error_code})</span>
                        )}
                        {r.duplicate_of && (
                          <span className="ml-1.5 text-[#64748B]">(duplicate)</span>
                        )}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>

            {/* Filter Bar */}
            <div className="rounded-2xl bg-white border border-[#E2E8F0] p-4 flex flex-wrap items-center gap-3">
              <div className="inline-flex items-center gap-1.5 text-xs font-bold text-[#64748B] mr-1">
                <Filter className="w-4 h-4 text-[#00A88F]" aria-hidden="true" />
                Filters:
              </div>
              <input
                placeholder="Filter by supplier..."
                value={supplierFilter}
                onChange={(e) => setSupplierFilter(e.target.value)}
                className="px-3.5 py-2 rounded-xl border border-[#CBD5E1] text-xs text-[#1E293B] focus:outline-none focus:ring-2 focus:ring-[#00A88F]"
              />
              <select
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value)}
                aria-label="Filter by status"
                className="px-3.5 py-2 rounded-xl border border-[#CBD5E1] text-xs text-[#1E293B] bg-white focus:outline-none focus:ring-2 focus:ring-[#00A88F]"
              >
                <option value="">All statuses</option>
                <option value="queued">Queued</option>
                <option value="processing">Processing</option>
                <option value="completed">Completed</option>
                <option value="failed">Failed</option>
              </select>
              <label className="inline-flex items-center gap-2 text-xs font-semibold text-[#1E293B] cursor-pointer ml-1">
                <input
                  type="checkbox"
                  checked={reviewOnly}
                  onChange={(e) => setReviewOnly(e.target.checked)}
                  className="rounded border-[#CBD5E1] accent-[#00A88F]"
                />
                Needs review only
              </label>
              {trackedIds.length > 0 && (
                <span className="ml-auto inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-sky-50 text-sky-700 text-xs font-semibold">
                  <RefreshCw className="w-3 h-3 animate-spin" />
                  Polling {trackedIds.length} active job(s)...
                </span>
              )}
            </div>

            {/* Documents Table */}
            <div className="rounded-2xl bg-white border border-[#E2E8F0] overflow-hidden shadow-xs">
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead className="bg-[#F8FAFC] text-xs uppercase tracking-wider text-[#64748B] border-b border-[#E2E8F0]">
                    <tr>
                      <th className="px-5 py-3.5 font-bold">Filename</th>
                      <th className="px-5 py-3.5 font-bold">Type</th>
                      <th className="px-5 py-3.5 font-bold">Status</th>
                      <th className="px-5 py-3.5 font-bold">Stage</th>
                      <th className="px-5 py-3.5 font-bold">Pages</th>
                      <th className="px-5 py-3.5 font-bold">Audit</th>
                      <th className="px-5 py-3.5 font-bold text-right">Action</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#F1F5F9]">
                    {docs.length === 0 ? (
                      <tr>
                        <td colSpan={7} className="px-5 py-12 text-center text-sm text-[#64748B]">
                          {docsQuery.isLoading
                            ? "Loading documents..."
                            : "No documents found. Upload a PDF, image, or spreadsheet above to begin."}
                        </td>
                      </tr>
                    ) : (
                      docs.map((d) => (
                        <tr
                          key={d.id}
                          className={`hover:bg-[#F8FAFC] transition-colors ${
                            selectedDocId === d.id ? "bg-[#00A88F]/5" : ""
                          }`}
                        >
                          <td className="px-5 py-3.5 font-semibold text-[#0F2942] max-w-xs truncate">
                            {d.filename}
                          </td>
                          <td className="px-5 py-3.5 text-xs font-mono uppercase text-[#64748B]">
                            {d.file_type}
                          </td>
                          <td className="px-5 py-3.5">{statusPill(d.status)}</td>
                          <td className="px-5 py-3.5 text-xs text-[#64748B] capitalize">
                            {d.stage}
                          </td>
                          <td className="px-5 py-3.5 text-xs font-mono text-[#1E293B]">
                            {d.pages_done}/{d.pages_total}
                          </td>
                          <td className="px-5 py-3.5">
                            {d.needs_review ? (
                              <span className="inline-flex items-center gap-1 text-xs font-bold text-[#E05A47]">
                                <ShieldAlert className="w-3.5 h-3.5" aria-hidden="true" />
                                Review
                              </span>
                            ) : (
                              <span className="inline-flex items-center gap-1 text-xs font-bold text-[#008A75]">
                                <CheckCircle2 className="w-3.5 h-3.5" aria-hidden="true" />
                                OK
                              </span>
                            )}
                          </td>
                          <td className="px-5 py-3.5 text-right">
                            <button
                              type="button"
                              onClick={() => setSelectedDocId(d.id)}
                              className="px-3.5 py-1.5 rounded-lg bg-[#0F2942] hover:bg-[#00A88F] text-white text-xs font-bold transition-colors cursor-pointer"
                            >
                              Inspect
                            </button>
                          </td>
                        </tr>
                      ))
                    )}
                  </tbody>
                </table>
              </div>
            </div>

            {selectedDocId && (
              <DocumentInspector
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

        {/* TAB 2: SEMANTIC & KEYWORD SEARCH */}
        {tab === "search" && (
          <div className="space-y-6">
            <form
              onSubmit={(e) => {
                e.preventDefault();
                setSubmittedQ(searchQ.trim());
              }}
              className="rounded-2xl bg-white border border-[#E2E8F0] p-5 flex flex-col sm:flex-row items-stretch sm:items-center gap-3 shadow-xs"
            >
              <div className="relative flex-1">
                <Search
                  className="w-4 h-4 text-[#64748B] absolute left-4 top-1/2 -translate-y-1/2"
                  aria-hidden="true"
                />
                <input
                  value={searchQ}
                  onChange={(e) => setSearchQ(e.target.value)}
                  placeholder="Search invoices, suppliers, line items, or clinical notes..."
                  className="w-full pl-11 pr-4 py-3 rounded-xl border border-[#CBD5E1] text-sm focus:outline-none focus:ring-2 focus:ring-[#00A88F]"
                />
              </div>

              <label className="inline-flex items-center gap-2 px-4 py-3 rounded-xl bg-[#F8FAFC] border border-[#E2E8F0] text-xs font-bold text-[#0F2942] cursor-pointer">
                <input
                  type="checkbox"
                  checked={semantic}
                  onChange={(e) => setSemantic(e.target.checked)}
                  className="accent-[#00A88F]"
                />
                <Sparkles className="w-4 h-4 text-[#00A88F]" aria-hidden="true" />
                <span>Semantic Vector (pgvector)</span>
              </label>

              <button
                type="submit"
                className="px-6 py-3 rounded-xl bg-[#0F2942] hover:bg-[#00A88F] text-white text-sm font-bold transition-colors cursor-pointer"
              >
                Search
              </button>
            </form>

            {searchQuery.isLoading && (
              <div className="text-center py-8 text-sm text-[#64748B]">Searching index...</div>
            )}

            {submittedQ && !searchQuery.isLoading && (searchQuery.data?.items || []).length === 0 && (
              <div className="rounded-2xl bg-white border border-[#E2E8F0] p-8 text-center text-sm text-[#64748B]">
                No matches found for “{submittedQ}”. Try another keyword or toggle Semantic search.
              </div>
            )}

            <div className="space-y-3">
              {(searchQuery.data?.items || []).map((hit) => (
                <article
                  key={`${hit.document_id}-${hit.matched_page}`}
                  className="rounded-2xl bg-white border border-[#E2E8F0] p-5 hover:border-[#00A88F]/50 hover:shadow-md transition-all"
                >
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <div className="flex items-center gap-2.5">
                      <h3 className="font-display font-bold text-base text-[#0F2942]">
                        {hit.filename}
                      </h3>
                      <span className="px-2.5 py-0.5 rounded-full bg-[#00A88F]/12 text-[#008A75] text-xs font-bold">
                        Score: {hit.score.toFixed(2)}
                      </span>
                      {hit.matched_page && (
                        <span className="px-2.5 py-0.5 rounded-full bg-[#F8FAFC] border border-[#E2E8F0] text-xs font-semibold text-[#64748B]">
                          Page {hit.matched_page}
                        </span>
                      )}
                    </div>
                    <button
                      type="button"
                      onClick={() => {
                        setSelectedDocId(hit.document_id);
                        setTab("documents");
                      }}
                      className="px-4 py-1.5 rounded-xl bg-[#0F2942] hover:bg-[#00A88F] text-white text-xs font-bold transition-colors cursor-pointer"
                    >
                      Open Inspector
                    </button>
                  </div>
                  <p className="mt-2.5 text-xs text-[#64748B] leading-relaxed bg-[#F8FAFC] p-3 rounded-xl border border-[#F1F5F9]">
                    {hit.snippet}
                  </p>
                </article>
              ))}
            </div>
          </div>
        )}

        {/* TAB 3: CROSS-VERIFICATION */}
        {tab === "crosschecks" && (
          <div className="space-y-6">
            <div className="rounded-2xl bg-white border border-[#E2E8F0] p-5 flex flex-wrap items-center justify-between gap-4">
              <div>
                <h2 className="font-display font-bold text-lg text-[#0F2942]">
                  Automated Cross-Verification Engine
                </h2>
                <p className="text-xs text-[#64748B] mt-0.5">
                  Reconciles invoices against receipts and spreadsheet ledgers using deterministic tolerance rules.
                </p>
              </div>
              <div className="flex items-center gap-3">
                <select
                  value={ccStatusFilter}
                  onChange={(e) => setCcStatusFilter(e.target.value)}
                  aria-label="Filter cross-checks by status"
                  className="px-3.5 py-2.5 rounded-xl border border-[#CBD5E1] text-xs bg-white"
                >
                  <option value="">All statuses</option>
                  <option value="matched">Matched</option>
                  <option value="mismatched">Mismatched</option>
                  <option value="unmatched">Unmatched</option>
                </select>
                <button
                  type="button"
                  disabled={runCrossChecksMutation.isPending}
                  onClick={() => runCrossChecksMutation.mutate()}
                  className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-[#E05A47] hover:bg-[#C84836] text-white text-xs font-bold shadow-xs transition-colors cursor-pointer disabled:opacity-60"
                >
                  <Play className="w-3.5 h-3.5 fill-current" aria-hidden="true" />
                  <span>
                    {runCrossChecksMutation.isPending
                      ? "Running..."
                      : "Run Cross-Verification"}
                  </span>
                </button>
              </div>
            </div>

            {runCrossChecksMutation.data && (
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
                <div className="rounded-xl bg-white border border-[#E2E8F0] p-4">
                  <div className="text-xs text-[#64748B]">Pairs Evaluated</div>
                  <div className="font-display text-xl font-extrabold text-[#0F2942]">
                    {runCrossChecksMutation.data.count}
                  </div>
                </div>
                <div className="rounded-xl bg-white border border-[#E2E8F0] p-4">
                  <div className="text-xs text-[#64748B]">Matched</div>
                  <div className="font-display text-xl font-extrabold text-[#00A88F]">
                    {runCrossChecksMutation.data.matched}
                  </div>
                </div>
                <div className="rounded-xl bg-white border border-[#E2E8F0] p-4">
                  <div className="text-xs text-[#64748B]">Mismatched</div>
                  <div className="font-display text-xl font-extrabold text-[#E05A47]">
                    {runCrossChecksMutation.data.mismatched}
                  </div>
                </div>
                <div className="rounded-xl bg-white border border-[#E2E8F0] p-4">
                  <div className="text-xs text-[#64748B]">Unmatched</div>
                  <div className="font-display text-xl font-extrabold text-amber-600">
                    {runCrossChecksMutation.data.unmatched}
                  </div>
                </div>
              </div>
            )}

            <div className="rounded-2xl bg-white border border-[#E2E8F0] overflow-hidden shadow-xs">
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="bg-[#F8FAFC] text-[#64748B] border-b border-[#E2E8F0] uppercase tracking-wider">
                    <tr>
                      <th className="px-5 py-3.5 font-bold">Pair Type</th>
                      <th className="px-5 py-3.5 font-bold">Match Key</th>
                      <th className="px-5 py-3.5 font-bold">Status</th>
                      <th className="px-5 py-3.5 font-bold">Detected Diffs</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#F1F5F9]">
                    {(crossChecksQuery.data?.items || []).length === 0 ? (
                      <tr>
                        <td colSpan={4} className="px-5 py-10 text-center text-sm text-[#64748B]">
                          No cross-check records yet. Click “Run Cross-Verification” after uploading invoices and receipts/spreadsheets.
                        </td>
                      </tr>
                    ) : (
                      (crossChecksQuery.data?.items || []).map((cc) => (
                        <tr key={cc.id} className="hover:bg-[#F8FAFC]">
                          <td className="px-5 py-3.5 font-semibold text-[#0F2942]">
                            {cc.pair_type}
                          </td>
                          <td className="px-5 py-3.5 font-mono text-[#1E293B]">{cc.match_key}</td>
                          <td className="px-5 py-3.5">{statusPill(cc.status)}</td>
                          <td className="px-5 py-3.5">
                            {cc.diffs.length === 0 ? (
                              <span className="text-[#008A75] font-semibold">No discrepancies</span>
                            ) : (
                              <pre className="m-0 font-mono text-[11px] bg-[#F8FAFC] p-2.5 rounded-lg border border-[#E2E8F0] overflow-x-auto max-w-md">
                                {JSON.stringify(cc.diffs, null, 2)}
                              </pre>
                            )}
                          </td>
                        </tr>
                      ))
                    )}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        )}
      </div>
    </section>
  );
};

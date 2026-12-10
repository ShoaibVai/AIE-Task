import React, { useState } from "react";
import {
  Activity,
  CheckCircle2,
  Database,
  RefreshCw,
  RotateCcw,
  Server,
  X,
  AlertTriangle,
} from "lucide-react";
import {
  getApiConfig,
  HealthResponse,
  MetricsResponse,
  resetApiConfig,
  setApiConfig,
} from "../api";

interface SettingsModalProps {
  open: boolean;
  onClose: () => void;
  onSaved: () => void;
  health?: HealthResponse;
  healthError?: boolean;
  metrics?: MetricsResponse;
}

export const SettingsModal: React.FC<SettingsModalProps> = ({
  open,
  onClose,
  onSaved,
  health,
  healthError,
  metrics,
}) => {
  const initial = getApiConfig();
  const [apiUrl, setApiUrl] = useState(initial.apiUrl);
  const [apiKey, setApiKey] = useState(initial.apiKey);
  const [savedNotice, setSavedNotice] = useState(false);

  if (!open) return null;

  const handleSave = (e: React.FormEvent) => {
    e.preventDefault();
    setApiConfig(apiUrl, apiKey);
    setSavedNotice(true);
    onSaved();
    setTimeout(() => setSavedNotice(false), 2000);
  };

  const handleReset = () => {
    resetApiConfig();
    const cfg = getApiConfig();
    setApiUrl(cfg.apiUrl);
    setApiKey(cfg.apiKey);
    onSaved();
  };

  const serviceBadge = (val?: string) => {
    const ok = val === "ok";
    return (
      <span
        className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-bold ${
          ok
            ? "bg-[#00A88F]/15 text-[#008A75]"
            : "bg-amber-100 text-amber-800"
        }`}
      >
        <span
          className={`w-1.5 h-1.5 rounded-full ${
            ok ? "bg-[#00A88F]" : "bg-amber-500"
          }`}
        />
        {val || "unknown"}
      </span>
    );
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-[#0F2942]/55 backdrop-blur-xs"
      role="dialog"
      aria-modal="true"
      aria-labelledby="settings-modal-title"
    >
      <div className="bg-white rounded-2xl max-w-lg w-full p-6 sm:p-8 shadow-2xl border border-[#E2E8F0] max-h-[90vh] overflow-y-auto">
        <div className="flex items-start justify-between gap-4 pb-4 border-b border-[#E2E8F0]">
          <div className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-xl bg-[#0F2942] text-white flex items-center justify-center">
              <Server className="w-4 h-4" aria-hidden="true" />
            </div>
            <div>
              <h3
                id="settings-modal-title"
                className="font-display text-xl font-bold text-[#0F2942]"
              >
                Backend Connection &amp; Telemetry
              </h3>
              <p className="text-xs text-[#64748B]">
                Configure FastAPI endpoint, API key, and inspect live health.
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close settings"
            className="p-1.5 rounded-lg text-[#64748B] hover:bg-[#F8FAFC] hover:text-[#0F2942] cursor-pointer"
          >
            <X className="w-5 h-5" aria-hidden="true" />
          </button>
        </div>

        {/* Live Health Status */}
        <div className="mt-5 rounded-xl bg-[#F8FAFC] border border-[#E2E8F0] p-4 space-y-3">
          <div className="flex items-center justify-between">
            <span className="inline-flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-[#0F2942]">
              <Activity className="w-4 h-4 text-[#00A88F]" aria-hidden="true" />
              Service Health
            </span>
            {healthError || !health ? (
              <span className="inline-flex items-center gap-1 text-xs font-bold text-amber-700">
                <AlertTriangle className="w-3.5 h-3.5" aria-hidden="true" />
                Unreachable
              </span>
            ) : (
              <span className="inline-flex items-center gap-1 text-xs font-bold text-[#008A75]">
                <CheckCircle2 className="w-3.5 h-3.5" aria-hidden="true" />
                {health.status.toUpperCase()}
              </span>
            )}
          </div>

          <div className="grid grid-cols-3 gap-2 text-xs">
            <div className="bg-white rounded-lg border border-[#E2E8F0] p-2.5 flex flex-col gap-1">
              <span className="text-[#64748B] font-medium flex items-center gap-1">
                <Database className="w-3 h-3" /> Database
              </span>
              {serviceBadge(health?.services?.db)}
            </div>
            <div className="bg-white rounded-lg border border-[#E2E8F0] p-2.5 flex flex-col gap-1">
              <span className="text-[#64748B] font-medium">Redis</span>
              {serviceBadge(health?.services?.redis)}
            </div>
            <div className="bg-white rounded-lg border border-[#E2E8F0] p-2.5 flex flex-col gap-1">
              <span className="text-[#64748B] font-medium">Ollama LLM</span>
              {serviceBadge(health?.services?.ollama)}
            </div>
          </div>

          {metrics && Object.keys(metrics.stages).length > 0 && (
            <div className="pt-2 border-t border-[#E2E8F0]">
              <div className="text-[11px] font-bold uppercase tracking-wider text-[#64748B] mb-2">
                Pipeline Stage Latencies (Avg / P95)
              </div>
              <div className="grid grid-cols-2 gap-2 text-xs">
                {Object.entries(metrics.stages).map(([stage, st]) => (
                  <div
                    key={stage}
                    className="bg-white rounded-lg border border-[#E2E8F0] px-2.5 py-1.5 flex items-center justify-between"
                  >
                    <span className="font-semibold text-[#0F2942] capitalize">
                      {stage}
                    </span>
                    <span className="text-[#64748B]">
                      {st.avg_ms}ms / {st.p95_ms}ms
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>

        {/* Connection Form */}
        <form onSubmit={handleSave} className="mt-5 space-y-4">
          <div>
            <label
              htmlFor="cfg-api-url"
              className="block text-xs font-bold text-[#1E293B] mb-1.5"
            >
              Backend API URL
            </label>
            <input
              id="cfg-api-url"
              type="url"
              required
              value={apiUrl}
              onChange={(e) => setApiUrl(e.target.value)}
              placeholder="http://127.0.0.1:8000"
              className="w-full px-4 py-2.5 rounded-xl border border-[#CBD5E1] text-sm focus:outline-none focus:ring-2 focus:ring-[#00A88F]"
            />
          </div>

          <div>
            <label
              htmlFor="cfg-api-key"
              className="block text-xs font-bold text-[#1E293B] mb-1.5"
            >
              X-API-Key
            </label>
            <input
              id="cfg-api-key"
              type="password"
              required
              value={apiKey}
              onChange={(e) => setApiKey(e.target.value)}
              className="w-full px-4 py-2.5 rounded-xl border border-[#CBD5E1] text-sm focus:outline-none focus:ring-2 focus:ring-[#00A88F]"
            />
          </div>

          <div className="flex items-center justify-between pt-2 gap-3">
            <button
              type="button"
              onClick={handleReset}
              className="inline-flex items-center gap-1.5 px-3.5 py-2.5 rounded-xl border border-[#CBD5E1] text-xs font-semibold text-[#64748B] hover:text-[#0F2942] hover:bg-[#F8FAFC] cursor-pointer"
            >
              <RotateCcw className="w-3.5 h-3.5" aria-hidden="true" />
              Reset Default
            </button>

            <button
              type="submit"
              className="inline-flex items-center gap-1.5 px-5 py-2.5 rounded-xl bg-[#0F2942] hover:bg-[#00A88F] text-white text-sm font-semibold transition-colors cursor-pointer"
            >
              <RefreshCw className="w-4 h-4" aria-hidden="true" />
              <span>{savedNotice ? "Saved & Reconnecting..." : "Save & Reconnect"}</span>
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};

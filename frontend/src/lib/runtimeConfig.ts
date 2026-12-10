/**
 * CareDoc runtime API configuration (desktop-first, web fallback).
 *
 * Drop this file into frontend/src/lib/runtimeConfig.ts, then make the ONE
 * change in the existing API client module (wherever fetch/axios is set up):
 *
 *   import { getApiConfig } from "./lib/runtimeConfig";
 *   const { apiUrl, apiKey } = getApiConfig();
 *   // use apiUrl instead of import.meta.env.VITE_API_URL
 *   // use apiKey  instead of import.meta.env.VITE_API_KEY
 *
 * Desktop: values are injected per launch by the Electron supervisor via
 * preload (window.caredoc) — the user never types a URL or key.
 * Web/dev:  falls back to the Vite build-time variables, unchanged behaviour.
 * Remote:   values persisted by the Backend Settings UI take precedence.
 */

export interface CareDocApiConfig {
  apiUrl: string;
  apiKey: string;
  source: "injected" | "settings" | "vite" | "default";
}

interface CareDocBridge {
  getApi(): { apiUrl: string; apiKey: string } | null;
  onApiConfig(cb: (api: { apiUrl: string; apiKey: string }) => void): () => void;
}

declare global {
  interface Window {
    caredoc?: CareDocBridge;
  }
}

const STORAGE_KEY = "caredoc.remoteApi";

/** Persisted remote backend (set by the Backend Settings UI). */
export function setRemoteBackend(apiUrl: string, apiKey: string): void {
  localStorage.setItem(STORAGE_KEY, JSON.stringify({ apiUrl, apiKey }));
}

export function clearRemoteBackend(): void {
  localStorage.removeItem(STORAGE_KEY);
}

/**
 * Read API config at call time.
 * Priority: persisted remote > desktop injection > Vite env > defaults.
 */
export function getApiConfig(): CareDocApiConfig {
  // 1. Remote server explicitly configured by the user.
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (raw) {
      const parsed = JSON.parse(raw) as { apiUrl: string; apiKey: string };
      if (parsed.apiUrl && parsed.apiKey) {
        return { ...parsed, source: "settings" };
      }
    }
  } catch { /* ignore malformed storage */ }

  // 2. Injection from the Electron supervisor (updated live on retries).
  if (typeof window !== "undefined" && window.caredoc) {
    const api = window.caredoc.getApi();
    if (api && api.apiUrl && api.apiKey) {
      return { apiUrl: api.apiUrl, apiKey: api.apiKey, source: "injected" };
    }
  }

  // 3. Vite build-time variables (plain web build / current behaviour).
  const viteUrl = import.meta.env.VITE_API_URL as string | undefined;
  const viteKey = import.meta.env.VITE_API_KEY as string | undefined;
  if (viteUrl && viteKey) {
    return { apiUrl: viteUrl, apiKey: viteKey, source: "vite" };
  }

  // 4. Last resort default (dev server shape).
  return { apiUrl: "http://127.0.0.1:8000", apiKey: "dev-secret-key-change-me", source: "default" };
}

/**
 * Subscribe to supervisor config pushes (first launch + backend restarts).
 * Returns an unsubscribe function. No-op outside Electron.
 */
export function onApiConfigChange(cb: (config: CareDocApiConfig) => void): () => void {
  if (typeof window === "undefined" || !window.caredoc) return () => {};
  return window.caredoc.onApiConfig((api) => cb({ ...api, source: "injected" }));
}

/**
 * CareDoc preload (revised).
 *
 * Exposes a minimal, typed surface to the renderer:
 *   window.caredoc.getApi()  -> { apiUrl, apiKey } | null
 *   window.caredoc.onApiConfig(cb) -> unsubscribe  (fires on launch & retries)
 *   window.caredoc.version
 *
 * The frontend consumes this via frontend/src/lib/runtimeConfig.ts, which
 * falls back to VITE_API_URL / VITE_API_KEY for plain web builds, so web and
 * desktop share one code path.
 */

const { contextBridge, ipcRenderer } = require("electron");

let currentApi = null;
const listeners = new Set();

ipcRenderer.on("caredoc-config", (_event, api) => {
  currentApi = api;
  listeners.forEach((cb) => {
    try { cb(api); } catch { /* listener error must not break others */ }
  });
});

contextBridge.exposeInMainWorld("caredoc", {
  version: process.env.npm_package_version || "0.0.0-dev",
  platform: process.platform,
  getApi: () => currentApi,
  onApiConfig(callback) {
    if (typeof callback !== "function") return () => {};
    listeners.add(callback);
    if (currentApi) callback(currentApi);
    return () => listeners.delete(callback);
  },
  // Support page helpers
  openLogsFolder: () => ipcRenderer.invoke("caredoc:open-logs"),
  runDiagnostics: () => ipcRenderer.invoke("caredoc:diagnose"),
});

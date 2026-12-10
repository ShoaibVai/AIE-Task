/**
 * CareDoc desktop main process (revised).
 *
 * Changes vs. the current desktop/main.js:
 *   - Startup is supervised: splash screen shows real state
 *     (preparing -> starting backend -> ready / error with retry).
 *   - The backend is spawned through BackendBridge (bundled PyInstaller
 *     binary in packaged builds; repo .venv in development).
 *   - API URL + API key are handed to the renderer via preload
 *     (window.caredoc) — the user never types them for local use.
 *   - Remote backend still supported via settings.json (Backend Settings UI).
 */

const { app, BrowserWindow, shell, ipcMain } = require("electron");
const http = require("http");
const fs = require("fs");
const path = require("path");
const { BackendBridge } = require("./backend-bridge");

const WEB_DIR = path.join(__dirname, "web");
const ICON_PATH = path.join(__dirname, "assets", "icon.png");

let staticServer = null;
let bridge = null;
let splash = null;
let win = null;

const MIME_TYPES = {
  ".html": "text/html; charset=utf-8",
  ".js": "application/javascript; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".json": "application/json",
  ".svg": "image/svg+xml",
  ".png": "image/png",
  ".jpg": "image/jpeg",
  ".jpeg": "image/jpeg",
  ".ico": "image/x-icon",
  ".woff2": "font/woff2",
};

function userSettings() {
  try {
    return JSON.parse(fs.readFileSync(path.join(app.getPath("userData"), "settings.json"), "utf-8"));
  } catch { return {}; }
}

function startStaticServer() {
  return new Promise((resolve, reject) => {
    const server = http.createServer((req, res) => {
      const reqPath = (req.url || "/").split("?")[0];
      const safePath = path.normalize(reqPath).replace(/^(\.\.[/\\])+/, "");
      let filePath = path.join(WEB_DIR, safePath === "/" ? "index.html" : safePath);
      if (!fs.existsSync(filePath) || fs.statSync(filePath).isDirectory()) {
        filePath = path.join(WEB_DIR, "index.html");
      }
      const ext = path.extname(filePath).toLowerCase();
      res.writeHead(200, { "Content-Type": MIME_TYPES[ext] || "application/octet-stream" });
      fs.createReadStream(filePath).pipe(res);
    });
    server.on("error", reject);
    server.listen(0, "127.0.0.1", () => {
      staticServer = server;
      resolve(`http://127.0.0.1:${server.address().port}`);
    });
  });
}

function setSplash(status, detail) {
  if (!splash || splash.isDestroyed()) return;
  splash.webContents.send("startup-status", { status, detail: detail ? String(detail) : "" });
}

function createSplash() {
  splash = new BrowserWindow({
    width: 520, height: 360, frame: false, resizable: false, alwaysOnTop: false,
    backgroundColor: "#1A2330", icon: fs.existsSync(ICON_PATH) ? ICON_PATH : undefined,
    webPreferences: { contextIsolation: true },
  });
  // Inline splash page: no extra asset needed.
  splash.loadURL("data:text/html;charset=utf-8," + encodeURIComponent(`
    <html><body style="margin:0;background:#1A2330;color:#fff;
      font-family:-apple-system,Segoe UI,sans-serif;display:flex;
      flex-direction:column;align-items:center;justify-content:center;height:100vh">
      <div style="font-size:22px;font-weight:700;letter-spacing:2px">CareDoc</div>
      <div id="status" style="margin-top:18px;color:#B0B8C0;font-size:14px">Preparing…</div>
      <div id="retry" style="display:none;margin-top:24px">
        <button onclick="retry()" style="background:#D4875A;border:0;color:#fff;
          padding:10px 22px;border-radius:6px;font-size:14px;cursor:pointer">Retry</button>
      </div>
      <script>
        const { ipcRenderer } = require("electron");
        ipcRenderer.on("startup-status", (_e, s) => {
          document.getElementById("status").textContent = s.status;
          document.getElementById("retry").style.display =
            (s.status && s.status.startsWith("failed")) ? "block" : "none";
        });
        function retry() { ipcRenderer.send("startup-retry"); }
      </script>
    </body></html>`));
}

ipcMain.on("startup-retry", () => relaunchBackend());

async function relaunchBackend() {
  if (!bridge) return;
  setSplash("Restarting…");
  await bridge.stop();
  const api = await bridge.start();
  if (api && win) win.webContents.send("caredoc-config", api);
}

async function createWindow() {
  createSplash();
  setSplash("Preparing…");

  const staticOrigin = await startStaticServer();
  bridge = new BackendBridge({
    staticOrigin,
    onState: (state, detail) => {
      const labels = {
        locating: "Locating document engine…",
        starting: "Starting document engine (first run may take a minute)…",
        ready: "Ready",
        restarting: "Document engine stopped — restarting…",
        failed: "Something went wrong. " + (detail && detail.message ? detail.message : "See Support for logs."),
      };
      setSplash(labels[state] !== undefined ? labels[state] : state, detail);
    },
  });

  const settings = userSettings();
  let api = null;
  if (settings.remoteApiUrl && settings.remoteApiKey) {
    // Remote server mode: no local engine needed.
    api = { apiUrl: settings.remoteApiUrl, apiKey: settings.remoteApiKey, port: null };
  } else {
    api = await bridge.start();
  }

  win = new BrowserWindow({
    width: 1360, height: 860, minWidth: 960, minHeight: 640,
    title: "CareDoc — Clinical Document Intelligence",
    icon: fs.existsSync(ICON_PATH) ? ICON_PATH : undefined,
    autoHideMenuBar: true,
    backgroundColor: "#FFFFFF",
    show: false,
    webPreferences: {
      preload: path.join(__dirname, "preload.js"),
      contextIsolation: true,
      nodeIntegration: false,
    },
  });

  win.webContents.setWindowOpenHandler(({ url: targetUrl }) => {
    if (targetUrl.startsWith("http://") || targetUrl.startsWith("https://")) {
      shell.openExternal(targetUrl);
      return { action: "deny" };
    }
    return { action: "allow" };
  });

  await win.loadURL(staticOrigin);
  if (api) win.webContents.send("caredoc-config", api);
  win.once("ready-to-show", () => {
    if (splash && !splash.isDestroyed()) splash.close();
    splash = null;
    win.show();
  });

  // Late backend readiness (e.g. retry after failure) also pushes config.
  if (bridge) {
    const push = () => {
      const a = bridge.getApi();
      if (a && win && !win.isDestroyed()) win.webContents.send("caredoc-config", a);
    };
    if (bridge.state === "ready") push();
  }
}

app.whenReady().then(createWindow);

app.on("window-all-closed", () => {
  if (process.platform !== "darwin") app.quit();
});

app.on("will-quit", async () => {
  if (staticServer) { staticServer.close(); staticServer = null; }
  if (bridge) await bridge.stop();
});

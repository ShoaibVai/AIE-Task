const { app, BrowserWindow, shell } = require("electron");
const http = require("http");
const fs = require("fs");
const path = require("path");
const { spawn } = require("child_process");

const WEB_DIR = path.join(__dirname, "web");
const ICON_PATH = path.join(__dirname, "assets", "icon.png");
const API_URL = process.env.CAREDOC_API_URL || "http://127.0.0.1:8000";

let staticServer = null;
let backendProc = null;

const MIME_TYPES = {
  ".html": "text/html; charset=utf-8",
  ".js": "application/javascript; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".json": "application/json; charset=utf-8",
  ".svg": "image/svg+xml",
  ".png": "image/png",
  ".jpg": "image/jpeg",
  ".jpeg": "image/jpeg",
  ".ico": "image/x-icon",
  ".woff2": "font/woff2",
};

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
      const addr = server.address();
      staticServer = server;
      resolve(`http://127.0.0.1:${addr.port}`);
    });
  });
}

function isBackendHealthy() {
  return new Promise((resolve) => {
    const req = http.get(`${API_URL}/health`, { timeout: 1200 }, (res) => {
      res.resume();
      resolve(res.statusCode === 200);
    });
    req.on("error", () => resolve(false));
    req.on("timeout", () => {
      req.destroy();
      resolve(false);
    });
  });
}

async function maybeStartLocalBackend() {
  if (await isBackendHealthy()) return;

  // Locate project root containing app/main.py when launched alongside repo
  const candidates = [
    path.resolve(__dirname, ".."),
    process.cwd(),
    path.dirname(process.execPath),
  ];

  for (const dir of candidates) {
    const mainPy = path.join(dir, "app", "main.py");
    if (!fs.existsSync(mainPy)) continue;

    const venvWin = path.join(dir, ".venv", "Scripts", "python.exe");
    const venvNix = path.join(dir, ".venv", "bin", "python");
    const pyExe = fs.existsSync(venvWin)
      ? venvWin
      : fs.existsSync(venvNix)
      ? venvNix
      : process.platform === "win32"
      ? "python"
      : "python3";

    try {
      backendProc = spawn(
        pyExe,
        ["-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000"],
        {
          cwd: dir,
          env: {
            ...process.env,
            CELERY_TASK_ALWAYS_EAGER: "true",
          },
          stdio: "ignore",
          windowsHide: true,
        }
      );
      backendProc.on("error", () => {
        backendProc = null;
      });
      break;
    } catch {
      backendProc = null;
    }
  }
}

async function createWindow() {
  maybeStartLocalBackend();
  const url = await startStaticServer();

  const win = new BrowserWindow({
    width: 1360,
    height: 860,
    minWidth: 960,
    minHeight: 640,
    title: "CareDoc — Clinical Document Intelligence",
    icon: fs.existsSync(ICON_PATH) ? ICON_PATH : undefined,
    autoHideMenuBar: true,
    backgroundColor: "#FFFFFF",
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

  await win.loadURL(url);
}

app.whenReady().then(createWindow);

app.on("window-all-closed", () => {
  if (process.platform !== "darwin") {
    app.quit();
  }
});

app.on("will-quit", () => {
  if (staticServer) {
    staticServer.close();
    staticServer = null;
  }
  if (backendProc && !backendProc.killed) {
    backendProc.kill();
    backendProc = null;
  }
});

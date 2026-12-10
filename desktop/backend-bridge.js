/**
 * CareDoc backend supervisor (Electron main process).
 *
 * Owns the embedded backend lifecycle:
 *   1. Locate the bundled PyInstaller binary (production) or the repo's
 *      .venv python (development fallback).
 *   2. Allocate the per-launch API key, pass data dir + static origin.
 *   3. Spawn the backend with no visible console.
 *   4. Wait for the handshake file (backend.json: port + apiKey + pid).
 *   5. Health-check /health, restart on crash with capped backoff.
 *   6. Terminate the whole process tree on quit (taskkill /T on Windows).
 *
 * Exposes:  BackendBridge class with start(), stop(), getApi(), onState(cb)
 * State:    "locating" -> "starting" -> "ready" | "restarting" | "failed"
 */

const { app } = require("electron");
const { spawn } = require("child_process");
const crypto = require("crypto");
const fs = require("fs");
const http = require("http");
const path = require("path");

const HANDSHAKE_TIMEOUT_MS = 45_000;      // cold start incl. SQLite migration
const HEALTH_INTERVAL_MS = 4_000;
const MAX_RESTARTS = 5;
const RESTART_BACKOFF_BASE_MS = 1_000;

class BackendBridge {
  /**
   * @param {object} opts
   * @param {string} opts.staticOrigin  e.g. "http://127.0.0.1:43123" (CORS)
   * @param {(state: string, detail?: any) => void} [opts.onState]
   */
  constructor(opts = {}) {
    this.staticOrigin = opts.staticOrigin || "";
    this.onState = opts.onState || (() => {});
    this.dataDir = path.join(app.getPath("userData"), "data");
    this.logDir = path.join(app.getPath("userData"), "logs");
    this.handshakePath = path.join(this.dataDir, "backend.json");
    this.proc = null;
    this.api = null;            // { port, apiUrl, apiKey, pid }
    this.state = "idle";
    this.restarts = 0;
    this.healthTimer = null;
    this.stopping = false;
    fs.mkdirSync(this.dataDir, { recursive: true });
    fs.mkdirSync(this.logDir, { recursive: true });
  }

  setState(state, detail) {
    this.state = state;
    this.onState(state, detail);
  }

  /* ---- binary resolution ------------------------------------------------ */

  resolveBackendCommand() {
    // 1. Bundled PyInstaller bundle (packaged app): resources/backend/<name>
    const resourceRoot = process.resourcesPath
      ? path.join(process.resourcesPath, "backend")
      : null;
    const exeName = process.platform === "win32" ? "caredoc-backend.exe" : "caredoc-backend";
    if (resourceRoot) {
      const bundled = [
        path.join(resourceRoot, "caredoc-backend", exeName), // onedir layout
        path.join(resourceRoot, exeName),
      ].find((p) => fs.existsSync(p));
      if (bundled) return { cmd: bundled, args: [], cwd: path.dirname(bundled) };
    }
    // 2. Development fallback: repo checkout with a .venv next to desktop/
    const repoRoot = path.resolve(__dirname, "..");
    const venvPy = process.platform === "win32"
      ? path.join(repoRoot, ".venv", "Scripts", "python.exe")
      : path.join(repoRoot, ".venv", "bin", "python");
    const py = fs.existsSync(venvPy)
      ? venvPy
      : (process.platform === "win32" ? "python" : "python3");
    const entry = path.join(repoRoot, "backend_entry.py");
    if (!fs.existsSync(entry)) return null;
    return { cmd: py, args: [entry], cwd: repoRoot };
  }

  /* ---- lifecycle --------------------------------------------------------- */

  async start() {
    this.stopping = false;
    this.setState("locating");
    const target = this.resolveBackendCommand();
    if (!target) {
      this.setState("failed", new Error(
        "No embedded backend found. Reinstall CareDoc, or point Backend Settings at a remote server."));
      return null;
    }
    this._spawnBackend(target);
    this.setState("starting");
    try {
      this.api = await this._awaitHandshake();
      this.setState("ready", this.api);
      this._startHealthLoop();
      return this.api;
    } catch (err) {
      this.setState("failed", err);
      return null;
    }
  }

  _spawnBackend(target) {
    const apiKey = crypto.randomBytes(24).toString("base64url");
    const env = {
      ...process.env,
      CAREDOC_DATA_DIR: this.dataDir,
      CAREDOC_API_KEY: apiKey,
      CAREDOC_STATIC_ORIGIN: this.staticOrigin,
      CAREDOC_LLM_MODE: this._llmMode(),
      CAREDOC_OCR_ENGINE: "rapidocr",
      PYTHONUNBUFFERED: "1",
    };
    // pythonhome pollution from Electron-bundled runtimes breaks PyInstaller
    delete env.PYTHONHOME;
    delete env.PYTHONPATH;

    const logStream = fs.createWriteStream(path.join(this.logDir, "backend.log"), { flags: "a" });
    this.proc = spawn(target.cmd, target.args, {
      cwd: target.cwd,
      env,
      stdio: ["ignore", "pipe", "pipe"],
      windowsHide: true,
      // New process group so we can signal the whole tree on POSIX.
      detached: process.platform !== "win32",
    });
    this.proc.stdout.pipe(logStream);
    this.proc.stderr.pipe(logStream);
    this.proc.on("error", (err) => logStream.write(`\n[spawn error] ${err}\n`));
    this.proc.on("exit", (code, signal) => {
      logStream.write(`\n[exit] code=${code} signal=${signal}\n`);
      if (this.stopping || this.state === "failed") return;
      this._restartWithBackoff();
    });
  }

  _restartWithBackoff() {
    if (this.restarts >= MAX_RESTARTS) {
      this.setState("failed", new Error(
        "The document engine stopped unexpectedly several times. " +
        "See logs/backend.log in the Support page for details."));
      return;
    }
    const delay = RESTART_BACKOFF_BASE_MS * Math.pow(2, this.restarts);
    this.restarts += 1;
    this.setState("restarting", { attempt: this.restarts, delayMs: delay });
    setTimeout(async () => {
      if (this.stopping) return;
      const target = this.resolveBackendCommand();
      if (!target) { this.setState("failed", new Error("Backend bundle missing.")); return; }
      this._spawnBackend(target);
      try {
        this.api = await this._awaitHandshake();
        this.setState("ready", this.api);
      } catch (err) {
        this.setState("failed", err);
      }
    }, delay);
  }

  _awaitHandshake() {
    const started = Date.now();
    return new Promise((resolve, reject) => {
      const poll = () => {
        if (this.stopping) return reject(new Error("Stopped"));
        try {
          if (fs.existsSync(this.handshakePath)) {
            const api = JSON.parse(fs.readFileSync(this.handshakePath, "utf-8"));
            if (api && api.port && api.apiKey) return resolve(api);
          }
        } catch { /* partial write — retry */ }
        if (Date.now() - started > HANDSHAKE_TIMEOUT_MS) {
          return reject(new Error(
            "The document engine did not start in time. " +
            "This can happen on first run while the database is created. Please retry, " +
            "and if it repeats, send the log file from the Support page."));
        }
        setTimeout(poll, 400);
      };
      poll();
    });
  }

  _startHealthLoop() {
    clearInterval(this.healthTimer);
    this.healthTimer = setInterval(async () => {
      const ok = await this._ping();
      if (!ok && !this.stopping && this.proc && this.proc.exitCode === null) {
        // Process alive but unhealthy: the exit handler will not fire — restart.
        this._restartWithBackoff();
      }
    }, HEALTH_INTERVAL_MS);
  }

  _ping() {
    return new Promise((resolve) => {
      if (!this.api) return resolve(false);
      const req = http.get(`${this.api.apiUrl}/health`, { timeout: 1500 }, (res) => {
        res.resume();
        resolve(res.statusCode === 200);
      });
      req.on("error", () => resolve(false));
      req.on("timeout", () => { req.destroy(); resolve(false); });
    });
  }

  getApi() { return this.api; }

  async stop() {
    this.stopping = true;
    clearInterval(this.healthTimer);
    if (!this.proc) return;
    const pid = this.proc.pid;
    try {
      if (process.platform === "win32") {
        // Kill the whole tree (PyInstaller onedir spawns children).
        spawn("taskkill", ["/pid", String(pid), "/T", "/F"], { windowsHide: true });
      } else if (this.proc.pid) {
        try { process.kill(-pid, "SIGTERM"); }     // process group
        catch { this.proc.kill("SIGTERM"); }
      }
    } catch { /* already gone */ }
    this.proc = null;
    try { fs.rmSync(this.handshakePath, { force: true }); } catch { }
  }

  _llmMode() {
    // Read the user's AI-mode choice (set by the first-run wizard).
    try {
      const settingsPath = path.join(app.getPath("userData"), "settings.json");
      const s = JSON.parse(fs.readFileSync(settingsPath, "utf-8"));
      return s.llmMode || "ollama";
    } catch { return "ollama"; }
  }
}

module.exports = { BackendBridge };

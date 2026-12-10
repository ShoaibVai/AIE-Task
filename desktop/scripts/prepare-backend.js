/**
 * desktop/scripts/prepare-backend.js
 * Copies the PyInstaller bundle produced by packaging/build-backend.* into
 * desktop/resources-backend/<os>-<arch>/ so electron-builder's extraResources
 * can embed it. Run automatically by npm run build:* (build:backend).
 *
 * Local layout produced:
 *   desktop/resources-backend/win32-x64/caredoc-backend/**
 *   desktop/resources-backend/linux-x64/caredoc-backend/**
 *   desktop/resources-backend/darwin-x64/caredoc-backend/**
 *   desktop/resources-backend/darwin-arm64/caredoc-backend/**
 */

const fs = require("fs");
const path = require("path");

const repoRoot = path.resolve(__dirname, "..", "..");
const sourceDir = path.join(repoRoot, "build", "backend-dist", "caredoc-backend");
const osMap = { win32: "win32", linux: "linux", darwin: "darwin" };
const targetOs = osMap[process.platform] || process.platform;
const targetArch = process.arch; // x64 / arm64
const destDir = path.join(repoRoot, "desktop", "resources-backend", `${targetOs}-${targetArch}`);

if (!fs.existsSync(sourceDir)) {
  console.error(
    "[prepare-backend] No backend bundle found at " + sourceDir + "\n" +
    "[prepare-backend] Build it first:\n" +
    "  Windows: powershell -ExecutionPolicy Bypass -File packaging\\build-backend.ps1\n" +
    "  Linux/macOS: bash packaging/build-backend.sh"
  );
  process.exit(1);
}

fs.rmSync(destDir, { recursive: true, force: true });
fs.mkdirSync(destDir, { recursive: true });
fs.cpSync(sourceDir, path.join(destDir, "caredoc-backend"), { recursive: true });
console.log(`[prepare-backend] Copied backend bundle -> ${destDir}`);

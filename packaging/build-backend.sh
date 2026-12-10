#!/usr/bin/env bash
# Build the CareDoc embedded backend (Linux / macOS) — exactly what CI runs.
# Usage:  bash packaging/build-backend.sh [output-dir]
# Output: <output-dir>/caredoc-backend/  (onedir bundle for electron-builder)

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUT_DIR="${1:-$ROOT_DIR/build/backend-dist}"
VENV_DIR="$ROOT_DIR/build/backend-venv"

echo "[build-backend] Root: $ROOT_DIR"
echo "[build-backend] Output: $OUT_DIR"

if [[ ! -f "$ROOT_DIR/backend_entry.py" ]]; then
    echo "[build-backend] ERROR: backend_entry.py not found in repo root." >&2
    exit 1
fi

# --- Python environment -----------------------------------------------------
if [[ ! -x "$VENV_DIR/bin/python" ]]; then
    echo "[build-backend] Creating build virtualenv..."
    python3 -m venv "$VENV_DIR"
fi
# shellcheck disable=SC1091
source "$VENV_DIR/bin/activate"

python -m pip install --upgrade pip >/dev/null
echo "[build-backend] Installing requirements (incl. pyinstaller)..."
python -m pip install -r "$ROOT_DIR/requirements.txt"
python -m pip install pyinstaller

# --- Sanity: run the test suite against the packaged code path -------------
echo "[build-backend] Running test suite (release gate)..."
python -m pytest -q "$ROOT_DIR/tests"

# --- Freeze -----------------------------------------------------------------
echo "[build-backend] Freezing backend with PyInstaller..."
rm -rf "$OUT_DIR"
pyinstaller "$ROOT_DIR/packaging/caredoc-backend.spec" \
    --noconfirm \
    --distpath "$OUT_DIR" \
    --workpath "$ROOT_DIR/build/backend-build"

# --- Smoke: run the frozen binary briefly ----------------------------------
BIN="$OUT_DIR/caredoc-backend/caredoc-backend"
if [[ -x "$BIN" ]]; then
    echo "[build-backend] Smoke-testing frozen binary..."
    BIN_CHECK="$(mktemp -d)"
    ( cd "$BIN_CHECK" && timeout 20 env CAREDOC_DATA_DIR="$BIN_CHECK" "$BIN" \
        >"$BIN_CHECK/stdout.log" 2>&1 & echo $! > "$BIN_CHECK/pid" )
    sleep 12
    if [[ -f "$BIN_CHECK/backend.json" ]]; then
        echo "[build-backend] Handshake OK: $(cat "$BIN_CHECK/backend.json")"
    else
        echo "[build-backend] WARNING: no backend.json; inspect $BIN_CHECK/stdout.log" >&2
    fi
    kill "$(cat "$BIN_CHECK/pid")" 2>/dev/null || true
    rm -rf "$BIN_CHECK"
else
    echo "[build-backend] ERROR: frozen binary not found at $BIN" >&2
    exit 1
fi

echo "[build-backend] Done. Bundle: $OUT_DIR/caredoc-backend/"
echo "[build-backend] Next: place it under desktop/resources-backend/<platform>/ (see desktop/package.json extraResources)."

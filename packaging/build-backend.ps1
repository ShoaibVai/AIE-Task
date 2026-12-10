# Build the CareDoc embedded backend (Windows) — exactly what CI runs.
# Usage:  powershell -ExecutionPolicy Bypass -File packaging\build-backend.ps1 [[-OutDir] <path>]
# Output: <OutDir>\caredoc-backend\  (onedir bundle for electron-builder)

param(
    [string]$OutDir = ""
)

$ErrorActionPreference = "Stop"
$RootDir = Split-Path -Parent $PSScriptRoot
if (-not $OutDir) { $OutDir = Join-Path $RootDir "build\backend-dist" }
$VenvDir = Join-Path $RootDir "build\backend-venv"

Write-Host "[build-backend] Root: $RootDir"
Write-Host "[build-backend] Output: $OutDir"

if (-not (Test-Path (Join-Path $RootDir "backend_entry.py"))) {
    Write-Error "backend_entry.py not found in repo root."
    exit 1
}

# --- Python environment -----------------------------------------------------
if (-not (Test-Path (Join-Path $VenvDir "Scripts\python.exe"))) {
    Write-Host "[build-backend] Creating build virtualenv..."
    python -m venv $VenvDir
    if ($LASTEXITCODE -ne 0) { Write-Error "python -m venv failed (is Python 3.11+ on PATH?)"; exit 1 }
}
$Python = Join-Path $VenvDir "Scripts\python.exe"

& $Python -m pip install --upgrade pip | Out-Null
Write-Host "[build-backend] Installing requirements (incl. pyinstaller)..."
& $Python -m pip install -r (Join-Path $RootDir "requirements.txt")
if ($LASTEXITCODE -ne 0) { Write-Error "pip install failed"; exit 1 }
& $Python -m pip install pyinstaller
if ($LASTEXITCODE -ne 0) { Write-Error "pip install pyinstaller failed"; exit 1 }

# --- Sanity: run the test suite against the packaged code path -------------
Write-Host "[build-backend] Running test suite (release gate)..."
& $Python -m pytest -q (Join-Path $RootDir "tests")
if ($LASTEXITCODE -ne 0) { Write-Error "Test suite failed — refusing to package."; exit 1 }

# --- Freeze -----------------------------------------------------------------
Write-Host "[build-backend] Freezing backend with PyInstaller..."
if (Test-Path $OutDir) { Remove-Item -Recurse -Force $OutDir }
& (Join-Path $VenvDir "Scripts\pyinstaller.exe") `
    (Join-Path $RootDir "packaging\caredoc-backend.spec") `
    --noconfirm `
    --distpath $OutDir `
    --workpath (Join-Path $RootDir "build\backend-build")
if ($LASTEXITCODE -ne 0) { Write-Error "PyInstaller failed"; exit 1 }

# --- Smoke: run the frozen binary briefly ----------------------------------
$Bin = Join-Path $OutDir "caredoc-backend\caredoc-backend.exe"
if (Test-Path $Bin) {
    Write-Host "[build-backend] Smoke-testing frozen binary..."
    $CheckDir = Join-Path $env:TEMP ("caredoc-smoke-" + [guid]::NewGuid().ToString("N"))
    New-Item -ItemType Directory -Path $CheckDir | Out-Null
    $env:CAREDOC_DATA_DIR = $CheckDir
    $proc = Start-Process -FilePath $Bin -WorkingDirectory $CheckDir -PassThru -WindowStyle Hidden
    Start-Sleep -Seconds 12
    $handshake = Join-Path $CheckDir "backend.json"
    if (Test-Path $handshake) {
        Write-Host "[build-backend] Handshake OK: $(Get-Content $handshake -Raw)"
    } else {
        Write-Warning "No backend.json produced; inspect logs in $CheckDir"
    }
    Stop-Process -Id $proc.Id -Force -ErrorAction SilentlyContinue
    Remove-Item -Recurse -Force $CheckDir -ErrorAction SilentlyContinue
} else {
    Write-Error "Frozen binary not found at $Bin"
    exit 1
}

Write-Host "[build-backend] Done. Bundle: $OutDir\caredoc-backend\"
Write-Host "[build-backend] Next: place it under desktop\resources-backend\win32\ (see desktop\package.json extraResources)."

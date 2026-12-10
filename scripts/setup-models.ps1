# CareDoc model setup helper (Phase 1 quick win) — Windows edition.
# Adopts an existing Ollama install or downloads the official installer,
# then pulls the two required models with resumable retries.
#
# Usage: powershell -ExecutionPolicy Bypass -File scripts\setup-models.ps1

$ErrorActionPreference = "Stop"
$Models = @("qwen2.5:7b-instruct", "nomic-embed-text")

function Ok($m)   { Write-Host "[CareDoc] $m" -ForegroundColor Green }
function Warn2($m){ Write-Host "[CareDoc] $m" -ForegroundColor Yellow }
function Fail($m) { Write-Host "[CareDoc] $m" -ForegroundColor Red; exit 1 }

# --- 1. Adopt or install Ollama ------------------------------------------------
$ollama = Get-Command ollama -ErrorAction SilentlyContinue
if ($ollama) {
    Ok "Found existing Ollama installation - reusing it (no download)."
} else {
    Warn2 "Ollama not found. Downloading the official installer…"
    $installer = Join-Path $env:TEMP "OllamaSetup.exe"
    Invoke-WebRequest -Uri "https://ollama.com/download/OllamaSetup.exe" -OutFile $installer
    Warn2 "Running the Ollama installer (about 1 GB, one time only)…"
    Start-Process -FilePath $installer -ArgumentList "/silent" -Wait
    # Refresh PATH for this session
    $env:PATH = [System.Environment]::GetEnvironmentVariable("PATH", "Machine") + ";" + $env:PATH
    $ollama = Get-Command ollama -ErrorAction SilentlyContinue
    if (-not $ollama) { Fail "Ollama did not install correctly. Please visit https://ollama.com/download and install manually, then run this script again." }
}

# --- 2. Ensure the Ollama server is running ------------------------------------
$tagsOk = $false
try { Invoke-RestMethod -Uri "http://127.0.0.1:11434/api/tags" -TimeoutSec 3 | Out-Null; $tagsOk = $true } catch { }
if (-not $tagsOk) {
    Ok "Starting Ollama server…"
    Start-Process -FilePath $ollama.Source -ArgumentList "serve" -WindowStyle Hidden
    foreach ($i in 1..30) {
        Start-Sleep -Seconds 1
        try { Invoke-RestMethod -Uri "http://127.0.0.1:11434/api/tags" -TimeoutSec 2 | Out-Null; $tagsOk = $true; break } catch { }
    }
}
if (-not $tagsOk) { Fail "Ollama server did not start. Restart your PC and run this script again." }

# --- 3. Pull models with resumable retries --------------------------------------
foreach ($model in $Models) {
    foreach ($attempt in 1..5) {
        Ok "Pulling $model (attempt $attempt of 5)…"
        # ollama pull shows its own progress bar
        & ollama pull $model
        if ($LASTEXITCODE -eq 0) { Ok "$model ready."; break }
        if ($attempt -eq 5) { Fail "Could not download $model. Check your internet connection and run this script again. Your download progress is kept." }
        $wait = $attempt * 5
        Warn2 "Download interrupted - retrying in $wait seconds (your progress is kept)…"
        Start-Sleep -Seconds $wait
    }
}

Ok "All models ready. Start CareDoc with start.bat"

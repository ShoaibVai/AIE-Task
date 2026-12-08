@echo off
setlocal enabledelayedexpansion

cd /d "%~dp0"

where docker >nul 2>&1
if %errorlevel%==0 (
    docker info >nul 2>&1
    if !errorlevel!==0 (
        echo [DocIntel] Stopping Docker Compose services...
        docker compose down
    )
)

echo [DocIntel] Stopping local DocIntel processes...
for %%T in ("DocIntel API" "DocIntel Worker" "DocIntel Frontend" "DocIntel Ollama") do (
    taskkill /FI "WINDOWTITLE eq %%~T*" /T /F >nul 2>&1
)

echo [DocIntel] Stopped.
exit /b 0

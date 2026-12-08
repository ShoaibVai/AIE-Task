#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

if command -v docker >/dev/null 2>&1 && docker info >/dev/null 2>&1; then
    echo "[DocIntel] Stopping Docker Compose services..."
    docker compose down
fi

RUN_DIR="$ROOT_DIR/.run"
if [[ -d "$RUN_DIR" ]]; then
    echo "[DocIntel] Stopping local DocIntel processes..."
    for pid_file in "$RUN_DIR"/*.pid; do
        [[ -e "$pid_file" ]] || continue
        pid="$(cat "$pid_file" 2>/dev/null || true)"
        name="$(basename "$pid_file" .pid)"
        if [[ -n "$pid" ]] && kill -0 "$pid" 2>/dev/null; then
            echo "  Stopping $name (PID $pid)..."
            kill -TERM "$pid" 2>/dev/null || true
            for _ in 1 2 3 4 5; do
                kill -0 "$pid" 2>/dev/null || break
                sleep 0.5
            done
            if kill -0 "$pid" 2>/dev/null; then
                kill -KILL "$pid" 2>/dev/null || true
            fi
        fi
        rm -f "$pid_file"
    done
fi

echo "[DocIntel] Stopped."

#!/usr/bin/env bash
# CareDoc model setup helper (Phase 1 quick win).
# Adopts an existing Ollama install or downloads one, then pulls the two
# required models with resumable retries and friendly progress.
#
# Usage: bash scripts/setup-models.sh [--llm-mode cloud|demo]

set -euo pipefail

LLM_MODEL="qwen2.5:7b-instruct"
EMBED_MODEL="nomic-embed-text"
MODE="${1:-local}"

ok()   { printf "\033[32m[CareDoc]\033[0m %s\n" "$1"; }
warn() { printf "\033[33m[CareDoc]\033[0m %s\n" "$1"; }
fail() { printf "\033[31m[CareDoc]\033[0m %s\n" "$1" >&2; exit 1; }

if [[ "$MODE" == "--llm-mode cloud" ]]; then
  ok "Cloud mode selected: set your API key in the app (Backend Settings). No models to download."
  exit 0
fi
if [[ "$MODE" == "--llm-mode demo" ]]; then
  ok "Demo mode selected: no models needed. You can switch later from the app."
  exit 0
fi

# --- 1. Adopt or install Ollama ---------------------------------------------
if command -v ollama >/dev/null 2>&1; then
  ok "Found existing Ollama installation — reusing it (no download)."
else
  warn "Ollama not found. Downloading the official installer (~1 GB)…"
  if command -v curl >/dev/null 2>&1; then
    curl -fsSL https://ollama.com/install.sh | sh
  else
    fail "Neither curl nor Ollama found. Please install curl first, or visit https://ollama.com/download"
  fi
fi

# --- 2. Ensure the Ollama server is running ----------------------------------
if ! curl -fsS http://127.0.0.1:11434/api/tags >/dev/null 2>&1; then
  ok "Starting Ollama server…"
  nohup ollama serve >"$HOME/.caredoc-ollama.log" 2>&1 &
  for _ in $(seq 1 30); do
    curl -fsS http://127.0.0.1:11434/api/tags >/dev/null 2>&1 && break
    sleep 1
  done
fi
curl -fsS http://127.0.0.1:11434/api/tags >/dev/null 2>&1 || fail "Ollama server did not start. See $HOME/.caredoc-ollama.log"

# --- 3. Pull models with resumable retries -----------------------------------
pull_with_retry() {
  local model="$1" attempt
  for attempt in 1 2 3 4 5; do
    ok "Pulling ${model} (attempt ${attempt}/5)…"
    if ollama pull "$model"; then
      ok "${model} ready."
      return 0
    fi
    warn "Download interrupted — retrying in $((attempt * 5)) seconds (your progress is kept)…"
    sleep $((attempt * 5))
  done
  fail "Could not download ${model}. Check your connection and run this script again, or choose cloud/demo mode in the app."
}

pull_with_retry "$LLM_MODEL"
pull_with_retry "$EMBED_MODEL"

ok "All models ready. Start CareDoc with ./start.sh"

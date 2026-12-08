# AI Disclosure

- **Coding Assistant**: Built with Google Antigravity AI coding assistant (Gemini) working phase-by-phase against `docs/SPEC.md` and `docs/BUILD_PROMPT.md`.
- **Runtime Models Configured**:
  - `qwen2.5:7b-instruct` via Ollama for structured JSON extraction and segmentation tie-breaking.
  - `nomic-embed-text` (768-dim) via Ollama for semantic search embeddings.
  - `FakeLlmClient` deterministic fixture/parser fallback for offline/CI `make test` and evaluation on hosts without Ollama/GPU.
- **Verification**: All 21 automated tests (`pytest`), `scripts/smoke.py`, `scripts/generate_dataset.py`, `scripts/evaluate.py`, and `frontend` TypeScript/Vite build were executed directly in this environment; outputs are recorded verbatim in `docs/PROGRESS.md`, `docs/TEST_RESULTS.txt`, and `docs/EVALUATION.md`.

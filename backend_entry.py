"""CareDoc portable backend entry point (PyInstaller target).

Run by the Electron supervisor (desktop/backend-bridge.js) or standalone:

    python backend_entry.py            # picks a free port, writes handshake file
    CAREDOC_PORT=8123 python backend_entry.py

When frozen with PyInstaller (packaging/caredoc-backend.spec), the same file
becomes the `caredoc-backend` executable bundled into the desktop app.

Responsibilities (in order):
  1. Resolve the data directory (CAREDOC_DATA_DIR), falling back to ./data.
  2. Configure the runtime environment via real OS environment variables.
     pydantic-settings (app/config.py) gives real env vars precedence over
     .env files, so NO changes to application code are needed.
  3. Run Alembic migrations programmatically.
  4. Pick a free loopback port, write backend.json (handshake file) with the
     port, generated API key and PID.
  5. Start uvicorn bound to 127.0.0.1 only.

Integration notes:
  - Requires alembic/, alembic.ini and app/ next to this file (repo root).
  - CAREDOC_ALLOWED_ORIGINS lets the Electron static server origin into CORS.
  - CAREDOC_API_KEY lets the supervisor inject a per-launch key; if absent a
    random one is generated (never the dev default).
"""

from __future__ import annotations

import json
import os
import secrets
import signal
import socket
import sys
from pathlib import Path

HANDSHAKE_FILENAME = "backend.json"


def is_frozen() -> bool:
    return getattr(sys, "frozen", False)


def base_dir() -> Path:
    """Directory containing the app package (repo root or PyInstaller bundle)."""
    if is_frozen():
        return Path(sys._MEIPASS)  # type: ignore[attr-defined]
    return Path(__file__).resolve().parent


def resolve_data_dir() -> Path:
    data_dir = os.environ.get("CAREDOC_DATA_DIR")
    if data_dir:
        p = Path(data_dir).expanduser()
    elif is_frozen():
        # Sensible default when run outside the supervisor (e.g. manual launch).
        p = Path.home() / ".caredoc"
    else:
        p = Path(__file__).resolve().parent / "data"
    p.mkdir(parents=True, exist_ok=True)
    (p / "uploads").mkdir(parents=True, exist_ok=True)
    return p


def pick_free_port(preferred: int | None = None) -> int:
    if preferred:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.bind(("127.0.0.1", preferred))
            return preferred
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def configure_environment(data_dir: Path, port: int) -> str:
    """Set real env vars; pydantic-settings prefers these over any .env file."""
    db_path = (data_dir / "docintel.db").as_posix()
    env = {
        "DATABASE_URL": f"sqlite:///{db_path}",
        "UPLOAD_DIR": (data_dir / "uploads").as_posix(),
        # Embedded mode: no Redis, no external workers.
        "CELERY_TASK_ALWAYS_EAGER": "true",
        # Local OCR works offline; OCR.space remains an optional escalation.
        "OCR_ENGINE": os.environ.get("CAREDOC_OCR_ENGINE", "rapidocr"),
        "OLLAMA_URL": os.environ.get("CAREDOC_OLLAMA_URL", "http://127.0.0.1:11434"),
        "LLM_MODE": os.environ.get("CAREDOC_LLM_MODE", "ollama"),
    }
    static_origin = os.environ.get("CAREDOC_STATIC_ORIGIN", "")
    origins = "null,http://127.0.0.1,http://localhost"
    if static_origin:
        origins = f"{static_origin},{origins}"
    env["CORS_ORIGINS"] = origins
    api_key = os.environ.get("CAREDOC_API_KEY") or secrets.token_urlsafe(32)

    for k, v in env.items():
        os.environ[k] = v
    return api_key


def run_migrations() -> None:
    from alembic import command
    from alembic.config import Config

    root = base_dir()
    cfg = Config(str(root / "alembic.ini"))
    cfg.set_main_option("script_location", str(root / "alembic"))
    # Never let alembic touch a stale .env: settings are already in os.environ.
    cfg.attributes["configure_logger"] = False
    command.upgrade(cfg, "head")


def write_handshake(data_dir: Path, port: int, api_key: str) -> Path:
    payload = {
        "port": port,
        "apiUrl": f"http://127.0.0.1:{port}",
        "apiKey": api_key,
        "pid": os.getpid(),
    }
    path = data_dir / HANDSHAKE_FILENAME
    path.write_text(json.dumps(payload), encoding="utf-8")
    try:
        path.chmod(0o600)  # only current user may read the key
    except OSError:
        pass
    return path


def main() -> int:
    data_dir = resolve_data_dir()
    preferred_port = os.environ.get("CAREDOC_PORT")
    port = pick_free_port(int(preferred_port) if preferred_port else None)
    api_key = configure_environment(data_dir, port)

    # chdir so relative paths (e.g. ./models/OXR-1.0) resolve under the data dir.
    os.chdir(data_dir)

    run_migrations()
    write_handshake(data_dir, port, api_key)
    print(f"[caredoc-backend] listening on http://127.0.0.1:{port}", flush=True)

    import uvicorn

    def _shutdown(signum, frame):  # noqa: ANN001
        try:
            (data_dir / HANDSHAKE_FILENAME).unlink(missing_ok=True)
        finally:
            sys.exit(0)

    signal.signal(signal.SIGTERM, _shutdown)
    if os.name == "posix":
        signal.signal(signal.SIGINT, _shutdown)

    uvicorn.run(
        "app.main:app",
        host="127.0.0.1",
        port=port,
        log_level="info",
        # Single-process: the app is the only consumer; eager Celery runs inside.
        workers=1,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

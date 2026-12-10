# -*- mode: python ; coding: utf-8 -*-
# PyInstaller spec for the CareDoc embedded backend.
# Build (from repo root):
#   pyinstaller packaging/caredoc-backend.spec --noconfirm --distpath build/backend-dist --workpath build/backend-build
# Output: build/backend-dist/caredoc-backend/  (onedir, NOT onefile)
#
# onedir is deliberate: faster startup, far fewer antivirus/SmartScreen false
# positives than onefile, and electron-builder embeds the whole directory as
# extraResources (see desktop/package.json "extraResources").
#
# The frozen binary must pass the existing test suite in CI before release:
#   build/backend-dist/caredoc-backend/caredoc-backend --selftest   (optional hook)

import sys
from pathlib import Path

block_cipher = None

ROOT = Path(SPECPATH).resolve().parent  # repo root (parent of packaging/)

hiddenimports = [
    # --- dynamic imports PyInstaller cannot see ---
    "app.main",
    "app.worker",
    "uvicorn.logging",
    "uvicorn.loops.auto",
    "uvicorn.loops.asyncio",
    "uvicorn.protocols.http.auto",
    "uvicorn.protocols.http.h11_impl",
    "uvicorn.protocols.websockets.auto",
    "uvicorn.lifespan.on",
    "alembic",
    "alembic.config",
    # OCR / vision stack
    "rapidocr_onnxruntime",
    "onnxruntime",
    "cv2",
    "pytesseract",
    "PIL",
    "openpyxl",
    "xlrd",
    # magic byte detection
    "magic",
    # database drivers (SQLite is stdlib; psycopg only needed in server mode)
    "pgvector",
]

# app.worker imports Celery at module level (eager mode still needs it).
from PyInstaller.utils.hooks import collect_submodules
hiddenimports += collect_submodules("celery") + collect_submodules("kombu")

a = Analysis(
    [str(ROOT / "backend_entry.py")],
    pathex=[str(ROOT)],
    binaries=[],
    datas=[
        # Application package (source distribution keeps imports simple & debuggable)
        (str(ROOT / "app"), "app"),
        # Alembic migrations must ship with the binary
        (str(ROOT / "alembic"), "alembic"),
        (str(ROOT / "alembic.ini"), "."),
    ],
    hiddenimports=hiddenimports,
    hookspath=[],
    runtime_hooks=[],
    excludes=[
        # Dev-only tooling — never ship inside the user's installer
        "pytest", "coverage", "ruff", "mypy", "tkinter",
        # Server-mode extras not needed in embedded mode
        "psycopg", "psycopg_binary",
    ],
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="caredoc-backend",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,          # UPX triggers antivirus heuristics — leave binaries alone
    console=True,       # hidden by Electron (windowsHide); stdout goes to log file
    disable_windowed_traceback=False,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    name="caredoc-backend",
)

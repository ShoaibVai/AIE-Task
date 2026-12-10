"""Build a genuine Linux x86_64 Type-2 AppImage on Windows or Linux from release/linux-unpacked.

Uses:
  - Official AppImage/type2-runtime (runtime-x86_64 ELF header)
  - Official squashfs-tools-ng (tar2sqfs) to build a POSIX-accurate SquashFS v4 image
"""

from __future__ import annotations

import io
import os
import re
import subprocess
import tarfile
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DESKTOP_DIR = ROOT / "desktop"
CACHE_DIR = DESKTOP_DIR / ".cache"
LINUX_UNPACKED = ROOT / "release" / "linux-unpacked"
ICON_PATH = DESKTOP_DIR / "assets" / "icon.png"
OUTPUT_APPIMAGE = ROOT / "release" / "CareDoc-1.0.0-x86_64.AppImage"

RUNTIME_URL = "https://github.com/AppImage/type2-runtime/releases/download/continuous/runtime-x86_64"
SQFS_INDEX_URL = "https://infraroot.at/pub/squashfs/windows/"

APPRUN_SCRIPT = """#!/usr/bin/env bash
set -e
HERE="$(dirname "$(readlink -f "${0}")")"
export APPDIR="${APPDIR:-$HERE}"
export PATH="${APPDIR}:${PATH}"
export LD_LIBRARY_PATH="${APPDIR}:${LD_LIBRARY_PATH:-}"
exec "${APPDIR}/caredoc-desktop" --no-sandbox "$@"
"""

DESKTOP_ENTRY = """[Desktop Entry]
Name=CareDoc
Comment=Clinical Document Intelligence & Care Operations Platform
Exec=AppRun %U
Icon=caredoc-desktop
Type=Application
Categories=Office;Utility;
Terminal=false
StartupWMClass=caredoc-desktop
"""

EXECUTABLE_NAMES = {
    "caredoc-desktop",
    "chrome-sandbox",
    "chrome_crashpad_handler",
}


def download_file(url: str, dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and dest.stat().st_size > 0:
        return dest
    print(f"[AppImage] Downloading {url} ...")
    req = urllib.request.Request(url, headers={"User-Agent": "CareDoc-AppImage-Builder/1.0"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        dest.write_bytes(resp.read())
    return dest


def ensure_tar2sqfs() -> Path:
    tools_dir = CACHE_DIR / "squashfs-tools-ng"
    for candidate in tools_dir.rglob("tar2sqfs.exe"):
        return candidate

    print(f"[AppImage] Fetching squashfs-tools-ng index from {SQFS_INDEX_URL} ...")
    html = urllib.request.urlopen(SQFS_INDEX_URL, timeout=30).read().decode("utf-8", errors="ignore")
    matches = sorted(set(re.findall(r"squashfs-tools-ng-[0-9.]+-mingw64\.zip", html)))
    if not matches:
        raise RuntimeError("Could not find squashfs-tools-ng mingw64 zip on infraroot.at")
    latest_zip_name = matches[-1]
    zip_path = download_file(f"{SQFS_INDEX_URL}{latest_zip_name}", CACHE_DIR / latest_zip_name)

    tools_dir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path, "r") as zf:
        zf.extractall(tools_dir)

    for candidate in tools_dir.rglob("tar2sqfs.exe"):
        return candidate
    raise RuntimeError("tar2sqfs.exe not found after extracting squashfs-tools-ng")


def add_bytes(tf: tarfile.TarFile, name: str, data: bytes, mode: int) -> None:
    info = tarfile.TarInfo(name=name)
    info.size = len(data)
    info.mode = mode
    info.uid = 0
    info.gid = 0
    info.uname = "root"
    info.gname = "root"
    tf.addfile(info, io.BytesIO(data))


def add_symlink(tf: tarfile.TarFile, name: str, target: str) -> None:
    info = tarfile.TarInfo(name=name)
    info.type = tarfile.SYMTYPE
    info.linkname = target
    info.mode = 0o777
    info.uid = 0
    info.gid = 0
    tf.addfile(info)


def build_tar(tar_path: Path) -> None:
    print(f"[AppImage] Packing AppDir into {tar_path} ...")
    with tarfile.open(tar_path, "w") as tf:
        add_bytes(tf, "AppRun", APPRUN_SCRIPT.encode("utf-8"), 0o755)
        add_bytes(tf, "caredoc-desktop.desktop", DESKTOP_ENTRY.encode("utf-8"), 0o644)
        icon_bytes = ICON_PATH.read_bytes()
        add_bytes(tf, "caredoc-desktop.png", icon_bytes, 0o644)
        add_symlink(tf, ".DirIcon", "caredoc-desktop.png")

        for root, dirs, files in os.walk(LINUX_UNPACKED):
            rel_root = Path(root).relative_to(LINUX_UNPACKED)
            for d in sorted(dirs):
                rel = (rel_root / d).as_posix()
                info = tarfile.TarInfo(name=rel)
                info.type = tarfile.DIRTYPE
                info.mode = 0o755
                info.uid = 0
                info.gid = 0
                tf.addfile(info)

            for f in sorted(files):
                full_path = Path(root) / f
                rel = (rel_root / f).as_posix()
                info = tf.gettarinfo(str(full_path), arcname=rel)
                info.uid = 0
                info.gid = 0
                info.uname = "root"
                info.gname = "root"
                if f in EXECUTABLE_NAMES or f.endswith(".so") or ".so." in f:
                    info.mode = 0o755
                else:
                    info.mode = 0o644
                with open(full_path, "rb") as fp:
                    tf.addfile(info, fp)


def main() -> None:
    if not LINUX_UNPACKED.exists():
        raise SystemExit(f"Missing {LINUX_UNPACKED}. Run electron-builder --linux first.")

    runtime_path = download_file(RUNTIME_URL, CACHE_DIR / "runtime-x86_64")
    tar2sqfs = ensure_tar2sqfs()

    tar_path = CACHE_DIR / "caredoc-appdir.tar"
    sqfs_path = CACHE_DIR / "caredoc-appdir.sqfs"

    build_tar(tar_path)

    if sqfs_path.exists():
        sqfs_path.unlink()

    print(f"[AppImage] Creating SquashFS v4 image via {tar2sqfs.name} ...")
    with open(tar_path, "rb") as tar_in:
        subprocess.run(
            [str(tar2sqfs), "--compressor", "gzip", "--force", str(sqfs_path)],
            stdin=tar_in,
            check=True,
        )

    runtime_bytes = runtime_path.read_bytes()
    print(f"[AppImage] Combining type2-runtime ({len(runtime_bytes)} bytes) + SquashFS -> {OUTPUT_APPIMAGE}")
    OUTPUT_APPIMAGE.parent.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT_APPIMAGE, "wb") as out:
        out.write(runtime_bytes)
        with open(sqfs_path, "rb") as sq:
            while True:
                chunk = sq.read(1024 * 1024)
                if not chunk:
                    break
                out.write(chunk)

    # Verify headers: ELF + AI\x02 magic + SquashFS 'hsqs' at offset len(runtime_bytes)
    with open(OUTPUT_APPIMAGE, "rb") as chk:
        head = chk.read(16)
        chk.seek(len(runtime_bytes))
        sq_magic = chk.read(4)

    assert head[:4] == b"\x7fELF", f"Invalid ELF header: {head[:4]!r}"
    assert head[8:11] == b"AI\x02", f"Invalid AppImage Type-2 magic: {head[8:11]!r}"
    assert sq_magic == b"hsqs", f"Invalid SquashFS superblock magic: {sq_magic!r}"

    tar_path.unlink(missing_ok=True)
    sqfs_path.unlink(missing_ok=True)

    size_mb = OUTPUT_APPIMAGE.stat().st_size / (1024 * 1024)
    print(f"[AppImage] SUCCESS: {OUTPUT_APPIMAGE} ({size_mb:.2f} MB) — ELF + AI\\x02 + hsqs verified!")


if __name__ == "__main__":
    main()

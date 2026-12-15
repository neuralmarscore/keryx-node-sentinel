# Keryx Node Sentinel – Copyright (c) 2026 RaRan88 – MIT License (see LICENSE)
"""Builds the standalone program (no Python needed for the people who run it) with PyInstaller.
Usage:  pip install -r requirements.txt pyinstaller  &&  python build_exe.py
Result: dist/KeryxNodeSentinel/  (and KeryxNodeSentinel-<system>.zip next to it). Build on the system you build for:
Windows builds a Windows program, Linux a Linux program. GitHub Actions does both on every release (see .github/workflows)."""
import os
import platform
import shutil
import sys

import PyInstaller.__main__

HERE = os.path.dirname(os.path.abspath(__file__))
SEP = os.pathsep  # ';' on Windows, ':' elsewhere


def data(src: str, dest: str) -> str:
    return f"{os.path.join(HERE, src)}{SEP}{dest}"


PyInstaller.__main__.run([
    "--noconfirm", "--onedir", "--name", "KeryxNodeSentinel",
    "--distpath", os.path.join(HERE, "dist"), "--workpath", os.path.join(HERE, "build"), "--specpath", os.path.join(HERE, "build"),
    "--collect-all", "streamlit",
    "--copy-metadata", "streamlit", "--copy-metadata", "psutil", "--copy-metadata", "nvidia-ml-py", "--copy-metadata", "websocket-client",
    "--hidden-import", "psutil", "--hidden-import", "pynvml", "--hidden-import", "websocket",
    "--hidden-import", "sqlite3", "--hidden-import", "getpass", "--hidden-import", "zipfile",
    "--add-data", data("app.py", "."), "--add-data", data("assets", "assets"), "--add-data", data(".streamlit", ".streamlit"),
    os.path.join(HERE, "run_sentinel.py"),
])

system = {"Windows": "windows", "Linux": "linux", "Darwin": "macos"}.get(platform.system(), platform.system().lower())
out = os.path.join(HERE, "dist", "KeryxNodeSentinel")
shutil.copy(os.path.join(HERE, "README.md"), out)
if os.path.exists(os.path.join(HERE, "LICENSE")):   # MIT requires the notice to travel with copies
    shutil.copy(os.path.join(HERE, "LICENSE"), out)
# optional one-click setup for the local diagnosis AI (Ollama) – does not need Python
ai_script = "setup-ai.bat" if system == "windows" else "setup-ai.sh"
shutil.copy(os.path.join(HERE, ai_script), out)
archive = shutil.make_archive(os.path.join(HERE, f"KeryxNodeSentinel-{system}"), "zip", os.path.join(HERE, "dist"), "KeryxNodeSentinel")
print("Built:", archive)

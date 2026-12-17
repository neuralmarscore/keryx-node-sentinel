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


def app_version() -> str:
    import re
    with open(os.path.join(HERE, "sentinel", "core.py"), encoding="utf-8") as f:
        m = re.search(r'^APP_VERSION = "([\d.]+)"', f.read(), re.M)
    return m.group(1) if m else "0.0.0"


def version_file() -> str:
    """Windows file properties (name, version, publisher) shown under Properties -> Details."""
    v = (app_version().split(".") + ["0", "0", "0", "0"])[:4]
    nums, dot = ", ".join(v), ".".join(v)
    fields = {"CompanyName": "RaRan88", "FileDescription": "Keryx Node Sentinel - local dashboard for Keryx miners",
              "FileVersion": dot, "InternalName": "KeryxNodeSentinel", "LegalCopyright": "Copyright (c) 2026 RaRan88 - MIT License",
              "OriginalFilename": "KeryxNodeSentinel.exe", "ProductName": "Keryx Node Sentinel", "ProductVersion": dot}
    strings = ",\n".join(f"        StringStruct({k!r}, {val!r})" for k, val in fields.items())
    text = ("VSVersionInfo(\n"
            f"  ffi=FixedFileInfo(filevers=({nums}), prodvers=({nums}), mask=0x3f, flags=0x0, OS=0x40004, fileType=0x1, subtype=0x0, date=(0, 0)),\n"
            "  kids=[\n"
            "    StringFileInfo([StringTable('040904B0', [\n"
            f"{strings}])]),\n"
            "    VarFileInfo([VarStruct('Translation', [1033, 1200])])\n"
            "  ]\n"
            ")\n")
    path = os.path.join(HERE, "build", "version_info.txt")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    return path


EXTRA = ["--version-file", version_file()] if platform.system() == "Windows" else []

PyInstaller.__main__.run(EXTRA + [
    "--noconfirm", "--onedir", "--name", "KeryxNodeSentinel",
    "--distpath", os.path.join(HERE, "dist"), "--workpath", os.path.join(HERE, "build"), "--specpath", os.path.join(HERE, "build"),
    "--collect-all", "streamlit",
    "--copy-metadata", "streamlit", "--copy-metadata", "psutil", "--copy-metadata", "nvidia-ml-py", "--copy-metadata", "websocket-client",
    "--hidden-import", "psutil", "--hidden-import", "pynvml", "--hidden-import", "websocket",
    "--hidden-import", "segno", "--hidden-import", "cryptography", "--hidden-import", "sqlite3", "--hidden-import", "getpass", "--hidden-import", "zipfile",
    "--add-data", data("app.py", "."), "--add-data", data("i18n.py", "."), "--add-data", data("sentinel", "sentinel"), "--add-data", data("assets", "assets"), "--add-data", data(".streamlit", ".streamlit"),
    os.path.join(HERE, "run_sentinel.py"),
])

system = {"Windows": "windows", "Linux": "linux", "Darwin": "macos"}.get(platform.system(), platform.system().lower())
out = os.path.join(HERE, "dist", "KeryxNodeSentinel")
shutil.copy(os.path.join(HERE, "README.md"), out)
for doc in ("PRIVACY.md", "CODE_SIGNING_POLICY.md"):
    shutil.copy(os.path.join(HERE, doc), out)
if os.path.exists(os.path.join(HERE, "LICENSE")):   # MIT requires the notice to travel with copies
    shutil.copy(os.path.join(HERE, "LICENSE"), out)
# optional one-click setup for the local diagnosis AI (Ollama) – does not need Python
ai_script = "setup-ai.bat" if system == "windows" else "setup-ai.sh"
shutil.copy(os.path.join(HERE, ai_script), out)
archive = shutil.make_archive(os.path.join(HERE, f"KeryxNodeSentinel-{system}"), "zip", os.path.join(HERE, "dist"), "KeryxNodeSentinel")
# checksum next to the zip: the one-click update in the dashboard only installs a download that matches it
import hashlib  # noqa: E402
with open(archive, "rb") as f:
    digest = hashlib.sha256(f.read()).hexdigest()
with open(archive + ".sha256", "w", encoding="utf-8") as f:
    f.write(f"{digest}  {os.path.basename(archive)}\n")
print("Built:", archive, digest)

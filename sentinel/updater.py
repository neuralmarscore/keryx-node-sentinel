# Keryx Node Sentinel – Copyright (c) 2026 RaRan88 – MIT License (see LICENSE)
"""One-click update for the standalone program (Windows and Linux builds from GitHub Actions).

How it works:
1. Download the zip for this system from the latest GitHub release.
2. Check it against the signed checksum list of the release (SHA256SUMS + SHA256SUMS.sig, see sentinel/signing.py).
   The signature is made offline by the maintainer, so a hacked GitHub account alone cannot ship an update.
   A release without a valid signature, or a download that does not match, is refused and nothing changes.
3. Unpack it next to the program (folder _update/) and check that it really is a Keryx Node Sentinel build.
4. Start a tiny helper script, close the Sentinel, let the helper swap the program files and start the new version.

Settings, history (keryx_data.db) and everything else you put next to the program stay untouched:
only the program itself (the .exe / binary, _internal/ and the bundled docs) is replaced.
Running from source (python / streamlit run) is not updated automatically: use git pull or download the source."""
import hashlib
import os
import shutil
import subprocess
import sys
import threading
import time
import urllib.parse
import urllib.request
import zipfile

from sentinel import signing
from sentinel.core import HOME_DIR

APP_NAME = "KeryxNodeSentinel"
_ALLOWED_HOSTS = {"github.com", "api.github.com", "objects.githubusercontent.com", "release-assets.githubusercontent.com"}
_UPD_DIR = os.path.join(HOME_DIR, "_update")

# progress of a running update, read by the dashboard on every refresh
STATUS = {"state": "idle", "pct": 0, "error": "", "tag": ""}
_LOCK = threading.Lock()


def system_tag() -> str:
    if sys.platform.startswith("win"):
        return "windows"
    if sys.platform.startswith("linux"):
        return "linux"
    return ""


def can_self_update() -> bool:
    """Only the packaged program on Windows/Linux can replace itself."""
    return bool(getattr(sys, "frozen", False) and system_tag())


def asset_name() -> str:
    return f"{APP_NAME}-{system_tag()}.zip"


def _set(**kw) -> None:
    with _LOCK:
        STATUS.update(kw)


def _check_url(url: str) -> str:
    u = urllib.parse.urlparse(url)
    if u.scheme != "https" or u.hostname not in _ALLOWED_HOSTS:
        raise ValueError(f"unexpected download address: {u.hostname}")
    return url


class _SafeRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        _check_url(newurl)   # GitHub redirects downloads to its own file servers only
        return super().redirect_request(req, fp, code, msg, headers, newurl)


_OPENER = urllib.request.build_opener(_SafeRedirect)


def _get(url: str, timeout: int = 30, accept: str = "application/octet-stream"):
    req = urllib.request.Request(_check_url(url), headers={"User-Agent": "KeryxSentinel", "Accept": accept})
    return _OPENER.open(req, timeout=timeout)


def pick_asset(assets: list) -> tuple:
    """(download url, sha256 GitHub lists for it or None, url of SHA256SUMS, url of SHA256SUMS.sig) for this system."""
    name = asset_name()
    zip_url = gh_sha = sums_url = sig_url = None
    for a in assets or []:
        if a.get("name") == name:
            zip_url = a.get("url")
            dg = a.get("digest") or ""
            if dg.startswith("sha256:"):
                gh_sha = dg.split(":", 1)[1].lower()
        elif a.get("name") == signing.MANIFEST:
            sums_url = a.get("url")
        elif a.get("name") == signing.MANIFEST + ".sig":
            sig_url = a.get("url")
    return zip_url, gh_sha, sums_url, sig_url


def _fresh_assets(tag: str) -> list:
    import json
    from sentinel.sources import SENTINEL_REPO
    try:
        with _get(f"https://api.github.com/repos/{SENTINEL_REPO}/releases/tags/{urllib.parse.quote(tag)}",
                  accept="application/vnd.github+json") as r:
            d = json.loads(r.read().decode())
    except Exception:  # noqa: BLE001 – then the cached list is all we have
        return []
    return [{"name": x.get("name", ""), "url": x.get("browser_download_url", ""), "digest": x.get("digest") or ""}
            for x in d.get("assets") or [] if isinstance(x, dict)]


def signed_sha(tag: str, assets: list) -> tuple:
    """(download url, SHA-256) of this system's zip; the checksum comes from the release's signed SHA256SUMS.
    Raises if anything is off."""
    zip_url, gh_sha, sums_url, sig_url = pick_asset(assets)
    if not sums_url or not sig_url:      # the release list is cached for an hour: the signature may have come since
        assets = _fresh_assets(tag)
        zip_url, gh_sha, sums_url, sig_url = pick_asset(assets)
    if not zip_url:
        raise RuntimeError(f"the release {tag} has no {asset_name()}")
    if not sums_url or not sig_url:
        raise RuntimeError(f"the release {tag} is not signed (yet) – update stopped for safety, try again later")
    with _get(sums_url) as r:
        data = r.read(65536)
    with _get(sig_url) as r:
        sig = r.read(1024)
    version = tag[1:] if tag[:1] in "vV" else tag
    sha = signing.read_manifest(data, sig, version).get(asset_name())
    if not sha or len(sha) != 64:
        raise RuntimeError(f"the signed checksum list has no entry for {asset_name()}")
    if gh_sha and gh_sha != sha:
        raise RuntimeError("the file on GitHub is not the one that was signed – update stopped")
    return zip_url, sha


def _safe_extract(zf: zipfile.ZipFile, dest: str) -> None:
    root = os.path.realpath(dest)
    for m in zf.infolist():
        target = os.path.realpath(os.path.join(dest, m.filename))
        if not (target == root or target.startswith(root + os.sep)):
            raise ValueError(f"unsafe path in the zip: {m.filename}")
    zf.extractall(dest)
    if system_tag() == "linux":   # zipfile drops the executable bit
        for m in zf.infolist():
            mode = (m.external_attr >> 16) & 0o777
            if mode:
                os.chmod(os.path.join(dest, m.filename), mode)


def _download(tag: str, assets: list) -> str:
    """Downloads, checks and unpacks the new version. Returns the folder with the new program files."""
    zip_url, sha = signed_sha(tag, assets)
    shutil.rmtree(_UPD_DIR, ignore_errors=True)
    os.makedirs(_UPD_DIR, exist_ok=True)
    zpath = os.path.join(_UPD_DIR, asset_name())
    h = hashlib.sha256()
    with _get(zip_url, timeout=60) as r, open(zpath, "wb") as f:
        total = int(r.headers.get("Content-Length") or 0)
        done = 0
        while chunk := r.read(1 << 16):
            f.write(chunk)
            h.update(chunk)
            done += len(chunk)
            if total:
                _set(pct=min(99, int(done * 100 / total)))
    if h.hexdigest() != sha:
        os.remove(zpath)
        raise RuntimeError("checksum does not match – the download was deleted, nothing was changed")
    _set(state="unpacking", pct=100)
    new_root = os.path.join(_UPD_DIR, "new")
    with zipfile.ZipFile(zpath) as zf:
        _safe_extract(zf, new_root)
    os.remove(zpath)
    src = os.path.join(new_root, APP_NAME)
    exe = APP_NAME + (".exe" if system_tag() == "windows" else "")
    if not os.path.isfile(os.path.join(src, exe)):
        raise RuntimeError("the download does not contain the Sentinel program")
    return src


def _helper(src: str, app_dir: str) -> list:
    """Writes the swap script and returns the command that starts it."""
    pid = os.getpid()
    exe = os.path.join(app_dir, APP_NAME + (".exe" if system_tag() == "windows" else ""))
    if system_tag() == "windows":
        path = os.path.join(_UPD_DIR, "swap.cmd")
        script = (
            "@echo off\r\n"
            "title Keryx Node Sentinel update\r\n"
            "echo Updating Keryx Node Sentinel - please wait ...\r\n"
            ":wait\r\n"
            f'tasklist /FI "PID eq {pid}" 2>nul | find "{pid}" >nul && (ping -n 2 127.0.0.1 >nul & goto wait)\r\n'
            f'if exist "{app_dir}\\_internal" rmdir /s /q "{app_dir}\\_internal"\r\n'
            f'robocopy "{src}" "{app_dir}" /E /NFL /NDL /NJH /NJS /NP >nul\r\n'
            "set KERYX_UPDATED=1\r\n"
            f'start "" /D "{app_dir}" "{exe}"\r\n'
            f'rmdir /s /q "{os.path.dirname(src)}"\r\n'
            "exit\r\n")
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(script)
        return ["cmd", "/c", "start", "Keryx Node Sentinel update", "/min", "cmd", "/c", path]
    path = os.path.join(_UPD_DIR, "swap.sh")
    q = lambda p: "'" + p.replace("'", "'\\''") + "'"
    script = (
        "#!/bin/sh\n"
        f"while kill -0 {pid} 2>/dev/null; do sleep 1; done\n"
        f"rm -rf {q(os.path.join(app_dir, '_internal'))}\n"
        f"cp -a {q(src)}/. {q(app_dir)}/\n"
        f"rm -rf {q(os.path.dirname(src))}\n"
        f"cd {q(app_dir)} && KERYX_UPDATED=1 nohup {q(exe)} >/dev/null 2>&1 &\n")
    with open(path, "w", encoding="utf-8") as f:
        f.write(script)
    os.chmod(path, 0o755)
    return ["/bin/sh", path]


def _run(tag: str, assets: list) -> None:
    try:
        src = _download(tag, assets)
        _set(state="restarting")
        app_dir = os.path.dirname(sys.executable)
        cmd = _helper(src, app_dir)
        flags = 0
        if system_tag() == "windows":
            flags = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0) | getattr(subprocess, "DETACHED_PROCESS", 0)
        subprocess.Popen(cmd, cwd=_UPD_DIR, close_fds=True, creationflags=flags,
                         start_new_session=system_tag() != "windows",
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(4)        # let the dashboard show "restarting" once more
        os._exit(0)          # the helper waits for this process to end, then swaps the files
    except Exception as e:  # noqa: BLE001 – shown to the user, the old version keeps running
        shutil.rmtree(_UPD_DIR, ignore_errors=True)
        _set(state="error", error=str(e)[:300])


def start_update(tag: str, assets: list) -> bool:
    """Starts the update in the background. False if one is already running or this build cannot update itself."""
    if not can_self_update():
        return False
    with _LOCK:
        if STATUS["state"] in ("downloading", "unpacking", "restarting"):
            return False
        STATUS.update(state="downloading", pct=0, error="", tag=tag)
    threading.Thread(target=_run, args=(tag, assets), daemon=True, name="updater").start()
    return True


def status() -> dict:
    with _LOCK:
        return dict(STATUS)


def cleanup_leftovers() -> None:
    """Removes a half-finished _update folder from an earlier attempt (called at start-up)."""
    try:
        if STATUS["state"] == "idle" and os.path.isdir(_UPD_DIR) and time.time() - os.path.getmtime(_UPD_DIR) > 300:
            shutil.rmtree(_UPD_DIR, ignore_errors=True)
    except OSError:
        pass

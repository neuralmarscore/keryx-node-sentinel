# Keryx Node Sentinel – Copyright (c) 2026 raran88 – GPL-3.0-only (see LICENSE)
"""Starts Keryx Node Sentinel: the dashboard server, its own app-style window and the HTTPS gateway for phones. Runs until you
close this window. Used by start.bat, start.sh and the packaged program (no Python needed).
KERYX_BROWSER_TAB=1 opens a normal browser tab, KERYX_NO_WINDOW=1 opens nothing, KERYX_PORT changes the port."""
import os
import shutil
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser

PORT = int(os.getenv("KERYX_PORT", "8501"))
URL = f"http://localhost:{PORT}"


def home_dir() -> str:
    """Where settings and history are stored: next to the program."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


def find_app_browser():
    if os.getenv("KERYX_BROWSER_TAB") == "1":
        return None
    if sys.platform.startswith("win"):
        roots = [os.environ.get("ProgramFiles"), os.environ.get("ProgramFiles(x86)"), os.environ.get("LOCALAPPDATA")]
        for rel in (r"Microsoft\Edge\Application\msedge.exe", r"Google\Chrome\Application\chrome.exe"):
            for root in filter(None, roots):
                path = os.path.join(root, rel)
                if os.path.exists(path):
                    return path
        return None
    for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "microsoft-edge", "brave-browser"):
        path = shutil.which(name)
        if path:
            return path
    return None


def open_window():
    if os.environ.pop("KERYX_UPDATED", "") == "1":   # restarted by the one-click update: the open window reloads itself
        return
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    for _ in range(240):
        try:
            opener.open(f"{URL}/api/health", timeout=2).read()
            break
        except OSError:
            time.sleep(0.5)
    else:
        return
    browser = find_app_browser()
    if browser:
        subprocess.Popen([browser, f"--app={URL}", "--window-size=1500,950"],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        webbrowser.open(URL)


def main():
    os.environ.setdefault("KERYX_HOME", home_dir())
    print("Keryx Node Sentinel is starting - it opens in its own window.")
    print("Keep THIS window open; closing it stops the Sentinel (and the history recording and alerts).")
    from sentinel import lan_https
    from sentinel.web.server import serve
    if os.getenv("KERYX_NO_WINDOW") != "1":
        threading.Thread(target=open_window, daemon=True).start()
    lan_https.start_background()               # HTTPS for phones and other PCs in the home network (:8443)
    if not serve(port=PORT):
        print(f"Port {PORT} is in use. The Sentinel is probably already running: {URL}")
        time.sleep(5)                          # long enough to read it, and for the window of the running Sentinel to open
        sys.exit(1)


if __name__ == "__main__":
    main()

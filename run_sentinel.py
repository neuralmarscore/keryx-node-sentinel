# Keryx Node Sentinel – Copyright (c) 2026 RaRan88 – MIT License (see LICENSE)
"""Launcher for the packaged (no Python needed) version of Keryx Node Sentinel.
Starts the dashboard server, opens it in its own app-style window and keeps running until you close this window."""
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


def base_dir() -> str:
    """Folder with app.py, assets/ and .streamlit/ (inside the bundle when packaged)."""
    return getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))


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
    for _ in range(120):
        try:
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
            opener.open(f"{URL}/_stcore/health", timeout=2).read()
            break
        except Exception:
            time.sleep(1)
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
    app = os.path.join(base_dir(), "app.py")
    os.chdir(base_dir())                      # so .streamlit/config.toml is found
    print("Keryx Node Sentinel is starting - it opens in its own window.")
    print("Keep THIS window open; closing it stops the Sentinel (and the history recording and alerts).")
    threading.Thread(target=open_window, daemon=True).start()
    if base_dir() not in sys.path:
        sys.path.insert(0, base_dir())
    from sentinel import lan_https             # HTTPS for phones and other PCs in the home network (:8443)
    lan_https.start_background()
    from streamlit.web import cli
    sys.argv = ["streamlit", "run", app, "--server.headless", "true", "--server.port", str(PORT),
                "--global.developmentMode", "false", "--browser.gatherUsageStats", "false"]
    sys.exit(cli.main())


if __name__ == "__main__":
    main()

# Keryx Node Sentinel – Copyright (c) 2026 RaRan88 – MIT License (see LICENSE)
"""Starts the preview of the new dashboard:  python -m sentinel.web
KERYX_WEB_PORT changes the port, KERYX_NO_WINDOW=1 does not open a window, KERYX_BROWSER_TAB=1 opens a normal tab."""
import os
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser

import uvicorn

from sentinel.web.server import PORT, app

URL = f"http://localhost:{PORT}"


def _open_window():
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    for _ in range(60):
        try:
            opener.open(f"{URL}/api/health", timeout=2).read()
            break
        except OSError:
            time.sleep(0.5)
    else:
        return
    from run_sentinel import find_app_browser
    browser = find_app_browser()
    if browser:
        subprocess.Popen([browser, f"--app={URL}", "--window-size=1500,950"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        webbrowser.open(URL)


def main():
    print(f"Keryx Node Sentinel, preview of the new dashboard: {URL}  (Ctrl+C stops it)")
    if os.getenv("KERYX_NO_WINDOW") != "1":
        threading.Thread(target=_open_window, daemon=True).start()
    # only this PC, like the Streamlit app; phones will come in through the HTTPS gateway once the new page takes over
    uvicorn.run(app, host="127.0.0.1", port=PORT, log_level="warning", proxy_headers=False, server_header=False)


if __name__ == "__main__":
    sys.exit(main())

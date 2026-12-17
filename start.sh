#!/usr/bin/env bash
# Starts Keryx Node Sentinel (Linux/macOS). Usage: bash start.sh
# It opens in its own app-style window (Chrome/Chromium/Edge/Brave) if one is installed, otherwise in your default browser.
# KERYX_BROWSER_TAB=1 forces a normal browser tab.
cd "$(dirname "$0")" || exit 1
[ -d venv ] || python3 -m venv venv
. venv/bin/activate
pip install -q -r requirements.txt

URL="http://localhost:8501"
open_window() {
  for _ in $(seq 1 90); do
    python - "$URL/_stcore/health" <<'PY' 2>/dev/null && break
import sys, urllib.request
urllib.request.build_opener(urllib.request.ProxyHandler({})).open(sys.argv[1], timeout=2).read()
PY
    sleep 1
  done
  if [ "$KERYX_BROWSER_TAB" != "1" ]; then
    for b in google-chrome google-chrome-stable chromium chromium-browser microsoft-edge brave-browser; do
      if command -v "$b" >/dev/null 2>&1; then "$b" --app="$URL" --window-size=1500,950 >/dev/null 2>&1 & return; fi
    done
  fi
  if command -v xdg-open >/dev/null 2>&1; then xdg-open "$URL" >/dev/null 2>&1 &
  elif command -v open >/dev/null 2>&1; then open "$URL" >/dev/null 2>&1 &
  fi
}
open_window &
# HTTPS gateway for phones and other PCs in the home network (https://<this PC>:8443)
( while true; do python -m sentinel.lan_https; sleep 10; done ) &
exec python -m streamlit run app.py --server.headless true --server.port 8501

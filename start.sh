#!/usr/bin/env bash
# Starts Keryx Node Sentinel (Linux/macOS). Usage: bash start.sh
# It opens in its own app-style window (Chrome/Chromium/Edge/Brave) if one is installed, otherwise in your default browser.
# KERYX_BROWSER_TAB=1 forces a normal browser tab.
cd "$(dirname "$0")" || exit 1
[ -d venv ] || python3 -m venv venv
. venv/bin/activate
pip install -q -r requirements.txt
exec python run_sentinel.py

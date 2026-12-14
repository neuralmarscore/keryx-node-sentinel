#!/usr/bin/env bash
# Starts Keryx Node Sentinel (Linux/macOS). Usage: bash start.sh
cd "$(dirname "$0")" || exit 1
[ -d venv ] || python3 -m venv venv
. venv/bin/activate
pip install -q -r requirements.txt
exec python -m streamlit run app.py

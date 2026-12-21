#!/usr/bin/env bash
# Preview of the new dashboard (FastAPI). Runs next to the normal Sentinel, saves nothing. Usage: bash start-preview.sh
cd "$(dirname "$0")" || exit 1
[ -d venv ] || python3 -m venv venv
. venv/bin/activate
pip install -q -r requirements.txt -r requirements-web.txt
exec python -m sentinel.web

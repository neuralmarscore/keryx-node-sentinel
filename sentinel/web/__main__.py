# Keryx Node Sentinel – Copyright (c) 2026 raran88 – GPL-3.0-only (see LICENSE)
"""python -m sentinel.web runs only the dashboard server, without a window and without the HTTPS gateway for phones."""
import sys

from sentinel.web.server import PORT, serve

print(f"Keryx Node Sentinel: http://localhost:{PORT}  (Ctrl+C stops it)")
if not serve():
    sys.exit(f"Port {PORT} is in use. Is the Sentinel already running?")

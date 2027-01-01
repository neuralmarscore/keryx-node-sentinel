# Keryx Node Sentinel – Copyright (c) 2026 raran88 – GPL-3.0-only (see LICENSE)
"""See __init__.py: starts the new dashboard."""
import sys

from sentinel.web.server import PORT, serve


def option(name: str, default: str) -> str:
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv[:-1] else default


if __name__ == "__main__":
    port = int(option("--server.port", str(PORT)))
    if not serve(option("--server.address", "127.0.0.1"), port):
        sys.exit(f"Port {port} is in use. Is the Sentinel already running?")

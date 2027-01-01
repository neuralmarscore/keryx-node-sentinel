# Keryx Node Sentinel – Copyright (c) 2026 raran88 – GPL-3.0-only (see LICENSE)
"""Diagnostics for the JSON wRPC connection to the Keryx node.
Start:  python wrpc_test.py            (or: python wrpc_test.py ws://127.0.0.1:24110)
Please send back the complete output."""
import json
import sys
import time

try:
    import websocket
except ImportError:
    sys.exit("Missing: python -m pip install websocket-client")

URL = sys.argv[1] if len(sys.argv) > 1 else "ws://127.0.0.1:24110"
ADDR = "keryx:DEINE_ADRESSE_HIER"
print("websocket-client", getattr(websocket, "__version__", "?"), "->", URL, "\n")


def attempt(title, messages, suppress_origin=False, wait=3.0):
    print(f"=== {title}")
    try:
        ws = websocket.create_connection(URL, timeout=5, suppress_origin=suppress_origin)
        ws.settimeout(1)
    except Exception as e:
        print(f"  Connection failed: {type(e).__name__}: {e}\n")
        return
    print("  connected")
    try:
        for m in messages:
            txt = m if isinstance(m, str) else json.dumps(m)
            print("  >>", txt[:150])
            ws.send(txt)
        end = time.time() + wait
        got = 0
        while time.time() < end:
            try:
                r = ws.recv()
                got += 1
                print("  <<", str(r)[:300])
            except websocket.WebSocketTimeoutException:
                continue
        if not got:
            print("  (no response)")
    except Exception as e:
        print(f"  ABORTED: {type(e).__name__}: {e}")
    finally:
        try:
            ws.close()
        except Exception:
            pass
    print()


dag = {"id": 1, "method": "getBlockDagInfo", "params": {}}
attempt("A: getBlockDagInfo (params {})", [dag])
attempt("B: getBlockDagInfo without params", [{"id": 1, "method": "getBlockDagInfo"}])
attempt("C: getBlockDagInfo without Origin header", [dag], suppress_origin=True)
attempt("D: JSON-RPC 2.0 style", [{"jsonrpc": "2.0", "id": 1, "method": "getBlockDagInfo", "params": {}}])
attempt("E: subscription subscribeVirtualDaaScoreChanged", [{"id": 2, "method": "subscribeVirtualDaaScoreChanged", "params": {}}], wait=5)
attempt("F: subscription notifyVirtualDaaScoreChanged (start)",
        [{"id": 2, "method": "notifyVirtualDaaScoreChanged", "params": {"command": "Start"}}], wait=5)
attempt("G: getBalanceByAddress", [{"id": 3, "method": "getBalanceByAddress", "params": {"address": ADDR}}])
print("Done.")

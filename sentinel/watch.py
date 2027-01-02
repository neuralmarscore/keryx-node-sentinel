# Keryx Node Sentinel – Copyright (c) 2026 raran88 – GPL-3.0-only (see LICENSE)
"""Guardian Watch: shows what the Chain Review Guardian reports about the Keryx network, and what the own node sees.

The Guardian leaves a small signed message on a public notice board (a topic of the free service ntfy), the Sentinel reads it there. So nobody
ever reaches the Guardian. Anybody can write on that board, that is why only a signature of a known key counts. An old message counts as no signal,
and one that is older than the last one is refused. So nobody can invent "all quiet". Nothing about this PC is sent.
Sending what the own node sees ("Help with my node") is a second, separate thing. It is off until the user switches it on."""
import json
import logging
import os
import threading
import time
import urllib.request
from collections import deque

from sentinel import core, sources
from sentinel.core import T
from sentinel.signing import ed25519_verify

try:
    import websocket
except ImportError:
    websocket = None

# The two public notice boards: the signal of the Guardian / the reports of helping nodes. Empty: Guardian Watch asks nobody and appears nowhere.
BOARD, REPORTS = "https://ntfy.sh/raran88-mini-guardian-signal", "https://ntfy.sh/raran88-mini-guardian-reports"
KEYS = ("786ee09f1a05849b6be55480529724bc30dbff727b045f3eebdb16cd4f2c64c4", "56436c1333f7c7efd0ed01cf3863f5581bd90ee716a8608c93c848984039753d")       # public keys (hex) of the Guardians whose signal counts
KEY_FILE = os.path.join(core.HOME_DIR, "watch_helper.key")

PURPOSE, REPORT = b"keryx-guardian/signal/v1\0", b"mini-guardian/report/v1\0"
EVERY, OLD, MAX_BODY, MOST = 60, 1500, 1_000_000, 200      # seconds between two looks / until a signal counts as none (it comes every 10 minutes and at every change) / bytes / messages looked at
BEAT, GAP, DAILY, MANY = 600, 60, 200, 10       # helping: seconds between two reports / after a special one / reports a day / blocks taken back that are worth a special one
GROUPS = ("reorg", "coins", "split", "blocks", "hashrate", "pool", "exchange", "pages", "alike")
STATES = ("ok", "wait", "pause", "unknown")
MEMORY = 900                          # blocks taken back count for 15 minutes
REORG, LAG, PEERS = 50, 900, 2        # own node: chain blocks taken back / DAA score behind the live stream (10 per second) / outgoing connections
POOL, MIN_BLOCKS = 40, 2000           # own pool: percent of all blocks of the last hour; fewer blocks say nothing about shares
ALERT = {"wait": "Guardian Watch: wait with larger KRX payments until it is quiet again.",
         "pause": "Guardian Watch: possible attack on the Keryx network. Do not accept larger KRX payments right now. Your miner can keep running."}

_lock, _wake = threading.Lock(), threading.Event()
_state = {"on": False}


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


OPEN, HEADERS = urllib.request.build_opener(_NoRedirect).open, {"User-Agent": "KeryxSentinel"}


def check(raw: bytes, newest: int, now: float) -> dict:
    """{"state", "time", "watch"} of a good signal, {"state": "none"} for everything else."""
    try:
        a = json.loads(raw)
        text, key = a["raw"].encode("ascii"), str(a["key"])
        if key not in KEYS or not ed25519_verify(bytes.fromhex(key), PURPOSE + text, bytes.fromhex(a["sig"])):
            return {"state": "none", "why": "fake"}
        b = json.loads(text)
        at, signal = int(b["time"]), b["signal"]
        if b["v"] != 1 or b["network"] != "mainnet" or signal not in STATES:
            return {"state": "none", "why": "unreadable"}
        if at < newest or not -OLD < now - at < OLD:
            return {"state": "none", "why": "old"}
        watch = {k: v for k, v in b["watch"].items() if k in GROUPS and v in (0, 1, 2, 3)}
        state = "none" if signal == "unknown" else "notice" if signal == "ok" and any(watch.values()) else signal
        return {"state": state, "time": at, "watch": watch}
    except (ValueError, KeyError, TypeError, AttributeError, RecursionError):
        return {"state": "none", "why": "unreadable"}


def newest_of(raw: bytes, newest: int, now: float) -> dict:
    """The newest good signal among the messages of the board, one line each."""
    best = {"state": "none", "why": "offline"}
    for line in raw.splitlines()[-MOST:]:
        try:
            m = json.loads(line)
            got = check(m["message"].encode(), newest, now) if m["event"] == "message" else {}
        except (ValueError, KeyError, TypeError, AttributeError, RecursionError):
            continue
        if got.get("time", -1) >= best.get("time", 0):
            best = got
    return best


def fetch(newest: int) -> dict:
    try:
        with OPEN(urllib.request.Request(f"{BOARD}/json?poll=1&since={OLD}s", headers=HEADERS), timeout=10) as r:
            return newest_of(r.read(MAX_BODY), newest, time.time())
    except (OSError, ValueError):
        return {"state": "none", "why": "offline"}


class Node:
    """A second, own connection to the node of this PC. It only asks and never changes anything."""

    def __init__(self):
        self.ws, self.url, self.rid, self.sink, self.reorgs = None, None, 0, None, deque()

    def close(self):
        ws, self.ws = self.ws, None
        if ws:
            try:
                ws.close()
            except Exception:
                pass

    def ask(self, method: str, params: dict | None = None) -> dict:
        self.rid += 1
        self.ws.send(json.dumps({"id": self.rid, "method": method, "params": params or {}}))
        for _ in range(50):
            msg = json.loads(self.ws.recv())
            if isinstance(msg, dict) and msg.get("id") == self.rid:
                if msg.get("error"):
                    raise ValueError(str(msg["error"])[:200])
                return msg.get("params") or msg.get("result") or {}
        raise ValueError("no answer")

    def look(self, url: str, now: float) -> dict:
        """{"daa", "taken_back", "peers"} of a synchronised node of the main network, {} if nothing can be said."""
        if url != self.url:
            self.close()
            self.url, self.sink = url, None
            self.reorgs.clear()
        try:
            if self.ws is None:
                self.ws = websocket.create_connection(url, timeout=5, skip_utf8_validation=True)   # recv() checks the text anyway, and much faster
            info = self.ask("getServerInfo")
            if info.get("isSynced") is not True or info.get("networkId") != "mainnet":
                self.sink = None
                return {}
            dag = self.ask("getBlockDagInfo")
            sink, before = str(dag["sink"]), self.sink
            self.sink = sink
            if before and before != sink:
                try:
                    gone = self.ask("getVirtualChainFromBlock", {"startHash": before, "includeAcceptedTransactionIds": False, "minConfirmationCount": None})
                    if gone["removedChainBlockHashes"]:
                        self.reorgs.append((now, len(gone["removedChainBlockHashes"])))
                except (ValueError, KeyError, TypeError):      # the old tip is unknown after a long pause: start again from here
                    pass
            while self.reorgs and now - self.reorgs[0][0] > MEMORY:
                self.reorgs.popleft()
            peers = self.ask("getConnectedPeerInfo").get("peerInfo") or []
            return {"daa": int(dag["virtualDaaScore"]), "taken_back": max((d for _, d in self.reorgs), default=0), "peers": sum(p.get("is_outbound") is True for p in peers)}
        except Exception as e:
            logging.getLogger("sentinel.watch").info("own node: %s", type(e).__name__)
            self.close()
            return {}


def own(node: dict, live_daa: int, share: int | None) -> list:
    """What this PC checks itself: [name, value, in order?]."""
    out = []
    if node:
        behind = max(0, live_daa - node["daa"]) if live_daa else None
        out += [["reorg", node["taken_back"], node["taken_back"] < REORG], ["peers", node["peers"], node["peers"] >= PEERS]]
        if behind is not None:
            out.append(["lag", behind, behind < LAG])
    if share is not None:
        out.append(["pool", share, share < POOL])
    return out


def pool_share(miners: list, pool: str | None) -> int | None:
    return round(100 * miners.count(pool) / len(miners)) if pool and len(miners) >= MIN_BLOCKS else None


def report(node: dict, now: float) -> str:
    """Exactly what "Help with my node" says, nothing else: no wallet, no name, nothing about this PC."""
    return json.dumps({"v": 1, "network": "mainnet", "time": int(now), "daa": node["daa"], "taken_back": node["taken_back"]}, sort_keys=True, separators=(",", ":")) if node else ""


def _helper_key():
    """The random key of this helper. It is made at the first report and never leaves this PC. The Guardian needs it to count every helper only once."""
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    try:
        with open(KEY_FILE, encoding="ascii") as f:
            return Ed25519PrivateKey.from_private_bytes(bytes.fromhex(f.read().strip()))
    except (OSError, ValueError):                  # none yet, or damaged: then the Guardian gets to know this helper anew
        key = Ed25519PrivateKey.generate()
        with os.fdopen(os.open(KEY_FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="ascii") as f:
            f.write(key.private_bytes_raw().hex())
        return key


def _send(body: bytes) -> bool:
    try:
        with OPEN(urllib.request.Request(REPORTS, data=body, headers={**HEADERS, "Content-Type": "text/plain"}), timeout=8) as r:
            return r.status == 200
    except (OSError, ValueError):
        return False


class Helper:
    """Every 10 minutes one signed report, and one more when many blocks are taken back."""

    def __init__(self):
        self.tried, self.back, self.times, self.ok = 0.0, 0, [], None

    def round(self, node: dict, now: float) -> bool | None:
        """Did the last report arrive? None: there is nothing to say."""
        if not node:
            self.ok = None
            return None
        self.times = [t for t in self.times if 0 <= now - t < 86400]
        special = node["taken_back"] >= MANY and node["taken_back"] > self.back and len(self.times) < DAILY
        if 0 <= now - self.tried < (GAP if special or self.ok is False else BEAT):
            return self.ok
        self.tried, key, raw = now, _helper_key(), report(node, now)
        self.times.append(now)
        self.ok = _send(json.dumps({"raw": raw, "key": key.public_key().public_bytes_raw().hex(), "sig": key.sign(REPORT + raw.encode()).hex()}).encode())
        if self.ok:
            self.back = node["taken_back"]
        return self.ok


class Watch:
    def __init__(self):
        self.node, self.newest, self.signal, self.helper = Node(), 0, {"state": "none", "why": "offline"}, Helper()

    def round(self, now: float):
        global _state
        s = core.load_state()
        if not BOARD or not core.ONLINE["watch"]:
            self.node.close()
            with _lock:
                _state = {"on": False}
            return
        new = fetch(self.newest)
        if new.get("time") or not self.signal.get("time"):      # no new one: the last one counts until it is too old, see last()
            self.signal = new
        self.newest = max(self.newest, new.get("time", 0))
        node = {} if s.get("no_node", False) or not websocket else self.node.look(s.get("node_ws") or sources.NODE_WS_URL, now)
        feed = sources.start_feed()
        live = feed.snapshot()
        pool = sources.address_to_pubkey_hex(s.get("pool_addr") or "") if s.get("mode") == "Pool" else None
        share = bool(REPORTS) and s.get("watch_share") is True
        sent = self.helper.round(node, now) if share else None
        with _lock:
            _state = {"on": True, **self.signal, "checked": now, "own": own(node, live["daa"] if live["connected"] else 0, pool_share(feed.miners(now), pool)),
                      "ack": bool(s.get("watch_ack")), "can_share": bool(REPORTS), "share": share, "sent": sent, "report": report(node, now)}


def last() -> dict:
    with _lock:
        s = dict(_state)
    if s.get("on") and s.get("time") and time.time() - s["time"] >= OLD:       # the PC slept: an old "all quiet" says nothing
        s.update(state="none", why="old")
    if s.get("time"):
        s["age"] = max(0, round(time.time() - s["time"]))
    return s


def offer() -> dict:
    """For the settings: is there a Guardian Watch, can one help with the own node, and what would be sent."""
    return {"on": bool(BOARD), "share": bool(REPORTS), "report": last().get("report") or None}


def problems() -> list:
    """For the alert channels. The two states have their own key, so a change from "wait" to "pause" is told at once."""
    s = last()
    return [(f"watch:{s['state']}", T(ALERT[s["state"]]))] if s.get("state") in ALERT and core.load_state().get("watch_alert", True) else []


def soon():
    """After a change of the settings: look now instead of at the next round."""
    _wake.set()


def _loop():
    watch = Watch()
    while True:
        try:
            watch.round(time.time())
        except Exception:
            logging.getLogger("sentinel.watch").exception("Guardian Watch failed")
        _wake.wait(EVERY)
        _wake.clear()


def start():
    threading.Thread(target=_loop, daemon=True, name="watch").start()

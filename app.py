# Keryx Node Sentinel – Copyright (c) 2026 RaRan88 – MIT License (see LICENSE)
"""Keryx Node Sentinel – dashboard for miners & nodes.

Start:  streamlit run app.py
Requires: streamlit>=1.37, psutil, nvidia-ml-py (pynvml), websocket-client
"""
import base64
import html as htmlmod
import json
import math
import getpass
import hashlib
import io
import os
import platform
import re
import socket
import sys
import sqlite3
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import psutil
import streamlit as st
import streamlit.components.v1 as components

try:
    import websocket  # pip install websocket-client
except ImportError:
    websocket = None

try:
    import pynvml
except ImportError:  # also runs without the NVIDIA library
    pynvml = None

# --- 1. SEITEN-KONFIGURATION ---
st.set_page_config(page_title="Keryx Node Sentinel", page_icon="🛡️",
                   layout="wide", initial_sidebar_state="collapsed")

# --- 2. CONFIGURATION (overridable via environment variables) ---
WALLET_ADDRESS = os.getenv(
    "KERYX_WALLET",
    "keryx:DEINE_ADRESSE_HIER",
)
# Exchange ticker endpoint (adjust the symbol if needed)
PAPRIKA_URL = os.getenv("KERYX_PAPRIKA_URL", "https://api.coinpaprika.com/v1/tickers/krx-keryx")  # Hauptquelle
PROVIDERS_URL = os.getenv("KERYX_PROVIDERS_URL", "https://keryx-labs.com/api/v1/ai/providers")  # public, read-only
PRICE_URL = os.getenv("KERYX_PRICE_URL", "https://api.nonkyc.io/api/v2/ticker/KRX_USDT")  # Reserve
FX_URL = os.getenv("KERYX_FX_URL", "https://api.frankfurter.dev/v1/latest?base=USD&symbols={code}")
# Explorer REST API for the wallet. {address} is substituted (URL-encoded).
WALLET_API_URL = os.getenv(
    "KERYX_WALLET_API",
    "https://keryx-labs.com/api/v1/addresses/{address}/balance",
)
# Miner holder reward (bracket, holding ratio, 24 h income) of an address, same explorer API
HOLDER_API_URL = os.getenv("KERYX_HOLDER_API", "https://keryx-labs.com/api/v1/addresses/{address}/holder-reward")
SERVICE_API_URL = os.getenv("KERYX_SERVICE_API", "https://keryx-labs.com/api/v1/addresses/{address}/service-strikes")
SERVED_API_URL = os.getenv("KERYX_SERVED_API", "https://keryx-labs.com/api/v1/addresses/{address}/inferences-served")
# Balance unit: "auto" (heuristic), "sompi" (÷1e8) or "coins"
BALANCE_UNIT = os.getenv("KERYX_BALANCE_UNIT", "auto").lower()

DEFAULT_GOAL = 2_000_000
DEFAULT_REWARD = 2.2283
REFRESH_SEK = 3
LOG_TAIL_BYTES = 120 * 1024
FALLBACK_KRX_USD = 0.00041
FALLBACK_FX = {"USD": 1.0, "EUR": 0.94, "GBP": 0.79}  # units of currency per 1 USD (only used if the live rate is unavailable)
CURRENCIES = {"USD": "$", "EUR": "€", "GBP": "£"}


# --- AI inference price draft (from the Keryx Discord, 2026-12-13) ---
# USD per request incl. response. Draft, not an official tariff!
INFERENCE_REF_KRX_USD = 0.000514
INFERENCE_CONTEXTS = ["1K", "8K", "16K", "32K", "64K"]
INFERENCE_USD = {
    "T0": [0.000005, 0.00004, 0.00008, 0.00016, 0.00032],
    "T1": [0.000008, 0.00006, 0.00013, 0.00026, 0.00051],
    "T2": [0.00001, 0.00008, 0.00016, 0.00032, 0.00064],
    "T3": [0.000013, 0.0001, 0.00021, 0.00042, 0.00083],
    "T4": [0.000016, 0.00013, 0.00026, 0.00051, 0.00102],
    "T5": [0.000019, 0.00015, 0.0003, 0.00061, 0.00122],
    "T6": [0.000022, 0.00018, 0.00035, 0.0007, 0.00141],
    "T7": [0.000025, 0.0002, 0.0004, 0.0008, 0.0016],
}


# --- GPU tiers per keryx-labs.com (tier, miner flag, model, VRAM GB, tier reward %, minimum price KRX) ---
# Minimum price = current fixed price per request per the website, plus 0.3 KRX network fee.
INFERENCE_TIERS = [
    ("T0", "--very-light", "Kev-4B", 8, 45, 0.5),
    ("T1", "--light", "GLiDE-9B", 12, 60, 1.0),
    ("T2", "(default)", "Gemma-4-26B-A4B", 16, 75, 1.5),
    ("T3", "--high", "Inkling-2-Mini", 24, 85, 2.0),
    ("T4", "--very-high", "Qwen3.8-27B TURBO", 32, 95, 2.5),
    ("T5", "--ultra", "Ling-3.2-air", 80, 250, 2.75),
    ("T6", "--very-ultra", "GLM-5.3-Flash", 96, 280, 3.0),
    ("T7", "--max", "DeepSeek-V4.1-Flash", 141, 540, 4.0),
]
TIER_INFO = {t[0]: t for t in INFERENCE_TIERS}

# --- LANGUAGE: every visible text goes through T(); translations live in i18n.py (English is the source) ---
try:
    if os.path.dirname(os.path.abspath(__file__)) not in sys.path:   # i18n.py sits next to app.py (also in the .exe)
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from i18n import LANGS, TR
except ImportError:   # i18n.py missing -> English only
    LANGS, TR = {"en": "English"}, {}


def _default_lang() -> str:
    import locale
    try:
        code = (locale.getlocale()[0] or os.getenv("LANG", "") or "").lower()
    except Exception:
        code = ""
    for k in ("de", "ru", "zh"):
        if code.startswith(k) or code.startswith({"de": "german", "ru": "russian", "zh": "chinese"}[k]):
            return k
    return "en"


LANG = "en"
_I18N_MISS = os.environ.get("KERYX_I18N_MISS", "")


def T(text: str, **kw) -> str:
    """Translated text (falls back to English). Placeholders like {n} are filled after translating."""
    out = text
    if LANG != "en" and text:
        out = TR.get(text, {}).get(LANG) or text
        if _I18N_MISS and text not in TR:   # developer aid: KERYX_I18N_MISS=file lists untranslated texts
            with open(_I18N_MISS, "a", encoding="utf-8") as f:
                f.write(repr(text) + "\n")
    return out.format(**kw) if kw else out


# Online lookups the Sentinel makes on its own (see PRIVACY.md). Each can be switched off in the start menu;
# KERYX_OFFLINE=1 switches all of them off. Connections you configure yourself (pool, webhook, AI) are not listed here.
_OFF = os.getenv("KERYX_OFFLINE", "") == "1"
ONLINE = {"price": not _OFF, "keryx": not _OFF, "wallet": not _OFF, "updates": not _OFF}


# --- 3. HILFSFUNKTIONEN (API) ---
def api_call(url: str, timeout: int = 3):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode())
    except Exception:
        return None


@st.cache_data(ttl=60, show_spinner=False)
def fetch_krx_quote(on: bool = True):
    """(price_usd, source, change_24h_%) – CoinPaprika first, then nonkyc. Cached for 60 s. on=False: no lookup."""
    if not on:
        return None, None, None
    d = api_call(PAPRIKA_URL)
    try:
        v = float(d["quotes"]["USD"]["price"])
        if v > 0:
            try:
                ch = float(d["quotes"]["USD"].get("percent_change_24h"))
            except (TypeError, ValueError):
                ch = None
            return v, "CoinPaprika", ch
    except (TypeError, KeyError, ValueError):
        pass
    v, ok = _fetch_nonkyc()
    return (v, "nonkyc", None) if ok else (None, None, None)


def fetch_krx_usd():
    """Returns (price, ok)."""
    v, src, _ = fetch_krx_quote(ONLINE["price"])
    return v, bool(src)


def _fetch_nonkyc():
    d = api_call(PRICE_URL)
    if isinstance(d, list) and d:
        d = d[0]
    if isinstance(d, dict):
        for key in ("last_price", "lastPrice", "last"):
            try:
                v = float(d[key])
                if v > 0:
                    return v, True
            except (KeyError, TypeError, ValueError):
                continue
    return None, False


@st.cache_data(ttl=60, show_spinner=False)
def fetch_providers(on: bool = True):
    """AI providers currently online per tier (public endpoint, read-only). Returns dict or None."""
    if not on:
        return None
    d = api_call(PROVIDERS_URL, timeout=5)
    try:
        cohort = d["cohort"]
        tiers = {}
        for e in cohort:
            t = tiers.setdefault(int(e["tier"]), {"model": str(e.get("model", "")), "slots": 0, "ids": []})
            t["slots"] += 1
            if e["identity"] not in t["ids"]:
                t["ids"].append(e["identity"])
        return {"daa": d.get("virtual_daa_score"), "window_daa": d.get("window_daa"),
                "slots": len(cohort), "miners": len({e["identity"] for e in cohort}),
                "tiers": {k: {"model": v["model"], "slots": v["slots"], "miners": len(v["ids"])} for k, v in tiers.items()}}
    except (TypeError, KeyError, ValueError):
        return None


@st.cache_data(ttl=3600, show_spinner=False)
def fetch_fx_rate(code: str, on: bool = True):
    """Units of `code` per 1 USD."""
    if code == "USD":
        return 1.0, True
    if not on:
        return None, False
    d = api_call(FX_URL.replace("{code}", code))
    try:
        return float(d["rates"][code]), True
    except (TypeError, KeyError, ValueError):
        return None, False


@st.cache_data(ttl=30, show_spinner=False)
def fetch_wallet_balance(address: str, on: bool = True):
    """Returns (balance | None, info). info explains errors or shows the raw response."""
    if not on:
        return None, "Online wallet lookup is switched off (start menu → Privacy). The balance comes from your node."
    if not WALLET_API_URL:
        return None, "No wallet API configured."
    url = WALLET_API_URL.replace("{address}", urllib.parse.quote(address, safe=""))
    try:
        req = urllib.request.Request(url, headers={
            "User-Agent": "Mozilla/5.0", "Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=5) as r:
            raw = r.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        return None, f"HTTP {e.code} {e.reason} – {url}"
    except Exception as e:
        return None, f"{type(e).__name__}: {e} – {url}"
    try:
        d = json.loads(raw)
    except ValueError:
        return None, f"No JSON response: {raw[:200]!r}"
    if isinstance(d, dict) and isinstance(d.get("data"), dict):
        d = d["data"]
    if not isinstance(d, dict):
        return None, f"Unexpected format: {raw[:200]}"
    for key in ("balance", "availableBalance", "total"):
        try:
            bal = float(d[key])
            break
        except (KeyError, TypeError, ValueError):
            continue
    else:
        return None, f"No balance field found. Response: {raw[:200]}"
    if BALANCE_UNIT == "sompi" or (BALANCE_UNIT == "auto" and bal >= 1e10):
        bal /= 1e8
    return bal, f"OK (raw value: {d.get(key)})"


@st.cache_data(ttl=120, show_spinner=False)
def fetch_holder_reward(address: str, on: bool = True):
    """Miner holder reward from the explorer: dict (KRX values already converted) or None. Never raises."""
    if not on or not address or not HOLDER_API_URL:
        return None
    url = HOLDER_API_URL.replace("{address}", urllib.parse.quote(address, safe=""))
    d = api_call(url, timeout=5)
    if not isinstance(d, dict) or "bracket_bps" not in d:
        return None

    def krx(v):
        try:
            return float(v) / 1e8
        except (TypeError, ValueError):
            return None
    inc = d.get("income") if isinstance(d.get("income"), dict) else {}
    nxt = d.get("next_bracket") if isinstance(d.get("next_bracket"), dict) else None
    try:
        return {
            "is_miner": bool(d.get("is_miner")), "pct": float(d.get("bracket_bps") or 0) / 100,
            "ratio": float(d.get("ratio") or 0), "full_ratio": float(d.get("full_bracket_ratio") or 120),
            "production": krx(d.get("production_24h_sompi")), "counted": krx(d.get("production_effective_sompi")),
            "probation": bool(d.get("ratio_probation")), "full_balance": krx(d.get("full_bracket_balance_sompi")),
            "next_pct": float(nxt["bps"]) / 100 if nxt and nxt.get("bps") is not None else None,
            "next_need": krx(nxt.get("need_sompi")) if nxt else None,
            "income": {"base": krx(inc.get("base_sompi")), "paid": krx(inc.get("paid_sompi")),
                       "escrow": krx(inc.get("escrow_sompi")), "burned": krx(inc.get("burned_sompi")),
                       "inference": krx(inc.get("inference_sompi")), "blocks": inc.get("chain_blocks")} if inc else None,
        }
    except (TypeError, ValueError, KeyError):
        return None


@st.cache_data(ttl=120, show_spinner=False)
def fetch_service_status(address: str, on: bool = True):
    """Inference service standing (strikes, misses, burns) and answered requests of a miner address, or None."""
    if not on or not address:
        return None
    q = urllib.parse.quote(address, safe="")
    st_ = api_call(SERVICE_API_URL.replace("{address}", q), timeout=5) if SERVICE_API_URL else None
    sv = api_call(SERVED_API_URL.replace("{address}", q), timeout=5) if SERVED_API_URL else None
    st_ = st_ if isinstance(st_, dict) and "consecutive_misses" in st_ else None
    sv = sv if isinstance(sv, dict) and ("served" in sv or "answered" in sv) else None
    if not st_ and not sv:
        return None
    res = {"is_miner": bool((st_ or {}).get("is_miner")) or bool(sv), "answered": None, "paid": None,
           "standing": None, "misses": None, "strikes": None, "burns": 0, "burned": 0.0, "suspended_until": None,
           "last_strike": None, "daa": None}
    try:
        if sv:
            res["paid"] = int(sv.get("served") or 0)
            res["answered"] = int(sv["answered"]) if sv.get("answered") is not None else res["paid"]
        if st_:
            burns = st_.get("pending_burns") or []
            res.update(misses=int(st_.get("consecutive_misses") or 0), strikes=int(st_.get("lifetime_strikes") or 0),
                       burns=len(burns), burned=sum(float(b.get("burned_sompi") or 0) for b in burns if isinstance(b, dict)) / 1e8,
                       suspended_until=st_.get("suspended_until_daa_score"), last_strike=st_.get("last_strike_daa_score"),
                       daa=st_.get("virtual_daa_score"))
            res["standing"] = ("Suspended" if res["suspended_until"] is not None
                               else "Struck" if res["misses"] > 0 else "Serving")
    except (TypeError, ValueError, AttributeError):
        return None
    return res


def last_good(key: str, value, fallback):
    """Remembers the last valid value (instead of hard fallbacks)."""
    if value is not None:
        st.session_state[key] = value
        return value, True
    return st.session_state.get(key, fallback), False


# --- LIVE STREAM (server-sent events from keryx-labs.com) ---
EVENTS_URL = os.getenv("KERYX_EVENTS_URL", "https://keryx-labs.com/api/v1/events")
CASH_CHARSET = "qpzry9x8gf2tvdw0s3jn54khce6mua7l"


def address_to_pubkey_hex(address: str):
    """Kaspa-style address -> 32-byte pubkey (hex). None for an invalid address."""
    try:
        body = address.split(":", 1)[1].strip().lower()
        vals = [CASH_CHARSET.index(c) for c in body][:-8]  # drop 8 checksum characters
        bits = "".join(f"{v:05b}" for v in vals)
        raw = bytes(int(bits[i:i + 8], 2) for i in range(0, len(bits) // 8 * 8, 8))
        return raw[1:33].hex() if len(raw) >= 33 and raw[0] == 0 else None
    except Exception:
        return None


class NetworkFeed:
    """Reads the event stream in a background thread and summarizes it."""

    def __init__(self):
        self.lock = threading.Lock()
        self.blocks = deque(maxlen=6000)   # (empfangen, daa_score, difficulty)
        self.seen = deque(maxlen=20000)
        self.seen_set = set()
        self.started = time.time()
        self.connected = False
        self.last_event = 0.0
        self.error = ""
        self.pubkey = None
        self.own_blocks = 0
        self.own_last = 0.0
        self.max_daa = 0
        self.difficulty = 0.0
        threading.Thread(target=self._run, daemon=True).start()

    def set_address(self, address: str):
        with self.lock:
            pk = address_to_pubkey_hex(address)
            if pk != self.pubkey:
                self.pubkey, self.own_blocks, self.own_last = pk, 0, 0.0

    def handle_event(self, obj: dict, now: float):
        with self.lock:
            txs_by_block = {}
            for tx in obj.get("txs", []):
                if tx.get("is_coinbase"):
                    txs_by_block.setdefault(tx.get("block_hash"), []).append(
                        (tx.get("payload_hex") or "").lower())
            for b in obj.get("blocks", []):
                h = b.get("hash")
                if not h or h in self.seen_set:
                    continue
                if len(self.seen) == self.seen.maxlen:
                    self.seen_set.discard(self.seen[0])
                self.seen.append(h)
                self.seen_set.add(h)
                daa, diff = int(b.get("daa_score", 0)), float(b.get("difficulty", 0))
                self.blocks.append((now, daa, diff))
                if daa >= self.max_daa:
                    self.max_daa, self.difficulty = daa, diff
                if self.pubkey and any("2220" + self.pubkey in pl
                                       for pl in txs_by_block.get(h, [])):
                    self.own_blocks += 1
                    self.own_last = now
            self.last_event = now

    def _run(self):
        while True:
            if not ONLINE["keryx"]:
                self.connected, self.error = False, "switched off (Privacy settings)"
                time.sleep(3)
                continue
            try:
                req = urllib.request.Request(EVENTS_URL, headers={
                    "User-Agent": "Mozilla/5.0", "Accept": "text/event-stream"})
                with urllib.request.urlopen(req, timeout=60) as r:
                    self.connected, self.error = True, ""
                    for raw in r:
                        line = raw.decode("utf-8", errors="ignore").strip()
                        if line.startswith("data:"):
                            try:
                                self.handle_event(json.loads(line[5:]), time.time())
                            except ValueError:
                                pass
            except Exception as e:
                self.error = f"{type(e).__name__}: {e}"
            self.connected = False
            time.sleep(3)

    def snapshot(self):
        now = time.time()
        with self.lock:
            window = [b for b in self.blocks if now - b[0] <= 60]
            span = min(60.0, max(now - self.started, 1.0))
            bps = len(window) / span if window else 0.0
            return {
                "connected": self.connected and (now - self.last_event < 30),
                "error": self.error, "daa": self.max_daa, "difficulty": self.difficulty,
                "bps": bps, "own_blocks": self.own_blocks,
                "own_age": (now - self.own_last) if self.own_last else None,
                "pubkey_ok": self.pubkey is not None,
            }


@st.cache_resource
def start_feed() -> NetworkFeed:
    return NetworkFeed()


# --- DIRECT CONNECTION TO THE LOCAL NODE (JSON wRPC) ---
NODE_WS_URL = os.getenv("KERYX_NODE_WS", "ws://127.0.0.1:24110")  # JSON-wRPC, Mainnet-Port 24110
# Push subscription is OFF by default: "subscribeVirtualDaaScoreChanged" makes the node drop the connection.
# To test another method name, set KERYX_SUB_METHOD.
SUB_METHOD = os.getenv("KERYX_SUB_METHOD", "")


def find_key(obj, key):
    """Finds a key at any depth in nested JSON."""
    if isinstance(obj, dict):
        if key in obj:
            return obj[key]
        for v in obj.values():
            r = find_key(v, key)
            if r is not None:
                return r
    elif isinstance(obj, list):
        for v in obj:
            r = find_key(v, key)
            if r is not None:
                return r
    return None


class NodeRpc:
    """Queries your own node via JSON wRPC: getBlockDagInfo (DAA, difficulty),
    optionally getBalanceByAddress (needs the UTXO index on the node) and tries to subscribe to
    VirtualDaaScoreChanged (push instead of polling)."""

    ID_DAG, ID_BAL, ID_SUB = 1, 2, 3

    def __init__(self):
        self.lock = threading.Lock()
        self.connected = False
        self.error = "" if websocket else "Package 'websocket-client' is missing (pip install websocket-client)"
        self.address = ""
        self.daa = 0
        self.difficulty = 0.0
        self.balance = None
        self.balance_error = ""
        self.sub_info = ""
        self.last_raw = ""
        self.last_update = 0.0
        if websocket:
            threading.Thread(target=self._run, daemon=True).start()

    def set_address(self, address: str):
        with self.lock:
            if address != self.address:
                self.address, self.balance, self.balance_error = address, None, ""

    @staticmethod
    def _send(ws, rid, method, params=None):
        ws.send(json.dumps({"id": rid, "method": method, "params": params or {}}))

    def _handle(self, raw: str):
        try:
            msg = json.loads(raw)
        except ValueError:
            return
        mid = msg.get("id") if isinstance(msg, dict) else None
        with self.lock:
            self.last_raw = raw[:300]
            err = msg.get("error") if isinstance(msg, dict) else None
            if mid == self.ID_SUB:
                self.sub_info = f"subscription rejected: {str(err)[:120]}" if err else "subscription active (push)"
                return
            if mid == self.ID_BAL:
                if err:
                    self.balance_error = str(err)[:200]
                else:
                    bal = find_key(msg, "balance")
                    try:
                        self.balance, self.balance_error = float(bal) / 1e8, ""  # Sompi -> KRX
                    except (TypeError, ValueError):
                        self.balance_error = f"No 'balance' in response: {raw[:150]}"
                return
            daa = find_key(msg, "virtualDaaScore")  # also in push notifications
            if daa is not None:
                try:
                    self.daa, self.last_update = int(daa), time.time()
                except (TypeError, ValueError):
                    pass
            diff = find_key(msg, "difficulty")
            if diff is not None:
                try:
                    self.difficulty = float(diff)
                except (TypeError, ValueError):
                    pass

    def _run(self):
        bad = set()  # calls after which the node dropped the connection
        while True:
            last_sent, last_feature_t = "Connecting", 0.0
            try:
                ws = websocket.create_connection(NODE_WS_URL, timeout=5)
                ws.settimeout(1)
                with self.lock:
                    self.connected, self.error = True, ""
                    self.sub_info = (("skipped: " + ", ".join(sorted(bad))) if bad
                                     else ("polling every 1 s" if not SUB_METHOD else "polling + subscription attempt"))
                subscribed = "sub" in bad or not SUB_METHOD
                last_dag = last_bal = 0.0
                while True:
                    now = time.time()
                    if now - last_dag >= 1:
                        self._send(ws, self.ID_DAG, "getBlockDagInfo")
                        last_sent, last_dag = "getBlockDagInfo", now
                    with self.lock:
                        addr, have_daa = self.address, self.daa > 0
                    if have_daa and not subscribed:  # erst nach erfolgreichem Polling abonnieren
                        self._send(ws, self.ID_SUB, SUB_METHOD)
                        last_sent, last_feature_t, subscribed = "sub", now, True
                    if (addr and have_daa and "balance" not in bad and now - last_bal >= 10):
                        self._send(ws, self.ID_BAL, "getBalanceByAddress", {"address": addr})
                        last_sent, last_feature_t, last_bal = "balance", now, now
                    try:
                        self._handle(ws.recv())
                    except websocket.WebSocketTimeoutException:
                        continue
            except Exception as e:
                if last_sent in ("sub", "balance") and time.time() - last_feature_t < 5:
                    bad.add(last_sent)  # skip on next connect
                with self.lock:
                    self.connected = False
                    self.error = f"{type(e).__name__}: {e} (last step: {last_sent})"
            time.sleep(3)

    def snapshot(self):
        with self.lock:
            return {
                "connected": self.connected, "error": self.error, "daa": self.daa,
                "difficulty": self.difficulty, "balance": self.balance,
                "balance_error": self.balance_error, "sub_info": self.sub_info,
                "last_raw": self.last_raw,
                "fresh": self.connected and (time.time() - self.last_update < 15),
            }


@st.cache_resource
def start_node() -> NodeRpc:
    return NodeRpc()


# --- UPDATE-RADAR (GitHub-Releases) ---
NODE_REPO = os.getenv("KERYX_NODE_REPO", "Keryx-Labs/keryx-node")
MINER_REPO = os.getenv("KERYX_MINER_REPO", "ocminer/keryx-miner-supr")  # the miner fork you use
VER_RE = re.compile(r"(\d+(?:\.\d+)+)")


def parse_ver(text):
    """'v1.6.9-PoM' -> (1, 6, 9); None if there is no version in it."""
    m = VER_RE.search(text or "")
    return tuple(int(x) for x in m.group(1).split(".")) if m else None


_REL_CACHE = {}          # repo -> (timestamp, result)
_REL_LOCK = threading.Lock()


def latest_release(repo: str):
    """Latest release per GitHub (unauthenticated: 60 requests/h).
    Success is cached for 1 h, failures only for 2 min (so a release published later is found quickly).
    Returns {"tag", "url"}, {"tag": None} if the repo has no release yet, or None if GitHub could not be reached."""
    if not ONLINE["updates"]:
        return {"tag": None, "url": "", "off": True}
    now = time.time()
    with _REL_LOCK:
        hit = _REL_CACHE.get(repo)
        if hit and now - hit[0] < (3600 if hit[1] and hit[1].get("tag") else 120):
            return hit[1]
    result = None
    try:
        req = urllib.request.Request(f"https://api.github.com/repos/{repo}/releases/latest",
                                     headers={"User-Agent": "KeryxSentinel", "Accept": "application/vnd.github+json"})
        with urllib.request.urlopen(req, timeout=6) as r:
            d = json.loads(r.read().decode())
        if isinstance(d, dict) and d.get("tag_name"):
            result = {"tag": d["tag_name"], "url": d.get("html_url", "")}
    except urllib.error.HTTPError as e:
        if e.code == 404:           # repo exists but has no (published, non-draft) release
            result = {"tag": None, "url": ""}
    except Exception:
        pass
    with _REL_LOCK:
        _REL_CACHE[repo] = (now, result)
    return result


@st.cache_data(ttl=300, show_spinner=False)
def local_version(log_path, kind: str, override: str):
    """Local version: 1) environment variable, 2) start of the log (64 KB only), 3) folder name."""
    if override:
        return override
    pat = (re.compile(r"keryxd\D{0,12}v?(\d+(?:\.\d+)+)", re.I) if kind == "node"
           else re.compile(r"miner\D{0,25}v?(\d+\.\d+(?:\.\d+)*)", re.I))
    if log_path and os.path.exists(log_path):
        try:
            with open(log_path, "rb") as f:
                head = f.read(65536).decode("utf-8", errors="ignore")
            m = pat.search(head)
            if m:
                return m.group(1)
        except OSError:
            pass
        m = re.search(r"v(\d+(?:\.\d+)+)", os.path.basename(os.path.dirname(os.path.abspath(log_path))))
        if m:
            return m.group(1)
    return None


# A riddle for people who read code: some doors open with a question mark in the URL,
# others with a slash and a short word, and the shield on top likes to be hovered.
APP_VERSION = "0.24.0"   # bump this with every release; the GitHub release tag (e.g. v0.9.1) must be higher to trigger the banner
SENTINEL_REPO = os.getenv("KERYX_SENTINEL_REPO", "neuralmarscore/keryx-node-sentinel")
UPSTREAM_MINER_REPO = "Keryx-Labs/keryx-miner"  # original miner, info only (own version numbering)


def radar_entries(miner_ver: str = "", official_miner: bool = False):
    out = []
    for name, repo, log, env in (("Node", NODE_REPO, node_log_file, "KERYX_NODE_VERSION"),
                                 ("Miner", UPSTREAM_MINER_REPO if official_miner else MINER_REPO, None, "KERYX_MINER_VERSION"),
                                 ("Sentinel", SENTINEL_REPO, None, "")):
        rel = latest_release(repo)
        # Miner: the log often names the original's base version (e.g. 0.16.9) -> only the manual entry counts.
        if name == "Sentinel":
            loc = APP_VERSION
        elif name == "Miner":
            loc = miner_ver or os.getenv(env, "") or None
        else:
            loc = local_version(log, name.lower(), os.getenv(env, ""))
        rv, lv = parse_ver(rel["tag"]) if rel else None, parse_ver(loc)
        out.append({"name": name, "repo": repo, "rel": rel, "local": loc,
                    "newer": bool(rv and lv and rv > lv)})  # only report if GitHub is REALLY newer
    return out


# --- 4. AUTO-DISCOVERY ---
def parse_mhs(text: str) -> float:
    """'1.737 Mhash/s' / '2 GH/s' -> MH/s (0.0 if unreadable)."""
    m = re.match(r"\s*([\d.]+)\s*([KMGT]?)", text or "", re.IGNORECASE)
    if not m:
        return 0.0
    factor = {"": 1e-6, "K": 1e-3, "M": 1.0, "G": 1e3, "T": 1e6}[m.group(2).upper()]
    return float(m.group(1)) * factor


MINER_API_DEFAULT = "http://127.0.0.1:4067/mmpos"
_HASH_UNITS = {"hs": 1e-6, "khs": 1e-3, "mhs": 1.0, "ghs": 1e3}


@st.cache_data(ttl=4, show_spinner=False)
def fetch_miner_api(url: str):
    """Local miner API in mmpOS format (keryx-miner --api-bind 127.0.0.1:4067).
    Example: {"busid":[0],"hash":[1718630.4],"units":"hs","air":["3","0","0"],"miner_name":"keryx-miner-supr","miner_version":"0.18.4"}
    Returns None if the API is off or unreadable, so the dashboard falls back to the log."""
    if not url:
        return None
    try:
        req = urllib.request.Request(url, headers={"Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=1.5) as r:
            d = json.loads(r.read().decode("utf-8", errors="replace"))
        f = _HASH_UNITS.get(str(d.get("units", "hs")).lower(), 1e-6)
        hashes = [float(h or 0) * f for h in (d.get("hash") or [])]
        bus = list(d.get("busid") or [])
        bus += [None] * (len(hashes) - len(bus))
        air = [int(float(x)) for x in (d.get("air") or [])[:3]] + [0, 0, 0]

        def _arr(key):   # optional per-GPU arrays some miners add (temp, fan); missing -> None
            vals = list(d.get(key) or [])
            out = []
            for k in range(len(hashes)):
                try:
                    out.append(float(vals[k]))
                except (IndexError, TypeError, ValueError):
                    out.append(None)
            return out
        temps, fans = _arr("temp"), _arr("fan")
        return {"per_gpu": [{"busid": b, "mhs": h, "temp": t, "fan": f} for b, h, t, f in zip(bus, hashes, temps, fans)],
                "total_mhs": sum(hashes),
                "accepted": air[0], "invalid": air[1], "rejected": air[2],   # mmpOS order: accepted, invalid, rejected
                "name": str(d.get("miner_name") or ""), "version": str(d.get("miner_version") or "").lstrip("vV")}
    except Exception:
        return None


@st.cache_data(ttl=30, show_spinner=False)
def fetch_pool_stats(url_tpl: str, address: str):
    """Optional pool API (JSON). Returns (dict | None, info). Field names are guesses -> tolerant."""
    if not url_tpl:
        return None, "No pool API URL entered (sidebar)."
    url = url_tpl.replace("{address}", urllib.parse.quote(address, safe=""))
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=5) as r:
            raw = r.read().decode("utf-8", errors="replace")
        d = json.loads(raw)
    except urllib.error.HTTPError as e:
        return None, f"HTTP {e.code} {e.reason} – {url}"
    except ValueError:
        return None, f"No JSON response from {url}"
    except Exception as e:
        return None, f"{type(e).__name__}: {e} – {url}"

    def pick(names, coins=False):
        for n in names:
            v = find_key(d, n)
            try:
                f = float(v)
            except (TypeError, ValueError):
                continue
            return f / 1e8 if coins and f >= 1e10 else f  # Sompi -> KRX
        return None

    res = {"pending": pick(("pending", "pendingBalance", "unpaid", "unpaidBalance", "balance"), True),
           "paid": pick(("paid", "totalPaid", "paidTotal"), True),
           "hashrate": pick(("hashrate", "hashRate", "currentHashrate"))}
    if all(v is None for v in res.values()):
        return None, f"No known fields found. Response: {raw[:200]}"
    return res, f"OK ({', '.join(k + '=' + str(v) for k, v in res.items() if v is not None)})"


def find_file(filename: str, extra_paths):
    for path in [os.path.join(os.getcwd(), filename), *extra_paths]:
        if path and os.path.exists(path):
            return path
    return None


miner_log_file = find_file("keryx-miner.log", [
    os.getenv("KERYX_MINER_LOG", ""),
    r"F:\keryx-miner-supr-windows-nvidia-pom\keryx-miner.log",
])
node_log_file = find_file("keryx.log", [
    os.getenv("KERYX_NODE_LOG", ""),
    r"F:\keryx-node-v1.6.9-PoM-win64-amd64\keryx.log",
])


# --- 5. HARDWARE ---
@st.cache_resource
def init_nvml():
    """List of NVML handles for all NVIDIA GPUs (empty if there is none / no driver)."""
    if pynvml is None:
        return []
    try:
        pynvml.nvmlInit()
        return [pynvml.nvmlDeviceGetHandleByIndex(i) for i in range(pynvml.nvmlDeviceGetCount())]
    except Exception:
        return []


def _txt(x) -> str:
    return x.decode("utf-8", errors="ignore") if isinstance(x, bytes) else str(x)


def gpu_readings():
    """One dict per GPU: index, name, temp, vram_pct, vram_gib, power (W). Broken readings become 0 instead of failing."""
    out = []
    for i, h in enumerate(init_nvml()):
        d = {"index": i, "name": f"GPU {i}", "temp": 0.0, "vram_pct": 0.0, "vram_gib": 0.0, "power": 0.0, "bus": None,
             "fan": None, "util": None, "vendor": "NVIDIA"}
        try:
            d["bus"] = int(pynvml.nvmlDeviceGetPciInfo(h).bus)
        except Exception:
            pass
        try:
            d["name"] = _txt(pynvml.nvmlDeviceGetName(h))
        except Exception:
            pass
        try:
            d["temp"] = float(pynvml.nvmlDeviceGetTemperature(h, pynvml.NVML_TEMPERATURE_GPU))
        except Exception:
            pass
        try:
            mem = pynvml.nvmlDeviceGetMemoryInfo(h)
            d["vram_pct"], d["vram_gib"] = mem.used / mem.total * 100, mem.total / 1024 ** 3
        except Exception:
            pass
        try:
            d["power"] = pynvml.nvmlDeviceGetPowerUsage(h) / 1000.0
        except Exception:
            pass
        try:
            d["fan"] = float(pynvml.nvmlDeviceGetFanSpeed(h))
        except Exception:
            pass
        try:
            d["util"] = float(pynvml.nvmlDeviceGetUtilizationRates(h).gpu)
        except Exception:
            pass
        out.append(d)
    for d in amd_readings():   # AMD cards (Linux amdgpu driver) follow the NVIDIA cards
        d["index"] = len(out)
        out.append(d)
    return out


DRM_DIR = "/sys/class/drm"   # Linux: amdgpu exposes temperature, power, fan and VRAM here (no extra library needed)


def _sysfs(path: str):
    try:
        with open(path, encoding="utf-8", errors="ignore") as f:
            return f.read().strip()
    except OSError:
        return None


def _sysfs_num(path: str):
    v = _sysfs(path)
    try:
        return float(v) if v not in (None, "") else None
    except ValueError:
        return None


def amd_readings():
    """AMD GPUs on Linux via sysfs (amdgpu). Windows has no simple open interface for AMD sensors, so there the list stays empty."""
    out = []
    if not sys.platform.startswith("linux") or not os.path.isdir(DRM_DIR):
        return out
    for card in sorted(os.listdir(DRM_DIR), key=lambda n: (len(n), n)):
        if not re.fullmatch(r"card\d+", card):
            continue
        dev = os.path.join(DRM_DIR, card, "device")
        if (_sysfs(os.path.join(dev, "vendor")) or "").lower() != "0x1002":
            continue
        d = {"index": 0, "name": _sysfs(os.path.join(dev, "product_name")) or "AMD Radeon GPU", "temp": 0.0, "vram_pct": 0.0,
             "vram_gib": 0.0, "power": 0.0, "bus": None, "fan": None, "util": None, "vendor": "AMD"}
        try:
            d["bus"] = int(os.path.basename(os.path.realpath(dev)).split(":")[-2], 16)   # 0000:03:00.0 -> 3
        except (ValueError, IndexError):
            pass
        used, total = _sysfs_num(os.path.join(dev, "mem_info_vram_used")), _sysfs_num(os.path.join(dev, "mem_info_vram_total"))
        if used is not None and total:
            d["vram_pct"], d["vram_gib"] = used / total * 100, total / 1024 ** 3
        d["util"] = _sysfs_num(os.path.join(dev, "gpu_busy_percent"))
        hw_root = os.path.join(dev, "hwmon")
        for hw in (sorted(os.listdir(hw_root)) if os.path.isdir(hw_root) else []):
            h = os.path.join(hw_root, hw)
            t = _sysfs_num(os.path.join(h, "temp1_input"))
            if t is not None:
                d["temp"] = t / 1000.0
            p = _sysfs_num(os.path.join(h, "power1_average"))
            if p is None:
                p = _sysfs_num(os.path.join(h, "power1_input"))
            if p is not None:
                d["power"] = p / 1e6
            pwm, pmax = _sysfs_num(os.path.join(h, "pwm1")), _sysfs_num(os.path.join(h, "pwm1_max")) or 255.0
            if pwm is not None:
                d["fan"] = pwm / pmax * 100
            break
        out.append(d)
    return out


def merge_gpus(gpus, api):
    """Adds the miner-API hashrate to every sensor card (matched by PCI bus, else by order) and appends cards
    only the miner API knows (e.g. AMD on Windows). Every entry gets "mhs" (None = unknown) and "sensors"."""
    api_gpus = (api or {}).get("per_gpu") or []
    out, used = [], set()
    for g in gpus:
        a = next((k for k, x in enumerate(api_gpus) if k not in used and x["busid"] is not None and x["busid"] == g["bus"]), None)
        if a is None and len(api_gpus) == len(gpus) and g["index"] not in used:
            a = g["index"]
        if a is not None:
            used.add(a)
        out.append({**g, "mhs": api_gpus[a]["mhs"] if a is not None else None, "sensors": True})
    for k, x in enumerate(api_gpus):
        if k not in used:
            out.append({"index": len(out), "name": f'Bus {x["busid"]}' if x["busid"] is not None else f"GPU {k}",
                        "temp": x.get("temp"), "vram_pct": None, "vram_gib": None, "power": None, "bus": x["busid"],
                        "fan": x.get("fan"), "util": None, "vendor": "", "mhs": x["mhs"], "sensors": False})
    return out


GPU_HOT, GPU_WARM = 85, 78


def gpu_status(g, total_mhs: float):
    """(ok|warn|bad, English text) for one card."""
    if g.get("mhs") is not None and g["mhs"] <= 0 and total_mhs > 0:
        return "bad", "No hashrate"
    t = g.get("temp") or 0
    if t >= GPU_HOT:
        return "bad", "Very hot"
    if t >= GPU_WARM:
        return "warn", "Warm"
    return "ok", "OK"


def short_gpu(name: str) -> str:
    for p in ("NVIDIA GeForce ", "NVIDIA ", "AMD Radeon ", "AMD "):
        name = name.replace(p, "")
    return name


def gpu_totals(gpus):
    """Hottest temperature, average VRAM use, total power of all GPUs (what the cards, alerts and history use)."""
    if not gpus:
        return None
    return (max(g["temp"] for g in gpus), sum(g["vram_pct"] for g in gpus) / len(gpus), sum(g["power"] for g in gpus))


def get_gpu_stats():
    return gpu_totals(gpu_readings())


@st.cache_data(ttl=600, show_spinner=False)
def get_gpu_info():
    """(name, VRAM in GiB) of the GPU with the most VRAM, or None. Names of several GPUs are joined for the header."""
    gpus = gpu_readings()
    if not gpus:
        return None
    main = max(gpus, key=lambda g: g["vram_gib"])
    return main["name"], main["vram_gib"]


def detect_tier(vram_gib: float):
    """Highest tier whose VRAM requirement the card meets (5 % tolerance, as cards report slightly less)."""
    best = None
    for t in INFERENCE_TIERS:
        if vram_gib >= t[3] * 0.95:
            best = t
    return best


# --- 6. LOG-PARSER ---
RE_ESCROW = re.compile(r"Escrow pending:.*,\s+([\d.]+)\s+KRX")
RE_ANY_TS = re.compile(r"(\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2})")
RE_TS = re.compile(r"Timestamp:\s+([\d\-]+\s+[\d:]+)")
RE_HASH = re.compile(r"Current hashrate is ([\d.]+ \w*hash/s)", re.IGNORECASE)
# Pool mode: shares (pool miner log format unverified, hence tolerant)
RE_SHARE_OK = re.compile(r"share.*\baccepted\b|\baccepted\b.*share", re.IGNORECASE)
RE_SHARE_BAD = re.compile(r"share.*\b(?:rejected|stale|invalid)\b|\b(?:rejected|stale|invalid)\b.*share", re.IGNORECASE)


def read_tail(path: str, nbytes: int):
    with open(path, "rb") as f:
        try:
            f.seek(-nbytes, os.SEEK_END)
            partial = True
        except OSError:
            f.seek(0)
            partial = False
        lines = f.read().decode("utf-8", errors="ignore").splitlines()
    return lines[1:] if partial and lines else lines  # discard the truncated first line


def get_miner_stats(log_path):
    stats = {"escrow": 0.0, "sec_per_block": 0.0, "blocks": 0,
             "hashrate": "–", "ai_requests": 0, "shares_ok": 0, "shares_bad": 0, "ok": False}
    if not log_path or not os.path.exists(log_path):
        return stats
    try:
        lines = read_tail(log_path, LOG_TAIL_BYTES)
    except OSError:
        return stats

    escrow, block_ts, found, submitted = None, [], 0, 0
    for line in lines:
        m = RE_ESCROW.search(line)
        if m:
            escrow = float(m.group(1))
        if "Found a block:" in line:
            found += 1
        if "block submitted successfully!" in line:
            submitted += 1
        if "Found a block:" in line or "block submitted successfully!" in line:
            tm = RE_TS.search(line)
            if tm:
                try:
                    block_ts.append(datetime.strptime(tm.group(1), "%Y-%m-%d %H:%M:%S").timestamp())
                except ValueError:
                    pass
        m = RE_HASH.search(line)
        if m:
            stats["hashrate"] = m.group(1)
        if "OPoI: inference complete" in line:
            stats["ai_requests"] += 1
        if RE_SHARE_BAD.search(line):
            stats["shares_bad"] += 1
        elif RE_SHARE_OK.search(line):
            stats["shares_ok"] += 1

    # Both messages usually belong to the same block -> do not count twice
    stats["blocks"] = max(found, submitted)
    if escrow is not None:
        stats["escrow"] = escrow
    block_ts = sorted(set(block_ts))
    diffs = [b - a for a, b in zip(block_ts, block_ts[1:]) if 0 < b - a < 3600]
    if diffs:
        stats["sec_per_block"] = sum(diffs) / len(diffs)
    stats["ok"] = True
    return stats


# --- 6b. NODE-LOG (Peers, Blockrate, Orphans) ---
RE_N_TS = re.compile(r"^(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})")
RE_N_PROC = re.compile(r"Processed (\d+) blocks and \d+ headers in the last ([\d.]+)s \((\d+) transactions;.*?([\d.]+) TPB")
RE_N_HEALTH = re.compile(r"P2P health: outbound=(\d+)/(\d+).*?inbound=(\d+)/(\d+)\s*\|\s*addresses=(\d+) cooling_down=(\d+) banned=(\d+)")
RE_N_CONN = re.compile(r"has (\d+)/(\d+) outgoing P2P connections")
RE_N_ORPH = re.compile(r"Orphaned (\d+) block")


def _line_ts(line):
    m = RE_N_TS.match(line)
    if m:
        try:
            return datetime.strptime(m.group(1), "%Y-%m-%d %H:%M:%S")
        except ValueError:
            pass
    return None


def get_node_log_stats(path):
    """Parses the end of the node log. Returns a dict (ok=False if unreadable)."""
    out = {"ok": False, "out_peers": None, "out_max": None, "in_peers": None, "in_max": None,
           "addresses": None, "banned": None, "blocks_s": None, "tpb": None, "orphans": 0,
           "net_errors": 0, "last_block_age": None}
    if not path or not os.path.exists(path):
        return out
    try:
        lines = read_tail(path, 80 * 1024)
    except OSError:
        return out
    last_acc = None
    for line in lines:
        if "Accepted " in line and " blocks" in line:
            last_acc = line
            continue
        m = RE_N_PROC.search(line)
        if m:
            secs = float(m.group(2)) or 1.0
            out["blocks_s"], out["tpb"] = int(m.group(1)) / secs, float(m.group(4))
            continue
        m = RE_N_HEALTH.search(line)
        if m:
            out["out_peers"], out["out_max"], out["in_peers"], out["in_max"] = (int(m.group(i)) for i in range(1, 5))
            out["addresses"], out["banned"] = int(m.group(5)), int(m.group(7))
            continue
        m = RE_N_CONN.search(line)
        if m and out["out_peers"] is None:
            out["out_peers"], out["out_max"] = int(m.group(1)), int(m.group(2))
        m = RE_N_ORPH.search(line)
        if m:
            out["orphans"] += int(m.group(1))
        if "network error" in line:
            out["net_errors"] += 1
    # the last "Connection manager" peers line does not override older health values (health is more precise)
    if last_acc:
        ts = _line_ts(last_acc)
        if ts:
            out["last_block_age"] = max((datetime.now() - ts).total_seconds(), 0.0)
    out["ok"] = True
    return out


@st.cache_data(ttl=10, show_spinner=False)
def running_process_names():
    names = set()
    for p in psutil.process_iter(["name"]):
        try:
            names.add((p.info["name"] or "").lower())
        except Exception:
            pass
    return names


def file_age(path):
    try:
        return time.time() - os.path.getmtime(path) if path else None
    except OSError:
        return None


def health_items(nd_fresh: bool, gpu_temp: float, have_gpu: bool):
    """List of (key, warning text). A process counts as stopped if it is not running AND its log is old."""
    names = running_process_names()
    alerts = []
    miner_proc = any("keryx-miner" in n or n.startswith("keryx_miner") for n in names)
    age = file_age(miner_log_file)
    if not miner_proc and (age is None or age > 300):
        alerts.append(("miner", T("Miner is not running (no process, log unchanged for {m} min.).", m=f"{age / 60:.0f}") if age
                       else T("Miner is not running (no process, no log found).")))
    node_proc = any(n.startswith("keryx") and "miner" not in n for n in names)
    age = file_age(node_log_file)
    if not nd_fresh and not node_proc and (age is None or age > 300):
        alerts.append(("node", T("Node is not running (no wRPC response, no process, log is old).")))
    if have_gpu and gpu_temp >= 85:
        alerts.append(("hot", T("GPU very hot: {t} °C.", t=f"{gpu_temp:.0f}")))
    return alerts


def health_alerts(nd_fresh: bool, gpu_temp: float, have_gpu: bool):
    """Only the texts (for the banner)."""
    return [t for _, t in health_items(nd_fresh, gpu_temp, have_gpu)]


# --- 6c. HISTORY IN SQLITE (background thread, independent of the browser) ---
# Settings and history live next to app.py, or in KERYX_HOME (the packaged program sets it to its own folder).
HOME_DIR = os.getenv("KERYX_HOME") or os.path.dirname(os.path.abspath(__file__))
DB_FILE = os.getenv("KERYX_DB", os.path.join(HOME_DIR, "keryx_data.db"))
DB_KEEP_DAYS = 7
SAMPLE_SEK = 5


def addr_key(address: str) -> str:
    """Short hash of the address so the history never mixes wallets (the address itself is not stored)."""
    return hashlib.sha256((address or "").encode()).hexdigest()[:12]


class Recorder:
    def __init__(self, sampler, balance_fn=None):
        self.sampler = sampler
        self.balance_fn = balance_fn   # returns (address, krx) or None
        self._last_bal = {}            # addr_key -> (ts, krx)
        self._lock = threading.Lock()
        self.error = ""
        self._ai_pos = None            # (path, byte offset) of the miner log already scanned for AI requests
        self.gpu_sampler = None        # () -> [(idx, temp, power, mhs)], recorded every 30 s
        self._init_db()
        threading.Thread(target=self._loop, daemon=True).start()

    def _conn(self):
        return sqlite3.connect(DB_FILE, timeout=5)

    def _init_db(self):
        try:
            with self._conn() as c:
                c.execute("CREATE TABLE IF NOT EXISTS metrics (ts REAL PRIMARY KEY, temp REAL, vram REAL, ram REAL, bpm REAL, mhs REAL)")
                try:  # older databases do not have the power column yet
                    c.execute("ALTER TABLE metrics ADD COLUMN power REAL")
                except sqlite3.OperationalError:
                    pass
                c.execute("CREATE TABLE IF NOT EXISTS balance (ts REAL, addr TEXT, krx REAL)")
                c.execute("CREATE INDEX IF NOT EXISTS balance_idx ON balance (addr, ts)")
                c.execute("CREATE TABLE IF NOT EXISTS gpu (ts REAL, idx INTEGER, temp REAL, power REAL, mhs REAL)")
                c.execute("CREATE INDEX IF NOT EXISTS gpu_ts ON gpu (ts)")
                c.execute("CREATE TABLE IF NOT EXISTS farm (ts REAL, rig TEXT, mhs REAL, ok INTEGER)")
                c.execute("CREATE INDEX IF NOT EXISTS farm_ts ON farm (ts)")
                c.execute("CREATE TABLE IF NOT EXISTS ai_req (k TEXT PRIMARY KEY, ts REAL)")
                c.execute("CREATE INDEX IF NOT EXISTS ai_req_ts ON ai_req (ts)")
        except Exception as e:
            self.error = f"{type(e).__name__}: {e}"

    def _loop(self):
        n = 0
        while True:
            try:
                row = self.sampler()
                with self._conn() as c:
                    c.execute("INSERT OR REPLACE INTO metrics (ts,temp,vram,ram,bpm,mhs,power) VALUES (?,?,?,?,?,?,?)", (time.time(), *row))
                    if self.gpu_sampler and n % 6 == 0:
                        _t = time.time()
                        c.executemany("INSERT INTO gpu (ts,idx,temp,power,mhs) VALUES (?,?,?,?,?)",
                                      [(_t, *r) for r in self.gpu_sampler()])
                    if n % 720 == 0:  # roughly hourly: delete old data
                        _old = time.time() - DB_KEEP_DAYS * 86400
                        c.execute("DELETE FROM metrics WHERE ts < ?", (_old,))
                        c.execute("DELETE FROM gpu WHERE ts < ?", (_old,))
                        c.execute("DELETE FROM farm WHERE ts < ?", (_old,))
                self.error = ""
                self.poll_ai_requests()
                if self.balance_fn:
                    b = self.balance_fn()
                    if b:
                        self.record_balance(*b)
            except Exception as e:
                self.error = f"{type(e).__name__}: {e}"
            n += 1
            time.sleep(SAMPLE_SEK)

    def poll_ai_requests(self):
        """Writes every completed AI inference from the miner log into ai_req (time only, never any content).
        Reads only the new part of the log each time; on the first run it back-fills lines that carry their own time."""
        path = miner_log_file
        if not path or not os.path.exists(path):
            return
        size = os.path.getsize(path)
        first = self._ai_pos is None or self._ai_pos[0] != path or size < self._ai_pos[1]  # new file or log restarted
        start = max(0, size - LOG_TAIL_BYTES) if first else self._ai_pos[1]
        if start >= size:
            self._ai_pos = (path, size)
            return
        with open(path, "rb") as fh:
            fh.seek(start)
            data = fh.read(size - start)
        end = start + data.rfind(b"\n") + 1          # only complete lines; the rest is read next time
        if end <= start:
            return
        rows, now, pos, seen = [], time.time(), start, {}
        for raw in data[:end - start].split(b"\n"):
            line = raw.decode("utf-8", errors="ignore")
            if "OPoI: inference complete" in line:
                tm = RE_ANY_TS.search(line)
                ts = None
                if tm:
                    try:
                        ts = datetime.strptime(tm.group(1).replace("T", " "), "%Y-%m-%d %H:%M:%S").timestamp()
                    except ValueError:
                        ts = None
                if ts is not None:   # line has its own time -> same key every time it is seen
                    n = seen[line] = seen.get(line, -1) + 1   # two identical lines in the same second still count twice
                    rows.append((hashlib.sha1(f"{line}#{n}".encode()).hexdigest(), ts))
                elif not first:      # no time in the line: only count lines that are really new
                    rows.append((hashlib.sha1(f"{path}|{size}|{pos}|{line}".encode()).hexdigest(), now))
            pos += len(raw) + 1
        self._ai_pos = (path, end)
        if rows:
            with self._conn() as c:
                c.executemany("INSERT OR IGNORE INTO ai_req (k, ts) VALUES (?, ?)", rows)
                c.execute("DELETE FROM ai_req WHERE ts < ?", (now - 90 * 86400,))

    def ai_stats(self):
        """Recorded AI requests: counts for 1 h / 24 h / 7 d, time of the last one, and 24 hourly buckets."""
        now = time.time()
        try:
            with self._conn() as c:
                rows = [r[0] for r in c.execute("SELECT ts FROM ai_req WHERE ts >= ? ORDER BY ts", (now - 7 * 86400,))]
                last = c.execute("SELECT MAX(ts) FROM ai_req").fetchone()[0]
        except Exception:
            return None
        hours = [0] * 24
        for t in rows:
            age = now - t
            if 0 <= age < 86400:
                hours[23 - int(age // 3600)] += 1
        return {"h1": sum(1 for t in rows if now - t < 3600), "h24": sum(hours), "d7": len(rows),
                "last": last, "hours": hours}

    def record_balance(self, address: str, krx: float):
        """Stores a balance point when it changed (or every 10 min as a heartbeat)."""
        if not address or krx is None:
            return
        key, now = addr_key(address), time.time()
        with self._lock:
            last = self._last_bal.get(key)
            if last and abs(last[1] - krx) < 1e-9 and now - last[0] < 600:
                return
            self._last_bal[key] = (now, krx)
        try:
            with self._conn() as c:
                c.execute("INSERT INTO balance VALUES (?,?,?)", (now, key, float(krx)))
                c.execute("DELETE FROM balance WHERE ts < ?", (now - 90 * 86400,))
        except Exception as e:
            self.error = f"{type(e).__name__}: {e}"

    def wallet_stats(self, address: str, seconds: int):
        """Real balance change over the last `seconds`. Returns dict or None if there is no history yet.
        change = latest - balance at window start; received = sum of all increases (includes any incoming transfer)."""
        try:
            with self._conn() as c:
                rows = c.execute("SELECT ts, krx FROM balance WHERE addr = ? AND ts >= ? ORDER BY ts",
                                 (addr_key(address), time.time() - seconds - 86400 * 7)).fetchall()
        except Exception:
            return None
        if len(rows) < 1:
            return None
        start = time.time() - seconds
        before = [r for r in rows if r[0] <= start]
        base = before[-1] if before else rows[0]
        window = [r for r in rows if r[0] >= base[0]]
        received = sum(max(b[1] - a[1], 0.0) for a, b in zip(window, window[1:]))
        return {"since": base[0], "full": bool(before), "start": base[1], "now": rows[-1][1],
                "change": rows[-1][1] - base[1], "received": received, "points": len(window)}

    def averages(self, seconds: int, offset: int = 0):
        """(avg MH/s, avg power W, number of samples) for [now-offset-seconds, now-offset]. Power ignores samples without a reading."""
        end = time.time() - offset
        try:
            with self._conn() as c:
                r = c.execute("SELECT AVG(mhs), AVG(CASE WHEN power > 0 THEN power END), COUNT(*) FROM metrics WHERE ts >= ? AND ts < ?",
                              (end - seconds, end)).fetchone()
        except Exception:
            return None, None, 0
        return r[0], r[1], r[2] or 0

    def series(self, seconds: int, maxpts: int = 120):
        try:
            with self._conn() as c:
                rows = c.execute("SELECT ts,temp,vram,ram,bpm,mhs,COALESCE(power,0) FROM metrics WHERE ts >= ? ORDER BY ts",
                                 (time.time() - seconds,)).fetchall()
        except Exception:
            return []
        if len(rows) > maxpts:  # split into equal blocks, average per block
            size = len(rows) / maxpts
            rows = [tuple(sum(col) / len(col) for col in zip(*rows[int(i * size):int((i + 1) * size)]))
                    for i in range(maxpts)]
        return [{"t": datetime.fromtimestamp(r[0]), "temp": r[1], "vram": r[2], "ram": r[3], "bpm": r[4], "mhs": r[5], "power": r[6]}
                for r in rows]

    def _grid(self, rows, seconds: int, points: int):
        """rows [(ts, key, value)] -> ({key: [value per time bucket]}, [bucket start datetimes]); empty buckets repeat the last value."""
        end = time.time()
        start = end - seconds
        step = seconds / points
        sums = {}
        for ts, key, v in rows:
            b = min(int((ts - start) / step), points - 1)
            if b >= 0 and v is not None:
                s = sums.setdefault(key, [[0.0, 0] for _ in range(points)])
                s[b][0] += v
                s[b][1] += 1
        out = {}
        for key, s in sums.items():
            vals, last = [], None
            for tot, cnt in s:
                last = tot / cnt if cnt else last
                vals.append(last)
            first = next((v for v in vals if v is not None), 0.0)
            out[key] = [first if v is None else v for v in vals]
        return out, [datetime.fromtimestamp(start + step * k) for k in range(points)]

    def gpu_series(self, seconds: int, points: int = 90):
        """Per-GPU temperature and hashrate on an even time grid: ({idx: temps}, {idx: mhs}, times)."""
        try:
            with self._conn() as c:
                rows = c.execute("SELECT ts, idx, temp, mhs FROM gpu WHERE ts >= ?", (time.time() - seconds,)).fetchall()
        except Exception:
            return {}, {}, []
        if len({r[0] for r in rows}) < 2:
            return {}, {}, []
        temps, times = self._grid([(r[0], r[1], r[2] or None) for r in rows], seconds, points)
        mhs, _ = self._grid([(r[0], r[1], r[3]) for r in rows], seconds, points)
        return temps, mhs, times

    def record_farm(self, rows):
        """rows: [(rig name, MH/s or None, ok)] – one round of the farm poller."""
        try:
            t = time.time()
            with self._conn() as c:
                c.executemany("INSERT INTO farm (ts,rig,mhs,ok) VALUES (?,?,?,?)", [(t, r, m, int(ok)) for r, m, ok in rows])
        except Exception as e:
            self.error = f"{type(e).__name__}: {e}"

    def farm_series(self, seconds: int, points: int = 90):
        """Total farm hashrate on an even time grid: ([MH/s], times). A rig that did not answer counts as 0."""
        try:
            with self._conn() as c:
                rows = c.execute("SELECT ts, SUM(CASE WHEN ok THEN COALESCE(mhs,0) ELSE 0 END) FROM farm WHERE ts >= ? GROUP BY ts",
                                 (time.time() - seconds,)).fetchall()
        except Exception:
            return [], []
        if len(rows) < 2:
            return [], []
        g, times = self._grid([(r[0], "all", r[1]) for r in rows], seconds, points)
        return g.get("all", []), times

    def balance_series(self, address: str, seconds: int, points: int = 96):
        """Balance over time as a step curve on an even time grid: [(datetime, krx)]. Empty if fewer than 2 data points."""
        try:
            with self._conn() as c:
                rows = c.execute("SELECT ts, krx FROM balance WHERE addr = ? AND ts >= ? ORDER BY ts",
                                 (addr_key(address), time.time() - seconds - 86400)).fetchall()
        except Exception:
            return []
        if len(rows) < 2:
            return []
        end = time.time()
        start = max(end - seconds, rows[0][0])
        out, j = [], 0
        for k in range(points):
            t = start + (end - start) * k / (points - 1)
            while j + 1 < len(rows) and rows[j + 1][0] <= t:
                j += 1
            out.append((datetime.fromtimestamp(t), rows[j][1]))
        return out


# --- 6d. WEBHOOK ALERTS (background thread, works without an open browser) ---
class Alerter:
    """Sends Discord/Slack webhook messages when a problem starts, repeats it hourly while it lasts, and says when it is fixed.
    A problem must be seen twice in a row (~1 min) before it is reported, so short glitches do not spam you."""
    CHECK_SEK = 30
    REPEAT_SEK = 3600
    GRACE_SEK = 90                 # after start: give node/miner time to show up

    def __init__(self, state_fn, rec):
        self.state_fn = state_fn   # () -> (node_fresh, gpu_temp, have_gpu)
        self.rec = rec
        self.url = ""
        self.drop_pct = 30.0
        self.drop_on = True
        self.last_error = ""
        self.last_sent = 0.0
        self._seen = {}            # key -> consecutive checks
        self._active = {}          # key -> time of last message
        self._t0 = time.time()
        self.gpu_fn = None         # () -> merged GPU list (per-card alerts)
        self.farm = None           # FarmPoller (rig alerts)
        threading.Thread(target=self._loop, daemon=True).start()

    def configure(self, url: str, drop_on: bool, drop_pct: float):
        self.url, self.drop_on, self.drop_pct = (url or "").strip(), bool(drop_on), float(drop_pct)

    @staticmethod
    def valid_url(url: str) -> bool:
        return url.startswith("https://") and len(url) > 20

    def send(self, text: str) -> str:
        """Returns "" on success, otherwise an error text."""
        if not self.valid_url(self.url):
            return T("Webhook URL must start with https://")
        try:
            body = json.dumps({"content": text, "text": text}).encode()   # Discord reads content, Slack reads text
            req = urllib.request.Request(self.url, data=body, method="POST",
                                         headers={"Content-Type": "application/json", "User-Agent": "KeryxSentinel"})
            urllib.request.urlopen(req, timeout=8).read()
            self.last_sent = time.time()
            return ""
        except urllib.error.HTTPError as e:
            return f"HTTP {e.code}"
        except Exception as e:
            return f"{type(e).__name__}"

    def drop_alert(self):
        """Hashrate of the last 10 min vs. the average of the 24 h before (needs >= 3 h of baseline data)."""
        if not self.drop_on:
            return None
        base, _, nb = self.rec.averages(86400, offset=600)
        rec_, _, nr = self.rec.averages(600)
        if nb < 3 * 3600 / SAMPLE_SEK or nr < 60 or not base or base < 0.05:
            return None
        if rec_ is not None and rec_ < base * (1 - self.drop_pct / 100):
            return ("drop", T("Hashrate dropped: {now} MH/s over the last 10 min vs. {base} MH/s usual ({pct} %).",
                              now=f"{rec_:.2f}", base=f"{base:.2f}", pct=f"{(rec_ / base - 1) * 100:+.0f}"))
        return None

    def card_and_rig_items(self):
        """Per-card problems (only with 2+ cards) and farm rigs that stop answering or hashing."""
        out = []
        gl = self.gpu_fn() if self.gpu_fn else []
        if len(gl) > 1:
            tot = sum(g["mhs"] or 0 for g in gl)
            for g in gl:
                name = f'GPU {g["index"]} ({short_gpu(g["name"])})'
                if (g.get("temp") or 0) >= GPU_HOT:
                    out.append((f"hot:{g['index']}", T("{gpu} very hot: {t} °C.", gpu=name, t=f'{g["temp"]:.0f}')))
                if g.get("mhs") is not None and g["mhs"] <= 0 and tot > 0:
                    out.append((f"gpu:{g['index']}", T("{gpu} delivers no hashrate while the other cards run.", gpu=name)))
        for r in (self.farm.snapshot() if self.farm else []):
            if r["local"]:
                continue   # this PC is covered by the miner/node alerts
            if not r["ok"]:
                out.append((f"rig:{r['name']}", T("Rig {name} is not answering ({url}).", name=r["name"], url=r["url"])))
            elif r["data"] and r["data"]["total_mhs"] <= 0:
                out.append((f"rigzero:{r['name']}", T("Rig {name} reports 0 MH/s.", name=r["name"])))
        return out

    def _check(self):
        fresh, temp, have_gpu = self.state_fn()
        items = health_items(fresh, temp, have_gpu)
        extra = self.card_and_rig_items()
        if any(k.startswith("hot:") for k, _ in extra):   # the per-card message says which card is hot
            items = [i for i in items if i[0] != "hot"]
        items += extra
        keys = {k for k, _ in items}
        if "miner" not in keys:       # a stopped miner is already reported, a second "drop" message would be noise
            d = self.drop_alert()
            if d:
                items.append(d)
                keys.add("drop")
        now = time.time()
        for k, text in items:
            self._seen[k] = self._seen.get(k, 0) + 1
            if self._seen[k] < 2:
                continue
            if now - self._active.get(k, 0) >= self.REPEAT_SEK:
                err = self.send(f"🔴 Keryx Sentinel: {text}")
                self.last_error = err
                if not err:
                    self._active[k] = now
        for k in list(self._seen):
            if k not in keys:
                self._seen.pop(k)
                if k in self._active:
                    self._active.pop(k)
                    self.last_error = self.send("✅ Keryx Sentinel: " + T("problem resolved ({what}).", what=alert_name(k)))

    def _loop(self):
        while True:
            time.sleep(self.CHECK_SEK)
            try:
                if self.valid_url(self.url) and time.time() - self._t0 > self.GRACE_SEK:
                    self._check()
            except Exception as e:
                self.last_error = f"{type(e).__name__}"


ALERT_NAMES = {"miner": "miner running again", "node": "node running again", "hot": "GPU temperature back to normal",
               "drop": "hashrate back to normal"}


def alert_name(k: str) -> str:
    kind, _, who = k.partition(":")
    if who and kind == "hot":
        return T("GPU {i} temperature back to normal", i=who)
    if kind == "gpu":
        return T("GPU {i} hashing again", i=who)
    if kind == "rig":
        return T("rig {name} answering again", name=who)
    if kind == "rigzero":
        return T("rig {name} hashing again", name=who)
    return T(ALERT_NAMES.get(k, k))


# --- 6e. FARM: other rigs via their miner API (polled from this PC, only the addresses you enter) ---
LOCAL_RIG = "This PC"


def parse_rigs(text: str):
    """Lines "name = address" (or just an address) -> [(name, url)]. http:// and /mmpos are added when missing."""
    rigs = []
    for line in (text or "").splitlines():
        line = line.split("#", 1)[0].strip()
        if not line:
            continue
        name, url = (p.strip() for p in line.split("=", 1)) if "=" in line else ("", line)
        if not url:
            continue
        if not re.match(r"https?://", url, re.I):
            url = "http://" + url
        u = urllib.parse.urlparse(url)
        if u.port is None and u.hostname:   # keryx-miner's default API port
            url = url.replace(u.netloc, f"{u.netloc}:4067", 1)
        if urllib.parse.urlparse(url).path in ("", "/"):
            url = url.rstrip("/") + "/mmpos"
        name = (name or urllib.parse.urlparse(url).hostname or url)[:40]
        if name not in [r[0] for r in rigs]:
            rigs.append((name, url))
    return rigs[:64]


class FarmPoller:
    """Asks every rig's miner API every 15 s (in parallel) and stores the farm hashrate once a minute."""
    POLL_SEK = 15
    RECORD_SEK = 60

    def __init__(self, rec, local_fn):
        self.rec, self.local_fn = rec, local_fn
        self.rigs, self.include_local = [], True
        self.state = {}
        self.lock = threading.Lock()
        self._last_rec = 0.0
        threading.Thread(target=self._loop, daemon=True).start()

    def configure(self, rigs, include_local: bool):
        with self.lock:
            self.rigs, self.include_local = list(rigs), bool(include_local)

    def _poll(self, job):
        name, url, local = job
        try:
            data = self.local_fn() if local else fetch_miner_api(url)
        except Exception:
            data = None
        return name, url, local, data

    def _loop(self):
        time.sleep(3)   # let the first page run call configure() before the first round
        while True:
            try:
                with self.lock:
                    jobs = ([(LOCAL_RIG, "", True)] if self.include_local else []) + [(n, u, False) for n, u in self.rigs]
                if jobs:
                    with ThreadPoolExecutor(max_workers=min(16, len(jobs))) as ex:
                        res = list(ex.map(self._poll, jobs))
                    now = time.time()
                    with self.lock:
                        names = {j[0] for j in jobs}
                        for n in [n for n in self.state if n not in names]:
                            self.state.pop(n)
                        for name, url, local, data in res:
                            s = self.state.setdefault(name, {"name": name, "data": None, "last_ok": None})
                            s.update(url=url, local=local, ok=data is not None)
                            if data is not None:
                                s["data"], s["last_ok"] = data, now
                    if now - self._last_rec >= self.RECORD_SEK:
                        self._last_rec = now
                        self.rec.record_farm([(n, d["total_mhs"] if d else None, d is not None) for n, _, _, d in res])
            except Exception:
                pass
            time.sleep(self.POLL_SEK)

    def snapshot(self):
        with self.lock:
            order = ([LOCAL_RIG] if self.include_local else []) + [n for n, _ in self.rigs]
            return [dict(self.state[n]) for n in order if n in self.state]


# --- 7. DESIGN (CSS) ---
# --- Graphics from the assets/ folder (PNG, cut out). If one is missing, a fallback icon is drawn. ---
ASSET_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")


@st.cache_data(show_spinner=False)
def asset_uri(name: str):
    path = os.path.join(ASSET_DIR, f"{name}.png")
    if not os.path.exists(path):
        return None
    with open(path, "rb") as f:
        return "data:image/png;base64," + base64.b64encode(f.read()).decode()


CSS = """<style>
@import url('https://fonts.googleapis.com/css2?family=Rajdhani:wght@500;600;700&family=Orbitron:wght@700;800&display=swap');
:root { --neon:#3dff5f; --ink:#e3f6e8; --mute:#8fb59a; --line:rgba(61,255,95,.40); --pink:#ff4f86; --blue:#2db6ff; }
.stApp { color:var(--ink); background:
  radial-gradient(1100px 480px at 18% -8%, rgba(35,170,70,.22), transparent 62%),
  radial-gradient(800px 460px at 100% 0%, rgba(35,170,70,.14), transparent 60%),
  linear-gradient(rgba(61,255,95,.035) 1px, transparent 1px) 0 0/44px 44px,
  linear-gradient(90deg, rgba(61,255,95,.035) 1px, transparent 1px) 0 0/44px 44px,
  #010703; }
.stApp::after { content:""; position:fixed; inset:5px; border:1px solid rgba(61,255,95,.50); border-radius:10px; box-shadow:0 0 20px rgba(61,255,95,.28), inset 0 0 26px rgba(61,255,95,.10); pointer-events:none; z-index:40; }
.stApp, .stApp p, .stApp label, .stApp button, .stApp input, .stApp textarea, .stApp [data-testid="stMarkdownContainer"], .stApp [data-testid="stMetricValue"], .stApp [data-testid="stCaptionContainer"] { font-family:'Rajdhani', 'Segoe UI', sans-serif; }
.stApp label p, .stApp [data-testid="stWidgetLabel"] p { color:#dcefe1; }
#MainMenu, footer { visibility:hidden; }
header[data-testid="stHeader"] { background:transparent; }
[data-testid="stAppDeployButton"], [data-testid="stMainMenu"], [data-testid="stStatusWidget"] { display:none; }
/* Streamlit greys out the page while a refresh is still running; with a 3 s auto-refresh that looks like flicker */
[data-stale="true"], .stale-element, [data-testid="stAppViewBlockContainer"] .element-container { opacity:1 !important; transition:none !important; }
[data-testid="stExpandSidebarButton"] { opacity:.5; }
.block-container { padding:12px 22px 8px; max-width:1700px; }
[data-testid="stVerticalBlock"] { gap:.45rem; }
.stTabs [data-baseweb="tab-panel"], .stTabs [role="tabpanel"] { padding-top:.3rem; }
.stTabs { margin-top:8px; }

.pw { display:flex; min-width:0; filter:drop-shadow(0 0 7px rgba(61,255,95,.30)); }
.panel, .card { --c:14px; --c2:13.4px; flex:1; min-width:0; padding:1px; background:linear-gradient(135deg, rgba(61,255,95,.80), rgba(61,255,95,.30) 42%, rgba(61,255,95,.60)); clip-path:polygon(var(--c) 0, 100% 0, 100% calc(100% - var(--c)), calc(100% - var(--c)) 100%, 0 100%, 0 var(--c)); }
.panel > .in, .card > .in { height:100%; box-sizing:border-box; clip-path:polygon(var(--c2) 0, 100% 0, 100% calc(100% - var(--c2)), calc(100% - var(--c2)) 100%, 0 100%, 0 var(--c2)); background:linear-gradient(180deg, rgba(5,32,15,.93), rgba(2,14,7,.95)); }
.panel > .in { display:flex; flex-direction:column; padding:8px 14px 10px; }
.panel h4, .sec { margin:0 0 8px; padding:0; font-weight:700; font-size:17px; letter-spacing:.04em; color:var(--neon); text-shadow:0 0 8px rgba(61,255,95,.55); }
.sec { margin-top:12px; }

.hdr { display:flex; align-items:center; justify-content:space-between; gap:18px; }
.hdrp { --c:24px; --c2:23.4px; }
.hdrp > .in { padding:5px 20px 5px 16px; }
.hdr .brand { display:flex; align-items:center; gap:16px; min-width:0; }
/* animated logo and globe */
.hdr svg.logo.alogo { height:64px; overflow:visible; animation:ks-glow 3.2s ease-in-out infinite; }
.alogo .ks-sweep { animation:ks-sweep 4.5s linear infinite; filter:drop-shadow(0 0 3px #b6ffc4); }
.alogo .ks-scan { animation:ks-scan 3.6s ease-in-out infinite; }
@keyframes ks-glow { 0%,100% { filter:drop-shadow(0 0 6px rgba(61,255,95,.55)); } 50% { filter:drop-shadow(0 0 14px rgba(61,255,95,.95)); } }
@keyframes ks-sweep { to { stroke-dashoffset:-200; } }
@keyframes ks-scan { 0% { transform:translateY(0); opacity:0; } 15% { opacity:1; } 85% { opacity:1; } 100% { transform:translateY(86px); opacity:0; } }
.brandp > .in { position:relative; overflow:hidden; }
.brandp .aglobe { position:absolute; left:10px; bottom:0; height:92%; width:auto; filter:drop-shadow(0 0 6px rgba(61,255,95,.55)); }
.aglobe .gm { transform-box:fill-box; transform-origin:center; animation:ks-mer 12s linear infinite; }
.aglobe .gn { animation:ks-node 7s ease-in-out infinite alternate; filter:drop-shadow(0 0 4px #b6ffc4); }
@keyframes ks-mer { 0% { transform:scaleX(0); } 12.5% { transform:scaleX(.383); } 25% { transform:scaleX(.707); } 37.5% { transform:scaleX(.924); }
  50% { transform:scaleX(1); } 62.5% { transform:scaleX(.924); } 75% { transform:scaleX(.707); } 87.5% { transform:scaleX(.383); } 100% { transform:scaleX(0); } }
@keyframes ks-node { from { transform:translateX(calc(-1 * var(--rx))); } to { transform:translateX(var(--rx)); } }
@media (prefers-reduced-motion: reduce) { .alogo, .alogo *, .aglobe * { animation:none !important; } }
.hdr img.logo, .hdr svg.logo { height:58px; width:auto; flex:none; filter:drop-shadow(0 0 8px rgba(61,255,95,.6)); }
.hdr h1 { margin:0; padding:0; font-family:'Orbitron', sans-serif; font-weight:800; font-size:clamp(22px, 3vw, 42px); letter-spacing:.05em; line-height:1.05; color:var(--neon); text-shadow:0 0 14px rgba(61,255,95,.65); }
.hdr .subt { margin-top:6px; font-weight:600; font-size:clamp(11px, 1.2vw, 16px); letter-spacing:.34em; color:#d3ecd9; }
.pill { display:flex; align-items:center; gap:12px; padding:9px 22px; border:1px solid var(--line); border-radius:30px; background:rgba(2,18,8,.8); font-weight:600; font-size:18px; white-space:nowrap; }
.pill .sep { color:var(--mute); }
.bars { display:flex; align-items:flex-end; gap:3px; height:28px; margin-left:6px; }
.bars i { width:6px; background:var(--neon); box-shadow:0 0 6px rgba(61,255,95,.7); }
.led { display:inline-block; width:11px; height:11px; border-radius:50%; background:var(--neon); box-shadow:0 0 9px var(--neon); flex:none; }
.led.warn { background:#ffb020; box-shadow:0 0 9px #ffb020; }
.led.bad { background:#ff4f4f; box-shadow:0 0 9px #ff4f4f; }

.stTabs [role="tablist"], .stTabs [data-baseweb="tab-list"] { gap:6px; border-bottom:1px solid var(--line); background:transparent; }
.stTabs .react-aria-SelectionIndicator, .stTabs [data-baseweb="tab-highlight"], .stTabs [data-baseweb="tab-border"] { display:none !important; }
.stTabs [role="tab"] { display:flex; align-items:center; gap:10px; height:auto; padding:7px 44px 7px 18px; background:rgba(2,18,8,.85); border:1px solid rgba(61,255,95,.22); border-bottom:none; border-radius:6px 6px 0 0; clip-path:polygon(0 0, calc(100% - 22px) 0, 100% 100%, 0 100%); opacity:1; }
.stTabs [role="tab"]::before { content:""; width:28px; height:28px; flex:none; background:var(--icon, none) center/contain no-repeat; }
.stTabs [role="tab"] p { font-weight:700; font-size:17px; letter-spacing:.05em; color:#9fdcae; margin:0; }
.stTabs [role="tab"][aria-selected="true"] { background:linear-gradient(180deg, rgba(61,255,95,.30), rgba(61,255,95,.05)); border-color:var(--neon); }
.stTabs [role="tab"][aria-selected="true"] p { color:#fff; text-shadow:0 0 8px rgba(61,255,95,.7); }

.layout { display:grid; grid-template-columns:minmax(0,3fr) minmax(0,2fr); gap:9px; margin-top:6px; }
.cards { display:grid; grid-template-columns:repeat(4, minmax(0,1fr)); gap:9px; flex:1; align-items:stretch; }
.cards.n2 { grid-template-columns:repeat(2, minmax(0,1fr)); }
.cards.n3 { grid-template-columns:repeat(3, minmax(0,1fr)); }
.cards.n5 { grid-template-columns:repeat(5, minmax(0,1fr)); }
.cw { display:flex; min-width:0; filter:drop-shadow(0 0 5px rgba(61,255,95,.22)); }
.card { --c:9px; --c2:8.4px; }
.card > .in { display:flex; align-items:center; gap:10px; padding:9px 10px 9px 14px; box-shadow:inset 3px 0 0 var(--neon); }
.cards.vert .card > .in { flex-direction:column; align-items:flex-start; gap:4px; }
.card .ico { flex:none; display:flex; align-items:center; }
.card .ic { width:36px; height:36px; display:block; object-fit:contain; }
.card svg.ic { width:32px; height:32px; color:var(--neon); filter:drop-shadow(0 0 5px rgba(61,255,95,.6)); }
.card .cbody { min-width:0; }
.card .lbl, .cur .lbl { font-weight:600; font-size:14px; letter-spacing:.07em; color:#dcefe1; }
.card .val, .cur .val { word-break:normal; overflow-wrap:normal; font-weight:700; font-size:clamp(16px, 1.3vw, 26px); line-height:1.1; color:var(--neon); text-shadow:0 0 9px rgba(61,255,95,.45); }
.card .val .u { font-size:.6em; letter-spacing:.04em; white-space:nowrap; }
.card .sub { margin-top:1px; font-size:15px; color:#b9d6c0; }

.netwrap { display:flex; gap:12px; align-items:stretch; flex:1; }
.chartbox { position:relative; flex:1; min-width:0; }
.legend { display:flex; flex-wrap:wrap; gap:14px; justify-content:flex-end; font-size:14px; color:#dcefe1; }
.legend .dot { display:inline-block; width:10px; height:10px; border-radius:50%; margin-right:6px; }
.cur { align-self:center; padding:8px 16px; text-align:center; border:1px solid var(--line); border-radius:4px; background:rgba(2,20,9,.7); }
svg.chart { width:100%; height:auto; display:block; }
svg.chart .grid { stroke:rgba(61,255,95,.16); stroke-width:1; }
svg.chart text { fill:#cfe9d6; font-size:11px; font-family:'Rajdhani', sans-serif; }

table.tbl { width:100%; border-collapse:collapse; border:none; font-size:16px; }
table.tbl tr { border:none; background:transparent; }
table.tbl td { padding:2px 8px; color:#e6f5ea; white-space:nowrap; border:none; border-bottom:1px solid rgba(61,255,95,.12); background:transparent; }
table.tbl td.r { text-align:right; }
table.tbl th { text-align:left; padding:5px 8px; font-weight:600; color:#8fb59a; white-space:nowrap; border:none; border-bottom:1px solid var(--line); background:transparent; }
.tblwrap { overflow-x:auto; margin:6px 0 4px; padding:6px 10px; border:1px solid var(--line); border-radius:6px; background:rgba(2,20,9,.72); }
table.tbl td.t { font-weight:700; }
table.tbl tr.me td { background:rgba(61,255,95,.18); color:#fff; }
table.tbl tr.me td:first-child { box-shadow:inset 3px 0 0 var(--neon); }

.foot { display:grid; grid-template-columns:minmax(0,1.15fr) minmax(0,1.25fr) minmax(0,.9fr); gap:10px; margin-top:10px; }
.stats { display:flex; flex-wrap:wrap; gap:22px; align-items:center; }
.stat { display:flex; align-items:center; gap:10px; font-size:15px; line-height:1.2; }
.stat b { color:var(--neon); font-weight:700; }
.stat.bad b { color:#ff6b6b; }
.stat.warn b { color:#ffb020; }
.stat img.ic, .earn img.ic { width:34px; height:34px; object-fit:contain; flex:none; }
.earn { display:flex; flex-wrap:wrap; gap:26px; align-items:center; }
.earn .e { display:flex; align-items:center; gap:12px; font-size:16px; line-height:1.3; }
.earn svg.ic { width:34px; height:34px; color:var(--neon); }
.brandp > .in { background-repeat:no-repeat; background-position:left center, 0 0; background-size:auto 135%, cover; }
.brandbox { display:flex; align-items:center; justify-content:flex-end; flex:1; text-align:right; min-height:54px; }
.brandbox .n { font-family:'Orbitron', sans-serif; font-size:24px; color:var(--neon); text-shadow:0 0 10px rgba(61,255,95,.6); }
.brandbox .t { font-size:12px; letter-spacing:.12em; color:#8cf0a1; font-weight:700; line-height:1.3; }

.update { margin:0 0 10px; padding:12px 16px; border:1px solid var(--neon); border-left:4px solid var(--neon); border-radius:6px; background:rgba(61,255,95,.10); box-shadow:0 0 16px rgba(61,255,95,.18); font-size:16px; }
.alert { margin:0 0 10px; padding:12px 16px; border:1px solid #ff4f86; border-left:4px solid #ff4f86; border-radius:6px; background:rgba(255,79,134,.10); box-shadow:0 0 16px rgba(255,79,134,.2); font-size:16px; }
.alert h4 { margin:0 0 6px; padding:0; font-size:17px; letter-spacing:.04em; color:#ff4f86; }
.nodeline { margin-top:6px; font-size:12.5px; color:#8fb59a; letter-spacing:.03em; }
.update h4 { margin:0 0 6px; padding:0; font-size:17px; letter-spacing:.04em; color:var(--neon); }
.update a { margin-left:10px; padding:2px 10px; border-radius:3px; background:var(--neon); color:#010703 !important; font-weight:700; font-size:13px; text-decoration:none; }
.bar { height:10px; margin-top:10px; border:1px solid var(--line); border-radius:6px; background:rgba(2,20,9,.8); overflow:hidden; }
.bar i { display:block; height:100%; background:linear-gradient(90deg, #1fae3f, var(--neon)); box-shadow:0 0 10px rgba(61,255,95,.6); }
.srow { display:flex; align-items:flex-start; gap:10px; padding:5px 0; font-size:16px; color:#dcefe1; }
.srow .led { margin-top:5px; }
div[data-testid="stMetric"] { padding:10px 14px; border:1px solid rgba(61,255,95,.28); border-radius:6px; background:rgba(2,20,9,.72); box-shadow:inset 3px 0 0 var(--neon); }
div[data-testid="stMetricLabel"] p { color:#dcefe1; letter-spacing:.06em; font-weight:600; }
div[data-testid="stMetricValue"] { color:var(--neon); font-weight:700; text-shadow:0 0 8px rgba(61,255,95,.4); }
@media (max-width:1050px) { .layout, .foot { grid-template-columns:minmax(0,1fr); } .cards, .cards.n3, .cards.n5 { grid-template-columns:repeat(2, minmax(0,1fr)); } .hdr { flex-wrap:wrap; } .brandbox { justify-content:flex-start; } }
@media (max-width:620px) { .cards, .cards.n3, .cards.n5 { grid-template-columns:minmax(0,1fr); } .netwrap { flex-direction:column; } }

/* ---- OS look: taskbar at the bottom (tabs), tray with clock, window title bars on panels ---- */
.block-container { padding-bottom:96px; }
.stTabs { margin-top:2px; }
.stTabs [role="tablist"], .stTabs [data-baseweb="tab-list"] { position:fixed; left:0; right:0; bottom:0; z-index:999; gap:8px; height:62px; box-sizing:border-box; align-items:center; padding:0 300px 0 84px; border-bottom:none; border-top:1px solid var(--neon); background:linear-gradient(180deg, rgba(4,26,12,.97), rgba(1,9,4,.99)); box-shadow:0 -8px 32px rgba(61,255,95,.16); overflow-x:auto; }
.stTabs [role="tablist"]::before { content:""; position:fixed; left:18px; bottom:9px; width:44px; height:44px; border-radius:12px; border:1px solid rgba(61,255,95,.55); background:rgba(61,255,95,.10) var(--logo, none) center/72% no-repeat; box-shadow:0 0 14px rgba(61,255,95,.35); }
.stTabs [role="tab"] { position:relative; clip-path:none; border-radius:10px; border:1px solid transparent; padding:6px 18px 6px 12px; background:transparent; height:46px; }
.stTabs [role="tab"]::before { width:26px; height:26px; }
.stTabs [role="tab"] p { font-size:16px; }
.stTabs [role="tab"]:hover { background:rgba(61,255,95,.08); border-color:rgba(61,255,95,.25); }
.stTabs [role="tab"][aria-selected="true"] { background:linear-gradient(180deg, rgba(61,255,95,.22), rgba(61,255,95,.06)); border-color:rgba(61,255,95,.6); box-shadow:0 0 14px rgba(61,255,95,.25); }
.stTabs [role="tab"][aria-selected="true"]::after { content:""; position:absolute; left:22%; right:22%; bottom:-1px; height:3px; border-radius:3px; background:var(--neon); box-shadow:0 0 8px var(--neon); }
.tray { position:fixed; right:18px; bottom:9px; z-index:1000; height:44px; box-sizing:border-box; display:flex; align-items:center; gap:12px; padding:0 16px; border:1px solid rgba(61,255,95,.40); border-radius:12px; background:rgba(2,16,7,.92); font-weight:700; font-size:15px; letter-spacing:.04em; color:#d3ecd9; white-space:nowrap; }
.tray .led { width:9px; height:9px; }
.tray .d { color:var(--mute); font-weight:600; }
.panel h4 { display:flex; align-items:center; padding-bottom:7px; margin:0 0 10px; border-bottom:1px solid rgba(61,255,95,.20); }
.panel h4::after { content:""; margin-left:auto; flex:none; width:46px; height:10px; opacity:.9;
  background:radial-gradient(circle at 5px 5px, #ff4f86 4px, transparent 4.6px), radial-gradient(circle at 23px 5px, #ffc247 4px, transparent 4.6px), radial-gradient(circle at 41px 5px, #3dff5f 4px, transparent 4.6px); }
/* ---- Start menu: the sidebar opens as a panel above the start button ---- */
#ks-start { position:fixed; left:18px; bottom:9px; z-index:1002; width:44px; height:44px; padding:0; cursor:pointer; border-radius:12px;
  border:1px solid rgba(61,255,95,.55); background:rgba(61,255,95,.10) var(--logo, none) center/72% no-repeat;
  box-shadow:0 0 14px rgba(61,255,95,.35); transition:background-color .15s, box-shadow .15s, transform .1s; }
#ks-start:hover { background-color:rgba(61,255,95,.22); box-shadow:0 0 20px rgba(61,255,95,.6); }
#ks-start:active { transform:scale(.94); }
body:has([data-testid="stSidebar"][data-collapsed="false"]) #ks-start { background-color:rgba(61,255,95,.28); border-color:var(--neon); box-shadow:0 0 22px rgba(61,255,95,.7); }
.stTabs [role="tablist"]::before { display:none; }
@media (min-width:821px) {
  section[data-testid="stSidebar"] { position:fixed !important; left:12px !important; top:auto !important; bottom:70px !important; z-index:1001;
    width:390px !important; min-width:390px !important; max-width:390px !important; height:min(78vh, 820px) !important;
    border:1px solid var(--neon); border-radius:14px; overflow:hidden; background:linear-gradient(180deg, rgba(5,32,15,.98), rgba(1,10,4,.99));
    box-shadow:0 0 34px rgba(61,255,95,.30), 0 18px 50px rgba(0,0,0,.6); transform-origin:bottom left; transition:opacity .16s ease, transform .16s ease !important; }
  section[data-testid="stSidebar"][data-collapsed="true"] { opacity:0; transform:translateY(14px) scale(.97) !important; pointer-events:none; }
  section[data-testid="stSidebar"] > div { width:100% !important; }
  [data-testid="stSidebarHeader"], [data-testid="stExpandSidebarButton"], [data-testid="stSidebarCollapsedControl"],
  [data-testid="stSidebarCollapseButton"], [data-testid="stSidebarResizeHandle"], section[data-testid="stSidebar"] [data-testid="stSidebarUserContent"] ~ div:empty { display:none !important; }
  [data-testid="stSidebarContent"] { padding-bottom:12px; background:linear-gradient(180deg, #05200f, #010a04) !important; }
  section[data-testid="stSidebar"] > div:first-child { background:#03150a !important; }
  [data-testid="stSidebarContent"]::before { content:"// START"; display:block; padding:14px 18px 8px; font-family:'Orbitron', sans-serif; font-size:14px;
    letter-spacing:.18em; color:var(--neon); text-shadow:0 0 8px rgba(61,255,95,.6); border-bottom:1px solid rgba(61,255,95,.25); }
}
[data-testid="stElementContainer"]:has(iframe[height="0"]), .element-container:has(iframe[height="0"]) { display:none; }
@media (max-width:820px) { #ks-start { display:none; } [data-testid="stSidebarContent"] { padding-bottom:84px; } }
@media (max-width:1600px) { .stTabs [role="tablist"], .stTabs [data-baseweb="tab-list"] { gap:4px; padding-right:220px; } .stTabs [role="tab"] { padding:6px 12px 6px 9px; gap:7px; } .stTabs [role="tab"]::before { width:22px; height:22px; } .stTabs [role="tab"] p { font-size:14px; } .tray .d { display:none; } }
@media (max-width:1300px) { .stTabs [role="tab"]:not([aria-selected="true"]) p { display:none; } }
@media (max-width:820px) { .stTabs [role="tablist"], .stTabs [data-baseweb="tab-list"] { padding:0 10px 0 10px; } .stTabs [role="tablist"]::before, .tray { display:none; } .stTabs [role="tab"] p { font-size:13px; } }
</style>"""
st.markdown(CSS, unsafe_allow_html=True)

# Start button: a real button in the taskbar that opens / closes the sidebar as a start menu.
# The script is copied into the page itself (not the component frame), so it keeps working when Streamlit redraws.
_START_JS = r"""
(function () {
  const d = document;
  // Browser translation (e.g. Edge/Chrome "translate this page") rewrites text nodes and breaks React updates
  // ("removeChild ... is not a child of this node"). The dashboard is in English on purpose: tell browsers not to translate.
  d.documentElement.setAttribute('translate', 'no');
  d.documentElement.classList.add('notranslate');
  if (!d.querySelector('meta[name="google"][content="notranslate"]')) {
    const m = d.createElement('meta'); m.name = 'google'; m.content = 'notranslate'; d.head.appendChild(m);
  }
  if (d.getElementById('ks-start')) return;
  const b = d.createElement('button');
  b.id = 'ks-start'; b.type = 'button'; b.title = 'Start menu (settings)'; b.setAttribute('aria-label', 'Start menu');
  d.body.appendChild(b);
  const bar = () => d.querySelector('section[data-testid="stSidebar"]');
  const isOpen = () => { const s = bar(); if (!s) return false;
    const c = s.getAttribute('data-collapsed'); if (c !== null) return c === 'false';
    return s.getBoundingClientRect().width > 60 && getComputedStyle(s).opacity !== '0'; };
  const pick = (sel) => { for (const q of sel) { const e = d.querySelector(q); if (e) return e.tagName === 'BUTTON' ? e : (e.querySelector('button') || e); } return null; };
  const toggle = () => { const t = isOpen()
      ? pick(['[data-testid="stSidebarCollapseButton"]', '[data-testid="stSidebarHeader"] button'])
      : pick(['[data-testid="stExpandSidebarButton"]', '[data-testid="stSidebarCollapsedControl"]']);
    if (t) t.click(); };
  b.addEventListener('click', (e) => { e.stopPropagation(); toggle(); });
  d.addEventListener('keydown', (e) => { if (e.key === 'Escape' && isOpen()) toggle(); });
  d.addEventListener('mousedown', (e) => {
    if (!isOpen() || window.innerWidth <= 820) return;
    const s = bar(); const t = e.target;
    if ((s && s.contains(t)) || b.contains(t) || (t.closest && t.closest('[data-baseweb="popover"], [role="listbox"], [role="dialog"], [data-baseweb="tooltip"]'))) return;
    toggle();
  }, true);
})();
"""
try:   # newer Streamlit runs the script directly in the page
    st.html(f"<script>{_START_JS}</script>", unsafe_allow_javascript=True)
except TypeError:   # older Streamlit: run it from a component frame and copy it into the page
    components.html("<script>(function(){var d=window.parent.document;if(d.getElementById('ks-start-js'))return;"
                    "var s=d.createElement('script');s.id='ks-start-js';s.textContent=" + json.dumps(_START_JS) + ";d.head.appendChild(s);})();</script>",
                    height=0)

# Dynamic CSS parts: tab icons and globe from the assets/ folder
_dyn = "".join(
    f'.stTabs [role="tab"]:nth-of-type({i}) {{ --icon:url("{uri}"); }}'
    for i, n in enumerate(("tab_k", "chip", "cube", "tab_brain", "tab_brain", "tab_gear"), start=1) if (uri := asset_uri(n)))
if (_logo := asset_uri("logo")):
    _dyn += f':root {{ --logo:url("{_logo}"); }}'
if _dyn:
    st.markdown(f"<style>{_dyn}</style>", unsafe_allow_html=True)

# --- Saved settings (address, manual value) ---
STATE_FILE = os.path.join(HOME_DIR, "sentinel_state.json")


def load_state() -> dict:
    try:
        with open(STATE_FILE, encoding="utf-8") as f:
            d = json.load(f)
            return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def save_state(**updates) -> None:
    state = load_state()
    if all(state.get(k) == v for k, v in updates.items()):
        return
    state.update(updates)
    try:
        with open(STATE_FILE, "w", encoding="utf-8") as f:
            json.dump(state, f, indent=2)
    except OSError:
        pass


_ps0 = load_state()   # privacy switches apply from the very first start, before the start menu is drawn
for _k in ONLINE:
    ONLINE[_k] = bool(_ps0.get(f"online_{_k}", True)) and not _OFF


# --- 7b. ASK KERYX AI (generic client; the official query API is not published yet) ---
AI_BODY_DEFAULT = '{"prompt": "{question}", "tier": "{tier}", "context": "{context}"}'
ANSWER_KEYS = ("answer", "text", "response", "output", "content", "result", "message")
SOURCE_KEYS = ("sources", "citations", "references", "results", "web_results")


def _fill(obj, mapping):
    if isinstance(obj, str):
        for k, v in mapping.items():
            obj = obj.replace("{" + k + "}", v)
        return obj
    if isinstance(obj, list):
        return [_fill(x, mapping) for x in obj]
    if isinstance(obj, dict):
        return {k: _fill(v, mapping) for k, v in obj.items()}
    return obj


def _extract_answer(d):
    """Tolerant: top-level key, OpenAI-style choices[0].message.content, or nested dicts."""
    if isinstance(d, str):
        return d
    if isinstance(d, dict):
        ch = d.get("choices")
        if isinstance(ch, list) and ch and isinstance(ch[0], dict):
            msg = ch[0].get("message") or ch[0]
            if isinstance(msg, dict) and isinstance(msg.get("content") or msg.get("text"), str):
                return msg.get("content") or msg.get("text")
        for k in ANSWER_KEYS:
            v = d.get(k)
            if isinstance(v, str) and v.strip():
                return v
            if isinstance(v, dict):
                r = _extract_answer(v)
                if r:
                    return r
        for v in d.values():
            if isinstance(v, dict):
                r = _extract_answer(v)
                if r:
                    return r
    return None


def _extract_sources(d):
    """List of (title, url) – accepts strings or dicts with url/link/href and title/name/source."""
    found = None
    if isinstance(d, dict):
        for k in SOURCE_KEYS:
            if isinstance(d.get(k), list):
                found = d[k]
                break
        if found is None:
            for v in d.values():
                if isinstance(v, dict):
                    r = _extract_sources(v)
                    if r:
                        return r
    out = []
    for it in found or []:
        if isinstance(it, str):
            title, url = it, it
        elif isinstance(it, dict):
            url = next((str(it[k]) for k in ("url", "link", "href", "uri") if it.get(k)), "")
            title = next((str(it[k]) for k in ("title", "name", "source", "site") if it.get(k)), url)
        else:
            continue
        out.append((title, url if url.startswith(("http://", "https://")) else ""))
    return out


def ask_ai(url: str, token: str, body_tpl: str, question: str, tier: str, ctx: str):
    """POSTs the question. Returns dict(answer, sources, raw, error)."""
    if not url.startswith(("http://", "https://")):
        return {"error": "Gateway URL must start with http:// or https://"}
    try:
        body = _fill(json.loads(body_tpl), {"question": question, "tier": tier, "context": ctx, "model": f"keryx-{tier.lower()}"})
    except json.JSONDecodeError as e:
        return {"error": f"Request body template is not valid JSON: {e}"}
    headers = {"Content-Type": "application/json", "Accept": "application/json", "User-Agent": "KeryxSentinel",
               # same question within 10 min -> same key: keryx-gateway returns the saved answer instead of paying twice
               "Idempotency-Key": hashlib.sha256(f"{json.dumps(body, sort_keys=True)}|{int(time.time() // 600)}".encode()).hexdigest()[:40]}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    try:
        req = urllib.request.Request(url, data=json.dumps(body).encode(), headers=headers, method="POST")
        with urllib.request.urlopen(req, timeout=90) as r:
            raw = r.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        extra = {401: "wrong or missing API key", 402: "above the gateway's per-request spending limit, or payment required",
                 429: "daily limit reached or gateway busy", 503: "Keryx requests paused or web search unavailable – nothing was paid",
                 504: "answer is late – ask the same question again within 10 minutes to get it without paying twice"}.get(e.code)
        return {"error": f"HTTP {e.code}{' (' + extra + ')' if extra else ''}: {e.read().decode('utf-8', errors='replace')[:300]}"}
    except Exception as e:
        return {"error": f"{type(e).__name__}: {e}"}
    try:
        d = json.loads(raw)
    except json.JSONDecodeError:
        return {"answer": raw[:6000], "sources": [], "raw": raw[:500]}
    ans = _extract_answer(d)
    if ans is None:
        return {"error": f"No answer field found. Raw response: {raw[:400]}"}
    srcs = []
    try:   # OpenAI-style url_citation annotations (keryx-gateway web search)
        for a in d["choices"][0]["message"].get("annotations") or []:
            c = a.get("url_citation") or {}
            if c.get("url"):
                srcs.append((str(c.get("title") or c["url"]), str(c["url"])))
    except (KeyError, IndexError, TypeError, AttributeError):
        pass
    receipt = d.get("keryx") if isinstance(d, dict) and isinstance(d.get("keryx"), dict) else None
    return {"answer": ans, "sources": srcs or _extract_sources(d), "raw": raw[:500], "receipt": receipt}


def md_safe(text: str) -> str:
    return text.replace("[", "(").replace("]", ")").replace("\n", " ").strip()


# --- 8. SIDEBAR (settings) ---
with st.sidebar:
    _lang_saved = load_state().get("lang") or _default_lang()
    LANG = st.selectbox("🌐 Language / Sprache / Язык / 语言", list(LANGS), format_func=LANGS.get,
                        index=list(LANGS).index(_lang_saved) if _lang_saved in LANGS else 0, key="lang")
    save_state(lang=LANG)
    st.markdown("### ⚙️ " + T("Settings"))
    goal_coins = st.number_input(T("Goal (KRX)"), min_value=1, value=DEFAULT_GOAL, step=100_000)
    reward = st.number_input(T("Reward / Block (KRX)"), min_value=0.0, value=DEFAULT_REWARD,
                             step=0.0001, format="%.4f")
    wallet_address = st.text_input(
        T("Wallet address"), value=load_state().get("address", WALLET_ADDRESS),
        help=T("Starts with keryx: – the balance is fetched from the blockchain API for it. "
               "A pool login like keryx:ADDRESS.rig01 also works – the worker name is ignored."),
    ).strip()
    if wallet_address.startswith("keryx:") and "." in wallet_address:   # pool login "address.worker"
        wallet_address = wallet_address.split(".", 1)[0]
    if wallet_address and not wallet_address.startswith("keryx:"):
        st.warning(T("Address should start with “keryx:”."))
    manual_wallet = st.number_input(
        T("Wallet manual (KRX, fallback)"), min_value=0.0,
        value=float(load_state().get("manual_wallet", 0.0)), step=1000.0,
        help=T("Only used if the wallet API does not respond."),
    )
    _st = load_state()
    mode = st.radio(T("Mining mode"), ["Solo", "Pool"], index=1 if _st.get("mode") == "Pool" else 0, format_func=T,
                    horizontal=True, help=T("Pool: rewards come via shares from the pool, not from your own blocks."))
    pool_api = ""
    pool_fee = 0.0
    pool_addr = _st.get("pool_addr", "")
    if mode == "Pool":
        pool_api = st.text_input(T("Pool API URL (optional)"), value=_st.get("pool_api", os.getenv("KERYX_POOL_API", "")),
                                 help=T("JSON URL of your pool for your wallet, {address} is replaced. "
                                        "Recognized e.g.: pending/unpaid, paid, hashrate.")).strip()
        pool_fee = st.number_input(T("Pool fee (%)"), min_value=0.0, max_value=100.0,
                                   value=float(_st.get("pool_fee", 0.0)), step=0.1,
                                   help=T("Suprnova (krx.suprnova.cc) charges 1 %."))
        pool_addr = st.text_input(T("Mining address of the pool (optional)"), value=pool_addr,
                                  help=T("The keryx: address that receives the pool's block rewards (see the pool website or its blocks in the explorer). "
                                         "Shows the pool's holder reward bracket and inference service, which decide how much of each block the pool keeps.")).strip()
    miner_build = st.radio(T("Miner build"), ["Suprnova fork (keryx-miner-supr)", "Official (keryx-miner)"],
                           index=1 if _st.get("miner_build") == "official" else 0, format_func=T,
                           help=T("The two builds have different version numbers (fork 0.18.x, official 0.6.x). "
                                  "Pick yours so the update check and the diagnosis compare against the right releases."))
    official_miner = miner_build.startswith("Official")
    miner_version = st.text_input(
        T("Miner version (local)"), value=_st.get("miner_version", os.getenv("KERYX_MINER_VERSION", "0.6.3" if official_miner else "0.18.4")),
        help=T("Version of your miner (e.g. 0.18.4 for the fork, 0.6.3 for the official build). "
               "The update banner only appears if GitHub has a higher version."),
    ).strip().lstrip("vV")
    with st.expander("⛏ " + T("Advanced: miner API (optional)")):
        st.caption(T("Start the miner with --api-bind 127.0.0.1:4067 to get live hashrate per GPU. "
                     "If the API does not answer, the values come from the log as before."))
        miner_api = st.text_input(T("Miner API URL"), value=_st.get("miner_api", MINER_API_DEFAULT),
                                  help=T("mmpOS-format JSON of keryx-miner. Leave empty to disable.")).strip()
    with st.expander("🏭 " + T("Farm: other rigs (optional)")):
        st.caption(T("One rig per line: name = miner API address. On each rig start the miner with --api-bind 0.0.0.0:4067 "
                     "so this PC can reach it. Only do this inside your home network and never forward port 4067 in your router."))
        farm_text = st.text_area(T("Rigs"), value=_st.get("farm_rigs", ""), height=120,
                                 placeholder="Rig-2 = 192.168.1.21:4067\nRig-3 = 192.168.1.22:4067")
        farm_local = st.checkbox(T("Include this PC"), value=bool(_st.get("farm_local", True)))
        farm_rigs = parse_rigs(farm_text)
        if farm_text.strip():
            st.caption(T("{n} rigs recognized.", n=len(farm_rigs)))
    st.session_state.setdefault("currency", _st.get("currency", "USD") if _st.get("currency", "USD") in CURRENCIES else "USD")
    currency = st.selectbox(T("Currency"), list(CURRENCIES), key="currency",
                            help=T("Currency for balances and earnings. The KRX price is quoted in USD and converted."))
    kwh_price = st.number_input(T("Electricity price (per kWh, in your currency)"), min_value=0.0,
                                value=float(_st.get("kwh_price", 0.0)), step=0.01, format="%.3f",
                                help=T("Used for the power-cost and net-profit estimate. 0 = hide costs."))
    with st.expander("🔔 " + T("Advanced: webhook alerts (optional)")):
        st.caption(T("Leave empty to disable. Works with any Discord or Slack webhook URL."))
        webhook_url = st.text_input(T("Webhook URL"), value=_st.get("webhook_url", os.getenv("KERYX_WEBHOOK", "")),
                                    type="password", placeholder="https://discord.com/api/webhooks/…",
                                    help=T("You get a message when the miner/node stops, the GPU gets too hot or the hashrate drops. "
                                           "Treat the URL like a password.")).strip()
        drop_on = st.checkbox(T("Hashrate-drop alert"), value=bool(_st.get("drop_on", True)),
                              help=T("Compares the last 10 min with the 24 h before. Needs at least 3 h of recorded history."))
        drop_pct = st.slider(T("Alert if hashrate is lower by (%)"), 10, 80, int(_st.get("drop_pct", 30)), 5, disabled=not drop_on)
        if st.button(T("Send test message")):
            _t = Alerter.__new__(Alerter)
            _t.url = webhook_url
            st.session_state["wh_test"] = Alerter.send(_t, "🔔 Keryx Sentinel: " + T("test message – alerts are working."))
        if "wh_test" in st.session_state:
            st.caption("✅ " + T("Sent.") if not st.session_state["wh_test"] else "❌ " + T("Failed: {err}", err=st.session_state['wh_test']))
        st.caption(T("Sent by a background thread, only while Streamlit is running. The URL is stored in sentinel_state.json (kept out of git)."))
    with st.expander("🧠 " + T("AI gateway (beta)")):
        st.caption(T("Works with the official keryx-gateway (github.com/Keryx-Labs/keryx-gateway): start it on this PC, "
                     "then enter http://127.0.0.1:8788 and the gateway's API key (KERYX_GATEWAY_API_KEY). "
                     "Requests are paid from the gateway's own wallet – the Sentinel never sees a key."))
        ai_url = st.text_input(T("Gateway URL"), value=_st.get("ai_url", os.getenv("KERYX_AI_URL", "")),
                               placeholder="http://127.0.0.1:8788").strip()
        ai_token = st.text_input(T("Bearer token (optional)"), type="password",
                                 help=T("Not saved to disk – you have to enter it again after a restart."))
        ai_fmt = st.radio(T("Request format"), ["OpenAI-compatible", "Custom JSON"], horizontal=True, format_func=T,
                          index=1 if _st.get("ai_fmt") == "custom" else 0,
                          help=T("OpenAI-compatible fits a local keryx-gateway (…/v1/chat/completions). Use Custom for anything else."))
        if ai_fmt == "OpenAI-compatible":
            _m = _st.get("ai_model", "auto")
            ai_model = st.text_input(T("Model name"), value="auto" if _m in ("", "keryx") else _m,
                                     help=T("auto = the tier you pick in the Ask tab (keryx-t2 … keryx-t7, as keryx-gateway names them). "
                                            "Or enter a fixed model name."))
            ai_body = json.dumps({"model": "{model}" if ai_model.strip().lower() in ("", "auto") else ai_model,
                                  "messages": [{"role": "user", "content": "{question}"}], "max_tokens": 1024})
        else:
            ai_model = _st.get("ai_model", "auto")
            ai_body = st.text_area(T("Request body (JSON template)"),
                                   value=_st.get("ai_body", AI_BODY_DEFAULT), height=110,
                                   help=T("Placeholders {question}, {tier}, {context} and {model} are replaced in all string values."))
    ai_url_call = ai_url
    if ai_fmt == "OpenAI-compatible" and ai_url and not ai_url.rstrip("/").endswith("/chat/completions"):
        ai_url_call = ai_url.rstrip("/") + ("/chat/completions" if ai_url.rstrip("/").endswith("/v1") else "/v1/chat/completions")
    with st.expander("🩺 " + T("Diagnosis AI (optional)")):
        st.caption(T("The rule-based diagnosis always runs. This optionally lets a language model explain it in plain words. "
                     "Default is a local Ollama – the data (anonymized) never leaves your PC. "
                     "Note: a model on the mining GPU competes with the miner; use the CPU or another PC if the hashrate drops."))
        llm_url = st.text_input(T("Endpoint (OpenAI-compatible)"), value=_st.get("llm_url", "http://localhost:11434"))
        llm_model = st.text_input(T("Model"), value=_st.get("llm_model", "qwen3:8b"),
                                  help=T("Any model you have pulled, e.g. qwen3:8b, llama3.1:8b. 7–14 B parameters give useful answers."))
        llm_token = st.text_input(T("API key (only for cloud services)"), type="password",
                                  help=T("Not saved to disk. If you use a cloud endpoint, the anonymized facts are sent to that provider."))
    save_state(llm_url=llm_url, llm_model=llm_model, miner_build="official" if official_miner else "fork")
    save_state(address=wallet_address, manual_wallet=manual_wallet, mode=mode,
               pool_api=pool_api, pool_fee=pool_fee, pool_addr=pool_addr, miner_version=miner_version, miner_api=miner_api,
               ai_url=ai_url, ai_body=ai_body if ai_fmt == "Custom JSON" else _st.get("ai_body", AI_BODY_DEFAULT),
               ai_fmt="custom" if ai_fmt == "Custom JSON" else "openai", ai_model=ai_model, currency=currency,
               webhook_url=webhook_url, drop_on=drop_on, drop_pct=drop_pct, kwh_price=kwh_price,
               farm_rigs=farm_text, farm_local=farm_local)
    hist_label = st.radio(T("History (charts)"), ["15 min", "1 h", "6 h", "24 h"], horizontal=True,
                          help=T("Saved to keryx_data.db every 5 s while Streamlit is running (even without an open browser)."))
    hist_secs = {"15 min": 900, "1 h": 3600, "6 h": 21600, "24 h": 86400}[hist_label]
    st.caption(T("Refreshes every {n} s", n=REFRESH_SEK))

SYM_PLAIN = CURRENCIES[currency]                  # for plain text / tables
SYM = SYM_PLAIN.replace("$", "&#36;")             # for HTML cards (a bare $ would trigger LaTeX)
SYM_MD = SYM_PLAIN.replace("$", "\\$")            # for st.caption / markdown

feed = start_feed()
feed.set_address(wallet_address)
node = start_node()
node.set_address(wallet_address)


def _sample_metrics():
    tot = gpu_totals(gpu_readings()) or (0.0, 0.0, 0.0)
    api = fetch_miner_api(miner_api)
    mhs = api["total_mhs"] if api else parse_mhs(get_miner_stats(miner_log_file)["hashrate"])
    return tot[0], tot[1], psutil.virtual_memory().percent, feed.snapshot()["bps"] * 60, mhs, tot[2]


def _sample_balance():
    s = node.snapshot()
    return (node.address, s["balance"]) if node.address and s["balance"] is not None else None


@st.cache_resource
def start_recorder():
    return Recorder(_sample_metrics, _sample_balance)


recorder = start_recorder()


def _alert_state():
    t = _sample_metrics()[0]
    return node.snapshot()["fresh"], t, t > 0


@st.cache_resource
def start_alerter():
    return Alerter(_alert_state, recorder)


alerter = start_alerter()
alerter.configure(webhook_url, drop_on, drop_pct)


def _merged_gpus():
    return merge_gpus(gpu_readings(), fetch_miner_api(miner_api))


def _sample_gpus():
    return [(g["index"], g["temp"], g["power"], g["mhs"]) for g in _merged_gpus()]


def _local_rig():
    api = fetch_miner_api(miner_api)
    if api:
        return api
    s = get_miner_stats(miner_log_file)
    if not s["ok"]:
        return None
    return {"per_gpu": [], "total_mhs": parse_mhs(s["hashrate"]), "accepted": None, "invalid": None, "rejected": None,
            "name": "", "version": miner_version}


@st.cache_resource
def start_farm():
    return FarmPoller(recorder, _local_rig)


recorder.gpu_sampler = _sample_gpus
farm = start_farm()
farm.configure(farm_rigs, farm_local)
alerter.gpu_fn = _merged_gpus
alerter.farm = farm


# --- 8b. SUPPORT EXPORT (anonymized, created locally only) ---
RE_ADDR = re.compile(r"keryx(?:test|dev)?:[a-z0-9]{20,}", re.I)
RE_IPV4 = re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}\b")
RE_IPV6 = re.compile(r"\[?(?:[0-9a-fA-F]{1,4}:){3,7}[0-9a-fA-F]{0,4}\]?")
RE_UNIXHOME = re.compile(r"(/(?:home|Users)/)[^/\\s\"']+")
RE_WINUSER = re.compile(r"([A-Za-z]:\\Users\\)[^\\/\s\"']+", re.I)


def anonymize(text: str, extra=()) -> str:
    """Removes wallet addresses, IPs, Windows user/computer names and custom extra terms."""
    text = RE_ADDR.sub("keryx:<ADRESSE>", text)
    text = RE_IPV6.sub("<IPv6>", text)
    text = RE_IPV4.sub("x.x.x.x", text)
    text = RE_WINUSER.sub(r"\1<user>", text)
    text = RE_UNIXHOME.sub(r"\1<user>", text)
    names = [n for n in (*extra, socket.gethostname()) if n and len(n) >= 3]
    try:
        names.append(getpass.getuser())
    except Exception:
        pass
    for n in names:
        text = re.sub(re.escape(n), "<name>", text, flags=re.I)
    return text


DEV_DISCORD = "raran88"


def issue_url(error: str = "", findings=(), extra=None) -> str:
    """Link to a new GitHub issue with the error and anonymized system info filled in. Nothing is sent until the user submits it."""
    info = {"Sentinel": f"v{APP_VERSION} ({'standalone' if getattr(sys, 'frozen', False) else 'Python ' + platform.python_version()})",
            "OS": platform.platform(terse=True), "Language": LANG}
    info.update(extra or {})
    body = ["**What happened?**", "<!-- What did you do, what did you expect, what happened instead? -->", ""]
    if error:
        body += ["**Error message**", "```", anonymize(error)[-3500:], "```", ""]
    body += ["**System**"] + [f"- {k}: {anonymize(str(v))}" for k, v in info.items()]
    if findings:
        body += ["", "**Diagnosis**"] + [f"- {anonymize(t)}" for _, t, _ in findings]
    body += ["", "_If you can, attach the support ZIP (start menu → Support export, anonymized). "
                 "Never post your private key or seed phrase – nobody needs it._", f"_Developer on Discord: {DEV_DISCORD}_"]
    title = "Bug: " + (anonymize(error.strip().splitlines()[-1])[:90] if error else "")
    q = urllib.parse.urlencode({"title": title, "body": "\n".join(body)[:6000], "labels": "bug"})
    return f"https://github.com/{SENTINEL_REPO}/issues/new?{q}"


def build_export(include_logs: bool, extra_terms) -> tuple:
    """Returns (zip_bytes, report_text)."""
    gi = get_gpu_info()
    driver = None
    if pynvml is not None:
        try:
            driver = pynvml.nvmlSystemGetDriverVersion()
            driver = driver.decode() if isinstance(driver, bytes) else str(driver)
        except Exception:
            pass
    hist24 = recorder.series(86400, 288)
    ms = get_miner_stats(miner_log_file)
    nls = get_node_log_stats(node_log_file)
    ndn = node.snapshot()
    vals = lambda k: [h[k] for h in hist24 if h[k] is not None]  # noqa: E731
    def agg(k):
        v = vals(k)
        return {"min": round(min(v), 2), "avg": round(sum(v) / len(v), 2), "max": round(max(v), 2)} if v else None
    tier = detect_tier(gi[1]) if gi else None
    report = {
        "created_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "sentinel_version": APP_VERSION,
        "system": {"os": f"{platform.system()} {platform.release()}", "python": platform.python_version(),
                   "ram_gb": round(psutil.virtual_memory().total / 1024 ** 3, 1)},
        "gpus": [{"name": g["name"], "vram_gib": round(g["vram_gib"], 1)} for g in gpu_readings()],
        "gpu": {"name": gi[0] if gi else None, "vram_gib": round(gi[1], 1) if gi else None, "driver": driver,
                "tier_by_vram": tier[0] if tier else None},
        "software": {"miner_local": miner_version or None, "node_local": local_version(node_log_file, "node", os.getenv("KERYX_NODE_VERSION", "")),
                     "mode": mode},
        "miner_log_window": {k: ms[k] for k in ("hashrate", "blocks", "sec_per_block", "ai_requests", "shares_ok", "shares_bad")},
        "node": {"wrpc_connected": ndn["fresh"], "daa_score": ndn["daa"], "difficulty": ndn["difficulty"], "error": ndn["error"] or None,
                 **{k: nls[k] for k in ("out_peers", "out_max", "in_peers", "in_max", "addresses", "banned",
                                        "blocks_s", "tpb", "orphans", "net_errors", "last_block_age")}},
        "history_24h": {"samples": len(hist24), "gpu_temp": agg("temp"), "vram_pct": agg("vram"), "ram_pct": agg("ram"),
                        "blocks_per_min": agg("bpm"), "hashrate_mhs": agg("mhs")},
        "note": "Anonymized: no wallet address, no IPs, no user/computer names, no balance.",
    }
    report_text = anonymize(json.dumps(report, indent=2, ensure_ascii=False), extra_terms)
    csv = ["time,gpu_temp,vram_pct,ram_pct,blocks_per_min,hashrate_mhs"] + [
        f'{h["t"]:%Y-%m-%d %H:%M:%S},{h["temp"]:.1f},{h["vram"]:.1f},{h["ram"]:.1f},{h["bpm"]:.2f},{h["mhs"]:.3f}' for h in hist24]
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("report.json", report_text)
        z.writestr("history_24h.csv", "\n".join(csv))
        if include_logs:
            for name, path in (("miner_log_tail.txt", miner_log_file), ("node_log_tail.txt", node_log_file)):
                if path and os.path.exists(path):
                    try:
                        z.writestr(name, anonymize("\n".join(read_tail(path, 60 * 1024)[-300:]), extra_terms))
                    except OSError:
                        pass
    return buf.getvalue(), report_text


with st.sidebar:
    st.markdown("---")
    st.markdown("### 🔒 " + T("Privacy: online lookups"))
    st.caption(T("Everything else runs locally. Switch off what you do not want; details in PRIVACY.md."))
    _ps = load_state()
    _labels = {"price": ("KRX price and exchange rate", "CoinPaprika, nonkyc.io, frankfurter.dev – no personal data is sent."),
               "keryx": ("Keryx network data", "keryx-labs.com live block stream and AI provider list – no personal data is sent."),
               "wallet": ("Wallet balance via keryx-labs.com", "Sends your wallet address to keryx-labs.com. Off: the balance comes from your own node."),
               "updates": ("Update check", "Asks api.github.com for new Node, Miner and Sentinel releases – no personal data is sent.")}
    for _k, (_lbl, _hlp) in _labels.items():
        ONLINE[_k] = st.checkbox(T(_lbl), value=bool(_ps.get(f"online_{_k}", True)) and not _OFF, disabled=_OFF, help=T(_hlp), key=f"online_{_k}")
    save_state(**{f"online_{_k}": ONLINE[_k] for _k in _labels})
    st.markdown("---")
    st.markdown("### 🐞 " + T("Problem with the Sentinel?"))
    st.caption(T("The button opens a new GitHub issue with version and system info already filled in (anonymized). "
                 "You see everything before you send it."))
    st.link_button(T("Report a problem on GitHub"), issue_url())
    st.caption(T("Or write to the developer on Discord: {name}", name=DEV_DISCORD))
    st.markdown("### 📦 " + T("Support export"))
    st.caption(T("Creates a ZIP **locally only** on your computer. Nothing is uploaded. "
                 "Wallet address, IPs, user name and computer name are removed."))
    exp_logs = st.checkbox(T("Include log excerpts (last 300 lines each)"), value=True)
    exp_terms = [t.strip() for t in st.text_input(T("Redact more terms (comma-separated)"), value="",
                                                   help=T("e.g. your Discord name or pool account")).split(",") if t.strip()]
    if st.button(T("Create ZIP")):
        st.session_state["export"] = build_export(exp_logs, [*exp_terms, wallet_address.split(":")[-1] if wallet_address else ""])
        st.session_state["export_name"] = f"keryx_sentinel_export_{datetime.now():%Y%m%d_%H%M}.zip"
    if "export" in st.session_state:
        st.download_button("⬇ " + T("Download ZIP"), st.session_state["export"][0],
                           file_name=st.session_state["export_name"], mime="application/zip")
        with st.expander(T("Preview: report.json")):
            st.code(st.session_state["export"][1], language="json")

# --- 8c. DIAGNOSIS (rules always; optional local LLM only explains the facts) ---
def linfit(xs, ys):
    """Least squares line through (xs, ys). Returns (slope, intercept) or None if it cannot be fitted."""
    n = len(xs)
    if n < 3:
        return None
    mx, my = sum(xs) / n, sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    if sxx <= 0:
        return None
    slope = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx
    return slope, my - slope * mx


def trends(series):
    """Trends of the last ~24 h from Recorder.series. Hashrate: % change over 24 h (only samples with hashrate).
    Temperature: change in degrees over 24 h. Needs at least 6 h of data, otherwise the values are None."""
    out = {"mhs_pct": None, "temp_delta": None, "hours": 0.0}
    if len(series) < 3:
        return out
    t0 = series[0]["t"].timestamp()
    hours = (series[-1]["t"].timestamp() - t0) / 3600
    out["hours"] = hours
    if hours < 6:
        return out
    day = lambda h: (h["t"].timestamp() - t0) / 86400  # noqa: E731
    pts = [(day(h), h["mhs"]) for h in series if (h["mhs"] or 0) > 0.05]
    fit = linfit([x for x, _ in pts], [y for _, y in pts]) if len(pts) >= 6 else None
    if fit and fit[1] > 0.05:
        out["mhs_pct"] = fit[0] * 1.0 / fit[1] * 100          # slope per day relative to the start value = % per 24 h
    pts = [(day(h), h["temp"]) for h in series if (h["temp"] or 0) > 0]
    fit = linfit([x for x, _ in pts], [y for _, y in pts]) if len(pts) >= 6 else None
    if fit:
        out["temp_delta"] = fit[0]                              # degrees per 24 h
    return out


def diagnose(f: dict):
    """Rule-based findings from a facts dict. Returns a list of (level, title, detail); level is bad | warn | info."""
    out = []
    add = lambda lvl, t, d: out.append((lvl, t, d))  # noqa: E731
    if f.get("miner_down"):
        add("bad", T("Miner is not running"), T("No miner process and the miner log has not changed for several minutes. Check the miner window for errors and restart it."))
    if f.get("node_down"):
        add("bad", T("Node is not running"), T("No wRPC answer, no node process and an old log. Start the node; the miner needs it."))
    elif f.get("node_fresh") is False:
        add("warn", T("Node not reachable via wRPC"), T("The node process seems to run, but the dashboard gets no answer on the wRPC port. Check the node's wRPC settings (default port 24110)."))
    idle = f.get("ai_req_idle_h")
    if f.get("ai_req_7d") and idle is not None and idle >= 6 and not f.get("miner_down"):
        add("info", T("No AI request for {h} h", h=f"{idle:.0f}"), T("Your miner served AI requests in the last 7 days, but none recently. Demand may just be low; "
            "if it lasts, check that the miner still runs with the right tier flag and that the model is loaded."))
    t = f.get("gpu_temp") or 0
    if t >= 85:
        add("bad", T("GPU is very hot ({t} °C)", t=f"{t:.0f}"), T("Clean the dust filter, raise the fan curve or lower the power limit. Sustained heat above ~85 °C throttles the card and shortens its life."))
    elif t >= 80:
        add("warn", T("GPU is warm ({t} °C)", t=f"{t:.0f}"), T("Still OK, but little headroom. A slightly lower power limit often costs almost no hashrate."))
    if f.get("vram_pct", 0) >= 95:
        add("warn", T("VRAM almost full"), T("Other programs on the GPU can make mining or AI inference unstable. Close games, browsers with GPU acceleration, etc."))
    now, base, nb = f.get("mhs_10m"), f.get("mhs_24h"), f.get("mhs_24h_samples", 0)
    if not f.get("miner_down"):
        if f.get("mhs_now") == 0 and f.get("miner_log_ok"):
            add("warn", T("Hashrate reads 0"), T("The miner process runs, but the log shows no hashrate. After a start it downloads its AI model first "
                        "(minutes, up to ~28 GB for the top tier) and shows 0 hash/s while preparing. If it stays at 0, check the miner window and the node."))
        elif now is not None and base and nb >= 720 and base > 0.05:
            drop = (1 - now / base) * 100
            if drop >= 30:
                add("bad", T("Hashrate dropped {p} %", p=f"{drop:.0f}"), T("{now} MH/s over the last 10 min vs. {base} MH/s usual. Typical causes: GPU throttling, another program using the GPU, node problems or a driver issue.", now=f"{now:.2f}", base=f"{base:.2f}"))
            elif drop >= 15:
                add("warn", T("Hashrate is {p} % below normal", p=f"{drop:.0f}"), T("{now} MH/s now vs. {base} MH/s usual. Watch temperature and other GPU load.", now=f"{now:.2f}", base=f"{base:.2f}"))
    op, om, ip, im = f.get("out_peers"), f.get("out_max"), f.get("in_peers"), f.get("in_max")
    if op is not None and om:
        if op == 0:
            add("bad", T("Node has no peers"), T("Without peers the node cannot sync. Check your internet connection, firewall and that the node was started with its normal settings."))
        elif op < om * 0.5:
            add("warn", T("Few outbound peers ({op}/{om})", op=op, om=om), T("The node finds fewer peers than usual. Often temporary; if it stays, check firewall/router and restart the node."))
    if ip is not None and im and ip == 0:
        add("info", T("No inbound peers"), T("Normal behind a home router (NAT). Only if you want to help the network: forward the node's P2P port to this PC."))
    if (f.get("orphans") or 0) >= 5:
        add("warn", T("{n} orphaned blocks in the node log", n=f['orphans']), T("Orphans can point to high latency or an out-of-sync node. A few are normal."))
    if (f.get("net_errors") or 0) >= 20:
        add("warn", T("{n} network errors in the node log", n=f['net_errors']), T("Frequent connection errors: check your internet connection and any VPN or firewall."))
    age = f.get("last_block_age")
    if age is not None and not f.get("node_down"):
        if age > 600:
            add("bad", T("No new block for {m} min", m=f"{age / 60:.0f}"), T("The node is probably stuck or disconnected. Restart it and check the peers."))
        elif age > 120:
            add("warn", T("Last block {s} s ago", s=f"{age:.0f}"), T("The node is receiving blocks slowly. Watch the peers."))
    if f.get("pool_mode"):
        ok_, bad_ = f.get("shares_ok", 0), f.get("shares_bad", 0)
        if ok_ + bad_ >= 20:
            rate = 100 * bad_ / (ok_ + bad_)
            if rate >= 10:
                add("bad", T("High reject rate ({r} %)", r=f"{rate:.1f}"), T("Many rejected/stale shares: check the connection to the pool, latency, and whether the miner is overloaded."))
            elif rate >= 5:
                add("warn", T("Reject rate {r} %", r=f"{rate:.1f}"), T("A bit high. Stale shares grow with latency; try a closer pool server."))
    tp = f.get("trend_mhs_pct")
    if tp is not None and tp <= -10 and not f.get("miner_down"):
        add("warn", T("Hashrate trend: {p} % per day", p=f"{tp:.0f}"), T("The hashrate is slowly sinking over the last day. Typical causes: rising GPU temperature (throttling), "
                    "dust, another program using the GPU, or a driver issue."))
    td = f.get("trend_temp")
    if td is not None and td >= 4 and (f.get("gpu_temp") or 0) >= 65:
        add("warn", T("GPU temperature is creeping up (+{t} °C per day)", t=f"{td:.0f}"), T("Check fans and dust filter and the room temperature before it reaches the throttling range."))
    for name in f.get("updates") or []:
        add("info", T("Update available: {name}", name=name), T("See the update banner at the top of the dashboard."))
    mv = f.get("miner_version")
    need = (0, 6, 3) if f.get("official_miner") else (0, 18, 0)
    if mv and mv < need:
        add("bad", T("Miner version too old"), T("Since the H18 hard fork you need {what}. Older miners produce invalid work. Update the miner.",
            what=T("the official keryx-miner v0.6.3 or newer") if f.get("official_miner") else "keryx-miner-supr v0.18.0 " + T("or newer")))
    if f.get("recorder_error"):
        add("warn", T("History database problem"), T("The history could not be written:") + " " + str(f["recorder_error"])[:120])
    if not f.get("have_gpu"):
        add("info", T("No GPU sensors found"), T("GPU temperature, VRAM, power and efficiency need an NVIDIA card or an AMD card under Linux. Everything else works."))
    return out


@st.cache_data(ttl=15, show_spinner=False)
def llm_reachable(url: str) -> bool:
    """True if something answers at the endpoint (any HTTP answer counts, also 401/404)."""
    url = (url or "").strip().rstrip("/")
    if not url.startswith(("http://", "https://")):
        return False
    base = url.split("/v1/")[0] if "/v1/" in url else url
    try:
        urllib.request.urlopen(urllib.request.Request(base + "/v1/models", headers={"User-Agent": "KeryxSentinel"}), timeout=2).read(64)
        return True
    except urllib.error.HTTPError:
        return True
    except Exception:
        return False


LLM_SYSTEM = ("You are a support assistant for Keryx (KRX) miners. You get a list of measured facts and the findings of a rule-based check "
              "from a dashboard. Explain in plain English what is probably going on and what the user should do first. "
              "Use ONLY the facts given; never invent numbers, ports or settings. If something is unclear, say what to check. "
              "You also get a history table of the last 24 hours (2-hour averages) and the wallet balance change. "
              "Use it to answer questions about trends, and say so if the data cannot answer the question (e.g. history is still short). "
              "Be short: at most 6 bullet points, most important first. If there are no problems, say so in one sentence.")


def history_text(series, w24=None, w7=None) -> str:
    """Compact text table of the history (list of dicts from Recorder.series) plus the wallet change."""
    if not series:
        return "History: none recorded yet."
    out = ["History of the last 24 h (2-hour averages; time, MH/s, GPU temp C, power W):"]
    for h in series:
        out.append(f"- {h['t']:%H:%M}  {h['mhs'] or 0:.2f}  {h['temp']:.0f}  {h.get('power') or 0:.0f}")
    mh = [h["mhs"] or 0 for h in series]
    out.append(f"MH/s min/avg/max: {min(mh):.2f} / {sum(mh) / len(mh):.2f} / {max(mh):.2f}")
    if w24:
        out.append(f"Wallet change 24 h: {w24['change']:+,.2f} KRX" + ("" if w24["full"] else " (tracking started later)"))
    if w7:
        out.append(f"Wallet change 7 d: {w7['change']:+,.2f} KRX" + ("" if w7["full"] else " (tracking started later)"))
    return "\n".join(out)


def facts_text(f: dict, findings, extra_terms=()) -> str:
    keys = ["miner_down", "node_down", "node_fresh", "gpu_temp", "vram_pct", "power_w", "mhs_now", "mhs_10m", "mhs_24h",
            "out_peers", "out_max", "in_peers", "in_max", "orphans", "net_errors", "last_block_age", "blocks_s",
            "shares_ok", "shares_bad", "pool_mode", "gpu_count"]
    lines = [f"{k}: {f[k]}" for k in keys if f.get(k) is not None]
    if f.get("trend_mhs_pct") is not None:
        lines.append(f"Hashrate trend over 24 h: {f['trend_mhs_pct']:+.1f} %")
    if f.get("trend_temp") is not None:
        lines.append(f"GPU temperature trend over 24 h: {f['trend_temp']:+.1f} C")
    if f.get("history_text"):
        lines.append(f["history_text"])
    lines.append("Rule-based findings:")
    lines += [f"- [{lvl}] {t}: {d}" for lvl, t, d in findings] or ["- none"]
    return anonymize("\n".join(lines), extra_terms)


def llm_explain(url: str, model: str, token: str, facts: str, question: str = ""):
    """Calls an OpenAI-compatible chat endpoint (Ollama, LM Studio, llama.cpp, cloud). Returns dict(answer | error)."""
    url = (url or "").strip().rstrip("/")
    if not url.startswith(("http://", "https://")):
        return {"error": T("URL must start with http:// or https://")}
    if not url.endswith("/chat/completions"):
        url += "/v1/chat/completions"
    lang_hint = {"de": "German", "ru": "Russian", "zh": "Simplified Chinese"}.get(LANG)
    system = LLM_SYSTEM.replace("in plain English", "in plain " + lang_hint) + f" Answer in {lang_hint}." if lang_hint else LLM_SYSTEM
    msgs = [{"role": "system", "content": system},
            {"role": "user", "content": "Facts:\n" + facts + ("\n\nUser question: " + question[:500] if question else "")}]
    headers = {"Content-Type": "application/json", "User-Agent": "KeryxSentinel"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    try:
        req = urllib.request.Request(url, headers=headers, method="POST",
                                     data=json.dumps({"model": model, "messages": msgs, "stream": False, "temperature": 0.2}).encode())
        with urllib.request.urlopen(req, timeout=240) as r:
            d = json.loads(r.read().decode("utf-8", errors="replace"))
        txt = d["choices"][0]["message"]["content"]
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")[:200]
        hint = " – " + T("is the model installed? Try: ollama pull {model}", model=model) if e.code == 404 else ""
        return {"error": f"HTTP {e.code}{hint} {body}"}
    except (urllib.error.URLError, ConnectionError, TimeoutError) as e:
        return {"error": T("Cannot reach {url} ({err}). Is Ollama running? (start it, then: ollama pull {model})", url=url, err=type(e).__name__, model=model)}
    except (KeyError, IndexError, TypeError, json.JSONDecodeError):
        return {"error": T("Unexpected answer format (expected an OpenAI-compatible /v1/chat/completions response).")}
    txt = re.sub(r"<think>.*?</think>", "", txt, flags=re.S).strip()   # reasoning models (e.g. Qwen3) add this
    return {"answer": txt or T("(empty answer)")}


# --- 9. DARSTELLUNG: Bausteine ---
NEON, BLUE, PINK = "#3dff5f", "#2db6ff", "#ff4f86"


def esc(x) -> str:
    return htmlmod.escape(str(x), quote=True)


def num(x: float, nd: int = 2) -> str:
    """English number formatting: 1,287,496.37"""
    return f"{x:,.{nd}f}"


ICONS = {
    "wallet": '<path d="M3 7h16a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7z"/><path d="M3 7l2.5-3.5H17"/><circle cx="17" cy="13.5" r="1.3"/>',
    "coins": '<ellipse cx="12" cy="6" rx="7" ry="3"/><path d="M5 6v6c0 1.7 3.1 3 7 3s7-1.3 7-3V6"/><path d="M5 12v6c0 1.7 3.1 3 7 3s7-1.3 7-3v-6"/>',
    "cube": '<path d="M12 2l9 5v10l-9 5-9-5V7z"/><path d="M12 12l9-5M12 12v10M12 12L3 7"/>',
    "gauge": '<path d="M4 17a8 8 0 1 1 16 0"/><path d="M12 17l4-6"/><circle cx="12" cy="17" r="1"/>',
    "thermo": '<path d="M10 4a2 2 0 0 1 4 0v9.5a4 4 0 1 1-4 0z"/><path d="M12 9v7"/>',
    "chip": '<rect x="6" y="6" width="12" height="12" rx="1"/><rect x="9.5" y="9.5" width="5" height="5"/><path d="M9 2v4M15 2v4M9 18v4M15 18v4M2 9h4M2 15h4M18 9h4M18 15h4"/>',
    "bolt": '<path d="M13 2L4 14h7l-1 8 9-12h-7z"/>',
    "ram": '<rect x="2" y="7" width="20" height="9" rx="1"/><path d="M6 16v3M10 16v3M14 16v3M18 16v3M6 10.5v2M10 10.5v2M14 10.5v2M18 10.5v2"/>',
    "pick": '<path d="M4 20l9-9"/><path d="M6 8c3-4 9-5 14-2-5 0-8 3-8 8"/>',
    "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    "brain": '<path d="M9 4a3 3 0 0 0-3 3 3 3 0 0 0-2 5 3 3 0 0 0 2 5 3 3 0 0 0 6 1V4z"/><path d="M15 4a3 3 0 0 1 3 3 3 3 0 0 1 2 5 3 3 0 0 1-2 5 3 3 0 0 1-6 1"/>',
    "cal": '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/>',
    "target": '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1"/>',
}


ICONS["coins_gold"] = ICONS["coins"]
ICONS["file"] = '<path d="M6 3h8l4 4v14H6z"/><path d="M14 3v4h4M9 12h6M9 16h6"/>'
ASSET_NAME = {"cal": "calendar"}


def icon(name: str) -> str:
    uri = asset_uri(ASSET_NAME.get(name, name))
    if uri:
        return f'<img class="ic" src="{uri}" alt="">'
    return ('<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" '
            'stroke-linecap="round" stroke-linejoin="round">' + ICONS[name] + "</svg>")


def card(label: str, value: str, sub: str = "", ic: str = "cube", tip: str = "") -> str:
    label, sub, tip = T(label), T(sub) if sub else sub, T(tip) if tip else tip   # fixed texts are translated here
    sub_html = f'<div class="sub">{sub}</div>' if sub else ""
    return (f'<div class="cw" title="{esc(tip)}"><div class="card"><div class="in"><div class="ico">{icon(ic)}</div>'
            f'<div class="cbody"><div class="lbl">{label}</div><div class="val">{value}</div>{sub_html}</div></div></div></div>')


def cards(*items: str, vert: bool = False) -> str:
    cls = f"cards n{len(items)}" + (" vert" if vert else "")
    return f'<div class="{cls}">' + "".join(items) + "</div>"


def html_table(headers, rows, highlight=None) -> str:
    """Dark HTML table (independent of the Streamlit theme). '$' is escaped (otherwise LaTeX)."""
    def cell(x):
        return esc(x).replace("$", "&#36;")
    head = "".join(f"<th>{cell(T(h))}</th>" for h in headers)
    body = "".join(
        f'<tr class="{"me" if highlight == i else ""}">'
        + "".join(f'<td class="{"t" if j == 0 else ""}">{cell(c)}</td>' for j, c in enumerate(r)) + "</tr>"
        for i, r in enumerate(rows))
    return f'<div class="tblwrap"><table class="tbl full"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'



# --- Miner holder reward (bracket ladder as on keryx-labs.com) ---
# (min holding ratio = effective balance / gross 24 h production, share of the base reward kept in %, ≈ holding time)
# The part a miner does not keep is burned.
HOLDER_LADDER = [(0, 5, "under 10 days"), (10, 10, "10 days"), (20, 20, "20 days"), (30, 30, "1 month"),
                 (40, 40, "40 days"), (50, 50, "50 days"), (60, 60, "2 months"), (70, 70, "70 days"),
                 (80, 80, "80 days"), (90, 85, "3 months"), (100, 90, "100 days"), (110, 95, "110 days"),
                 (120, 100, "4 months")]


def holder_reward(balance: float, produced_day: float):
    """Holding ratio, current bracket index and KRX missing for the next bracket (local estimate)."""
    if not produced_day or produced_day <= 0 or balance is None:
        return None
    ratio = balance / produced_day
    idx = max(i for i, (need, _, _) in enumerate(HOLDER_LADDER) if ratio >= need)
    nxt = HOLDER_LADDER[idx + 1] if idx + 1 < len(HOLDER_LADDER) else None
    missing = max(nxt[0] * produced_day - balance, 0.0) if nxt else 0.0
    headroom = balance - HOLDER_LADDER[idx][0] * produced_day if idx else None  # KRX you can move before falling a bracket
    return {"ratio": ratio, "bracket": idx, "pct": HOLDER_LADDER[idx][1], "next": nxt, "missing": missing, "headroom": headroom}


def fmt_min(v: float) -> str:
    s = f"{v:.2f}"
    return s[:-1] if s.endswith("0") else s


def panel(title: str, inner: str, cls: str = "") -> str:
    return f'<div class="pw"><section class="panel {cls}"><div class="in"><h4>// {T(title)}</h4>{inner}</div></section></div>'


def srow(state: str, text: str, raw: bool = False) -> str:
    """state: ok | warn | bad"""
    led = "" if state == "ok" else f" {state}"
    text = T(text)
    return f'<div class="srow"><span class="led{led}"></span><span>{text if raw else esc(text)}</span></div>'


def nice_ymax(vmax: float) -> float:
    target = max(vmax * 1.2, 4)
    for cand in (8, 20, 40, 100, 200, 400, 600, 800, 1000, 1200, 1600, 2000, 3000, 4000, 6000):
        if cand >= target:
            return float(cand)
    return float(int(target / 1000 + 1) * 1000)


def svg_chart(series, ymax: float, xlabels, yticks: int = 4, w: int = 640, h: int = 118, ymin: float = 0.0, nd: int = 0) -> str:
    """series: [(name, color, [values])]; xlabels: [(anteil 0..1, text)]"""
    pl, pr, pt, pb = 46, 12, 12, 30
    iw, ih = w - pl - pr, h - pt - pb
    out = [f'<svg class="chart" viewBox="0 0 {w} {h}" preserveAspectRatio="xMidYMid meet">']
    for i in range(yticks + 1):
        y = pt + ih - ih * i / yticks
        out.append(f'<line class="grid" x1="{pl}" y1="{y:.1f}" x2="{w - pr}" y2="{y:.1f}"/>')
        out.append(f'<text x="{pl - 8}" y="{y + 4:.1f}" text-anchor="end">{ymin + (ymax - ymin) * i / yticks:.{nd}f}</text>')
    for frac, _t in xlabels:
        x = pl + iw * frac
        out.append(f'<line class="grid" x1="{x:.1f}" y1="{pt}" x2="{x:.1f}" y2="{pt + ih}"/>')
    for _name, color, vals in series:
        n = len(vals)
        if n < 2:
            continue
        pts = " ".join(
            f"{pl + iw * i / (n - 1):.1f},{pt + ih - (min(max(v, ymin), ymax) - ymin) / (ymax - ymin) * ih:.1f}"
            for i, v in enumerate(vals))
        out.append(f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="2.2" '
                   f'stroke-linejoin="round" stroke-linecap="round" style="filter:drop-shadow(0 0 3px {color})"/>')
    for frac, text in xlabels:
        anchor = "start" if frac <= 0.02 else ("end" if frac >= 0.98 else "middle")
        out.append(f'<text x="{pl + iw * frac:.1f}" y="{h - 8}" text-anchor="{anchor}">{esc(text)}</text>')
    out.append("</svg>")
    return "".join(out)


def _nice_int(v) -> int:
    """Chart ceiling for small counts (at least 4, ~20 % headroom)."""
    return max(4, math.ceil(v * 1.2))


def time_labels(hist, count: int = 5):
    fmt = "%H:%M:%S" if hist_secs <= 900 else "%H:%M"
    if len(hist) < 2:
        return []
    labels = []
    for k in range(count):
        frac = k / (count - 1)
        idx = round(frac * (len(hist) - 1))
        labels.append((frac, hist[idx]["t"].strftime(fmt)))
    return labels


def legend(items) -> str:
    return '<div class="legend">' + "".join(
        f'<span><span class="dot" style="background:{c};box-shadow:0 0 6px {c}"></span>{esc(T(n))}</span>'
        for n, c in items) + "</div>"


SHIELD = ('<svg class="logo" viewBox="0 0 64 72" fill="none" stroke="#3dff5f" stroke-width="3" '
          'stroke-linejoin="round" stroke-linecap="round"><title>psst… some URLs have secrets</title><path d="M32 3L60 14v24c0 16-12 26-28 31C16 64 4 54 4 38V14z"/>'
          '<path d="M22 20v32M22 37l20-17M27 35l16 17"/></svg>')


ANIM_LOGO = (
    '<svg class="logo alogo" viewBox="0 0 64 72" fill="none" stroke-linejoin="round" stroke-linecap="round">'
    '<title>psst… some URLs have secrets</title>'
    '<defs><clipPath id="ks-shield"><path d="M32 3L60 14v24c0 16-12 26-28 31C16 64 4 54 4 38V14z"/></clipPath>'
    '<linearGradient id="ks-scan" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#3dff5f" stop-opacity="0"/>'
    '<stop offset="1" stop-color="#b6ffc4" stop-opacity=".55"/></linearGradient></defs>'
    '<path d="M32 3L60 14v24c0 16-12 26-28 31C16 64 4 54 4 38V14z" fill="rgba(61,255,95,.07)" stroke="#3dff5f" stroke-width="3.2"/>'
    '<path d="M32 9.5L54.5 18.3v19.7c0 12.8-9.6 21-22.5 25.2C19.1 59 9.5 50.8 9.5 38V18.3z" stroke="#3dff5f" stroke-width="1" opacity=".35"/>'
    '<g clip-path="url(#ks-shield)"><rect class="ks-scan" x="0" y="-14" width="64" height="14" fill="url(#ks-scan)" stroke="none"/></g>'
    '<path d="M23 20v32M23 37l19-17M28 35l15 17" stroke="#3dff5f" stroke-width="7.5"/>'
    '<path d="M23 20v32M23 37l19-17M28 35l15 17" stroke="#03150a" stroke-width="3.2"/>'
    '<path class="ks-sweep" d="M32 3L60 14v24c0 16-12 26-28 31C16 64 4 54 4 38V14z" pathLength="200" stroke="#eafff0" stroke-width="3.2" stroke-dasharray="22 178"/>'
    '</svg>')


ANIM_GLOBE = ('<svg class="aglobe" viewBox="0 0 200 112" fill="none" aria-hidden="true">'
              '<circle cx="100" cy="112" r="100" fill="rgba(61,255,95,.05)" stroke="#3dff5f" stroke-width="2"/>'
              '<ellipse cx="100" cy="77.8" rx="94.0" ry="11.3" stroke="#3dff5f" stroke-width="1" opacity=".55"/>'
              '<ellipse cx="100" cy="47.7" rx="76.6" ry="9.2" stroke="#3dff5f" stroke-width="1" opacity=".55"/>'
              '<ellipse cx="100" cy="25.4" rx="50.0" ry="6.0" stroke="#3dff5f" stroke-width="1" opacity=".55"/>'
              '<ellipse cx="100" cy="15.4" rx="25.9" ry="3.1" stroke="#3dff5f" stroke-width="1" opacity=".55"/>'
              '<ellipse cx="100" cy="112" rx="100" ry="12.0" stroke="#3dff5f" stroke-width="1.2" opacity=".7"/>'
              '<ellipse class="gm" style="animation-delay:-0s" cx="100" cy="112" rx="100" ry="100" stroke="#3dff5f" stroke-width="1.1"/>'
              '<ellipse class="gm" style="animation-delay:-2s" cx="100" cy="112" rx="100" ry="100" stroke="#3dff5f" stroke-width="1.1"/>'
              '<ellipse class="gm" style="animation-delay:-4s" cx="100" cy="112" rx="100" ry="100" stroke="#3dff5f" stroke-width="1.1"/>'
              '<ellipse class="gm" style="animation-delay:-6s" cx="100" cy="112" rx="100" ry="100" stroke="#3dff5f" stroke-width="1.1"/>'
              '<ellipse class="gm" style="animation-delay:-8s" cx="100" cy="112" rx="100" ry="100" stroke="#3dff5f" stroke-width="1.1"/>'
              '<ellipse class="gm" style="animation-delay:-10s" cx="100" cy="112" rx="100" ry="100" stroke="#3dff5f" stroke-width="1.1"/>'
              '<circle class="gn" style="--rx:94px;animation-duration:7s;animation-delay:0s" cx="100" cy="77.8" r="2.6" fill="#b6ffc4" stroke="none"/>'
              '<circle class="gn" style="--rx:77px;animation-duration:9s;animation-delay:-2.5s" cx="100" cy="47.7" r="2.6" fill="#b6ffc4" stroke="none"/>'
              '<circle class="gn" style="--rx:50px;animation-duration:6s;animation-delay:-5s" cx="100" cy="25.4" r="2.6" fill="#b6ffc4" stroke="none"/>'
              '<circle class="gn" style="--rx:99px;animation-duration:11s;animation-delay:-1s" cx="100" cy="98.1" r="2.6" fill="#b6ffc4" stroke="none"/>'
              '</svg>')


def header_html(active: bool, now: datetime) -> str:
    led = "" if active else " warn"
    text = T("System active") if active else T("Limited")
    wd = T(("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")[now.weekday()])
    logo = ANIM_LOGO   # the status (LED, text, clock) lives in the tray at the bottom right
    return (f'<div class="pw"><div class="panel hdrp"><div class="in"><div class="hdr"><div class="brand">{logo}<div><h1>KERYX NODE SENTINEL</h1>'
            f'<div class="subt">MINING · NODE · AI · ANALYTICS</div></div></div></div></div></div></div>'
            f'<div class="tray"><span class="led{led}"></span><span>{text}</span>'
            f'<span class="d">{wd} {now:%d.%m.%Y}</span><span>{now:%H:%M}</span></div>')


# --- 10. LIVE DASHBOARD (refreshes itself, does not block the app) ---
def _egg_command():
    """Handles the hidden /egg and /egg off commands before the page is drawn (no extra rerun needed)."""
    v = st.session_state.get("diag_q", "").strip().lower()
    if v in ("/egg", "/egg off"):
        st.session_state["egg_on"] = v == "/egg"
        st.session_state["diag_q"] = ""


@st.fragment(run_every=REFRESH_SEK)
def dashboard():
    """Draws the live dashboard. If anything breaks, the user gets a one-click GitHub issue with the error filled in."""
    try:
        _dashboard()
    except Exception:
        import traceback
        err = traceback.format_exc()
        st.error(T("Something went wrong in the dashboard. Please report it – the button fills in the error message for you."))
        st.link_button("🐞 " + T("Report a problem on GitHub"), issue_url(err))
        st.caption(T("Or write to the developer on Discord: {name}", name=DEV_DISCORD))
        with st.expander(T("Error details")):
            st.code(anonymize(err))


def _dashboard():
    now = datetime.now()
    # collect data
    gpus = gpu_readings()
    gpu = gpu_totals(gpus)       # hottest temp, average VRAM, total power across all GPUs
    gpu_temp, vram_pct, power = gpu if gpu else (0, 0.0, 0.0)
    ram_pct = psutil.virtual_memory().percent
    m = get_miner_stats(miner_log_file)
    mapi = fetch_miner_api(miner_api)
    ai_rec = recorder.ai_stats()
    miner_ver = mapi["version"] if mapi and mapi["version"] else miner_version   # the API knows the real version

    price_raw, price_src, price_chg = fetch_krx_quote(ONLINE["price"])
    price_ok = bool(price_src)
    fx_raw, fx_ok = fetch_fx_rate(currency, ONLINE["price"])
    price_usd, price_live = last_good("last_krx_usd", price_raw, FALLBACK_KRX_USD)
    fx_rate, fx_live = last_good(f"last_fx_{currency}", fx_raw, FALLBACK_FX[currency])
    fiat_per_krx = price_usd * fx_rate

    api_wallet, wallet_info = fetch_wallet_balance(wallet_address, ONLINE["wallet"])
    if api_wallet is not None:
        recorder.record_balance(wallet_address, api_wallet)
    net = feed.snapshot()
    nd = node.snapshot()
    if api_wallet is not None:
        wallet_coins, wallet_src = api_wallet, "API"
    elif nd["balance"] is not None:
        wallet_coins, wallet_src = nd["balance"], "Node-wRPC"
    elif manual_wallet > 0:
        wallet_coins, wallet_src = manual_wallet, "manual"
    else:
        wallet_coins, wallet_src = 0.0, "unknown"

    # Berechnungen
    total_coins = m["escrow"] + wallet_coins
    total_fiat = total_coins * fiat_per_krx
    blocks_per_day = 86400 / m["sec_per_block"] if m["sec_per_block"] > 0 else 0.0
    krx_day = blocks_per_day * reward
    pool_mode = mode == "Pool"
    my_mhs = mapi["total_mhs"] if mapi else parse_mhs(m["hashrate"])
    dv = nd["difficulty"] if nd["fresh"] and nd["difficulty"] else net["difficulty"]
    net_mhs = dv * 2 * net["bps"] / 1e6 if dv and net["bps"] else 0.0
    share = my_mhs / net_mhs if my_mhs and net_mhs else 0.0
    pool, pool_info = fetch_pool_stats(pool_api, wallet_address) if pool_mode else (None, "")
    if pool_mode:  # estimate via hashrate share of the network (shares do not show up as blocks in the log)
        blocks_per_day = share * net["bps"] * 86400
        krx_day = blocks_per_day * reward * (1 - pool_fee / 100)
    fiat_day = krx_day * fiat_per_krx
    fiat_block = reward * fiat_per_krx
    rest = max(goal_coins - total_coins, 0)
    days_to_goal = rest / krx_day if krx_day > 0 else None
    daa_val = nd["daa"] if nd["fresh"] else net["daa"]
    diff_val = nd["difficulty"] if nd["fresh"] and nd["difficulty"] else net["difficulty"]
    bpm_now = net["bps"] * 60
    gi = get_gpu_info()
    my_tier = detect_tier(gi[1]) if gi else None

    # Verlauf (letzte ~5 Minuten)
    hist = recorder.series(hist_secs)
    if not hist:  # database still empty / unreadable -> at least show the current point
        hist = [{"t": now, "temp": gpu_temp, "vram": vram_pct, "ram": ram_pct, "bpm": bpm_now, "mhs": my_mhs}]
    nl = get_node_log_stats(node_log_file)
    alerts = health_alerts(nd["fresh"], gpu_temp, bool(gpu))

    # efficiency and power costs (average power of the last hour, falls back to the live reading)
    _, avg_w, _n = recorder.averages(3600)
    watts = avg_w or (power if gpu and power else 0.0)
    eff_cards = []
    if watts and my_mhs:
        eff_cards.append(card("EFFICIENCY", f"{num(my_mhs / watts * 1000, 2)} <span class=\"u\">kH/s per W</span>", T("{w} W avg (1 h)", w=num(watts, 0)), "gauge",
                              "Hashrate divided by average GPU power draw. Higher is better – compare before/after changing power limit or clocks."))
    if watts and kwh_price > 0:
        cost_day = watts * 24 / 1000 * kwh_price
        eff_cards.append(card("POWER COST / DAY", f"{SYM}{num(cost_day)}", "≈ " + T("{v} / month (GPU only)", v=f"{SYM}{num(cost_day * 30, 0)}"), "bolt",
                              "Only the GPU power draw is counted, not the rest of the PC."))
        eff_cards.append(card("NET / DAY", f"{'-' if fiat_day - cost_day < 0 else ''}{SYM}{num(abs(fiat_day - cost_day))}",
                              "estimate minus power", "coins", "Estimated earnings per day minus GPU power cost."))

    st.markdown(header_html(nd["fresh"] or net["connected"], now), unsafe_allow_html=True)
    _egg_slot = st.container()   # always present, so the page layout never shifts when the egg toggles
    if st.session_state.get("egg_on") or st.query_params.get("egg") is not None:
        _f = [T(x) for x in ["Blocks are found one hash at a time.", "A GPU that holds a whole model in VRAM is a proud GPU.",
              "Hashrate goes up, electricity bill goes up – the circle of mining.", "The best optimization is a clean dust filter.",
              "Every answer is a public on-chain transaction from a proven model.", "Patience is a proof-of-work too.",
              "Today's forecast: 100 % chance of blocks (somewhere).", "Keep calm and keep mining."]]
        _who = SENTINEL_REPO.split("/")[0]
        _egg_slot.markdown('<div class="alert" style="border-color:var(--neon);background:linear-gradient(180deg,rgba(61,255,95,.14),rgba(2,14,7,.9));'
                    'box-shadow:0 0 22px rgba(61,255,95,.3)"><h4 style="color:var(--neon)">// EASTER EGG</h4>'
                    '<div style="font-family:Orbitron,sans-serif;font-size:26px;letter-spacing:.2em;color:var(--neon);text-shadow:0 0 12px var(--neon);margin:2px 0 8px">⛏ K R X ⛏</div>'
                    f'{esc(_f[int(time.time() // 10) % len(_f)])}<br><span style="color:var(--mute)">'
                    f'Keryx Node Sentinel v{esc(APP_VERSION)} · {esc(T("made by RaRan88 (GitHub: {who}) with too much coffee ☕", who=_who))}</span></div>', unsafe_allow_html=True)
    radar = radar_entries(miner_ver, official_miner)
    news = [r for r in radar if r["newer"]]
    _keys = {k for k, _ in health_items(nd["fresh"], gpu_temp, bool(gpu))}
    _m10, _, _ = recorder.averages(600)
    _m24, _, _n24 = recorder.averages(86400, offset=600)
    _tr = trends(recorder.series(86400, 288))
    facts = {"miner_down": "miner" in _keys, "node_down": "node" in _keys, "node_fresh": nd["fresh"],
             "gpu_temp": gpu_temp if gpu else None, "vram_pct": round(vram_pct, 1) if gpu else 0, "power_w": round(power) if gpu else None,
             "have_gpu": bool(gpu), "gpu_count": len(gpus), "mhs_now": round(my_mhs, 3), "miner_log_ok": m["ok"],
             "mhs_10m": round(_m10, 3) if _m10 is not None else None, "mhs_24h": round(_m24, 3) if _m24 else None, "mhs_24h_samples": _n24,
             "out_peers": nl["out_peers"], "out_max": nl["out_max"], "in_peers": nl["in_peers"], "in_max": nl["in_max"],
             "orphans": nl["orphans"], "net_errors": nl["net_errors"], "last_block_age": nl["last_block_age"],
             "blocks_s": round(nl["blocks_s"], 2) if nl["blocks_s"] else None,
             "pool_mode": pool_mode, "shares_ok": m["shares_ok"], "shares_bad": m["shares_bad"],
             "updates": [r["name"] for r in news], "recorder_error": recorder.error,
             "miner_version": parse_ver(miner_ver), "miner_api": bool(mapi),
             "ai_req_7d": ai_rec["d7"] if ai_rec else None,
             "ai_req_idle_h": round((time.time() - ai_rec["last"]) / 3600, 1) if ai_rec and ai_rec["last"] else None, "official_miner": official_miner,
             "trend_mhs_pct": _tr["mhs_pct"], "trend_temp": _tr["temp_delta"],
             "history_text": history_text(recorder.series(86400, 12), recorder.wallet_stats(wallet_address, 86400),
                                          recorder.wallet_stats(wallet_address, 7 * 86400))}
    findings = diagnose(facts)
    if news:
        lines = "<br>".join(
            esc(T("{name}: local v{local} → new {new}", name=r["name"], local=r["local"], new=r["rel"]["tag"])) + " "
            f'<a href="{esc(r["rel"]["url"])}" target="_blank" rel="noopener">{esc(T("Open release"))}</a>' for r in news)
        st.markdown(f'<div class="update"><h4>// {esc(T("UPDATE AVAILABLE"))}</h4>{lines}</div>', unsafe_allow_html=True)
    if alerts:
        st.markdown(f'<div class="alert"><h4>// {esc(T("WARNING"))}</h4>' + "<br>".join(esc(a) for a in alerts) + "</div>",
                    unsafe_allow_html=True)
    tab1, tab_gpu, tab_farm, tab2, tab_ask, tab3 = st.tabs([T("MINING & RIG"), T("GPUS"), T("FARM"), T("AI & INFERENCE"),
                                                           T("ASK KERYX AI"), T("SETTINGS & INFO")])

    # ---------- Tab 1: Mining & Rig ----------
    with tab1:
        hr_parts = m["hashrate"].split()
        hr_val = hr_parts[0] if hr_parts and hr_parts[0] != "–" else "–"
        hr_unit = " ".join(hr_parts[1:]).replace("Mhash/s", "MH/s").replace("mhash/s", "MH/s")
        hr_html = f'{esc(hr_val)} <span class="u">{esc(hr_unit)}</span>' if hr_unit else esc(hr_val)
        if mapi:
            hr_html = f'{num(mapi["total_mhs"], 3)} <span class="u">MH/s</span>'
        blk_min = 60 / m["sec_per_block"] if m["sec_per_block"] > 0 else None

        p_net = panel("NETWORK &amp; WALLET", cards(
            card("WALLET BALANCE", f'{num(wallet_coins)} <span class="u">KRX</span>',
                 f"≈ {SYM}{num(wallet_coins * fiat_per_krx)}", "wallet", T("Source: {src}", src=T(wallet_src))),
            (card("POOL PENDING", (f'{num(pool["pending"])} <span class="u">KRX</span>' if pool and pool["pending"] is not None else "–"),
                  (f"≈ {SYM}{num(pool['pending'] * fiat_per_krx)}" if pool and pool["pending"] is not None else ""), "coins",
                  "Not yet paid out (per pool API). Unknown without an API URL in the start menu.")
             if pool_mode else
             card("ESCROW", f'{num(m["escrow"])} <span class="u">KRX</span>',
                  f"≈ {SYM}{num(m['escrow'] * fiat_per_krx)}", "coins", "Share not yet released (bond)")),
            card("DAA SCORE", num(daa_val, 0) if daa_val else "–", "", "cube",
                 T("Source: {src}", src=T("own node (wRPC)") if nd["fresh"] else T("live stream keryx-labs.com"))),
            card("NETWORK DIFF", f"{num(diff_val / 1e6)} M" if diff_val else "–", "", "gauge")))

        bpm_vals = [h["bpm"] for h in hist]
        chart_net = svg_chart([("Blocks/min", NEON, bpm_vals)], nice_ymax(max(bpm_vals or [0])), time_labels(hist))
        p_live = panel("LIVE NETWORK", (
            '<div class="netwrap"><div class="chartbox">' + legend([("Blocks/min", NEON)]) + chart_net + "</div>"
            f'<div class="cur"><div class="lbl">{esc(T("Current"))}</div><div class="val">{num(bpm_now, 1) if net["bps"] else "–"}</div></div></div>'
            + (f'<div class="nodeline">NODE · Peers {nl["out_peers"] if nl["out_peers"] is not None else "–"}/{nl["out_max"] or "–"} · '
               f'{num(nl["blocks_s"], 1) if nl["blocks_s"] else "–"} Blk/s · {num(nl["tpb"], 2) if nl["tpb"] else "–"} TPB · '
               f'Orphans {nl["orphans"]}</div>' if nl["ok"] else "")))

        p_hw = panel("HARDWARE &amp; MINING", cards(
            card("GPU TEMP" + (" (MAX)" if len(gpus) > 1 else ""), f"{gpu_temp:.0f} °C" if gpu else "n/a", "", "thermo"),
            card("VRAM USAGE", f"{num(vram_pct, 1)} %" if gpu else "n/a", "", "chip"),
            card("POWER DRAW" + (" (TOTAL)" if len(gpus) > 1 else ""), f"{num(power, 1)} W" if gpu else "n/a", "", "bolt"),
            card("SYSTEM RAM", f"{num(ram_pct, 1)} %", "", "ram"))
            + (f'<div style="height:9px"></div>{cards(*eff_cards)}' if eff_cards else ""))

        p_miner = panel("MINER STATISTICS", cards(
            card("HASHRATE", hr_html, "live (miner API)" if mapi else "", "pick",
                 "From the miner API" if mapi else "From the miner log"),
            *((card("SHARES (LOG)", str(m["shares_ok"]), T("{n} rejected", n=m["shares_bad"]), "cube",
                    "Accepted shares in the log window read"),
               card("REJECT-RATE", f"{num(100 * m['shares_bad'] / max(m['shares_ok'] + m['shares_bad'], 1), 1)} %", "", "clock",
                    "Share of rejected/stale shares"))
              if pool_mode else
              (card("BLOCKS (LOG)", str(m["blocks"]), "", "cube", "Blocks found in the log window read"),
               card("BLOCKS / MIN", num(blk_min, 2) if blk_min else "–", "", "clock"))),
            card("AI REQUESTS", str(m["ai_requests"]), "", "brain", "Completed inferences in the log window"), vert=True))

        perf_series = [("GPU Temp", NEON, [h["temp"] for h in hist]),
                       ("VRAM Usage %", BLUE, [h["vram"] for h in hist]),
                       ("System RAM %", PINK, [h["ram"] for h in hist])]
        p_perf = panel("PERFORMANCE CHART",
                       legend([(n, c) for n, c, _ in perf_series]) + svg_chart(perf_series, 100, time_labels(hist)))

        rows = "".join(
            f'<tr class="{"me" if my_tier and my_tier[0] == t[0] else ""}"><td class="t">{t[0]}</td><td>{esc(t[2])}</td>'
            f'<td class="r">{t[3]} GB</td><td class="r">{t[4]}%</td><td class="r">{fmt_min(t[5])} KRX</td></tr>'
            for t in INFERENCE_TIERS)
        p_price = panel("AI &amp; INFERENCE PRICES (SOURCE: KERYX-LABS.COM)", f'<table class="tbl">{rows}</table>')

        def stat(state, label, word):
            return (f'<div class="stat {"" if state == "ok" else state}"><span class="led {"" if state == "ok" else state}"></span>'
                    f'<div>{esc(T(label))}<br><b>{esc(T(word))}</b></div></div>')

        log_name = os.path.basename(miner_log_file) if miner_log_file else T("not found")
        foot_status = panel("SYSTEM STATUS", '<div class="stats">' + "".join([
            f'<div class="stat {"" if m["ok"] else "bad"}">{icon("file")}<div>{esc(T("Miner Log:"))}<br><b>{esc(log_name)}</b></div></div>',
            stat("ok" if nd["fresh"] else "bad", "Node connection:", "Connected" if nd["fresh"] else "Disconnected"),
            stat("ok" if net["connected"] else "bad", "Feed connection:", "Connected" if net["connected"] else "Disconnected"),
        ]) + "</div>")
        foot_earn = panel("EARNINGS ESTIMATE", '<div class="earn">' +
                          (f'<div class="e">{icon("coins_gold")}<div>≈ {esc(T("{p} % network share", p=num(share * 100, 3)))}<br>≈ {esc(T("{n} blocks/day (pro rata)", n=num(blocks_per_day, 0)))}</div></div>'
                           if pool_mode else
                           f'<div class="e">{icon("coins_gold")}<div>≈ {reward:.4f} {T("KRX/block")}<br>≈ {SYM}{num(fiat_block, 2 if fiat_block >= 1 else 4)} {T("/ block")}</div></div>') +
                          f'<div class="e">{icon("cal")}<div>≈ {num(krx_day, 1)} {T("KRX/day")}<br>≈ {SYM}{num(fiat_day)} {T("/ day")}</div></div></div>')
        foot_brand = ('<div class="pw"><section class="panel brandp"><div class="in">' + ANIM_GLOBE + '<div class="brandbox"><div>'
                      '<div class="n">KERYX</div><div class="t">DECENTRALIZED AI<br>FOR A SMARTER TOMORROW</div>'
                      '</div></div></div></section></div>')

        def _nice(v):  # chart ceiling with ~20 % headroom, in sensible steps
            v = max(v * 1.2, 0.5)
            mag = 10 ** math.floor(math.log10(v))
            return next(m_ * mag for m_ in (1, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10) if m_ * mag >= v)
        hp_note = f'<div class="srow" style="color:#8fb59a">{esc(T("Recorded every 5 s while Streamlit runs. Averaged over the selected history range."))}</div>'
        hp_panel = '<div style="height:12px"></div><div class="layout">'
        hr_vals = [h["mhs"] or 0.0 for h in hist]
        pw_vals = [h.get("power") or 0.0 for h in hist]
        hp_panel += panel("HASHRATE (MH/S)", legend([("MH/s", NEON)]) + (
            svg_chart([("MH/s", NEON, hr_vals)], _nice(max(hr_vals)), time_labels(hist), nd=1) if len(hist) > 1 and max(hr_vals) > 0
            else f'<div class="srow">{esc(T("Not enough data yet."))}</div>'))
        hp_panel += panel("POWER DRAW (W)", legend([("Watt", BLUE)]) + (
            svg_chart([("W", BLUE, pw_vals)], _nice(max(pw_vals)), time_labels(hist)) if len(hist) > 1 and max(pw_vals) > 0
            else f'<div class="srow">{esc(T("No power data (GPU sensors needed) or not enough history yet."))}</div>'))
        hp_panel += "</div>"

        st.markdown(f'<div class="layout">{p_net}{p_live}{p_hw}{p_miner}{p_perf}{p_price}</div>{hp_panel}'
                    f'<div class="foot">{foot_status}{foot_earn}{foot_brand}</div>', unsafe_allow_html=True)

    # ---------- Tab: GPUs (one row per card) ----------
    _pal = [NEON, BLUE, PINK, "#ffb020", "#b26bff", "#00e0c6", "#ff7a45", "#c6ff3d"]
    _dot = {"ok": "🟢", "warn": "🟠", "bad": "🔴"}

    def _xl(times):
        return [(k / 4, times[round(k / 4 * (len(times) - 1))].strftime("%H:%M")) for k in range(5)] if times else []

    with tab_gpu:
        mg = merge_gpus(gpus, mapi)
        tot_mhs = sum(g["mhs"] or 0 for g in mg) if mapi else my_mhs
        if not mg:
            st.markdown(panel("GPUS", srow("warn", "No GPU found. Temperature, power and VRAM need an NVIDIA card (driver installed) or an AMD card under Linux. "
                                                   "Hashrate per card needs the miner API (start the miner with --api-bind 127.0.0.1:4067).")),
                        unsafe_allow_html=True)
        else:
            sts = [gpu_status(g, tot_mhs) for g in mg]
            n_bad, n_warn = sum(s_ == "bad" for s_, _ in sts), sum(s_ == "warn" for s_, _ in sts)
            hot = max((g for g in mg if g.get("temp")), key=lambda g: g["temp"], default=None)
            pw_sum = sum(g["power"] or 0 for g in mg)
            st.markdown(cards(
                card("GPUS", str(len(mg)), T("{a} OK · {w} warm · {b} problem", a=len(mg) - n_bad - n_warn, w=n_warn, b=n_bad), "chip"),
                card("TOTAL HASHRATE", f'{num(tot_mhs, 3)} <span class="u">MH/s</span>' if tot_mhs else "–",
                     "live (miner API)" if mapi else "", "pick"),
                card("HOTTEST GPU", f'{hot["temp"]:.0f} °C' if hot else "n/a",
                     f'GPU {hot["index"]} · {short_gpu(hot["name"])}' if hot else "", "thermo"),
                card("TOTAL POWER", f'{num(pw_sum, 0)} W' if pw_sum else "n/a",
                     f'{num(tot_mhs / pw_sum * 1000, 2)} kH/s per W' if pw_sum and tot_mhs else "", "bolt")), unsafe_allow_html=True)

            def _v(x, fmt):
                return fmt.format(x) if x is not None else "–"
            rows = [[g["index"], short_gpu(g["name"]), f"{_dot[s_]} {T(t_)}",
                     _v(g["mhs"], "{:.3f} MH/s"), _v(g["temp"] or None, "{:.0f} °C"), _v(g.get("fan"), "{:.0f} %"),
                     _v(g["power"] or None, "{:.0f} W"),
                     f'{g["mhs"] / g["power"] * 1000:.2f}' if g["mhs"] and g["power"] else "–",
                     T("{p} % of {g} GiB", p=f'{g["vram_pct"]:.0f}', g=f'{g["vram_gib"]:.0f}') if g["vram_gib"] else "–",
                     _v(g["util"], "{:.0f} %")] for g, (s_, t_) in zip(mg, sts)]
            st.markdown('<div style="height:12px"></div>' + panel(T("GPUS ({n})", n=len(mg)), html_table(
                ["#", "GPU", "Status", "Hashrate", "Temp", "Fan", "Power", "kH/s per W", "VRAM", "Load"], rows)
                + srow("ok", "Hashrate per card comes from the miner API; temperature, fan, power and VRAM from the driver (NVIDIA, or AMD under Linux).")
                + ("" if mapi else srow("warn", "Hashrate per GPU needs the miner API (start the miner with --api-bind 127.0.0.1:4067)."))),
                unsafe_allow_html=True)
            g_t, g_m, g_times = recorder.gpu_series(hist_secs)
            if g_times:
                ts_ = [(f"GPU {k}", _pal[n_ % len(_pal)], v) for n_, (k, v) in enumerate(sorted(g_t.items()))]
                ms_ = [(f"GPU {k}", _pal[n_ % len(_pal)], v) for n_, (k, v) in enumerate(sorted(g_m.items()))]
                _tmax = max([max(v) for _, _, v in ts_] + [0])
                _mmax = max([max(v) for _, _, v in ms_] + [0])
                st.markdown('<div style="height:12px"></div><div class="layout">'
                            + panel("TEMPERATURE PER GPU (°C)", legend([(n_, c_) for n_, c_, _ in ts_]) + (
                                svg_chart(ts_, 100 if _tmax <= 95 else _nice(_tmax), _xl(g_times)) if _tmax > 0
                                else srow("ok", "No temperature readings (no NVIDIA/AMD sensors).")))
                            + panel("HASHRATE PER GPU (MH/S)", legend([(n_, c_) for n_, c_, _ in ms_]) + (
                                svg_chart(ms_, _nice(_mmax), _xl(g_times), nd=2) if _mmax > 0
                                else srow("ok", "Hashrate per GPU needs the miner API (start the miner with --api-bind 127.0.0.1:4067).")))
                            + "</div>", unsafe_allow_html=True)
            else:
                st.markdown('<div style="height:12px"></div>' + panel("HISTORY PER GPU", srow(
                    "ok", "Per-card charts appear after a few minutes of recording (one point every 30 s).")), unsafe_allow_html=True)

    # ---------- Tab: Farm (all rigs) ----------
    with tab_farm:
        rigs = farm.snapshot()
        online = [r for r in rigs if r["ok"] and r["data"]]
        farm_mhs = sum(r["data"]["total_mhs"] for r in online)

        def _ngpu(r):
            if r["local"]:
                return len(merge_gpus(gpus, mapi))
            return len(r["data"]["per_gpu"]) if r["data"] else 0
        farm_gpus = sum(_ngpu(r) for r in rigs)
        farm_krx = farm_mhs / net_mhs * net["bps"] * 86400 * reward * ((1 - pool_fee / 100) if pool_mode else 1) if net_mhs else None
        acc = sum(r["data"].get("accepted") or 0 for r in online)
        rej = sum((r["data"].get("rejected") or 0) + (r["data"].get("invalid") or 0) for r in online)
        st.markdown(cards(
            card("RIGS ONLINE", f"{len(online)} / {len(rigs)}" if rigs else "–", "", "gauge"),
            card("FARM HASHRATE", f'{num(farm_mhs, 3)} <span class="u">MH/s</span>' if farm_mhs else "–",
                 T("{p} % network share", p=num(farm_mhs / net_mhs * 100, 3)) if farm_mhs and net_mhs else "", "pick"),
            card("GPUS (FARM)", str(farm_gpus) if farm_gpus else "–", T("{n} rejected", n=rej) if acc or rej else "", "chip"),
            card("ESTIMATE / DAY (FARM)", f'{num(farm_krx)} <span class="u">KRX</span>' if farm_krx else "–",
                 f"≈ {SYM}{num(farm_krx * fiat_per_krx)}" if farm_krx else "", "cal",
                 "Network share of the whole farm × blocks per second × block reward. A rough estimate.")), unsafe_allow_html=True)
        rows = []
        for r in rigs:
            d = r["data"] if r["ok"] else None
            if r["local"] and not r["ok"]:
                s_, t_ = "bad", "Miner not running"
            elif not r["ok"]:
                s_, t_ = "bad", "Not answering"
            elif d and d["total_mhs"] <= 0:
                s_, t_ = "warn", "0 MH/s"
            else:
                s_, t_ = "ok", "Online"
            age = time.time() - r["last_ok"] if r["last_ok"] else None
            rows.append([f"{_dot[s_]} {T(t_)}", T(r["name"]) if r["local"] else r["name"],
                         f'{d["total_mhs"]:.3f} MH/s' if d else "–", _ngpu(r) or "–",
                         d.get("accepted") if d and d.get("accepted") is not None else "–",
                         (d.get("rejected") or 0) + (d.get("invalid") or 0) if d and d.get("accepted") is not None else "–",
                         (d.get("version") or "–") if d else "–",
                         ("–" if age is None else T("{n} s ago", n=f"{age:.0f}"))])
        st.markdown('<div style="height:12px"></div>' + panel("RIGS", (html_table(
            ["Status", "Rig", "Hashrate", "GPUs", "Accepted", "Rejected", "Miner", "Last answer"], rows) if rows else "")
            + (srow("ok", "Add your other rigs in the start menu under 🏭 Farm. On each rig start the miner with --api-bind 0.0.0.0:4067; "
                          "the Sentinel then asks it every 15 s over your home network. Only inside your home network – never forward port 4067.")
               if not farm_rigs else srow("ok", "Webhook alerts also report a rig that stops answering or drops to 0 MH/s."))),
            unsafe_allow_html=True)
        f_vals, f_times = recorder.farm_series(hist_secs)
        st.markdown('<div style="height:12px"></div>' + panel("FARM HASHRATE (MH/S)", legend([("MH/s", NEON)]) + (
            svg_chart([("MH/s", NEON, f_vals)], _nice(max(f_vals)), _xl(f_times), w=1300, h=150, nd=1) if f_vals and max(f_vals) > 0
            else srow("ok", "Farm history builds up while the Sentinel runs (one point per minute)."))), unsafe_allow_html=True)

    # ---------- Tab 2: KI & Inference ----------
    with tab2:
        st.markdown(f'<div class="sec">// {esc(T("YOUR TIER (by VRAM)"))}</div>', unsafe_allow_html=True)
        st.markdown(cards(
            card("GPU", esc(gi[0].replace("NVIDIA GeForce ", "")) if gi else "n/a", "", "chip",
                 f"{gi[1]:.1f} GiB VRAM" if gi else ""),
            card("TIER (BY VRAM)", my_tier[0] if my_tier else "–", "", "target",
                 "Derived from the website's VRAM table. Which tier your miner really runs is determined by the miner flag."),
            card("MODEL", esc(my_tier[2]) if my_tier else "–", "", "brain"),
            card("TIER REWARD", f"{my_tier[4]} %" if my_tier else "–", "", "coins",
                 "Scales the miner share (75 % of the block reward)."),
            card("INFERENCE REQUESTS", str(m["ai_requests"]), "", "pick", "In the log window")), unsafe_allow_html=True)
        st.markdown(html_table(
            ["Tier", "Flag", "Model", "VRAM", "Tier reward", "Minimum price (current)"],
            [[t[0], t[1], t[2], f"{t[3]} GB+", f"{t[4]} %", T("{p} KRX + 0.3 fee", p=f"{t[5]:.2f}")] for t in INFERENCE_TIERS],
            highlight=next((i for i, t in enumerate(INFERENCE_TIERS) if my_tier and t[0] == my_tier[0]), None)),
            unsafe_allow_html=True)
        st.caption(T("Source: keryx-labs.com (as of integration, 2026-12-15)."))
        if ai_rec is not None:
            _last = ai_rec["last"]
            _ago = time.time() - _last if _last else None
            _ago_txt = ("–" if _ago is None else T("{n} min ago", n=f"{_ago / 60:.0f}") if _ago < 3600
                        else T("{n} h ago", n=f"{_ago / 3600:.1f}") if _ago < 172800 else T("{n} days ago", n=f"{_ago / 86400:.0f}"))
            _hrs = ai_rec["hours"]
            _now_h = datetime.now()
            _xl = [(k / 4, (_now_h.replace(minute=0, second=0) - timedelta(hours=24 - 6 * k)).strftime("%H:%M")) for k in range(5)]
            st.markdown(panel("AI REQUESTS (RECORDED)", cards(
                card("LAST HOUR", str(ai_rec["h1"]), "", "brain"),
                card("LAST 24 H", str(ai_rec["h24"]), "", "brain"),
                card("LAST 7 DAYS", str(ai_rec["d7"]), "", "cal"),
                card("LAST REQUEST", _ago_txt, "", "clock", "Time of the newest completed inference in the miner log")) +
                ('<div style="height:9px"></div>' + legend([("Requests per hour (24 h)", NEON)]) +
                 svg_chart([("req/h", NEON, _hrs)], _nice_int(max(_hrs)), _xl) if any(_hrs) else
                 srow("ok", "No AI requests recorded in the last 24 hours yet. Every completed inference in the miner log is stored with its time (never its content) while the Sentinel runs."))), unsafe_allow_html=True)
        _g = lambda lvl, t: srow(lvl, t)  # noqa: E731
        st.markdown(panel("GOOD TO KNOW", "".join([
            _g("ok", "Proof-of-model: your GPU must hold a full model in VRAM to win blocks. Your tier is set by your VRAM."),
            _g("ok", "Block reward: 75 % miner, 20 % service bond (locked about 22 h / 792,000 blocks – this is why rewards arrive late), 5 % R&D."),
            _g("warn", "New payout addresses start on probation: about 14 h at the tier 0 rate (45 %), whatever your tier."),
            _g("warn", "Strikes: failing audits or refusing requests gives strikes. Three strikes suspend payouts for 24 h. "
                       "Strikes do not appear in any log the Sentinel reads."),
            _g("ok", "Tiers 5–7 pay more than 100 % from the tier reserve. The bonus shrinks if the reserve runs short."),
            _g("ok", "100 % of transaction fees are burned. Every request costs at least its tier price plus 0.3 KRX network fee."),
            _g("ok", "After the first start the miner downloads its model (minutes, up to ~28 GB for the top tier) and shows 0 hash/s while preparing."),
        ])), unsafe_allow_html=True)

        prov = fetch_providers(ONLINE["keryx"])
        st.markdown(f'<div class="sec">// {esc(T("AI PROVIDERS ONLINE (LIVE)"))}</div>', unsafe_allow_html=True)
        if prov:
            st.markdown(cards(
                card("MINERS SERVING AI", str(prov["miners"]), "", "chip", "Unique miner identities in the current provider cohort"),
                card("PROVIDER SLOTS", str(prov["slots"]), "", "cube", "One miner can serve several tiers/models"),
                card("YOUR TIER", (T("{n} miners", n=prov['tiers'].get(int(my_tier[0][1:]), {}).get('miners', 0)) if my_tier else "–"), "", "target",
                     "Miners currently serving the model of your tier (by VRAM)")), unsafe_allow_html=True)
            st.markdown(html_table(
                ["Tier", "Model", "Miners", "Provider slots"],
                [[f"T{k}", v["model"], v["miners"], v["slots"]] for k, v in sorted(prov["tiers"].items())],
                highlight=next((i for i, k in enumerate(sorted(prov["tiers"])) if my_tier and f"T{k}" == my_tier[0]), None)),
                unsafe_allow_html=True)
            st.caption(T("Source: keryx-labs.com/api/v1/ai/providers (public, read-only). Refreshed every 60 s. Only counts are shown – no identities or keys."))
        else:
            st.info(T("Provider list not available right now (keryx-labs.com/api/v1/ai/providers did not answer)."))

        st.markdown(f'<div class="sec">// {esc(T("PRICE DRAFT PER REQUEST (FIXED USD PRICE)"))}</div>', unsafe_allow_html=True)
        st.caption(T("Draft from the Keryx Discord (2026-12-13), not an official tariff. The mapping of T0–T7 to the website tiers is assumed. Price per request incl. response. The USD prices are fixed, the KRX amount follows from the exchange rate."))
        o = st.columns(2)
        unit = o[0].radio(T("Display"), ["KRX", "USD"] + ([currency] if currency != "USD" else []), horizontal=True, key="inf_unit")
        basis = o[1].radio(T("KRX price"), ["Live", f"Reference (${INFERENCE_REF_KRX_USD})"],
                           horizontal=True, key="inf_price", format_func=lambda v: T("Live") if v == "Live" else T("Reference") + f" (${INFERENCE_REF_KRX_USD})")
        price_inf = price_usd if basis == "Live" else INFERENCE_REF_KRX_USD

        def preis(usd: float) -> str:
            if unit == "USD":
                return f"${usd:.6f}"
            if unit == currency:
                return f"{SYM_PLAIN}{usd * fx_rate:.6f}"
            return f"{usd / price_inf:.2f} KRX"

        tiers = list(INFERENCE_USD)
        st.markdown(html_table(
            ["Tier"] + INFERENCE_CONTEXTS,
            [[f"{t} · {TIER_INFO[t][2]}"] + [preis(u) for u in INFERENCE_USD[t]] for t in tiers]),
            unsafe_allow_html=True)

        st.markdown(f'<div class="sec">// {esc(T("COST CALCULATOR"))}</div>', unsafe_allow_html=True)
        r = st.columns(3)
        tier_sel = r[0].selectbox(T("Tier"), tiers, key="inf_tier",
                                  format_func=lambda t: f"{t} · {TIER_INFO[t][2]}")
        ctx_sel = r[1].selectbox(T("Context"), INFERENCE_CONTEXTS, key="inf_ctx")
        n_req = r[2].number_input(T("Requests / day"), min_value=0, value=1000, step=100, key="inf_n")
        usd_day_inf = INFERENCE_USD[tier_sel][INFERENCE_CONTEXTS.index(ctx_sel)] * n_req
        r = st.columns(3 if currency != "USD" else 2)
        r[0].metric(T("Per day ({c})", c="KRX"), f"{usd_day_inf / price_inf:,.2f}")
        r[1].metric(T("Per day ({c})", c="USD"), f"${usd_day_inf:,.4f}")
        if currency != "USD":
            r[2].metric(T("Per day ({c})", c=currency), f"{SYM_PLAIN}{usd_day_inf * fx_rate:,.4f}")
        st.info(T("The x402 gateway (Base/Solana) will be shown here later."))

    # ---------- Tab: Ask Keryx AI ----------
    with tab_ask:
        st.markdown(f'<div class="sec">// {esc(T("ASK KERYX AI"))}</div>', unsafe_allow_html=True)
        if not ai_url:
            st.info(T("Every Keryx AI answer is a paid request signed with a wallet key. The Sentinel never handles private keys, so it uses the official keryx-gateway, which keeps its own wallet on your PC: 1) download keryx-gateway from github.com/Keryx-Labs/keryx-gateway/releases, 2) create and fund its wallet (keryx-agent init) and start keryx-gateway, 3) enter http://127.0.0.1:8788 and the gateway's API key in the start menu (🧠 AI gateway). Live providers and prices are in the “AI & INFERENCE” tab."))
        with st.form("ask_form", clear_on_submit=False):
            c = st.columns(2)
            _chat_tiers = [t for t in INFERENCE_USD if ai_fmt != "OpenAI-compatible" or t not in ("T0", "T1")]   # T0/T1 only answer typed decisions
            ask_tier = c[0].selectbox(T("Tier"), _chat_tiers, key="ask_tier",
                                      format_func=lambda t: f"{t} · {TIER_INFO[t][2]}")
            ask_ctx = c[1].selectbox(T("Context"), INFERENCE_CONTEXTS, key="ask_ctx")
            question = st.text_area(T("Your question"), key="ask_q", height=110,
                                    placeholder=T("Ask the Keryx AI anything…"))
            ask_usd = INFERENCE_USD[ask_tier][INFERENCE_CONTEXTS.index(ask_ctx)]
            st.caption(T("Estimated price per request:") + f" {ask_usd / price_usd:,.2f} KRX · {SYM_MD if currency == 'USD' else chr(92) + '$'}{ask_usd:.4f}"
                       + (f" · {SYM_MD}{ask_usd * fx_rate:.4f}" if currency != "USD" else "")
                       + " (" + T("draft price list, not an official tariff") + ")")
            go = st.form_submit_button(T("Ask"), disabled=not ai_url)
        hist_ai = st.session_state.setdefault("ask_hist", [])
        if go and question.strip():
            with st.spinner(T("Waiting for the answer…")):
                res = ask_ai(ai_url_call, ai_token, ai_body, question.strip(), ask_tier, ask_ctx)
            hist_ai.insert(0, {"q": question.strip(), "tier": ask_tier, "t": datetime.now(), **res})
            del hist_ai[20:]
        elif go:
            st.warning(T("Please enter a question."))
        for h in hist_ai:
            with st.container(border=True):
                st.caption(f"{h['t']:%H:%M:%S} · {h['tier']}")
                st.markdown("**" + md_safe(h["q"]) + "**")
                if h.get("error"):
                    st.error(h["error"])
                else:
                    st.markdown(h["answer"])
                    _r = h.get("receipt")
                    if _r:
                        st.caption(" · ".join(x for x in [
                            T("Cost: {v} KRX", v=f'{_r["cost_sompi"] / 1e8:,.4f}') if isinstance(_r.get("cost_sompi"), (int, float)) else "",
                            f'{_r.get("network", "")}',
                            T("Request transaction: {tx}", tx=_r["request_transaction_id"]) if _r.get("request_transaction_id") else "",
                            T("Block: {b}", b=_r["accepting_block"]) if _r.get("accepting_block") else ""] if x))
                    if h.get("sources"):
                        st.markdown("**" + T("Sources") + "**\n\n" + "\n".join(
                            (f"{i}. [{md_safe(t)[:120]}]({u})" if u else f"{i}. {md_safe(t)[:160]}")
                            for i, (t, u) in enumerate(h["sources"], 1)))
                    else:
                        st.caption(T("The gateway returned no sources."))

    # ---------- Tab 3: Settings & Info ----------
    with tab3:
        _ic = {"bad": "bad", "warn": "warn", "info": "ok"}
        diag_panel = panel("DIAGNOSIS", (
            "".join(srow(_ic[lvl], f"{t} – {d}") for lvl, t, d in findings)
            if findings else srow("ok", "No problems found – everything looks normal.")))
        st.markdown(diag_panel, unsafe_allow_html=True)
        dq = st.text_input(T("Question for the diagnosis AI (optional)"), key="diag_q", on_change=_egg_command,
                           placeholder=T("e.g. Why is my hashrate lower than yesterday? Was last night stable?"))
        st.caption(T("Optional. Needs a local model: run setup-ai.bat (Windows) or setup-ai.sh (Linux) once, or install Ollama yourself."))
        _llm_up = llm_reachable(llm_url)
        if not _llm_up:
            st.caption("⚪ " + T("No AI endpoint reachable right now – start Ollama (or run setup-ai) to enable the button."))
        if st.button("🩺 " + T("Explain with AI"), disabled=not _llm_up, help=T("Sends the anonymized facts above to the endpoint set in the start menu (default: local Ollama).")):
            with st.spinner(T("Asking {m}… (can take a minute on a CPU)", m=llm_model)):
                st.session_state["diag_ai"] = {"t": datetime.now(), "model": llm_model,
                                               **llm_explain(llm_url, llm_model, llm_token,
                                                             facts_text(facts, findings, [wallet_address.split(":")[-1] if wallet_address else ""]), dq)}
        _d = st.session_state.get("diag_ai")
        if _d:
            with st.container(border=True):
                st.caption(f"{_d['t']:%H:%M:%S} · {_d['model']} · " + T("AI-generated, may be wrong"))
                if _d.get("error"):
                    st.error(_d["error"])
                else:
                    st.markdown(_d["answer"].replace("$", "\\$").replace("![", "["))
        goal_txt = num(goal_coins, 0)
        prog = min(total_coins / goal_coins, 1.0) if goal_coins else 0.0
        prognose = panel("FORECAST &amp; MILESTONE", cards(
            card("KRX / DAY", num(krx_day), "", "coins"),
            card("BLOCKS / DAY", num(blocks_per_day, 1), "", "cube"),
            card("TOTAL BALANCE", f"{SYM}{num(total_fiat)}", f"{num(total_coins)} KRX", "wallet"),
            card(T("TIME TO {n} KRX", n=goal_txt), "–" if days_to_goal is None else T("{n} days", n=num(days_to_goal, 1)),
                 T("{p} % reached", p=num(prog * 100, 1)), "target"))
            + f'<div class="bar"><i style="width:{prog * 100:.1f}%"></i></div>')
        netz = panel("NETWORK DETAILS", cards(
            card("BLOCKS / SEC.", num(net["bps"], 1) if net["bps"] else "–", "", "clock"),
            card("NETWORK HASHRATE (≈)",
                 f"{num(diff_val * 2 * net['bps'] / 1e6, 0)} MH/s" if diff_val and net["bps"] else "–", "", "gauge",
                 "Rough estimate: difficulty × 2 × blocks/sec. (Kaspa formula, unverified for Keryx). Compare with keryx-labs.com/stats."),
            (card("POOL PAID OUT", (f'{num(pool["paid"])} KRX' if pool and pool["paid"] is not None else "–"), "", "coins",
                  "Paid out so far (per pool API)")
             if pool_mode else
             card("OWN BLOCKS (SINCE START)", str(net["own_blocks"]) if net["pubkey_ok"] else "n/a",
                  T("{n} s ago", n=f"{net['own_age']:.0f}") if net["own_age"] is not None else "", "pick",
                  "Blocks in the stream whose coinbase payload contains your address."))))

        def state(ok, warn=False):
            return "ok" if ok else ("warn" if warn else "bad")

        quellen = panel("DATA SOURCES", "".join([
            srow(state(bool(miner_log_file)), T("Miner log: {p}", p=miner_log_file) if miner_log_file
                 else T("Miner log not found (set the path via the KERYX_MINER_LOG environment variable)")),
            srow(state(bool(node_log_file)), T("Node log: {p}", p=node_log_file) if node_log_file
                 else T("Node log not found (set the path via the KERYX_NODE_LOG environment variable)")),
            srow(state(price_live, True), T("KRX price live ({src}): {v} USD", src=price_src, v=f"{price_usd:.6f}") + (f" ({price_chg:+.2f} % / 24 h)" if price_chg is not None else "") if price_live
                 else T("KRX price unavailable – last/default value {v} USD", v=f"{price_usd:.6f}")),
            srow(state(fx_live, True), T("{c} per USD live: {v}", c=currency, v=f"{fx_rate:.4f}") if fx_live
                 else T("Exchange rate unavailable – last/default value {v}", v=f"{fx_rate:.4f}")),
            srow(state(bool(gpu), True), T("GPU sensors: {n} card(s) ({v})", n=len(gpus), v=", ".join(sorted({g["vendor"] for g in gpus}))) if gpu
                 else T("No GPU sensors (NVIDIA driver, or AMD under Linux, needed)")),
            srow(state(api_wallet is not None, True), T("Wallet balance via API – {i}", i=wallet_info) if api_wallet is not None
                 else T("Wallet API failed (source now: {s}): {i}", s=T(wallet_src), i=wallet_info)),
            srow(state(nd["fresh"], True), T("Node wRPC connected ({u}) – {i}", u=NODE_WS_URL, i=nd['sub_info']) if nd["fresh"]
                 else T("Node wRPC unavailable: {e}", e=nd['error'] or T('no response to getBlockDagInfo'))
                      + (" | " + T("last response:") + f" {nd['last_raw']}" if nd["connected"] and nd["last_raw"] else "")),
            (srow("warn", T("Node balance: {e} (node started with UTXO index?)", e=nd['balance_error']))
             if nd["connected"] and nd["balance"] is None and nd["balance_error"] else ""),
            *[srow("warn" if r["newer"] else state(bool(r["rel"] and r["local"]), True),
                   f'{r["name"]}: {T("local")} {r["local"] or T("unknown (set {v})", v="KERYX_" + r["name"].upper() + "_VERSION")}'
                   f' · GitHub {(T("check off") if r["rel"].get("off") else r["rel"]["tag"] or T("no release yet")) if r["rel"] else T("unavailable")} ({r["repo"]})'
                   + (" → " + T("update available") if r["newer"] else "")) for r in radar],
            srow("ok", f'Info: {esc(T("original miner"))} <a href="https://github.com/{UPSTREAM_MINER_REPO}" target="_blank" rel="noopener">{UPSTREAM_MINER_REPO}</a>'
                       f' · {esc(T("Fork releases"))} <a href="https://github.com/{MINER_REPO}/releases" target="_blank" rel="noopener">{MINER_REPO}</a>', raw=True),
            srow(state(prov is not None, True), T("AI providers: {m} miners / {s} slots (keryx-labs.com)", m=prov['miners'], s=prov['slots'])
                 if prov else T("AI providers: keryx-labs.com/api/v1/ai/providers did not answer")),
            srow("ok", esc(T('Price data')) + ': <a href="https://coinpaprika.com/coin/krx-keryx" target="_blank" rel="noopener">Powered by CoinPaprika</a>', raw=True),
            srow(state(not recorder.error, True), T("History: {p}", p=DB_FILE) if not recorder.error else T("History database error: {e}", e=recorder.error)),
            *([srow(state(pool is not None, True), T("Pool API: {i}", i=pool_info))] if pool_mode else []),
            srow(state(net["connected"], True), T("Live stream connected") if net["connected"]
                 else T("Live stream not connected") + (': ' + net['error'] if net['error'] else ' (' + T("waiting for data") + ')')),
            f'<div class="srow" style="color:#8fb59a">{esc(T("Last update: {t}", t=f"{now:%H:%M:%S}"))} · '
            f'{esc(T("Settings (wallet address, goal, reward) are in the start menu (button at the bottom left)."))}</div>',
        ]))
        def pr(a, b):
            return f"{a}/{b}" if a is not None and b else "–"
        node_panel = panel("NODE (FROM THE NODE LOG)", (
            cards(card("PEERS OUTBOUND", pr(nl["out_peers"], nl["out_max"]), "", "gauge", "Connections your node opens"),
                  card("PEERS INBOUND", pr(nl["in_peers"], nl["in_max"]), "", "gauge",
                       "0 = port 22111 not reachable from outside (no problem for mining, but it helps the network)"),
                  card("BLOCKS / SEC.", num(nl["blocks_s"], 1) if nl["blocks_s"] else "–", "", "cube", "Processed, average of the last 10 s"),
                  card("TX / BLOCK (TPB)", num(nl["tpb"], 2) if nl["tpb"] else "–", "", "clock"))
            + '<div style="height:9px"></div>' +
            cards(card("LAST BLOCK", T("{n} s ago", n=f'{nl["last_block_age"]:.0f}') if nl["last_block_age"] is not None else "–", "", "clock",
                       "Time since the last 'Accepted' line in the log. If it rises above 30 s, the node is stuck."),
                  card("ORPHANS (LOG WINDOW)", str(nl["orphans"]), "", "cube", "Briefly orphaned blocks, normal in small numbers"),
                  card("ADDRESSES / BANNED", f'{nl["addresses"] if nl["addresses"] is not None else "–"} / {nl["banned"] if nl["banned"] is not None else "–"}',
                       "", "chip", "Known peer addresses / banned peers"),
                  card("NETWORK ERRORS", str(nl["net_errors"]), "", "bolt", "Connection drops in the log window, a few are normal"))
        ) if nl["ok"] else srow("warn", "Node log not found – set the path via the KERYX_NODE_LOG environment variable."))
        w24, w7 = recorder.wallet_stats(wallet_address, 86400), recorder.wallet_stats(wallet_address, 7 * 86400)

        def wsub(w):
            if not w:
                return ""
            return (f"≈ {SYM}{num(abs(w['change']) * fiat_per_krx)}" if w["full"]
                    else T("since {t}", t=f"{datetime.fromtimestamp(w['since']):%d.%m. %H:%M}"))
        wb = recorder.balance_series(wallet_address, 7 * 86400)
        wb_chart = ""
        if wb:
            _vals = [v for _, v in wb]
            _lo, _hi = min(_vals), max(_vals)
            _pad = max((_hi - _lo) * 0.1, 1.0)
            _lo, _hi = max(_lo - _pad, 0.0), _hi + _pad
            _lab = [(k / 4, wb[round(k / 4 * (len(wb) - 1))][0].strftime("%d.%m. %H:%M")) for k in range(5)]
            wb_chart = ('<div style="height:10px"></div>' + legend([("Balance (KRX), last 7 days", NEON)])
                        + svg_chart([("KRX", NEON, _vals)], _hi, _lab, ymin=_lo, nd=0))
        wallet_hist = panel("WALLET HISTORY (REAL, MEASURED)", (
            cards(card("CHANGE 24 H", f"{w24['change']:+,.2f} <span class=\"u\">KRX</span>" if w24 else "–", wsub(w24), "wallet",
                       "Balance now minus balance 24 h ago (or since tracking started)"),
                  card("RECEIVED 24 H", f"{num(w24['received'])} <span class=\"u\">KRX</span>" if w24 else "–", "", "coins",
                       "Sum of all balance increases. Includes incoming transfers, not only mining rewards."),
                  card("CHANGE 7 D", f"{w7['change']:+,.2f} <span class=\"u\">KRX</span>" if w7 else "–", wsub(w7), "wallet"),
                  card("ESTIMATE / DAY", f"{num(krx_day)} <span class=\"u\">KRX</span>", "", "cal",
                       "The forecast from your hashrate, for comparison with the measured change"))
            + wb_chart
            + '<div class="srow" style="color:#8fb59a">' + esc(T("Measured from the wallet balance, stored locally every time it changes. Rewards may arrive late (bond/escrow release), so short periods can look off. Spending or sending coins lowers the change.")) + '</div>')
            if w7 or w24 else
            srow("ok", "No balance history yet. It builds up while Streamlit runs and the node or wallet API reports your balance."))
        # miner holder reward: from the explorer when available, otherwise estimated locally
        _hr_pool = mode == "Pool"
        _hr_addr = pool_addr if _hr_pool else wallet_address
        _hr_title = "POOL HOLDER REWARD (24 H WINDOW)" if _hr_pool else "MINER HOLDER REWARD (24 H WINDOW)"
        _api_hr = fetch_holder_reward(_hr_addr, ONLINE["wallet"]) if _hr_addr.startswith("keryx") else None
        _api_hr = _api_hr if (_api_hr and _api_hr["is_miner"]) else None
        _measured = bool(w24 and w24["full"] and w24["received"] > 0)
        if _api_hr:
            _prod = _api_hr["production"] or 0.0
            _prod_src = T("keryx-labs.com, last 24 h")
            _idx = max(i for i, (_, pct, _) in enumerate(HOLDER_LADDER) if _api_hr["pct"] >= pct)
            _nx = HOLDER_LADDER[_idx + 1] if _idx + 1 < len(HOLDER_LADDER) else None
            _hr = {"ratio": _api_hr["ratio"], "bracket": _idx, "pct": _api_hr["pct"],
                   "next": (_nx[0], _api_hr["next_pct"] or _nx[1]) if (_nx and _api_hr["next_need"] is not None) else None,
                   "missing": _api_hr["next_need"] or 0.0,
                   "headroom": (_api_hr["ratio"] - HOLDER_LADDER[_idx][0]) * (_api_hr["counted"] or _prod) if _idx else None}
        else:
            _prod = w24["received"] if _measured else krx_day
            _prod_src = T("measured, last 24 h") if _measured else T("estimate from hashrate")
            _hr = holder_reward(wallet_coins, _prod) if mode == "Solo" else None
            if _hr and _hr["next"]:
                _hr["next"] = (_hr["next"][0], _hr["next"][1])
        if _hr:
            _ladder = [(str(i), ("< 10×" if not need else f"≥ {need}×"), T(held), f"{pct} %") for i, (need, pct, held) in enumerate(HOLDER_LADDER)]
            _pct_txt = f"{_hr['pct']:g} %"
            _income = ""
            _inc = _api_hr["income"] if _api_hr else None
            if _inc and _inc.get("base") is not None:
                _income = ('<div style="height:9px"></div>' + cards(
                    card("PAID TO WALLET 24 H", f"{num(_inc['paid'] or 0)} <span class=\"u\">KRX</span>",
                         T("{n} blocks", n=_inc["blocks"]) if _inc.get("blocks") is not None else "", "wallet",
                         "Part of the block rewards that reached your wallet directly"),
                    card("TO ESCROW 24 H", f"{num(_inc['escrow'] or 0)} <span class=\"u\">KRX</span>", "", "coins",
                         "Part held in escrow (service bond). It is released later, which is why rewards show up with a delay."),
                    card("BURNED 24 H", f"{num(_inc['burned'] or 0)} <span class=\"u\">KRX</span>",
                         T("{p} % of base", p=f"{(_inc['burned'] or 0) / _inc['base'] * 100:.0f}") if _inc["base"] else "", "bolt",
                         "Part of the base reward you did not keep (bracket below 100 %, tier multiplier or strike burns)"),
                    card("AI INFERENCE 24 H", f"{num(_inc['inference'] or 0)} <span class=\"u\">KRX</span>", "", "brain",
                         "Inference rewards paid to this address")))
            _probation = (srow("warn", "Probation: your production more than doubled within the 24 h window, so keryx-labs counts 7.2 × your last 3 h as daily production. It clears within 24 h.")
                          if _api_hr and _api_hr["probation"] else "")
            holder_panel = panel(_hr_title, (
                (srow("ok", "Values of your pool's mining address. A bracket below 100 % means part of every pool block is burned, so all pool miners get less.") if _hr_pool else "")
                + cards(card("BRACKET", _pct_txt, T("bracket {n} of {m}", n=_hr["bracket"], m=len(HOLDER_LADDER) - 1), "target",
                           "Share of the base reward you keep on each block. The rest is burned."),
                      card("HOLDING RATIO", f"{num(_hr['ratio'], 1)}×", T("120× = full reward"), "gauge",
                           "Wallet balance divided by your gross production of one day"),
                      card("GROSS PRODUCTION 24 H", f"{num(_prod)} <span class=\"u\">KRX</span>", _prod_src, "coins",
                           "Base miner cut of your blocks in the last 24 h. This is the yardstick for the bracket, not what reached the wallet."),
                      card("NEXT BRACKET", (T("+{n} KRX", n=num(_hr["missing"], 0)) if _hr["next"] else "✓ " + T("Full reward")),
                           (T("for {p} % at {r}×", p=f"{_hr['next'][1]:g}", r=_hr["next"][0]) if _hr["next"]
                            else T("{n} KRX buffer before 110×", n=num(_hr["headroom"] or 0, 0))), "wallet",
                           "How many KRX you would need to hold additionally (or how many you could move without dropping a bracket)"))
                + _income + _probation
                + '<div style="height:9px"></div>'
                + html_table(["Bracket", "Holding ratio", "≈ holding time", "Reward"], _ladder, highlight=_hr["bracket"])
                + '<div class="srow" style="color:#8fb59a">' + esc(T("Live values from keryx-labs.com (refreshed every 2 minutes)." if _api_hr else
                    "Calculated locally from your wallet balance and your production. keryx-labs.com uses the effective balance of the chain, so the numbers can differ slightly. More rigs raise the production and lower the ratio.")) + '</div>'))
        elif _hr_pool:
            holder_panel = panel(_hr_title, srow("ok", "In pool mode the bracket belongs to the pool's mining address. Enter it in the start menu (Pool) to see how much of each block your pool keeps.")
                                 if not pool_addr else srow("warn", "keryx-labs.com reports no mining in the last 24 h for this pool address, or the lookup is switched off."))
        else:
            holder_panel = panel("MINER HOLDER REWARD (24 H WINDOW)", srow("ok", "Needs your wallet balance and a hashrate or 24 h of wallet history."))
        # inference service (strikes) from the explorer
        _svc = fetch_service_status(_hr_addr, ONLINE["wallet"]) if _hr_addr.startswith("keryx") else None
        service_panel = ""
        if _svc and _svc["is_miner"]:
            _note = (srow("bad", T("Suspended until DAA {d}: the miner cut of your blocks is burned until then.", d=f"{_svc['suspended_until']:,}"))
                     if _svc["suspended_until"] is not None else
                     srow("warn", T("Last strike at DAA {d}. Answering the next request resets the misses to 0.", d=f"{_svc['last_strike']:,}"))
                     if _svc["last_strike"] is not None else
                     srow("ok", "No open strike") if _svc["standing"] else "")
            service_panel = '<div style="height:12px"></div>' + panel("POOL INFERENCE SERVICE" if _hr_pool else "INFERENCE SERVICE", (
                cards(card("INFERENCES ANSWERED", str(_svc["answered"]) if _svc["answered"] is not None else "–", "", "brain",
                           "Requests this address answered, first or not. Each valid answer clears strikes."),
                      card("PAID ANSWERS", str(_svc["paid"]) if _svc["paid"] is not None else "–", "", "coins",
                           "Answers that were paid an inference reward (counted about 12 h after the request)"),
                      card("STANDING", T(_svc["standing"]) if _svc["standing"] else "–", "", "gauge",
                           "Serving: no open miss. Struck: missed a request assigned to its tier. Suspended: the miner cut of its blocks is burned until the suspension ends."),
                      card("MISSES IN A ROW", str(_svc["misses"]) if _svc["misses"] is not None else "–",
                           T("{n} strikes logged", n=_svc["strikes"]) if _svc["strikes"] is not None else "", "bolt",
                           "1st miss burns a few escrow claims, 2nd burns all pending claims, 3rd suspends. Answering any request resets it to 0."))
                + ('<div style="height:9px"></div>' + srow("warn", T("{n} escrow claims sentenced to burn ({k} KRX)", n=_svc["burns"], k=num(_svc["burned"])))
                   if _svc["burns"] else "")
                + _note))
        # projection from the MEASURED balance change (not from the hashrate estimate)
        _days = (time.time() - w7["since"]) / 86400 if w7 else 0
        if w7 and _days >= 1 and w7["change"] > 0:
            _per_day = w7["change"] / _days
            _left = max(goal_coins - total_coins, 0)
            _d_left = _left / _per_day if _per_day > 0 else None
            _eta = "–" if _d_left is None else (T("{n} days", n=num(_d_left, 1)) if _d_left < 365 else T("{n} years", n=num(_d_left / 365, 1)))
            _vs = T("{p} % vs. estimate", p=f"{(_per_day / krx_day - 1) * 100:+.0f}") if krx_day > 0 else ""
            proj_cards = cards(
                card("MEASURED / DAY", f"{num(_per_day)} <span class=\"u\">KRX</span>", T("over {n} days", n=num(_days, 1)), "coins",
                     "Balance change per day since tracking started (max. 7 days). Spending lowers it."),
                card("≈ 30 DAYS", f"{num(_per_day * 30, 0)} <span class=\"u\">KRX</span>", f"≈ {SYM}{num(_per_day * 30 * fiat_per_krx, 0)}", "cal",
                     "Projection if the rate stays the same. Not a promise: difficulty, price and your uptime change."),
                card("TIME TO GOAL", _eta, T("{n} KRX goal", n=num(goal_coins, 0)), "target", "Based on the measured rate"),
                card("MEASURED vs ESTIMATE", _vs or "–", T("estimate {n} KRX/day", n=num(krx_day)), "gauge",
                     "Compares real earnings with the forecast from your hashrate"))
        else:
            proj_cards = srow("ok", "Projection from measured earnings needs at least 1 day of wallet history with a positive change.")
        _tr_row = ""
        if _tr["mhs_pct"] is not None or _tr["temp_delta"] is not None:
            _tr_row = cards(
                card("HASHRATE TREND", f"{_tr['mhs_pct']:+.1f} %" if _tr["mhs_pct"] is not None else "–", "per 24 h", "pick",
                     "Straight line through the last 24 h (only while the miner reports a hashrate)"),
                card("GPU TEMP TREND", f"{_tr['temp_delta']:+.1f} °C" if _tr["temp_delta"] is not None else "–", "per 24 h", "thermo",
                     "Straight line through the last 24 h"))
        else:
            _tr_row = srow("ok", "Trends need at least 6 hours of recorded history.")
        trend_panel = panel("TRENDS & PROJECTION (MEASURED)", proj_cards + '<div style="height:9px"></div>' + _tr_row)
        st.markdown(f'<div class="layout">{prognose}{netz}</div><div style="height:12px"></div>{wallet_hist}'
                    f'<div style="height:12px"></div>{holder_panel}{service_panel}'
                    f'<div style="height:12px"></div>{trend_panel}'
                    f'<div style="height:12px"></div>{node_panel}'
                    f'<div style="height:12px"></div>{quellen}', unsafe_allow_html=True)
        st.markdown(f'<div class="sec">// {esc(T("HELP & SUPPORT"))}</div>', unsafe_allow_html=True)
        _sup = st.columns([1, 2])
        _sup[0].link_button("🐞 " + T("Report a problem on GitHub"), issue_url(findings=findings, extra={
            "Mining mode": mode, "Miner": f"{'official' if official_miner else 'fork'} {miner_ver or '?'}",
            "Miner API": "answers" if mapi else "off / no answer", "GPUs": f"{len(gpus)} ({', '.join(sorted({g['vendor'] for g in gpus})) or 'no sensors'})",
            "Node wRPC": "connected" if nd["fresh"] else "not connected", "Live stream": "connected" if net["connected"] else "not connected",
            "Farm rigs": len(farm_rigs)}))
        _sup[1].markdown(T("The issue opens with version, system info and the diagnosis above filled in (anonymized). "
                           "You see everything before you send it. Developer: **RaRan88** · Discord: **{name}**", name=DEV_DISCORD))



if not load_state().get("privacy_ack"):   # one-time privacy notice on the first start
    with st.container(border=True):
        st.markdown("**🔒 " + T("Privacy in short:") + "** " + T("Keryx Node Sentinel runs on your computer – no account, no telemetry, no private keys. It looks up the KRX price, Keryx network data, your wallet balance (sends your wallet address to keryx-labs.com) and new releases on GitHub. You can switch each of these off in the start menu (button at the bottom left). Details: PRIVACY.md in the program folder."))
        if st.button(T("Got it")):
            save_state(privacy_ack=True)
            st.rerun()

dashboard()

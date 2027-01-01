# Keryx Node Sentinel – Copyright (c) 2026 raran88 – GPL-3.0-only (see LICENSE)
"""Shared basics: imports, configuration, language (T), privacy switches and saved settings."""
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
from contextvars import ContextVar
from datetime import datetime, timedelta, timezone

import psutil

from sentinel.cache import cached

try:
    import websocket  # pip install websocket-client
except ImportError:
    websocket = None

try:
    import pynvml
except ImportError:  # also runs without the NVIDIA library
    pynvml = None

APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # folder of app.py

# --- 2. CONFIGURATION (overridable via environment variables) ---
WALLET_ADDRESS = os.getenv(
    "KERYX_WALLET",
    "keryx:DEINE_ADRESSE_HIER",
)
# Exchange ticker endpoint (adjust the symbol if needed)
PAPRIKA_URL = os.getenv("KERYX_PAPRIKA_URL", "https://api.coinpaprika.com/v1/tickers/krx-keryx")  # Hauptquelle
TIER_SHARE_URL = os.getenv("KERYX_TIER_SHARE_URL", "https://keryx-labs.com/api/v1/stats/tier-share?period={period}")  # public, read-only
TIER_RESERVE_URL = os.getenv("KERYX_TIER_RESERVE_URL", "https://keryx-labs.com/api/v1/tier-reserve")  # public, read-only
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
LOG_TAIL_BYTES = 120 * 1024
FALLBACK_KRX_USD = 0.00041
FALLBACK_FX = {"USD": 1.0, "EUR": 0.94, "GBP": 0.79}  # units of currency per 1 USD (only used if the live rate is unavailable)
CURRENCIES = {"USD": "$", "EUR": "€", "GBP": "£"}


# --- Values that change with the "First Contact" network upgrade (keryx-node v1.7.0) ---
# Both sets are kept and the Sentinel switches by itself at the activation DAA score, see set_era(). Values from the
# Keryx-Labs/keryx-node v1.7.0 source (consensus/core/src/config/params.rs, H19 constants).
FIRST_CONTACT_DAA = 189_350_000
FIRST_CONTACT_ETA = 1_798_293_600   # about 2026-12-26 14:00 UTC; only used while no DAA score is known
FIRST_CONTACT_NODE = (1, 7, 0)      # older nodes are disconnected from the activation on

INFERENCE_REF_KRX_USD = 0.000514
INFERENCE_CONTEXTS = ["1K", "8K", "16K", "32K", "64K"]
ANSWER_TOKEN_FACTOR = 6     # from First Contact: one requested answer token costs as much as 6 prompt tokens
ANSWER_TOKENS_MAX = 4096

# USD per request, by context. Before First Contact: draft from the Keryx Discord (2026-12-13), answer included.
_USD_BEFORE = {
    "T0": [0.000005, 0.00004, 0.00008, 0.00016, 0.00032],
    "T1": [0.000008, 0.00006, 0.00013, 0.00026, 0.00051],
    "T2": [0.00001, 0.00008, 0.00016, 0.00032, 0.00064],
    "T3": [0.000013, 0.0001, 0.00021, 0.00042, 0.00083],
    "T4": [0.000016, 0.00013, 0.00026, 0.00051, 0.00102],
    "T5": [0.000019, 0.00015, 0.0003, 0.00061, 0.00122],
    "T6": [0.000022, 0.00018, 0.00035, 0.0007, 0.00141],
    "T7": [0.000025, 0.0002, 0.0004, 0.0008, 0.0016],
}
# From First Contact: consensus price in USD per 1,000 prompt tokens (network fee included), answer tokens on top.
_USD_PER_1K = {"T0": 0.000005, "T1": 0.000008, "T2": 0.00001, "T3": 0.000013, "T4": 0.000016,
               "T5": 0.000017, "T6": 0.000019, "T7": 0.000022, "T8": 0.000025}
_USD_AFTER = {t: [round(p * int(c[:-1]), 9) for c in INFERENCE_CONTEXTS] for t, p in _USD_PER_1K.items()}
_KRX_RATE_INITIAL = 0.00038   # USD per KRX the node uses until the first rate is published on chain

# GPU tiers: tier, miner flag, model, VRAM GB, tier reward %, minimum price per request in KRX
# (before First Contact plus 0.3 KRX network fee; after it 1,000 prompt tokens at the node's initial KRX rate)
_TIERS_BEFORE = [
    ("T0", "--very-light", "Kev-4B", 8, 45, 0.5),
    ("T1", "--light", "GLiDE-9B", 12, 60, 1.0),
    ("T2", "(default)", "Gemma-4-26B-A4B", 16, 75, 1.5),
    ("T3", "--high", "Inkling-2-Mini", 24, 85, 2.0),
    ("T4", "--very-high", "Qwen3.8-27B TURBO", 32, 95, 2.5),
    ("T5", "--ultra", "Ling-3.2-air", 80, 250, 2.75),
    ("T6", "--very-ultra", "GLM-5.3-Flash", 96, 280, 3.0),
    ("T7", "--max", "DeepSeek-V4.1-Flash", 141, 540, 4.0),
]
TIERS_FIRST_CONTACT = [(t, flag, model, vram, pct, round(_USD_PER_1K[t] / _KRX_RATE_INITIAL, 4)) for t, flag, model, vram, pct in (
    ("T0", "--very-light", "Kev-4B", 8, 25),
    ("T1", "--light", "GLiDE-9B", 12, 40),
    ("T2", "(default)", "Gemma-4-26B-A4B", 16, 55),
    ("T3", "--high", "Cerno-27B", 24, 60),
    ("T4", "--very-high", "Inkling-2-Mini", 32, 95),
    ("T5", "--ultra", "Qwen4-35B-A3B", 48, 200),
    ("T6", "--very-ultra", "Ling-3.2-air", 80, 350),
    ("T7", "--max", "GLM-5.3-Flash", 96, 400),
    ("T8", "--very-max", "DeepSeek-V4.1-Flash 1214", 141, 1200),
)]

# Miner holder reward: (min holding ratio = effective balance / gross 24 h production, share of the base reward kept in %,
# ≈ holding time). The part a miner does not keep is burned. First Contact doubles every holding time.
_LADDER_BEFORE = [(0, 5, "under 10 days"), (10, 10, "10 days"), (20, 20, "20 days"), (30, 30, "1 month"),
                  (40, 40, "40 days"), (50, 50, "50 days"), (60, 60, "2 months"), (70, 70, "70 days"),
                  (80, 80, "80 days"), (90, 85, "3 months"), (100, 90, "100 days"), (110, 95, "110 days"),
                  (120, 100, "4 months")]
LADDER_FIRST_CONTACT = [(0, 5, "under 20 days"), (20, 10, "20 days"), (40, 20, "40 days"), (60, 30, "2 months"),
                        (80, 40, "80 days"), (100, 50, "100 days"), (120, 60, "4 months"), (140, 70, "140 days"),
                        (160, 80, "160 days"), (180, 85, "6 months"), (200, 90, "200 days"), (220, 95, "220 days"),
                        (240, 100, "8 months")]

# The tables everything else reads. set_era() changes their content in place, so "from sentinel.core import *" stays valid.
INFERENCE_TIERS, TIER_INFO, INFERENCE_USD, HOLDER_LADDER = [], {}, {}, []
_ERA = {"active": None, "seen": False}   # seen: the activation DAA score was really reached, so there is no way back


def first_contact_active() -> bool:
    """True once the tables above hold the First Contact values."""
    return bool(_ERA["active"])


def set_era(daa=None, now=None) -> bool:
    """Fills the tables with the values valid at this DAA score. Without a DAA score the expected date decides. Once the
    activation score was seen, a lower one (own node stuck or syncing) changes nothing any more.
    Call it on every refresh, before the tables are read."""
    if daa and daa >= FIRST_CONTACT_DAA:
        _ERA["seen"] = True
    if _ERA["seen"]:
        active = True
    elif daa:
        active = False
    else:
        active = (time.time() if now is None else now) >= FIRST_CONTACT_ETA
    if active == _ERA["active"]:
        return active
    tiers = TIERS_FIRST_CONTACT if active else _TIERS_BEFORE
    usd = _USD_AFTER if active else _USD_BEFORE
    INFERENCE_TIERS[:] = tiers
    HOLDER_LADDER[:] = LADDER_FIRST_CONTACT if active else _LADDER_BEFORE
    for table, fresh in ((TIER_INFO, {t[0]: t for t in tiers}), (INFERENCE_USD, usd)):
        table.update(fresh)              # first add, then drop: another window may be reading right now
        for k in [k for k in table if k not in fresh]:
            table.pop(k, None)
    _ERA["active"] = active
    return active


set_era()


def decision_tiers() -> tuple:
    """Tiers whose model only answers typed decisions, no chat."""
    return ("T0", "T1", "T3") if first_contact_active() else ("T0", "T1")


def request_usd(tier: str, context: str, answer_tokens: int = 0) -> float:
    """USD per request. From First Contact the requested answer tokens cost extra, before it they are included."""
    usd = INFERENCE_USD[tier][INFERENCE_CONTEXTS.index(context)]
    if first_contact_active():
        usd += _USD_PER_1K[tier] * ANSWER_TOKEN_FACTOR * max(answer_tokens, 0) / 1000
    return usd

# --- LANGUAGE: every visible text goes through T(); translations live in i18n.py (English is the source) ---
try:
    if APP_DIR not in sys.path:   # i18n.py sits next to app.py (also in the .exe)
        sys.path.insert(0, APP_DIR)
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


LANG = "en"   # language of alerts and other background texts, set through set_lang()
_PAGE_LANG = ContextVar("page_lang", default=None)      # language of the browser window that asks right now


def set_lang(code: str) -> None:
    global LANG
    LANG = code if code in LANGS else "en"


def set_page_lang(code: str | None) -> None:
    """Only for the running web request: every window can have its own language."""
    _PAGE_LANG.set(code if code in LANGS else None)


def lang() -> str:
    return _PAGE_LANG.get() or LANG


_I18N_MISS = os.environ.get("KERYX_I18N_MISS", "")


def T(text: str, **kw) -> str:
    """Translated text (falls back to English). Placeholders like {n} are filled after translating."""
    out = text
    if lang() != "en" and text:
        out = TR.get(text, {}).get(lang()) or text
        if _I18N_MISS and text not in TR:   # developer aid: KERYX_I18N_MISS=file lists untranslated texts
            with open(_I18N_MISS, "a", encoding="utf-8") as f:
                f.write(repr(text) + "\n")
    return out.format(**kw) if kw else out


_INFO_PREFIXES = ("No JSON response from ", "No JSON response: ", "Unexpected format: ", "No balance field found. Response: ",
                  "No known fields found. Response: ", "OK (raw value: ")


def tr_info(text: str) -> str:
    """Status texts from the data sources: whole fixed texts are translated, and for texts with a value behind a fixed
    start ("No JSON response from https://…") only the fixed start, so no English is left in another language."""
    if not text or lang() == "en":
        return text or ""
    if text in TR:
        return T(text)
    for p in _INFO_PREFIXES:
        if text.startswith(p):
            return T(p.strip()) + " " + text[len(p):]
    return text


# Online lookups the Sentinel makes on its own (see PRIVACY.md). Each can be switched off in the settings;
# KERYX_OFFLINE=1 switches all of them off. Connections you configure yourself (pool, webhook, AI) are not listed here.
_OFF = os.getenv("KERYX_OFFLINE", "") == "1"
ONLINE = {"price": not _OFF, "keryx": not _OFF, "wallet": not _OFF, "updates": not _OFF, "watch": not _OFF}

APP_VERSION = "0.37.0"   # bump this with every release; the GitHub release tag (e.g. v0.9.1) must be higher to trigger the banner

# Settings and history live next to app.py, or in KERYX_HOME (the packaged program sets it)
HOME_DIR = os.getenv("KERYX_HOME") or APP_DIR


# --- Saved settings (address, manual value) ---
STATE_FILE = os.path.join(HOME_DIR, "sentinel_state.json")


_STATE_LOCK = threading.Lock()       # also for reading: Windows cannot swap a file that is open


def _read_state() -> dict:
    try:
        with open(STATE_FILE, encoding="utf-8") as f:
            d = json.load(f)
            return d if isinstance(d, dict) else {}
    except (FileNotFoundError, ValueError):
        return {}


def load_state() -> dict:
    with _STATE_LOCK:
        try:
            return _read_state()
        except OSError:
            return {}


def save_state(**updates) -> bool:
    """Saves settings. False if the file cannot be read or written; the old settings then stay as they are."""
    with _STATE_LOCK:
        try:
            state = _read_state()
            if all(k in state and state[k] == v for k, v in updates.items()):
                return True
            state.update(updates)
            with open(STATE_FILE + ".tmp", "w", encoding="utf-8") as f:       # first a new file, then swap: a power cut
                json.dump(state, f, indent=2)                                 # never leaves half a settings file
            os.replace(STATE_FILE + ".tmp", STATE_FILE)
        except OSError:
            return False
        return True


_ps0 = load_state()   # privacy switches apply from the very first start, before the settings page is opened
for _k in ONLINE:
    ONLINE[_k] = bool(_ps0.get(f"online_{_k}", True)) and not _OFF


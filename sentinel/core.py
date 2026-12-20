# Keryx Node Sentinel – Copyright (c) 2026 RaRan88 – MIT License (see LICENSE)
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

APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # folder of app.py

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
REFRESH_SEK = 5   # default redraw interval of the open window; changeable in the start menu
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


LANG = "en"   # set by the language picker in app.py through set_lang(); read it as core.LANG from other modules


def set_lang(code: str) -> None:
    global LANG
    LANG = code if code in LANGS else "en"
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


_INFO_PREFIXES = ("No JSON response from ", "No JSON response: ", "Unexpected format: ", "No balance field found. Response: ",
                  "No known fields found. Response: ", "OK (raw value: ")


def tr_info(text: str) -> str:
    """Status texts from the data sources: whole fixed texts are translated, and for texts with a value behind a fixed
    start ("No JSON response from https://…") only the fixed start, so no English is left in another language."""
    if not text or LANG == "en":
        return text or ""
    if text in TR:
        return T(text)
    for p in _INFO_PREFIXES:
        if text.startswith(p):
            return T(p.strip()) + " " + text[len(p):]
    return text


# Online lookups the Sentinel makes on its own (see PRIVACY.md). Each can be switched off in the start menu;
# KERYX_OFFLINE=1 switches all of them off. Connections you configure yourself (pool, webhook, AI) are not listed here.
_OFF = os.getenv("KERYX_OFFLINE", "") == "1"
ONLINE = {"price": not _OFF, "keryx": not _OFF, "wallet": not _OFF, "updates": not _OFF}

APP_VERSION = "0.31.1"   # bump this with every release; the GitHub release tag (e.g. v0.9.1) must be higher to trigger the banner

# Settings and history live next to app.py, or in KERYX_HOME (the packaged program sets it)
HOME_DIR = os.getenv("KERYX_HOME") or APP_DIR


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


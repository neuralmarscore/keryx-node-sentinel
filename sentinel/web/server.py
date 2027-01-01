# Keryx Node Sentinel – Copyright (c) 2026 raran88 – GPL-3.0-only (see LICENSE)
"""FastAPI server of the dashboard. It shows values from the sentinel/*.py modules; sentinel/service.py does the work that
goes on without an open window.

    /              the page (static/index.html)
    /api/health    is the server up?
    /api/config    version, languages and the saved look settings
    /api/i18n/de   all translations of one language (English text -> translated text)
    /api/live      the live values once
    /api/history/rig/900   recorded values of the last 900 s (also gpus, farm; 3600, 21600, 86400)
    /api/calc, /api/pool...   earnings calculator and pools (earnings.py)
    /api/farm...   all rigs and farm control (farm.py)
    /api/ai, /api/gateway, /api/ask   AI requests, keryx-gateway and paid questions (ai.py)
    /api/settings, /api/startfile, /api/alerts..., /api/update   (settings.py)
    /api/wallet    answers to "KRX left your wallet" (wallet.py)
    /api/coin      facts about a new coin (coin.py)
    /api/info, /api/explain, /api/export   diagnosis, data sources and support (info.py)
    /ws            the live values every second"""
import asyncio
import ipaddress
import logging
import os
import socket
import time
from contextlib import asynccontextmanager
from urllib.parse import urlsplit

import psutil
import uvicorn
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles

from sentinel import core, hardware, monitor, service, sources, updater, watch
from sentinel.web import ai, coin, earnings, farm, info, mining, settings, wallet

PORT = int(os.getenv("KERYX_PORT", "8501"))
STATIC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
TICK = 1.0          # seconds between two live updates
DETAILS = 5.0       # seconds between two readings of the slower values (wallet, earnings, holder reward)
WARM = 60           # from this temperature on a card is lit in gold instead of green

HEADERS = [
    (b"content-security-policy", b"default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
                                 b"connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"),
    (b"x-content-type-options", b"nosniff"),
    (b"referrer-policy", b"no-referrer"),
    (b"cache-control", b"no-cache"),     # after an update the browser asks for the new files (unchanged ones: 304)
]


# --- who may talk to the server ---
def host_ok(host: str) -> bool:
    """Only names that really mean this PC: localhost, an IP address, or the PC's own name in the home network. A website
    that points its own domain at 127.0.0.1 (DNS rebinding) is refused, otherwise it could read the dashboard."""
    try:
        name = (urlsplit("//" + host).hostname or "").rstrip(".")
    except ValueError:
        return False
    try:
        ipaddress.ip_address(name)
        return True
    except ValueError:
        pass
    me = socket.gethostname().lower().split(".")[0]
    return name == "localhost" or name in {me + end for end in ("", ".local", ".lan", ".home", ".home.arpa", ".fritz.box")}


class Guard:
    """Checks Host and Origin of every request and WebSocket, and adds the security headers."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] not in ("http", "websocket"):
            return await self.app(scope, receive, send)
        head = {k: v.decode("latin-1") for k, v in scope["headers"]}
        host, origin = head.get(b"host", ""), head.get(b"origin")
        if not host_ok(host) or (origin is not None and urlsplit(origin).netloc.lower() != host.lower()):
            if scope["type"] == "websocket":
                await receive()
                return await send({"type": "websocket.close", "code": 1008})
            await send({"type": "http.response.start", "status": 403, "headers": [(b"content-type", b"text/plain")]})
            return await send({"type": "http.response.body", "body": b"Forbidden"})

        # changes need a header that a foreign website can only send after asking this server first, which it refuses
        if scope["type"] == "http" and scope["method"] not in ("GET", "HEAD") and head.get(b"x-sentinel") != "1":
            await send({"type": "http.response.start", "status": 403, "headers": [(b"content-type", b"text/plain")]})
            return await send({"type": "http.response.body", "body": b"Forbidden"})

        core.set_page_lang(head.get(b"x-lang"))       # language of this window for sentences that the server writes

        async def send_with_headers(msg):
            if msg["type"] == "http.response.start":
                msg["headers"] = [*msg.get("headers", []), *HEADERS]
            await send(msg)
        await self.app(scope, receive, send_with_headers)


# --- live values ---
def snapshot() -> dict:
    """Everything the page shows live. Blocking (sensors, miner API), so it runs in a worker thread."""
    api = service.miner_api()
    log = None if api else monitor.get_miner_stats(sources.miner_log_file)
    # a log that has not been written for 5 minutes belongs to a stopped miner: its last hashrate is not live
    age = monitor.file_age(sources.miner_log_file) if log and log["ok"] else None
    running = bool(api) or (age is not None and age < 300)
    total = api["total_mhs"] if api else sources.parse_mhs(log["hashrate"]) if running else 0.0
    cards = hardware.merge_gpus(hardware.gpu_readings(), api)
    if len(cards) == 1 and cards[0]["mhs"] is None and running:    # one card: the whole hashrate is its hashrate
        cards[0]["mhs"] = total
    gpus = []
    for g in cards:
        state, text = hardware.gpu_status(g, total)
        tier = hardware.detect_tier(g["vram_gib"]) if g.get("vram_gib") else None
        gpus.append({"index": g["index"], "name": hardware.short_gpu(g["name"]), "mhs": g["mhs"], "temp": g["temp"] or None,
                     "watt": g["power"] or None, "fan": g["fan"], "vram": g["vram_pct"] if g.get("vram_gib") else None,
                     "vram_gib": g.get("vram_gib") or None, "util": g.get("util"), "tier": tier[0] if tier else None, "state": state, "status": text,
                     "level": "hot" if state == "bad" else "warm" if (g["temp"] or 0) >= WARM else "cool"})
    vram = [g["vram_pct"] for g in cards if g.get("vram_pct")]
    temps, watts = [g["temp"] for g in gpus if g["temp"]], [g["watt"] for g in gpus if g["watt"]]
    return {"time": time.time(), "rig": socket.gethostname(), "mining": total > 0, "mhs": total if running else None,
            "source": "api" if api else "log" if running else None,
            "temp": max(temps) if temps else None, "watt": sum(watts) if watts else None,
            "vram": sum(vram) / len(vram) if vram else None, "ram": psutil.virtual_memory().percent,
            "accepted": (api or {}).get("accepted"), "gpus": gpus}


def reading() -> dict:
    return {**snapshot(), "net": mining.network(), "watch": watch.last(), "version": core.APP_VERSION, "update": updater.status(),
            "guard": service.guard.view() if service.guard else None}


class Live:
    """One reading per tick, shared by all open windows. Without an open window nothing is read at all.
    The slower values are read in the background, so a slow internet lookup never holds up the live values."""

    def __init__(self):
        self._lock, self._at, self._data = asyncio.Lock(), 0.0, None
        self._details, self._details_at, self._task = None, 0.0, None

    async def _read_details(self, live):
        try:
            self._details = await asyncio.to_thread(mining.details, live)
        except Exception:
            logging.getLogger("sentinel.web").exception("Could not read the values of the mining tab")
            self._details = None        # the page shows "–" instead of old numbers
        self._details_at = time.monotonic()

    async def get(self) -> dict:
        async with self._lock:
            if self._data is None or time.monotonic() - self._at >= TICK * 0.9:
                self._data = await asyncio.to_thread(reading)
                self._at = time.monotonic()
                if (self._task is None or self._task.done()) and (not self._details_at or self._at - self._details_at >= DETAILS):
                    self._task = asyncio.create_task(self._read_details(self._data))
            return self.last()

    def last(self) -> dict:
        """The newest values without reading again."""
        return {**(self._data or {}), "details": self._details}


def create_app() -> FastAPI:
    @asynccontextmanager
    async def background(_):
        await asyncio.to_thread(service.start)
        yield

    app = FastAPI(title="Keryx Node Sentinel", lifespan=background, version=core.APP_VERSION, docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(Guard)
    live = Live()

    @app.get("/_stcore/health", include_in_schema=False)     # a window left open by Sentinel 0.32 or older waits for this and then reloads
    @app.get("/api/health")
    async def health():
        return {"ok": True, "version": core.APP_VERSION}

    @app.get("/api/config")
    def config():
        st = core.load_state()
        lang = st.get("lang") or core._default_lang()
        return {"version": core.APP_VERSION, "langs": core.LANGS, "lang": lang if lang in core.LANGS else "en",
                "still": bool(st.get("still", False)), "privacy_ack": bool(st.get("privacy_ack"))}

    @app.get("/api/i18n/{lang}")
    def translations(lang: str):
        if lang not in core.LANGS:
            raise HTTPException(404, "unknown language")
        return {} if lang == "en" else {en: row[lang] for en, row in core.TR.items() if row.get(lang)}

    @app.get("/api/live")
    async def live_once():
        return await live.get()

    @app.get("/api/history/{kind}/{seconds}")
    def recorded(kind: str, seconds: int):
        read = {"rig": mining.history.columns, "gpus": mining.history.gpus, "farm": mining.history.farm}.get(kind)
        if not read or seconds not in mining.HISTORY:
            raise HTTPException(404, "unknown range")
        return read(seconds)

    app.include_router(earnings.router(live.last))
    app.include_router(farm.router(live.last))
    app.include_router(ai.router(live.last))
    app.include_router(info.router(live.last))
    app.include_router(settings.router())
    app.include_router(wallet.router())
    app.include_router(coin.router())

    @app.websocket("/ws")
    async def live_stream(ws: WebSocket):
        await ws.accept()
        try:
            while True:
                await ws.send_json(await live.get())
                try:     # waits for the next tick and notices at once when the window is closed
                    await asyncio.wait_for(ws.receive_text(), TICK)
                except asyncio.TimeoutError:
                    pass
        except WebSocketDisconnect:
            pass

    app.mount("/", StaticFiles(directory=STATIC, html=True), name="static")
    return app


def serve(host: str = "127.0.0.1", port: int = PORT) -> bool:
    """Runs the dashboard until it is stopped. False if the port is taken, usually by a Sentinel that is already running:
    then nothing is started, so the history is never recorded twice."""
    try:
        sock = socket.create_server((host, port), backlog=100)
    except OSError:
        return False
    uvicorn.Server(uvicorn.Config(create_app(), log_level="warning", proxy_headers=False, server_header=False,
                                  timeout_graceful_shutdown=3)).run(sockets=[sock])
    return True

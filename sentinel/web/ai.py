# Keryx Node Sentinel – Copyright (c) 2026 RaRan88 – MIT License (see LICENSE)
"""The tabs AI & INFERENCE, GATEWAY and ASK KERYX AI.

Everything is free and read-only except POST /api/ask: it sends one paid request to the keryx-gateway, which pays from its
own wallet. The gateway's API key is never saved. It stays in memory and belongs to the browser that entered it, so nobody
else in the home network can spend with it."""
import json
import secrets
import sqlite3
import threading
import time
from typing import Annotated

from fastapi import APIRouter, Cookie, HTTPException, Response
from pydantic import BaseModel, Field

from sentinel import assist, core, gateway, hardware, inference_log, monitor, sources
from sentinel.web import mining

COOKIE, HOURS = "ks_ai", 12
ANSWER_TOKENS = 1024             # length of an answer the Ask tab requests
PROBE_SEC = 30                   # how often the gateway is asked for its health and models
_keys = {}                       # key of a browser -> (API key, gateway it was entered for, valid until)
_probes, _probe_lock = {}, threading.Lock()


class _Watch(mining.History):
    """Follows the miner log to see a request that is on the GPU right now. The normal Sentinel stores the finished ones."""

    def __init__(self):
        super().__init__()
        self._ai_pos, self.ai_track, self._one = None, inference_log.InferenceTracker(), threading.Lock()

    def active(self):
        with self._one:
            try:
                self.poll_ai_requests()
            except (sqlite3.Error, OSError):      # storing is refused on purpose: this connection only reads
                pass
            return self.ai_track.active()


class _Costs(mining.History):
    """Time, tier, answer time and cost of the Sentinel's own paid requests. This is the only history the new page writes."""

    def _conn(self):
        c = sqlite3.connect(monitor.DB_FILE, timeout=5)
        c.execute("CREATE TABLE IF NOT EXISTS gw_req (ts REAL, tier TEXT, secs REAL, cost_sompi INTEGER, ok INTEGER, code INTEGER)")
        return c


watch, costs = _Watch(), _Costs()


class Connection:
    """The saved gateway settings plus the API key of this browser."""

    def __init__(self, browser=None):
        s = core.load_state()
        self.url, self.daily = str(s.get("ai_url") or "").strip(), float(s.get("ai_daily") or 0)
        self.custom = s.get("ai_fmt") == "custom"
        token, url, until = _keys.get(browser) or ("", "", 0)
        # a key only goes to the gateway it was entered for, also when somebody changes the address later
        self.key = token if until > time.time() and url == gateway.gateway_base(self.url) else ""
        model = str(s.get("ai_model") or "auto").strip()
        self.body = (s.get("ai_body") or assist.AI_BODY_DEFAULT) if self.custom else json.dumps(
            {"model": "{model}" if model.lower() in ("", "auto", "keryx") else model, "messages": [{"role": "user", "content": "{question}"}],
             "max_tokens": ANSWER_TOKENS})
        self.ask_url = self.url if self.custom else gateway.gateway_base(self.url) + "/v1/chat/completions" if self.url else ""


def probe(url: str, key: str) -> dict:
    """Health and models of the gateway, at most every 30 s."""
    with _probe_lock:
        at, seen = _probes.get((url, key), (0, None))
        if seen is None or time.monotonic() - at > PROBE_SEC:
            seen = gateway.probe(url, key)
            _probes.clear()
            _probes[(url, key)] = (time.monotonic(), seen)
        return seen


def _tiers(rows) -> list:
    return [{"tier": t[0], "flag": t[1], "model": t[2], "vram": t[3], "reward": t[4], "price": t[5]} for t in rows]


def _job(j: dict) -> dict:
    return {"t": j["t_start"] or j["t_seen"], **{k: j[k] for k in ("kind", "mode", "outcome", "max_tokens", "retries")}, "id": (j["rid"] or "")[:10],
            **inference_log.durations(j)}


def overview(live: dict) -> dict:
    """Everything of the AI tab that is not already in the live values."""
    mining.Settings()             # the privacy switches count here too
    card = max((g for g in live.get("gpus") or [] if g.get("vram_gib")), key=lambda g: g["vram_gib"], default=None)
    after = None
    if not core.first_contact_active():
        mine = hardware.detect_tier(card["vram_gib"], core.TIERS_FIRST_CONTACT) if card else None
        after = {"tiers": _tiers(core.TIERS_FIRST_CONTACT), "tier": mine[0] if mine else None}
    timing, active = inference_log.summarize(mining.history.ai_jobs(86400)), watch.active()
    d = live.get("details") or {}
    earned = ((d.get("holder") or {}).get("income") or {}).get("inference") if not d.get("pool") else None
    providers = sources.fetch_providers(core.ONLINE["keryx"])
    return {"gpu": {"name": card["name"], "vram": card["vram_gib"]} if card else None, "tiers": _tiers(core.INFERENCE_TIERS), "after": after,
            "recorded": mining.history.ai_stats(), "timing": timing, "running": time.time() - (active["t_start"] or active["t_seen"]) if active else None,
            "per_request": earned / timing["ok"] if earned and timing["ok"] else None,
            "jobs": [_job(j) for j in mining.history.ai_jobs(86400, limit=40)],
            "providers": providers and {"miners": providers["miners"], "slots": providers["slots"],
                                        "tiers": [{"tier": f"T{k}", **v} for k, v in sorted(providers["tiers"].items())]}}


def prices() -> dict:
    """Prices per request in USD. `answer` is the price of one answer token (0 while the answer is included)."""
    tiers = list(core.INFERENCE_USD)
    first = core.INFERENCE_CONTEXTS[0]
    return {"contexts": core.INFERENCE_CONTEXTS, "reference": core.INFERENCE_REF_KRX_USD, "answer_max": core.ANSWER_TOKENS_MAX,
            "tiers": [{"tier": t, "model": core.TIER_INFO[t][2], "usd": core.INFERENCE_USD[t], "chat": t not in core.decision_tiers(),
                       "answer": (core.request_usd(t, first, 1000) - core.request_usd(t, first, 0)) / 1000} for t in tiers]}


class Setup(BaseModel):
    url: str = Field(max_length=300)
    daily: float = Field(0, ge=0, le=1e9, allow_inf_nan=False)
    key: str | None = Field(None, max_length=500)       # None: keep the key of this browser


class Ask(BaseModel):
    question: str = Field(max_length=200_000)
    tier: str
    context: str


def router(last) -> APIRouter:
    r = APIRouter(prefix="/api")

    @r.get("/ai")
    def ai():
        return {**overview(last()), "prices": prices()}

    @r.get("/gateway")
    def status(ks_ai: Annotated[str | None, Cookie()] = None):
        c = Connection(ks_ai)
        rows = costs.gw_requests()
        return {"url": c.url, "daily": c.daily, "key": bool(c.key), "custom": c.custom, "answer_tokens": ANSWER_TOKENS,
                "status": probe(c.url, c.key) if c.url else None, "spent": gateway.spend_summary(rows), "requests": rows[:10], "prices": prices()}

    @r.post("/gateway")
    def setup(q: Setup, response: Response, ks_ai: Annotated[str | None, Cookie()] = None):
        url = q.url.strip()
        if url and not url.startswith(("http://", "https://")):
            raise HTTPException(422, "URL must start with http:// or https://")
        core.save_state(ai_url=url, ai_daily=q.daily)
        if q.key is not None:
            _keys.pop(ks_ai, None)
            now = time.time()
            for k in [k for k, v in _keys.items() if v[2] < now]:
                _keys.pop(k, None)
            if q.key.strip():
                browser = secrets.token_urlsafe(32)
                _keys[browser] = (q.key.strip(), gateway.gateway_base(url), now + HOURS * 3600)
                response.set_cookie(COOKIE, browser, max_age=HOURS * 3600, path="/api", httponly=True, samesite="strict")
        with _probe_lock:
            _probes.clear()
        return {"ok": True}

    @r.post("/ask")
    def ask(q: Ask, ks_ai: Annotated[str | None, Cookie()] = None):
        c, question = Connection(ks_ai), q.question.strip()
        if not question:
            raise HTTPException(422, "Please enter a question.")
        if q.tier not in core.INFERENCE_USD or q.context not in core.INFERENCE_CONTEXTS:
            raise HTTPException(422, "unknown tier")
        if not c.url:
            raise HTTPException(409, "No gateway set up yet.")
        a = assist.ask_ai(c.ask_url, c.key, c.body, question, q.tier, q.context)
        receipt = a.get("receipt") or {}
        cost = receipt.get("cost_sompi") if isinstance(receipt.get("cost_sompi"), (int, float)) else None
        costs.gw_record(q.tier, a.get("secs"), cost, not a.get("error"), a.get("code"))
        text = lambda k: str(receipt[k])[:200] if receipt.get(k) else None  # noqa: E731
        return {"error": a.get("error"), "answer": a.get("answer"), "secs": a.get("secs"), "sources": a.get("sources") or [],
                "cost": cost / gateway.SOMPI if cost is not None else None, "network": text("network"),
                "transaction": text("request_transaction_id"), "block": text("accepting_block")}
    return r

# Keryx Node Sentinel – Copyright (c) 2026 raran88 – GPL-3.0-only (see LICENSE)
"""Status of the local keryx-gateway (github.com/Keryx-Labs/keryx-gateway) for the GATEWAY tab.

Only the two read-only routes are used: GET /healthz (no key) and GET /v1/models (with the gateway's API key).
Neither costs anything. Paid requests are only sent from the Ask tab, when the user presses "Ask".
"""
import json
import time
import urllib.error
import urllib.request

SOMPI = 100_000_000


def gateway_base(url: str) -> str:
    """http://127.0.0.1:8788/v1/chat/completions -> http://127.0.0.1:8788 (the gateway's root)."""
    u = (url or "").strip().rstrip("/")
    for tail in ("/chat/completions", "/v1"):
        if u.endswith(tail):
            u = u[: -len(tail)].rstrip("/")
    return u


def _get(url: str, token: str = "", timeout: float = 4):
    headers = {"Accept": "application/json", "User-Agent": "KeryxSentinel"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=timeout) as r:
            body = r.read(512_000).decode("utf-8", errors="replace")
            code = r.status
    except urllib.error.HTTPError as e:
        body, code = e.read(4000).decode("utf-8", errors="replace"), e.code
    return code, body, (time.perf_counter() - t0) * 1000


def probe(url: str, token: str = ""):
    """Returns dict(online, ping_ms, auth, models, error). auth: 'ok', 'wrong', 'missing' or None (not checked)."""
    base = gateway_base(url)
    out = {"base": base, "online": False, "ping_ms": None, "auth": None, "models": [], "error": ""}
    if not base.startswith(("http://", "https://")):
        out["error"] = "Gateway URL must start with http:// or https://"
        return out
    try:
        code, body, ms = _get(base + "/healthz")
        out["online"], out["ping_ms"] = code == 200, ms
        if code != 200:
            out["error"] = f"/healthz: HTTP {code}"
            return out
    except Exception as e:
        out["error"] = f"{type(e).__name__}: {e}"
        return out
    try:
        code, body, _ = _get(base + "/v1/models", token)
    except Exception as e:
        out["error"] = f"/v1/models: {type(e).__name__}: {e}"
        return out
    if code == 401:
        out["auth"] = "wrong" if token else "missing"
        return out
    if code != 200:
        out["error"] = f"/v1/models: HTTP {code}"
        return out
    out["auth"] = "ok" if token else None
    out["models"] = parse_models(body)
    return out


def parse_models(body: str):
    """keryx-gateway /v1/models -> [{tier, id, name, cost_krx, miners, price_usd}], sorted by tier."""
    try:
        data = json.loads(body).get("data") or []
    except (json.JSONDecodeError, AttributeError):
        return []
    out = []
    for m in data:
        if not isinstance(m, dict):
            continue
        k = m.get("keryx") if isinstance(m.get("keryx"), dict) else {}
        cost = k.get("cost_sompi")
        out.append({"tier": k.get("tier"), "id": str(m.get("id", "")), "name": str(k.get("name") or ""),
                    "cost_krx": cost / SOMPI if isinstance(cost, (int, float)) else None,
                    "miners": k.get("eligible_miners"), "price_usd": k.get("price_usd")})
    return sorted(out, key=lambda m: (m["tier"] is None, m["tier"] if isinstance(m["tier"], int) else 99))


def utc_day_start(now=None) -> float:
    """Start of the current UTC day (the gateway's daily limit resets then)."""
    now = time.time() if now is None else now
    return now - now % 86400


def spend_summary(rows, now=None):
    """Ask-tab requests (from Recorder.gw_requests) -> numbers for today (UTC) and the last 7 days."""
    now = time.time() if now is None else now
    day = [r for r in rows if r["ts"] >= utc_day_start(now)]
    week = [r for r in rows if r["ts"] >= now - 7 * 86400]
    ok7 = [r for r in week if r["ok"]]
    secs = sorted(r["secs"] for r in ok7 if r["secs"] is not None)
    return {"today_n": len(day), "today_krx": sum((r["cost_sompi"] or 0) for r in day if r["ok"]) / SOMPI,
            "week_n": len(week), "week_ok": len(ok7), "week_krx": sum((r["cost_sompi"] or 0) for r in ok7) / SOMPI,
            "avg_s": sum(secs) / len(secs) if secs else None, "min_s": secs[0] if secs else None,
            "max_s": secs[-1] if secs else None}

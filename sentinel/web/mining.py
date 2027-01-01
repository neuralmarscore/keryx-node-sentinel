# Keryx Node Sentinel – Copyright (c) 2026 raran88 – GPL-3.0-only (see LICENSE)
"""Values of the MINING & RIG tab: network, wallet, earnings, holder reward, inference service and the recorded history.

It only sends numbers and English texts; the page formats and translates them. The history is read from keryx_data.db, which
sentinel/service.py records."""
import json
import os
import sqlite3
import time
from pathlib import Path

from sentinel import calc, core, holder, monitor, pools, service, sources, updater

HISTORY = {900: 10, 3600: 15, 21600: 90, 86400: 360}     # selectable range -> seconds per point (recorded every 5 s)
HISTORY_GPU = {900: 30, 3600: 60, 21600: 180, 86400: 600}       # recorded every 30 s
HISTORY_TIERS = {1: 600, 7: 3600, 30: 4 * 3600}      # days -> seconds per point, recorded every 10 minutes
HISTORY_FARM = {900: 90, 3600: 120, 21600: 240, 86400: 600}     # recorded every 60 to 75 s


class History(monitor.Recorder):
    """The recorder's read functions without its threads, on a connection that cannot write."""

    def __init__(self):
        self.error = ""

    def _conn(self):
        return sqlite3.connect(Path(monitor.DB_FILE).resolve().as_uri() + "?mode=ro", uri=True, timeout=2)

    def columns(self, seconds: int) -> dict:
        """{"t": [...], "mhs": [...], ...}. A time without records has no point, 0 from a missing sensor is None."""
        step, names = HISTORY[seconds], ("t", "mhs", "watt", "temp", "vram", "ram", "bpm")
        try:
            with self._conn() as c:
                rows = c.execute("SELECT (CAST(ts / ? AS INTEGER) + 0.5) * ?, AVG(mhs), AVG(NULLIF(power, 0)), AVG(NULLIF(temp, 0)), "
                                 "AVG(NULLIF(vram, 0)), AVG(ram), AVG(NULLIF(bpm, 0)) FROM metrics WHERE ts >= ? GROUP BY 1 ORDER BY 1",
                                 (step, step, time.time() - seconds)).fetchall()
        except sqlite3.Error:      # no history file yet
            rows = []
        return {"step": step, **{n: [r[i] for r in rows] for i, n in enumerate(names)}}

    def gpus(self, seconds: int) -> dict:
        """{"t": [...], "gpus": {"0": {"mhs": [...], "temp": [...]}}}, all lists on the same times."""
        step = HISTORY_GPU[seconds]
        try:
            with self._conn() as c:
                rows = c.execute("SELECT (CAST(ts / ? AS INTEGER) + 0.5) * ?, idx, AVG(mhs), AVG(NULLIF(temp, 0)) FROM gpu "
                                 "WHERE ts >= ? GROUP BY 1, 2 ORDER BY 1", (step, step, time.time() - seconds)).fetchall()
        except sqlite3.Error:
            rows = []
        times = sorted({r[0] for r in rows})
        at = {t: i for i, t in enumerate(times)}
        out = {str(i): {"mhs": [None] * len(times), "temp": [None] * len(times)} for i in sorted({r[1] for r in rows})}
        for t, idx, mhs, temp in rows:
            out[str(idx)]["mhs"][at[t]], out[str(idx)]["temp"][at[t]] = mhs, temp
        return {"step": step, "t": times, "gpus": out}

    def tiers(self, days: int) -> dict:
        """Block share per tier, the tier reserve and what it needs for the full bonus, all lists on the same times."""
        step = HISTORY_TIERS[days]
        try:
            with self._conn() as c:       # the newest record of each step
                rows = c.execute("SELECT MAX(ts), share, reserve, need FROM tiers WHERE ts >= ? GROUP BY CAST(ts / ? AS INTEGER) ORDER BY 1",
                                 (time.time() - days * 86400, step)).fetchall()
        except sqlite3.Error:
            rows = []
        shares = [json.loads(r[1]) if r[1] else {} for r in rows]
        return {"step": step, "t": [r[0] for r in rows], "reserve": [r[2] for r in rows], "need": [r[3] for r in rows],
                "share": {t: [s.get(t) for s in shares] for t in sorted({t for s in shares for t in s})}}

    def farm(self, seconds: int) -> dict:
        """Hashrate of the whole farm; a rig that did not answer counts as 0."""
        step = HISTORY_FARM[seconds]
        try:
            with self._conn() as c:
                rows = c.execute("SELECT (CAST(ts / ? AS INTEGER) + 0.5) * ?, AVG(mhs) FROM (SELECT ts, SUM(CASE WHEN ok THEN COALESCE(mhs, 0) "
                                 "ELSE 0 END) AS mhs FROM farm WHERE ts >= ? GROUP BY ts) GROUP BY 1 ORDER BY 1",
                                 (step, step, time.time() - seconds)).fetchall()
        except sqlite3.Error:
            rows = []
        return {"step": step, "t": [r[0] for r in rows], "mhs": [r[1] for r in rows]}


history = History()
_last = {}       # last good price and exchange rate, for a moment without internet


def _last_good(key, value, fallback):
    if value is not None:
        _last[key] = value
    return _last.get(key, fallback)


class Settings:
    """The saved settings this tab needs, read again every time so a change counts at once."""

    def __init__(self):
        s = core.load_state()
        self.address = service.address()
        self.pool = s.get("mode") == "Pool"
        self.pool_api, self.pool_fee = s.get("pool_api", ""), float(s.get("pool_fee") or 0) if self.pool else 0.0
        self.pool_id = s.get("pool_id") or (pools.find(s.get("ms_pool_server"))[0] or {}).get("id") or pools.OTHER
        self.pool_addrs = {k: v for k, v in (s.get("pool_addrs") or {}).items() if v}
        self.pool_addr = (s.get("pool_addrs") or {}).get(s.get("pool_id")) or s.get("pool_addr", "")
        self.manual = float(s.get("manual_wallet") or 0)
        self.currency = s.get("currency") if s.get("currency") in core.CURRENCIES else "USD"
        self.kwh = float(s.get("kwh_price") or 0)
        self.own_node = not s.get("no_node", False)
        self.node_ws = s.get("node_ws") or sources.NODE_WS_URL
        self.official = s.get("miner_build") == "official"
        self.miner_version = s.get("miner_version", "")


_net_mhs = calc.net_mhs


def network() -> dict:
    """Quick values for every tick, nothing is fetched here."""
    own_node = not core.load_state().get("no_node", False)
    net, nd = service.connections()
    diff = nd["difficulty"] if nd["fresh"] and nd["difficulty"] else net["difficulty"]
    return {"daa": (nd["daa"] if nd["fresh"] else net["daa"]) or None, "difficulty": diff or None, "mhs": _net_mhs(diff, net["bps"]) or None,
            "bpm": net["bps"] * 60 or None, "feed": net["connected"], "own_node": own_node, "node": nd["fresh"],
            "source": "own node (wRPC)" if nd["fresh"] else "live stream keryx-labs.com"}


def _holder(cfg: Settings, api, wallet_krx, gross_day):
    """Holder reward bracket: from the explorer when it knows the address, otherwise estimated from balance and production."""
    ladder = core.HOLDER_LADDER
    if api:
        idx = max(i for i, (_, pct, _) in enumerate(ladder) if api["pct"] >= pct or i == 0)
        nxt = ladder[idx + 1] if idx + 1 < len(ladder) and api["next_need"] is not None else None
        return {"pct": api["pct"], "index": idx, "ratio": api["ratio"], "production": api["production"] or 0.0, "live": True,
                "source": "keryx-labs.com, last 24 h", "next_pct": (api["next_pct"] or nxt[1]) if nxt else None,
                "next_ratio": nxt[0] if nxt else None, "missing": api["next_need"] or 0.0, "probation": api["probation"],
                "headroom": (api["ratio"] - ladder[idx][0]) * (api["counted"] or api["production"] or 0.0), "income": api["income"]}
    if cfg.pool or wallet_krx is None:
        return None
    w24 = history.wallet_stats(cfg.address, 86400)
    measured = bool(w24 and w24["full"] and w24["received"] > 0)
    production = w24["received"] if measured else gross_day
    h = holder.holder_reward(wallet_krx, production)
    return h and {"pct": h["pct"], "index": h["bracket"], "ratio": h["ratio"], "production": production, "live": False,
                  "source": "measured, last 24 h" if measured else "estimate from hashrate",
                  "next_pct": h["next"][1] if h["next"] else None, "next_ratio": h["next"][0] if h["next"] else None,
                  "missing": h["missing"], "headroom": h["headroom"] or 0.0, "probation": False, "income": None}


def details(live: dict) -> dict:
    """The slower values, about every 5 s in a worker thread. `live` is the current snapshot() of the server.
    Wallet balance and expected earnings are recorded on the way, for the wallet history and the luck view."""
    cfg, on = Settings(), core.ONLINE
    net, nd = service.connections()
    log = monitor.get_miner_stats(sources.miner_log_file)
    api = sources.fetch_miner_api(core.load_state().get("miner_api", sources.MINER_API_DEFAULT)) or {}
    node_log = monitor.get_node_log_stats(sources.node_log_file) if cfg.own_node else {"ok": False}

    price, price_src, change = sources.fetch_krx_quote(on["price"])
    fx, _ = sources.fetch_fx_rate(cfg.currency, on["price"])
    usd = _last_good("usd", price, core.FALLBACK_KRX_USD)
    fiat = usd * _last_good("fx_" + cfg.currency, fx, core.FALLBACK_FX[cfg.currency])

    balance = sources.fetch_wallet_balance(cfg.address, on["wallet"])[0] if cfg.address else None
    wallet, wallet_src = ((balance, "keryx-labs.com") if balance is not None else (nd["balance"], "own node (wRPC)") if nd["balance"] is not None
                          else (cfg.manual, "manual") if cfg.manual > 0 else (None, "unknown"))
    escrow = log["escrow"] or api.get("escrow_krx") or (0.0 if log["ok"] else None)
    pending = None
    if cfg.pool and cfg.pool_api:
        pending = (sources.fetch_pool_stats(cfg.pool_api, cfg.address)[0] or {}).get("pending")

    # earnings
    mhs = live["mhs"] or 0.0
    diff = nd["difficulty"] if nd["fresh"] and nd["difficulty"] else net["difficulty"]
    net_mhs = _net_mhs(diff, net["bps"])
    share = mhs / net_mhs if mhs and net_mhs else 0.0
    blocks_day = share * net["bps"] * 86400 if cfg.pool else 86400 / log["sec_per_block"] if log["sec_per_block"] > 0 else 0.0
    daa = max(nd["daa"] or 0, net["daa"] or 0)
    subsidy = calc.block_subsidy(daa)
    gross_day = blocks_day * subsidy * calc.MINER_SHARE
    reward_addr = cfg.pool_addr if cfg.pool else cfg.address
    reward = sources.fetch_holder_reward(reward_addr, on["wallet"]) if reward_addr.startswith("keryx:") else None
    reward = reward if reward and reward["is_miner"] else None
    if reward:
        holder_pct = reward["pct"]
    else:
        holder_pct = 100 if cfg.pool else (holder.holder_reward(wallet or 0.0, gross_day) or {}).get("pct", 100)
    card_tier = max((g["tier"] for g in live["gpus"] if g["tier"]), default=None)      # the biggest card
    tier = service.own_tier(reward, live["gpus"], cfg.pool) or card_tier
    fill = (sources.fetch_tier_reserve(on["keryx"]) or {}).get("fill", 1.0)
    per_block = calc.per_block(calc.paid_tier(core.TIER_INFO[tier or "T2"][4], fill), holder_pct, subsidy, cfg.pool_fee)
    krx_day = blocks_day * per_block

    if service.recorder:
        if balance is not None:
            service.recorder.record_balance(cfg.address, balance)
        if krx_day > 0:
            service.recorder.record_expect(cfg.address, krx_day)

    era = core.first_contact_active()       # from then on the prices are fixed in USD
    watts = history.averages(3600)[1] or live["watt"]
    cost = watts * 24 / 1000 * cfg.kwh if watts and cfg.kwh > 0 else None
    standing = sources.fetch_service_status(reward_addr, on["wallet"]) if reward_addr.startswith("keryx:") else None
    hot = max((g["temp"] or 0 for g in live["gpus"]), default=0)
    miner_ver = api.get("version") or cfg.miner_version
    # older nodes are disconnected at First Contact
    node_ver = sources.local_version(sources.node_log_file, "node", os.getenv("KERYX_NODE_VERSION", "")) if cfg.own_node else None
    node_old = bool(sources.parse_ver(node_ver) and sources.parse_ver(node_ver) < core.FIRST_CONTACT_NODE)
    alerts = [[text, kw] for _, text, kw in monitor.health_checks(nd["fresh"], hot, bool(live["gpus"]), cfg.own_node)]
    if era and node_old:
        alerts.append(["Your node v{v} is too old: since First Contact the network disconnects nodes older than 1.7.0. Update it now.", {"v": node_ver}])
    news = [{"name": r["name"], "local": r["local"], "new": r["rel"]["tag"],
             "url": r["rel"]["url"] if r["rel"]["url"].startswith("https://github.com/") else ""}
            for r in sources.radar_entries(miner_ver, cfg.official) if r["newer"]]
    return {
        "currency": cfg.currency, "pool": cfg.pool, "pool_id": cfg.pool_id, "pool_fee": cfg.pool_fee, "kwh": cfg.kwh, "price": {"fiat": fiat, "usd": usd, "live": bool(price_src), "change": change},
        "wallet": {"krx": wallet, "source": wallet_src, "escrow": escrow, "pending": pending},
        "subsidy": subsidy,
        "earn": {"krx_day": krx_day or None, "fiat_day": krx_day * fiat or None, "per_block": per_block, "fiat_block": per_block * fiat,
                 "blocks_day": blocks_day or None, "share": share or None, "watts": watts, "cost_day": cost,
                 "net_day": krx_day * fiat - cost if krx_day and cost is not None else None},
        "miner": {"log": os.path.basename(sources.miner_log_file) if sources.miner_log_file else None, "log_ok": log["ok"],
                  "version": miner_ver or None, "blocks": log["blocks"], "blocks_min": 60 / log["sec_per_block"] if log["sec_per_block"] > 0 else None,
                  "shares_ok": log["shares_ok"], "shares_bad": log["shares_bad"], "ai_requests": log["ai_requests"]},
        "node_log": {k: node_log[k] for k in ("out_peers", "out_max", "blocks_s", "tpb", "orphans")} if node_log["ok"] else None,
        "holder": _holder(cfg, reward, wallet, gross_day), "holder_address": bool(reward_addr),
        "service": standing if standing and standing["is_miner"] else None,
        "tier": tier, "card_tier": card_tier, "alerts": alerts,
        "updates": news, "self_update": updater.can_self_update(), "ladder": [list(x) for x in core.HOLDER_LADDER],
        "upgrade": None if era else {"daa": core.FIRST_CONTACT_DAA, "node": node_ver, "node_old": node_old, "own_node": cfg.own_node,
                                     "at": time.time() + (core.FIRST_CONTACT_DAA - daa) / calc.BPS_DEFAULT if daa else core.FIRST_CONTACT_ETA},
        "first_contact": era, "tiers": [{"tier": t[0], "model": t[2], "vram": t[3], "reward": t[4],
                                         "price": core.INFERENCE_USD[t[0]][0] / usd if era and usd else t[5]} for t in core.INFERENCE_TIERS]}

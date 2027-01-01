# Keryx Node Sentinel – Copyright (c) 2026 raran88 – MIT License (see LICENSE)
"""Earnings calculator and pool list of the EARNINGS & POOLS tab. The page sends the values of its form, the formulas stay in
sentinel/calc.py, so the page and the tests count the same."""
from concurrent.futures import ThreadPoolExecutor

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from sentinel import calc, core, minerstart, pools, sources
from sentinel.holder import first_contact_match
from sentinel.web import mining


class Question(BaseModel):
    """The form of the calculator."""
    mhs: float = Field(ge=0, le=1e12, allow_inf_nan=False)
    net: float = Field(ge=0, le=1e15, allow_inf_nan=False)
    tier: str
    holder: float = Field(ge=0, le=100, allow_inf_nan=False)
    pool: bool = False
    fee: float = Field(0, ge=0, le=100, allow_inf_nan=False)
    subsidy: float = Field(default_factory=calc.block_subsidy, ge=0, le=1e6, allow_inf_nan=False)
    inference: float = Field(0, ge=0, le=1e9, allow_inf_nan=False)
    escrow: bool = True


class PoolChoice(BaseModel):
    id: str
    server: str = Field("", max_length=200)


class PoolAddress(BaseModel):
    id: str
    address: str = Field("", max_length=200)


def _brackets(cfg) -> dict:
    """Live holder bracket of every pool whose mining address is known."""
    out = {}
    for pid, addr in cfg.pool_addrs.items():
        h = sources.fetch_holder_reward(addr, core.ONLINE["wallet"]) if str(addr).startswith("keryx:") else None
        if h and h["is_miner"]:
            out[pid] = h["pct"]
    return out


def _luck(cfg):
    """Expected and received KRX of the last days, None without at least an hour of history."""
    exp = mining.history.expected_krx(cfg.address, 7 * 86400) if cfg.address else None
    if not exp or exp[1] < 3600 or exp[0] <= 0:
        return None
    got = mining.history.wallet_stats(cfg.address, int(exp[1]))
    return {"expected": exp[0], "days": exp[1] / 86400, "received": got["received"]} if got else None


def calculate(q: Question, live: dict) -> dict:
    if q.tier not in core.TIER_INFO:
        raise HTTPException(422, "unknown tier")
    cfg, d = mining.Settings(), live.get("details") or {}
    fiat, watts = (d.get("price") or {}).get("fiat") or 0.0, (d.get("earn") or {}).get("watts") or 0.0
    bps = ((live.get("net") or {}).get("bpm") or 0) / 60 or calc.BPS_DEFAULT

    def est(tier_pct, holder_pct, fee=None):
        return calc.estimate(q.mhs, q.net, tier_pct, holder_pct, q.subsidy, bps, (q.fee if q.pool else 0.0) if fee is None else fee,
                             q.escrow, q.inference, fiat, watts, cfg.kwh)

    def block(tier_pct, holder_pct):
        return calc.block_parts(tier_pct, holder_pct, q.subsidy, q.fee if q.pool else 0.0, q.escrow)
    tier_pct, t0 = core.TIER_INFO[q.tier][4], core.TIER_INFO["T0"][4]
    fill = (sources.fetch_tier_reserve(core.ONLINE["keryx"]) or {}).get("fill", 1.0)
    now, known = est(tier_pct, q.holder), _brackets(cfg)
    out = {"now": now, "block": block(tier_pct, q.holder), "probation": calc.probation_loss(now["blocks"], tier_pct, q.holder, t0, q.subsidy) * (1 - (q.fee if q.pool else 0) / 100),
           "tiers": [{"tier": t[0], "model": t[2], "vram": t[3], "reward": t[4], **{k: est(calc.paid_tier(t[4], fill), q.holder)[k] for k in ("total", "fiat")}}
                     for t in core.INFERENCE_TIERS],
           "pools": {p["id"]: {"bracket": known.get(p["id"]), "krx_day": None if p["fee"] is None else
                               est(tier_pct, known.get(p["id"], q.holder), p["fee"])["total"] - q.inference} for p in pools.POOLS},
           "luck": _luck(cfg), "first_contact": None}
    if not core.first_contact_active():
        h = d.get("holder") or {}
        vram = max((g["vram_gib"] or 0 for g in live.get("gpus") or []), default=0) if q.tier == d.get("tier") else None
        t, pct = first_contact_match(q.tier, q.holder, vram, h.get("ratio") if q.holder == h.get("pct") else None)
        out["first_contact"] = {"tier": t[0], "model": t[2], "reward": t[4], "holder": pct, "block": block(t[4], pct), **{k: est(t[4], pct)[k] for k in ("total", "fiat")}}
    return out


PERIODS = ("1h", "24h", "7d")


def tier_share() -> dict:
    """How full each tier is: its share of all blocks in the last hour, 24 h and 7 days."""
    on = core.ONLINE["keryx"]
    with ThreadPoolExecutor(len(PERIODS)) as ex:
        share = dict(zip(PERIODS, ex.map(lambda p: sources.fetch_tier_share(p, on), PERIODS)))
    online = (sources.fetch_providers(on) or {}).get("tiers")
    return {"on": on, "share": share, "miners": {f"T{k}": v["miners"] for k, v in online.items()} if online else None, "reserve": sources.fetch_tier_reserve(on), "growing": calc.growing_tiers(share["24h"] or {}, share["7d"] or {})}


def _pool(pid: str) -> dict:
    if pid not in pools.BY_ID:
        raise HTTPException(422, "unknown pool")
    return pools.BY_ID[pid]


def router(last) -> APIRouter:
    r = APIRouter(prefix="/api")

    @r.post("/calc")
    def calc_(q: Question):
        return calculate(q, last())

    @r.get("/tier-share")
    def share():
        return tier_share()

    @r.get("/tier-history/{days}")
    def tier_history(days: int):
        if days not in mining.HISTORY_TIERS:
            raise HTTPException(404, "unknown range")
        return mining.history.tiers(days)

    @r.get("/pools")
    def pool_list():
        cfg = mining.Settings()
        return {"pools": [{**p, "address": cfg.pool_addrs.get(p["id"], "")} for p in pools.POOLS],
                "current": cfg.pool_id if cfg.pool else None}

    @r.post("/pools/ping")
    def ping():
        pings = pools.ping_all()
        return {p["id"]: dict(zip(("label", "url", "ms"), pools.best_server(p, pings))) for p in pools.POOLS}

    @r.post("/pools/use")
    def use(c: PoolChoice):
        p, server = _pool(c.id), c.server.strip()
        if not minerstart._RE_SERVER.match(server):
            raise HTTPException(422, "The server address does not look right (e.g. stratum+tcp://host:4401).")
        cfg = mining.Settings()
        core.save_state(mode="Pool", pool_id=p["id"], ms_pool_server=server, pool_addr=cfg.pool_addrs.get(p["id"], ""),
                        **({"pool_fee": p["fee"]} if p["fee"] is not None else {}))
        return {"name": p["name"], "server": server}

    @r.post("/pools/address")
    def address(c: PoolAddress):
        p, addr = _pool(c.id), c.address.strip()
        if addr and not sources.address_to_pubkey_hex(addr):
            raise HTTPException(422, "Address should start with “keryx:”.")
        cfg = mining.Settings()
        addrs = {**cfg.pool_addrs, p["id"]: addr}
        core.save_state(pool_addrs={k: v for k, v in addrs.items() if v}, **({"pool_addr": addr} if cfg.pool_id == p["id"] else {}))
        return {"ok": True}
    return r

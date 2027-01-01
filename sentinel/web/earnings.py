# Keryx Node Sentinel – Copyright (c) 2026 raran88 – GPL-3.0-only (see LICENSE)
"""Earnings calculator and pool list of the EARNINGS & POOLS tab. The page sends the values of its form, the formulas stay in
sentinel/calc.py, so the page and the tests count the same."""
from concurrent.futures import ThreadPoolExecutor

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from sentinel import calc, core, hardware, minerstart, pools, service, sources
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
    reserve, t0 = sources.fetch_tier_reserve(core.ONLINE["keryx"]), core.TIER_INFO["T0"][4]
    fill = (reserve or {}).get("fill", 1.0)
    tier_pct = calc.paid_tier(core.TIER_INFO[q.tier][4], fill)
    now, known = est(tier_pct, q.holder), _brackets(cfg)
    out = {"now": now, "paid": tier_pct, "reserve": reserve, "block": block(tier_pct, q.holder), "probation": calc.probation_loss(now["blocks"], tier_pct, q.holder, t0, q.subsidy) * (1 - (q.fee if q.pool else 0) / 100),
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


DAY, MIN_RECORDS = 86400, 18       # records of 3 hours on each day, or a comparison would say nothing


def why() -> dict:
    """The reasons why the expected earnings of the last 24 h differ from the 24 h before."""
    now, before = mining.history.factors(DAY), mining.history.factors(DAY, DAY)
    enough = all(x and x["n"] >= MIN_RECORDS for x in (now, before))
    return {"result": calc.why(before, now) if enough else None, "tiers": [before["tier"], now["tier"]] if enough else None,
            "hours": [round(x["n"] * service.TIER_LOG / 3600, 1) if x else 0.0 for x in (before, now)]}


def better(live: dict):
    """What would bring this rig more: hold more KRX, another tier, less power. Only from known values; what nobody can know
    (the hashrate with another model or less power) is not guessed. None without a live hashrate."""
    d, mhs, net = live.get("details") or {}, live.get("mhs"), (live.get("net") or {}).get("mhs")
    tier, h = d.get("tier"), d.get("holder")
    if not mhs or not net or not tier:
        return None
    fee, fiat, kwh, watts = d["pool_fee"], d["price"]["fiat"], d["kwh"], d["earn"]["watts"]
    fill = (sources.fetch_tier_reserve(core.ONLINE["keryx"]) or {}).get("fill", 1.0)
    bps = (live["net"].get("bpm") or 0) / 60 or calc.BPS_DEFAULT
    pct = h["pct"] if h else 100

    def est(t, holder_pct):
        return calc.estimate(mhs, net, calc.paid_tier(core.TIER_INFO[t][4], fill), holder_pct, d["subsidy"], bps, fee)["total"]
    now = est(tier, pct)
    out = {"tier": tier, "now": {"krx": now, "fiat": now * fiat}, "holder": [], "holder_known": bool(h), "tiers": [], "power": None}
    if h and not d["pool"] and h["next_pct"] and h["production"] and not h["probation"]:
        full, top = core.HOLDER_LADDER[-1][0], core.HOLDER_LADDER[-1][1]
        steps = [(h["next_pct"], h["missing"])] + ([(top, max((full - h["ratio"]) * h["production"], h["missing"]))] if top > h["next_pct"] else [])
        for p, missing in steps:
            gain = est(tier, p) - now
            out["holder"].append({"pct": p, "missing": missing, "cost": missing * fiat, "krx": gain, "fiat": gain * fiat, "days": missing / gain if gain > 0 else None})
    cards = [g["vram_gib"] for g in live.get("gpus") or [] if g.get("vram_gib") and g.get("tier")]
    for t in core.INFERENCE_TIERS if cards else ():        # a tier counts only if every mining card can run it
        fits = hardware.detect_tier(min(cards), [t])
        gain = est(t[0], pct) - now if fits and t[0] != tier else 0
        if gain > 0:
            out["tiers"].append({"tier": t[0], "model": t[2], "vram": t[3], "card": min(cards), "krx": gain, "fiat": gain * fiat,
                                 "even": gain / (now + gain) * 100, "tight": min(cards) < 1.1 * t[3]})
    out["tiers"] = sorted(out["tiers"], key=lambda t: -t["krx"])[:2]
    if watts and kwh > 0:
        cost = watts * 24 / 1000 * kwh
        out["power"] = {"watts": watts, "cost": cost, "less": watts * .1, "saves": cost * .1, "even": cost * .1 / (now * fiat) * 100 if now * fiat else None, "loss": cost > now * fiat}
    return out


PERIODS = ("1h", "24h", "7d")


def tier_share() -> dict:
    """How full each tier is: its share of all blocks in the last hour, 24 h and 7 days."""
    on = core.ONLINE["keryx"]
    with ThreadPoolExecutor(len(PERIODS)) as ex:
        share = dict(zip(PERIODS, ex.map(lambda p: sources.fetch_tier_share(p, on), PERIODS)))
    online = (sources.fetch_providers(on) or {}).get("tiers")
    return {"on": on, "share": share, "miners": {f"T{k}": v["miners"] for k, v in online.items()} if online else None, "growing": calc.growing_tiers(share["24h"] or {}, share["7d"] or {})}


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

    @r.get("/insight")
    def insight():
        return {"why": why(), "better": better(last())}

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

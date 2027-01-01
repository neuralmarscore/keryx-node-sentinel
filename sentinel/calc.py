# Keryx Node Sentinel – Copyright (c) 2026 raran88 – GPL-3.0-only (see LICENSE)
"""Earnings calculator for Keryx, with the parts other calculators leave out: AI tier reward and holder reward.

How a block is split (keryx-labs.com, 2026-12):
  - 75 % miner cut, scaled by the tier reward and the holder bracket (5–100 %). Tier rewards: T0 45 % … T7 540 % before
    the First Contact upgrade, T0 25 % … T8 1200 % from it on (tables and switch: sentinel/core.py).
    What a tier below 100 % leaves goes to the tier reserve, which pays the bonus of the tiers above 100 %. What the holder
    bracket withholds of the miner cut is burned; a withheld bonus stays in the reserve (keryx-node coinbase.rs).
  - 20 % service bond (escrow), locked about 22 h and then paid back to the miner if no strikes happen.
  - 5 % research and development.
  - Transaction fees are burned completely.
Block subsidy: 5.4 KRX per block at the start of the chain, then a little less every month (half after 4 years), see block_subsidy().
New payout addresses run about 14 h on probation at the T0 rate.

In a pool the bracket of the pool's own mining address counts, not yours, and the pool takes its fee."""

import math
import time

from sentinel import core

SUBSIDY_START = 5.4        # KRX per block in the first month
MONTH_DAA = 26_298_000     # DAA score of one emission month: 30.4375 days at 10 blocks per second
HALVING_MONTHS = 48
BPS_DEFAULT = 10.0         # blocks per second
MINER_SHARE = 0.75
ESCROW_SHARE = 0.20
DEV_SHARE = 0.05
PROBATION_HOURS = 14
RESERVE_HORIZON = 600      # the tier reserve pays the full bonus while it covers this many chain blocks (keryx-node params.rs)
RESERVE_MAX = 360_000      # KRX; what flows in above this is burned (keryx-node params.rs, until the Ignition upgrade)


def block_subsidy(daa=None, now=None) -> float:
    """KRX per block at this DAA score, the same schedule as in keryx-node (consensus/src/processes/coinbase.rs).
    Without a DAA score it is estimated from the date."""
    if not daa:
        daa = core.FIRST_CONTACT_DAA + ((time.time() if now is None else now) - core.FIRST_CONTACT_ETA) * BPS_DEFAULT
    month = max(int(daa // MONTH_DAA), 0)
    per_second = int(SUBSIDY_START * 1e9 * 2 ** (-month / HALVING_MONTHS))    # whole units of 0.00000001 KRX, as the node counts
    return -(-per_second // 10) / 1e8


def estimate(my_mhs: float, net_mhs: float, tier_pct: float, holder_pct: float, subsidy: float = SUBSIDY_START,
             bps: float = BPS_DEFAULT, pool_fee: float = 0.0, escrow_back: bool = True, inference_day: float = 0.0,
             krx_price: float = 0.0, watts: float = 0.0, kwh_price: float = 0.0) -> dict:
    """Expected earnings per day. Hashrates in MH/s, percentages as 0–100 (tier up to 1200), price in your currency.

    Returns per-day values in KRX: blocks, gross (whole subsidy of your blocks), miner (kept miner cut), escrow
    (service bond that comes back), reserve (left to the tier reserve by a tier below 100 %), burned (withheld by the holder bracket), dev, fee (pool), inference, total;
    and fiat, power, net, plus effective (share of the gross that reaches you, in %)."""
    share = my_mhs / net_mhs if my_mhs and net_mhs and net_mhs > 0 else 0.0
    share = min(share, 1.0)
    blocks = share * bps * 86400
    gross = blocks * subsidy
    full_cut = gross * MINER_SHARE
    miner = full_cut * tier_pct / 100 * holder_pct / 100
    escrow = gross * ESCROW_SHARE if escrow_back else 0.0
    reserve = full_cut * max(1 - tier_pct / 100, 0.0)
    burned = full_cut * min(tier_pct / 100, 1.0) * (1 - holder_pct / 100)
    before_fee = miner + escrow
    fee = before_fee * pool_fee / 100
    total = before_fee - fee + max(inference_day, 0.0)
    fiat = total * krx_price
    power = watts * 24 / 1000 * kwh_price if watts and kwh_price else 0.0
    return {"share": share, "blocks": blocks, "gross": gross, "miner": miner, "escrow": escrow, "reserve": reserve, "burned": burned,
            "dev": gross * DEV_SHARE, "fee": fee, "inference": max(inference_day, 0.0), "total": total,
            "fiat": fiat, "power": power, "net": fiat - power,
            "effective": (before_fee - fee) / gross * 100 if gross else 0.0}


def per_block(tier_pct: float, holder_pct: float, subsidy: float = SUBSIDY_START, pool_fee: float = 0.0,
              escrow_back: bool = True) -> float:
    """KRX that reach you per block found (or per block-equivalent of shares in a pool)."""
    return (subsidy * MINER_SHARE * tier_pct / 100 * holder_pct / 100
            + (subsidy * ESCROW_SHARE if escrow_back else 0.0)) * (1 - pool_fee / 100)


def block_parts(tier_pct: float, holder_pct: float, subsidy: float, pool_fee: float = 0.0, escrow_back: bool = True) -> dict:
    """One block step by step: whole subsidy, what arrives right away, service bond, pool fee, total."""
    instant = subsidy * MINER_SHARE * tier_pct / 100 * holder_pct / 100
    bond = subsidy * ESCROW_SHARE if escrow_back else 0.0
    return {"subsidy": subsidy, "instant": instant, "bond": bond, "fee": (instant + bond) * pool_fee / 100,
            "total": per_block(tier_pct, holder_pct, subsidy, pool_fee, escrow_back)}


def reserve_state(krx: float, ask: float) -> dict:
    """What the tier reserve pays at the moment, as keryx-node counts it (coinbase.rs, tier_fill). ask: average bonus that one
    chain block asks for, in KRX. Below the KRX needed for the full bonus every tier above 100 % gets the same smaller part."""
    need = RESERVE_HORIZON * ask
    return {"krx": krx, "need": need, "fill": min(krx / need, 1.0) if need > 0 else 1.0, "max": RESERVE_MAX}


def paid_tier(tier_pct: float, fill: float) -> float:
    """Tier reward that really arrives: only the part above 100 % comes from the reserve."""
    return min(tier_pct, 100) + max(tier_pct - 100, 0) * fill


def growing_tiers(day: dict, week: dict) -> list:
    """Tiers that hold clearly more blocks in the last 24 h than on average over 7 days. The last hour is left out on purpose:
    it swings so much that a short peak would look like a wave."""
    return [{"tier": t, "day": day[t], "week": week[t]} for t in day
            if t in week and day[t] - week[t] >= 5 and day[t] >= 1.2 * week[t]]


def net_mhs(difficulty, bps) -> float:
    """Hashrate of the whole network in MH/s."""
    return difficulty * 2 * bps / 1e6 if difficulty and bps else 0.0


def why(before: dict, now: dict):
    """Splits the change of the expected earnings between two days into its reasons. Both are averages with mhs, net, price,
    subsidy, fee, paid (tier reward that arrives, %) and holder (%); a value that is unknown on one side counts as unchanged.
    Earnings are a product, so every reason gets its share of the logarithm and the points add up exactly to the change.
    Returns {"change": %, "parts": [{"key", "before", "now", "points"}]}, the biggest reason first, or None."""
    if not all(x.get(k) for x in (before, now) for k in ("mhs", "net")):
        return None
    logs = {"mhs": math.log(now["mhs"] / before["mhs"]), "net": -math.log(now["net"] / before["net"])}
    for k in ("price", "subsidy"):
        if before.get(k) and now.get(k):
            logs[k] = math.log(now[k] / before[k])
    if before.get("fee") is not None and now.get("fee") is not None and max(before["fee"], now["fee"]) < 100:
        logs["fee"] = math.log((100 - now["fee"]) / (100 - before["fee"]))
    both = lambda k: before.get(k) is not None and now.get(k) is not None  # noqa: E731
    (p0, p1), (h0, h1) = ((before[k], now[k]) if both(k) else (100.0, 100.0) for k in ("paid", "holder"))
    cut = lambda p, h: math.log(per_block(p, h, 1.0))  # noqa: E731
    # tier and holder reward are multiplied with each other but not with the service bond: the mean of both orders is fair
    if both("paid"):
        logs["paid"] = (cut(p1, h0) - cut(p0, h0) + cut(p1, h1) - cut(p0, h1)) / 2
    if both("holder"):
        logs["holder"] = (cut(p0, h1) - cut(p0, h0) + cut(p1, h1) - cut(p1, h0)) / 2
    total = sum(logs.values())
    change = math.expm1(total) * 100
    scale = change / total if abs(total) > 1e-9 else 100.0
    return {"change": change, "parts": sorted(({"key": k, "before": before[k], "now": now[k], "points": v * scale} for k, v in logs.items()),
                                              key=lambda p: -abs(p["points"]))}


def probation_loss(blocks_day: float, tier_pct: float, holder_pct: float, t0_pct: float, subsidy: float = SUBSIDY_START) -> float:
    """KRX less during the ~14 h probation of a new payout address (T0 rate instead of your tier)."""
    diff = max(tier_pct - t0_pct, 0)
    return blocks_day * PROBATION_HOURS / 24 * subsidy * MINER_SHARE * diff / 100 * holder_pct / 100


def hashrate_for(krx_day: float, net_mhs: float, tier_pct: float, holder_pct: float, subsidy: float = SUBSIDY_START,
                 bps: float = BPS_DEFAULT, pool_fee: float = 0.0, escrow_back: bool = True) -> float:
    """MH/s you would need for a target of KRX per day (ignores inference rewards)."""
    pb = per_block(tier_pct, holder_pct, subsidy, pool_fee, escrow_back)
    if pb <= 0 or not net_mhs:
        return 0.0
    return krx_day / (pb * bps * 86400) * net_mhs

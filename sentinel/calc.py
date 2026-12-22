# Keryx Node Sentinel – Copyright (c) 2026 RaRan88 – MIT License (see LICENSE)
"""Earnings calculator for Keryx, with the parts other calculators leave out: AI tier reward and holder reward.

How a block is split (keryx-labs.com, 2026-12):
  - 75 % miner cut, scaled by the tier reward and the holder bracket (5–100 %). Tier rewards: T0 45 % … T7 540 % before
    the First Contact upgrade, T0 25 % … T8 1200 % from it on (tables and switch: sentinel/core.py).
    What is scaled away below 100 % is burned or goes to the tier reserve; tiers above 100 % get their bonus from it.
  - 20 % service bond (escrow), locked about 22 h and then paid back to the miner if no strikes happen.
  - 5 % research and development.
  - Transaction fees are burned completely.
Block subsidy: 5.4 KRX per block at the start of the chain, then a little less every month (half after 4 years), see block_subsidy().
New payout addresses run about 14 h on probation at the T0 rate.

In a pool the bracket of the pool's own mining address counts, not yours, and the pool takes its fee."""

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
    (service bond that comes back), burned (part of the miner cut scaled away), dev, fee (pool), inference, total;
    and fiat, power, net, plus effective (share of the gross that reaches you, in %)."""
    share = my_mhs / net_mhs if my_mhs and net_mhs and net_mhs > 0 else 0.0
    share = min(share, 1.0)
    blocks = share * bps * 86400
    gross = blocks * subsidy
    full_cut = gross * MINER_SHARE
    miner = full_cut * tier_pct / 100 * holder_pct / 100
    escrow = gross * ESCROW_SHARE if escrow_back else 0.0
    burned = max(full_cut - miner, 0.0)
    before_fee = miner + escrow
    fee = before_fee * pool_fee / 100
    total = before_fee - fee + max(inference_day, 0.0)
    fiat = total * krx_price
    power = watts * 24 / 1000 * kwh_price if watts and kwh_price else 0.0
    return {"share": share, "blocks": blocks, "gross": gross, "miner": miner, "escrow": escrow, "burned": burned,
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

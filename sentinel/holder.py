# Keryx Node Sentinel – Copyright (c) 2026 raran88 – GPL-3.0-only (see LICENSE)
"""Miner holder reward: which bracket a wallet balance reaches (the ladder itself lives in core.py)."""
from sentinel import core
from sentinel.hardware import detect_tier


def holder_reward(balance: float, produced_day: float):
    """Holding ratio, current bracket index and KRX missing for the next bracket (local estimate)."""
    if not produced_day or produced_day <= 0 or balance is None:
        return None
    ladder = core.HOLDER_LADDER
    ratio = balance / produced_day
    idx = max(i for i, (need, _, _) in enumerate(ladder) if ratio >= need)
    nxt = ladder[idx + 1] if idx + 1 < len(ladder) else None
    missing = max(nxt[0] * produced_day - balance, 0.0) if nxt else 0.0
    headroom = balance - ladder[idx][0] * produced_day if idx else None  # KRX you can move before falling a bracket
    return {"ratio": ratio, "bracket": idx, "pct": ladder[idx][1], "next": nxt, "missing": missing, "headroom": headroom}


def first_contact_match(tier, holder, vram_gib=None, ratio=None):
    """(tier row, holder %) that the same rig and wallet get with the First Contact tables. vram_gib and ratio only if they
    are known for exactly this tier and bracket."""
    tiers = core.TIERS_FIRST_CONTACT
    new = detect_tier(vram_gib, tiers) if vram_gib else None
    new = new or next((t for t in reversed(tiers) if t[3] <= core.TIER_INFO[tier][3]), tiers[0])
    if ratio is None:   # only the bracket is known: count with its lower end
        ratio = next(need for need, pct, _ in core.HOLDER_LADDER if pct >= holder)
    return new, next(pct for need, pct, _ in reversed(core.LADDER_FIRST_CONTACT) if ratio >= need)

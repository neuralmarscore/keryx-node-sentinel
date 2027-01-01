# Keryx Node Sentinel – Copyright (c) 2026 raran88 – GPL-3.0-only (see LICENSE)
"""Known Keryx (KRX) pools with their connection data and fees, and a ping that measures how fast each one answers.

The list comes from the pools' own websites (as of 2026-12-19; the seven pools a Keryx developer named on Discord).
Fees and ports can change: the pool website is always right. The ping only runs when you press the button, opens a
plain TCP connection to the stratum port (or the website if the port is not known), measures the time and closes it
again. Nothing is sent, no wallet address and no login."""
import socket
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor

# name, website, [(label, stratum URL)], fee %, payout scheme, minimum payout KRX, note
# A stratum URL of "" means: not published in a form we could read, look it up on the pool website.
POOLS = [
    {"id": "suprnova", "name": "Suprnova", "web": "https://krx.suprnova.cc/",
     "servers": [("Small cards (low difficulty)", "stratum+tcp://krx.suprnova.cc:4401"),
                 ("Standard", "stratum+tcp://krx.suprnova.cc:4404")],
     "fee": 1.0, "scheme": "PPLNS", "min_payout": None,
     "note": "Oldest KRX pool. Works with both miners. Pays every hour."},
    {"id": "neuropool", "name": "NeuroPool", "web": "https://neuropool.net/krx",
     "servers": [("EU · PPLNS", "stratum+tcp://eu.neuropool.net:10211"),
                 ("US · PPLNS", "stratum+tcp://us.neuropool.net:10211"),
                 ("EU · holder reward 60 days", "stratum+tcp://eu.neuropool.net:10260"),
                 ("EU · holder reward 90 days", "stratum+tcp://eu.neuropool.net:10290"),
                 ("US · holder reward 60 days", "stratum+tcp://us.neuropool.net:10260"),
                 ("US · holder reward 90 days", "stratum+tcp://us.neuropool.net:10290")],
     "fee": 0.0, "scheme": "PPLNS / HR-PPLNS", "min_payout": 10,
     "note": "0 % on plain PPLNS. The holder reward ports (HR60/HR90) cost 2 % and pay out the holder bonus to the cohort."},
    {"id": "nushypool", "name": "NushyPool", "web": "https://nushypool.com/krx/pool",
     "servers": [("Europe / South America", "stratum+tcp://nushypool.com:40016"),
                 ("North America", "stratum+tcp://us.nushypool.com:40016"),
                 ("Asia", "stratum+tcp://as.nushypool.com:40016"),
                 ("Europe · SOLO", "stratum+tcp://nushypool.com:45016")],
     "fee": 1.0, "scheme": "PPS", "min_payout": 20,
     "note": "Official keryx-miner only. Pays every 10 minutes. SOLO port: the block finder gets the whole block."},
    {"id": "nodvexa", "name": "Nodvexa", "web": "https://nodvexa.eu/krx",
     "servers": [("Europe (TLS)", "stratum+ssl://nodvexa.eu:5555")],
     "fee": 0.0, "scheme": "PROP", "min_payout": 100,
     "note": "Encrypted connection (stratum+ssl). Rounds every 5 minutes."},
    {"id": "cryo", "name": "Cryo Pool", "web": "https://cryo-pool.com/krx",
     "servers": [], "fee": 1.0, "scheme": "PPLNS", "min_payout": 10,
     "note": "Encrypted connection (stratum+ssl). Copy the server address from the pool website."},
    {"id": "keryxpool", "name": "KeryxPool", "web": "https://keryxpool.com/",
     "servers": [], "fee": None, "scheme": "", "min_payout": None,
     "note": "Copy the server address and fee from the pool website."},
    {"id": "communist", "name": "CommunistPool", "web": "https://communistpool.com/krx",
     "servers": [], "fee": None, "scheme": "", "min_payout": None,
     "note": "Copy the server address and fee from the pool website. It also has its own calculator."},
]
BY_ID = {p["id"]: p for p in POOLS}
OTHER = "other"


def host_port(url: str):
    """("krx.suprnova.cc", 4401) from a stratum or web URL; None if it cannot be read."""
    if not url:
        return None
    u = urllib.parse.urlparse(url if "://" in url else "stratum+tcp://" + url)
    if not u.hostname:
        return None
    try:
        port = u.port
    except ValueError:
        return None
    return u.hostname, port or (443 if u.scheme in ("https", "stratum+ssl") else 80)


def find(server: str):
    """(pool, label) for a stratum URL from the list, or (None, None)."""
    for p in POOLS:
        for label, url in p["servers"]:
            if url == (server or "").strip():
                return p, label
    return None, None


def ping(host: str, port: int, tries: int = 3, timeout: float = 2.5):
    """Fastest TCP connect time in ms over a few tries, or None if the server does not answer."""
    best = None
    for _ in range(tries):
        t0 = time.perf_counter()
        try:
            with socket.create_connection((host, port), timeout=timeout):
                ms = (time.perf_counter() - t0) * 1000
        except OSError:
            continue
        best = ms if best is None else min(best, ms)
    return best


def ping_all(pools=POOLS, pinger=ping) -> dict:
    """{stratum URL or website: ms | None} for every server of every pool (website if no server is known), in parallel."""
    targets = []
    for p in pools:
        for _, url in (p["servers"] or [("", p["web"])]):
            hp = host_port(url)
            if hp:
                targets.append((url, hp))
    with ThreadPoolExecutor(max_workers=12) as ex:
        res = list(ex.map(lambda t: pinger(*t[1]), targets))
    return {url: ms for (url, _), ms in zip(targets, res)}


def best_server(pool: dict, pings: dict):
    """(label, url, ms) of the fastest answering server of a pool, or the first one if none answered."""
    rows = [(lbl, url, pings.get(url)) for lbl, url in pool["servers"] if "SOLO" not in lbl]
    ok = [r for r in rows if r[2] is not None]
    if ok:
        return min(ok, key=lambda r: r[2])
    return rows[0] if rows else (None, None, pings.get(pool["web"]))

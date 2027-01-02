# Keryx Node Sentinel – Copyright (c) 2026 raran88 – GPL-3.0-only (see LICENSE)
"""Online and local data sources: price, explorer, live stream, node wRPC, GitHub releases, miner and pool APIs."""
from sentinel import calc
from sentinel.core import *  # noqa: F401,F403


# --- 3. HILFSFUNKTIONEN (API) ---
def api_call(url: str, timeout: int = 3):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode())
    except Exception:
        return None


@cached(60)
def fetch_krx_quote(on: bool = True):
    """(price_usd, source, change_24h_%) – CoinPaprika first, then nonkyc. Cached for 60 s. on=False: no lookup."""
    if not on:
        return None, None, None
    d = api_call(PAPRIKA_URL)
    try:
        v = float(d["quotes"]["USD"]["price"])
        if v > 0:
            try:
                ch = float(d["quotes"]["USD"].get("percent_change_24h"))
            except (TypeError, ValueError):
                ch = None
            return v, "CoinPaprika", ch
    except (TypeError, KeyError, ValueError):
        pass
    v, ok = _fetch_nonkyc()
    return (v, "nonkyc", None) if ok else (None, None, None)


def fetch_krx_usd():
    """Returns (price, ok)."""
    v, src, _ = fetch_krx_quote(ONLINE["price"])
    return v, bool(src)


def _fetch_nonkyc():
    d = api_call(PRICE_URL)
    if isinstance(d, list) and d:
        d = d[0]
    if isinstance(d, dict):
        for key in ("last_price", "lastPrice", "last"):
            try:
                v = float(d[key])
                if v > 0:
                    return v, True
            except (KeyError, TypeError, ValueError):
                continue
    return None, False


@cached(60)
def fetch_providers(on: bool = True):
    """AI providers currently online per tier (public endpoint, read-only). Returns dict or None."""
    if not on:
        return None
    d = api_call(PROVIDERS_URL, timeout=5)
    try:
        cohort = d["cohort"]
        tiers = {}
        for e in cohort:
            t = tiers.setdefault(int(e["tier"]), {"model": str(e.get("model", "")), "slots": 0, "ids": []})
            t["slots"] += 1
            if e["identity"] not in t["ids"]:
                t["ids"].append(e["identity"])
        return {"daa": d.get("virtual_daa_score"), "window_daa": d.get("window_daa"),
                "slots": len(cohort), "miners": len({e["identity"] for e in cohort}),
                "tiers": {k: {"model": v["model"], "slots": v["slots"], "miners": len(v["ids"])} for k, v in tiers.items()}}
    except (TypeError, KeyError, ValueError):
        return None


@cached(120)
def fetch_tier_share(period: str, on: bool = True):
    """Share of all blocks that each tier found in the last "1h", "24h" or "7d" (public endpoint, read-only, no address is
    sent). {"T0": percent, …} or None."""
    if not on:
        return None
    d = api_call(TIER_SHARE_URL.replace("{period}", period), timeout=5)
    try:
        blocks = {f"T{int(t['tier'])}": int(t["blocks"]) for t in d["tiers"]}
        total = int(d["total_blocks"])
        if total <= 0 or min(blocks.values()) < 0 or sum(blocks.values()) > total:
            return None
        return {t: n / total * 100 for t, n in blocks.items()}
    except (TypeError, KeyError, ValueError):
        return None


@cached(60)
def fetch_tier_reserve(on: bool = True):
    """State of the tier reserve that pays the bonus of the tiers above 100 % (public endpoint, read-only), see
    calc.reserve_state(). None if it is unknown."""
    if not on:
        return None
    d = api_call(TIER_RESERVE_URL, timeout=5)
    try:
        krx, ask = int(d["reserve_sompi"]) / 1e8, int(d["ask_average_sompi"]) / 1e8
        return calc.reserve_state(krx, ask) if d["active"] is True and krx >= 0 and ask >= 0 else None
    except (TypeError, KeyError, ValueError):
        return None


@cached(3600)
def fetch_fx_rate(code: str, on: bool = True):
    """Units of `code` per 1 USD."""
    if code == "USD":
        return 1.0, True
    if not on:
        return None, False
    d = api_call(FX_URL.replace("{code}", code))
    try:
        return float(d["rates"][code]), True
    except (TypeError, KeyError, ValueError):
        return None, False


@cached(30)
def fetch_wallet_balance(address: str, on: bool = True):
    """Returns (balance | None, info). info explains errors or shows the raw response."""
    if not on:
        return None, "Online wallet lookup is switched off (Settings → Privacy). The balance comes from your node."
    if not WALLET_API_URL:
        return None, "No wallet API configured."
    url = WALLET_API_URL.replace("{address}", urllib.parse.quote(address, safe=""))
    try:
        req = urllib.request.Request(url, headers={
            "User-Agent": "Mozilla/5.0", "Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=5) as r:
            raw = r.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        return None, f"HTTP {e.code} {e.reason} – {url}"
    except Exception as e:
        return None, f"{type(e).__name__}: {e} – {url}"
    try:
        d = json.loads(raw)
    except ValueError:
        return None, f"No JSON response: {raw[:200]!r}"
    if isinstance(d, dict) and isinstance(d.get("data"), dict):
        d = d["data"]
    if not isinstance(d, dict):
        return None, f"Unexpected format: {raw[:200]}"
    for key in ("balance", "availableBalance", "total"):
        try:
            bal = float(d[key])
            break
        except (KeyError, TypeError, ValueError):
            continue
    else:
        return None, f"No balance field found. Response: {raw[:200]}"
    if BALANCE_UNIT == "sompi" or (BALANCE_UNIT == "auto" and bal >= 1e10):
        bal /= 1e8
    return bal, f"OK (raw value: {d.get(key)})"


@cached(120)
def fetch_holder_reward(address: str, on: bool = True):
    """Miner holder reward from the explorer: dict (KRX values already converted) or None. Never raises."""
    if not on or not address or not HOLDER_API_URL:
        return None
    url = HOLDER_API_URL.replace("{address}", urllib.parse.quote(address, safe=""))
    d = api_call(url, timeout=5)
    if not isinstance(d, dict) or "bracket_bps" not in d:
        return None

    def krx(v):
        try:
            return float(v) / 1e8
        except (TypeError, ValueError):
            return None
    inc = d.get("income") if isinstance(d.get("income"), dict) else {}
    tiers = [krx(v) or 0.0 for v in inc.get("tier_base_sompi") or []] if isinstance(inc.get("tier_base_sompi") or [], list) else []
    nxt = d.get("next_bracket") if isinstance(d.get("next_bracket"), dict) else None
    # the explorer's burned_sompi is all of the base cut that was not paid: what a tier below 100 % leaves goes to the reserve
    left, to_reserve = krx(inc.get("burned_sompi")), None
    if tiers and left is not None:
        to_reserve = min(sum(v * max(1 - TIER_INFO[f"T{i}"][4] / 100, 0) for i, v in enumerate(tiers) if f"T{i}" in TIER_INFO), max(left, 0.0))
        left = max(left - to_reserve, 0.0)
    try:
        return {
            "is_miner": bool(d.get("is_miner")), "pct": float(d.get("bracket_bps") or 0) / 100,
            "ratio": float(d.get("ratio") or 0), "full_ratio": float(d.get("full_bracket_ratio") or 120),
            "production": krx(d.get("production_24h_sompi")), "counted": krx(d.get("production_effective_sompi")),
            "probation": bool(d.get("ratio_probation")), "full_balance": krx(d.get("full_bracket_balance_sompi")),
            "next_pct": float(nxt["bps"]) / 100 if nxt and nxt.get("bps") is not None else None,
            "next_need": krx(nxt.get("need_sompi")) if nxt else None,
            "tier": f"T{tiers.index(max(tiers))}" if any(tiers) else None,      # the tier most of the last 24 h was mined on
            "income": {"base": krx(inc.get("base_sompi")), "paid": krx(inc.get("paid_sompi")),
                       "escrow": krx(inc.get("escrow_sompi")), "burned": left, "reserve": to_reserve,
                       "inference": krx(inc.get("inference_sompi")), "blocks": inc.get("chain_blocks")} if inc else None,
        }
    except (TypeError, ValueError, KeyError):
        return None


@cached(120)
def fetch_service_status(address: str, on: bool = True):
    """Inference service standing (strikes, misses, burns) and answered requests of a miner address, or None."""
    if not on or not address:
        return None
    q = urllib.parse.quote(address, safe="")
    st_ = api_call(SERVICE_API_URL.replace("{address}", q), timeout=5) if SERVICE_API_URL else None
    sv = api_call(SERVED_API_URL.replace("{address}", q), timeout=5) if SERVED_API_URL else None
    st_ = st_ if isinstance(st_, dict) and "consecutive_misses" in st_ else None
    sv = sv if isinstance(sv, dict) and ("served" in sv or "answered" in sv) else None
    if not st_ and not sv:
        return None
    res = {"is_miner": bool((st_ or {}).get("is_miner")) or bool(sv), "answered": None, "paid": None,
           "standing": None, "misses": None, "strikes": None, "burns": 0, "burned": 0.0, "suspended_until": None,
           "last_strike": None, "daa": None}
    try:
        if sv:
            res["paid"] = int(sv.get("served") or 0)
            res["answered"] = int(sv["answered"]) if sv.get("answered") is not None else res["paid"]
        if st_:
            burns = st_.get("pending_burns") or []
            res.update(misses=int(st_.get("consecutive_misses") or 0), strikes=int(st_.get("lifetime_strikes") or 0),
                       burns=len(burns), burned=sum(float(b.get("burned_sompi") or 0) for b in burns if isinstance(b, dict)) / 1e8,
                       suspended_until=st_.get("suspended_until_daa_score"), last_strike=st_.get("last_strike_daa_score"),
                       daa=st_.get("virtual_daa_score"))
            res["standing"] = ("Suspended" if res["suspended_until"] is not None
                               else "Struck" if res["misses"] > 0 else "Serving")
    except (TypeError, ValueError, AttributeError):
        return None
    return res


# --- LIVE STREAM (server-sent events from keryx-labs.com) ---
EVENTS_URL = os.getenv("KERYX_EVENTS_URL", "https://keryx-labs.com/api/v1/events")
CASH_CHARSET = "qpzry9x8gf2tvdw0s3jn54khce6mua7l"


def address_to_pubkey_hex(address: str):
    """Kaspa-style address -> 32-byte pubkey (hex). None for an invalid address."""
    try:
        body = address.split(":", 1)[1].strip().lower()
        vals = [CASH_CHARSET.index(c) for c in body][:-8]  # drop 8 checksum characters
        bits = "".join(f"{v:05b}" for v in vals)
        raw = bytes(int(bits[i:i + 8], 2) for i in range(0, len(bits) // 8 * 8, 8))
        return raw[1:33].hex() if len(raw) >= 33 and raw[0] == 0 else None
    except Exception:
        return None


RE_FINDER = re.compile(r"2220([0-9a-f]{64})ac")      # payout script in the payload of a coinbase


class NetworkFeed:
    """Reads the event stream in a background thread and summarizes it."""

    def __init__(self):
        self.lock = threading.Lock()
        self.blocks = deque(maxlen=6000)   # (empfangen, daa_score, difficulty)
        self.seen = deque(maxlen=20000)
        self.found = deque(maxlen=40000)   # (time, public key of the finder): about one hour of blocks
        self.seen_set = set()
        self.started = time.time()
        self.connected = False
        self.last_event = 0.0
        self.error = ""
        self.pubkey = None
        self.own_blocks = 0
        self.own_last = 0.0
        self.max_daa = 0
        self.difficulty = 0.0
        threading.Thread(target=self._run, daemon=True).start()

    def set_address(self, address: str):
        with self.lock:
            pk = address_to_pubkey_hex(address)
            if pk != self.pubkey:
                self.pubkey, self.own_blocks, self.own_last = pk, 0, 0.0

    def handle_event(self, obj: dict, now: float):
        with self.lock:
            txs_by_block = {}
            for tx in obj.get("txs", []):
                if tx.get("is_coinbase"):
                    txs_by_block.setdefault(tx.get("block_hash"), []).append(
                        (tx.get("payload_hex") or "").lower())
            for b in obj.get("blocks", []):
                h = b.get("hash")
                if not h or h in self.seen_set:
                    continue
                if len(self.seen) == self.seen.maxlen:
                    self.seen_set.discard(self.seen[0])
                self.seen.append(h)
                self.seen_set.add(h)
                daa, diff = int(b.get("daa_score", 0)), float(b.get("difficulty", 0))
                self.blocks.append((now, daa, diff))
                if daa >= self.max_daa:
                    self.max_daa, self.difficulty = daa, diff
                who = next((m.group(1) for m in map(RE_FINDER.search, txs_by_block.get(h, [])) if m), None)
                if who:
                    self.found.append((now, who))
                if self.pubkey and any("2220" + self.pubkey in pl
                                       for pl in txs_by_block.get(h, [])):
                    self.own_blocks += 1
                    self.own_last = now
            self.last_event = now

    def _run(self):
        while True:
            if not ONLINE["keryx"]:
                self.connected, self.error = False, "switched off (Privacy settings)"
                time.sleep(3)
                continue
            try:
                req = urllib.request.Request(EVENTS_URL, headers={
                    "User-Agent": "Mozilla/5.0", "Accept": "text/event-stream"})
                with urllib.request.urlopen(req, timeout=60) as r:
                    self.connected, self.error = True, ""
                    for raw in r:
                        line = raw.decode("utf-8", errors="ignore").strip()
                        if line.startswith("data:"):
                            try:
                                self.handle_event(json.loads(line[5:]), time.time())
                            except ValueError:
                                pass
            except Exception as e:
                self.error = f"{type(e).__name__}: {e}"
            self.connected = False
            time.sleep(3)

    def miners(self, now: float) -> list:
        """Who found the blocks of the last hour, as public keys."""
        with self.lock:
            while self.found and now - self.found[0][0] > 3600:
                self.found.popleft()
            return [who for _, who in self.found]

    def snapshot(self):
        now = time.time()
        with self.lock:
            window = [b for b in self.blocks if now - b[0] <= 60]
            span = min(60.0, max(now - self.started, 1.0))
            bps = len(window) / span if window else 0.0
            return {
                "connected": self.connected and (now - self.last_event < 30),
                "error": self.error, "daa": self.max_daa, "difficulty": self.difficulty,
                "bps": bps, "own_blocks": self.own_blocks,
                "own_age": (now - self.own_last) if self.own_last else None,
                "pubkey_ok": self.pubkey is not None,
            }


@cached()
def start_feed() -> NetworkFeed:
    return NetworkFeed()


# --- DIRECT CONNECTION TO THE LOCAL NODE (JSON wRPC) ---
NODE_WS_URL = os.getenv("KERYX_NODE_WS", "ws://127.0.0.1:24110")  # JSON-wRPC, Mainnet-Port 24110
# Push subscription is OFF by default: "subscribeVirtualDaaScoreChanged" makes the node drop the connection.
# To test another method name, set KERYX_SUB_METHOD.
SUB_METHOD = os.getenv("KERYX_SUB_METHOD", "")


def find_key(obj, key):
    """Finds a key at any depth in nested JSON."""
    if isinstance(obj, dict):
        if key in obj:
            return obj[key]
        for v in obj.values():
            r = find_key(v, key)
            if r is not None:
                return r
    elif isinstance(obj, list):
        for v in obj:
            r = find_key(v, key)
            if r is not None:
                return r
    return None


class NodeRpc:
    """Queries your own node via JSON wRPC: getBlockDagInfo (DAA, difficulty),
    optionally getBalanceByAddress (needs the UTXO index on the node) and tries to subscribe to
    VirtualDaaScoreChanged (push instead of polling)."""

    ID_DAG, ID_BAL, ID_SUB = 1, 2, 3

    def __init__(self):
        self.lock = threading.Lock()
        self.connected = False
        self.error = "" if websocket else "Package 'websocket-client' is missing (pip install websocket-client)"
        self.address = ""
        self.daa = 0
        self.difficulty = 0.0
        self.balance = None
        self.balance_error = ""
        self.sub_info = ""
        self.last_raw = ""
        self.last_update = 0.0
        self.url = NODE_WS_URL       # changed from the settings through configure()
        self.enabled = True          # False: the user runs no own node (e.g. pool mining)
        self._gen = 0                # bumped on every change so a running connection reconnects
        if websocket:
            threading.Thread(target=self._run, daemon=True).start()

    def configure(self, url: str, enabled: bool):
        """Node address and on/off from the settings. A change closes the current connection."""
        url = (url or "").strip() or NODE_WS_URL
        with self.lock:
            if url != self.url or enabled != self.enabled:
                self.url, self.enabled, self._gen = url, enabled, self._gen + 1
                self.connected, self.daa, self.difficulty, self.last_update = False, 0, 0.0, 0.0
                self.balance, self.balance_error, self.sub_info, self.last_raw = None, "", "", ""

    def set_address(self, address: str):
        with self.lock:
            if address != self.address:
                self.address, self.balance, self.balance_error = address, None, ""

    @staticmethod
    def _send(ws, rid, method, params=None):
        ws.send(json.dumps({"id": rid, "method": method, "params": params or {}}))

    def _handle(self, raw: str):
        try:
            msg = json.loads(raw)
        except ValueError:
            return
        mid = msg.get("id") if isinstance(msg, dict) else None
        with self.lock:
            self.last_raw = raw[:300]
            err = msg.get("error") if isinstance(msg, dict) else None
            if mid == self.ID_SUB:
                self.sub_info = f"subscription rejected: {str(err)[:120]}" if err else "subscription active (push)"
                return
            if mid == self.ID_BAL:
                if err:
                    self.balance_error = str(err)[:200]
                else:
                    bal = find_key(msg, "balance")
                    try:
                        self.balance, self.balance_error = float(bal) / 1e8, ""  # Sompi -> KRX
                    except (TypeError, ValueError):
                        self.balance_error = f"No 'balance' in response: {raw[:150]}"
                return
            daa = find_key(msg, "virtualDaaScore")  # also in push notifications
            if daa is not None:
                try:
                    self.daa, self.last_update = int(daa), time.time()
                except (TypeError, ValueError):
                    pass
            diff = find_key(msg, "difficulty")
            if diff is not None:
                try:
                    self.difficulty = float(diff)
                except (TypeError, ValueError):
                    pass

    def _run(self):
        bad = set()  # calls after which the node dropped the connection
        while True:
            last_sent, last_feature_t = "Connecting", 0.0
            with self.lock:
                url, enabled, gen = self.url, self.enabled, self._gen
            if not enabled:
                with self.lock:
                    self.connected, self.error = False, "switched off (no own node)"
                time.sleep(1)
                continue
            ws = None
            try:
                ws = websocket.create_connection(url, timeout=5, skip_utf8_validation=True)   # recv() checks the text anyway, and much faster
                ws.settimeout(1)
                with self.lock:
                    self.connected, self.error = True, ""
                    self.sub_info = (("skipped: " + ", ".join(sorted(bad))) if bad
                                     else ("polling every 1 s" if not SUB_METHOD else "polling + subscription attempt"))
                subscribed = "sub" in bad or not SUB_METHOD
                last_dag = last_bal = 0.0
                while True:
                    now = time.time()
                    with self.lock:
                        if self._gen != gen:      # address changed or node switched off in the settings
                            break
                    if now - last_dag >= 1:
                        self._send(ws, self.ID_DAG, "getBlockDagInfo")
                        last_sent, last_dag = "getBlockDagInfo", now
                    with self.lock:
                        addr, have_daa = self.address, self.daa > 0
                    if have_daa and not subscribed:  # erst nach erfolgreichem Polling abonnieren
                        self._send(ws, self.ID_SUB, SUB_METHOD)
                        last_sent, last_feature_t, subscribed = "sub", now, True
                    if (addr and have_daa and "balance" not in bad and now - last_bal >= 10):
                        self._send(ws, self.ID_BAL, "getBalanceByAddress", {"address": addr})
                        last_sent, last_feature_t, last_bal = "balance", now, now
                    try:
                        self._handle(ws.recv())
                    except websocket.WebSocketTimeoutException:
                        continue
            except Exception as e:
                if last_sent in ("sub", "balance") and time.time() - last_feature_t < 5:
                    bad.add(last_sent)  # skip on next connect
                with self.lock:
                    self.connected = False
                    self.error = f"{type(e).__name__}: {e} (last step: {last_sent})"
            finally:
                if ws is not None:
                    try:
                        ws.close()
                    except Exception:
                        pass
            with self.lock:
                if self._gen != gen:          # reconnect right away with the new settings
                    bad.clear()
                    continue
            time.sleep(3)

    def snapshot(self):
        with self.lock:
            return {
                "connected": self.connected, "error": self.error, "daa": self.daa, "url": self.url, "enabled": self.enabled,
                "difficulty": self.difficulty, "balance": self.balance,
                "balance_error": self.balance_error, "sub_info": self.sub_info,
                "last_raw": self.last_raw,
                "fresh": self.connected and (time.time() - self.last_update < 15),
            }


@cached()
def start_node() -> NodeRpc:
    return NodeRpc()



# --- UPDATE-RADAR (GitHub-Releases) ---
NODE_REPO = os.getenv("KERYX_NODE_REPO", "Keryx-Labs/keryx-node")
MINER_REPO = os.getenv("KERYX_MINER_REPO", "ocminer/keryx-miner-supr")  # the miner fork you use
VER_RE = re.compile(r"(\d+(?:\.\d+)+)")


def parse_ver(text):
    """'v1.6.9-PoM' -> (1, 6, 9); None if there is no version in it."""
    m = VER_RE.search(text or "")
    return tuple(int(x) for x in m.group(1).split(".")) if m else None


_REL_CACHE = {}          # repo -> (timestamp, result)
_REL_LOCK = threading.Lock()


def latest_release(repo: str):
    """Latest release per GitHub (unauthenticated: 60 requests/h).
    Success is cached for 1 h, failures only for 2 min (so a release published later is found quickly).
    Returns {"tag", "url"}, {"tag": None} if the repo has no release yet, or None if GitHub could not be reached."""
    if not ONLINE["updates"]:
        return {"tag": None, "url": "", "off": True}
    now = time.time()
    with _REL_LOCK:
        hit = _REL_CACHE.get(repo)
        if hit and now - hit[0] < (3600 if hit[1] and hit[1].get("tag") else 120):
            return hit[1]
    result = None
    try:
        req = urllib.request.Request(f"https://api.github.com/repos/{repo}/releases/latest",
                                     headers={"User-Agent": "KeryxSentinel", "Accept": "application/vnd.github+json"})
        with urllib.request.urlopen(req, timeout=6) as r:
            d = json.loads(r.read().decode())
        if isinstance(d, dict) and d.get("tag_name"):
            result = {"tag": d["tag_name"], "url": d.get("html_url", ""),
                      "assets": [{"name": a.get("name", ""), "url": a.get("browser_download_url", ""), "digest": a.get("digest") or ""}
                                 for a in d.get("assets") or [] if isinstance(a, dict)]}
    except urllib.error.HTTPError as e:
        if e.code == 404:           # repo exists but has no (published, non-draft) release
            result = {"tag": None, "url": ""}
    except Exception:
        pass
    with _REL_LOCK:
        _REL_CACHE[repo] = (now, result)
    return result


@cached(300)
def local_version(log_path, kind: str, override: str):
    """Local version: 1) environment variable, 2) start of the log (64 KB only), 3) folder name."""
    if override:
        return override
    pat = (re.compile(r"keryxd\D{0,12}v?(\d+(?:\.\d+)+)", re.I) if kind == "node"
           else re.compile(r"miner\D{0,25}v?(\d+\.\d+(?:\.\d+)*)", re.I))
    if log_path and os.path.exists(log_path):
        try:
            with open(log_path, "rb") as f:
                head = f.read(65536).decode("utf-8", errors="ignore")
            m = pat.search(head)
            if m:
                return m.group(1)
        except OSError:
            pass
        m = re.search(r"v(\d+(?:\.\d+)+)", os.path.basename(os.path.dirname(os.path.abspath(log_path))))
        if m:
            return m.group(1)
    return None


# A riddle for people who read code: some doors open with a question mark in the URL,
# others with a slash and a short word, and the shield on top likes to be hovered.
SENTINEL_REPO = os.getenv("KERYX_SENTINEL_REPO", "neuralmarscore/keryx-node-sentinel")
UPSTREAM_MINER_REPO = "Keryx-Labs/keryx-miner"  # original miner, info only (own version numbering)


def radar_entries(miner_ver: str = "", official_miner: bool = False):
    out = []
    for name, repo, log, env in (("Node", NODE_REPO, node_log_file, "KERYX_NODE_VERSION"),
                                 ("Miner", UPSTREAM_MINER_REPO if official_miner else MINER_REPO, None, "KERYX_MINER_VERSION"),
                                 ("Sentinel", SENTINEL_REPO, None, "")):
        rel = latest_release(repo)
        # Miner: the log often names the original's base version (e.g. 0.16.9) -> only the manual entry counts.
        if name == "Sentinel":
            loc = APP_VERSION
        elif name == "Miner":
            loc = miner_ver or os.getenv(env, "") or None
        else:
            loc = local_version(log, name.lower(), os.getenv(env, ""))
        rv, lv = parse_ver(rel["tag"]) if rel else None, parse_ver(loc)
        out.append({"name": name, "repo": repo, "rel": rel, "local": loc,
                    "newer": bool(rv and lv and rv > lv)})  # only report if GitHub is REALLY newer
    return out



# --- 4. AUTO-DISCOVERY ---
def parse_mhs(text: str) -> float:
    """'1.737 Mhash/s' / '2 GH/s' -> MH/s (0.0 if unreadable)."""
    m = re.match(r"\s*([\d.]+)\s*([KMGT]?)", text or "", re.IGNORECASE)
    if not m:
        return 0.0
    factor = {"": 1e-6, "K": 1e-3, "M": 1.0, "G": 1e3, "T": 1e6}[m.group(2).upper()]
    return float(m.group(1)) * factor


MINER_API_DEFAULT = "http://127.0.0.1:4067/mmpos"
_HASH_UNITS = {"hs": 1e-6, "khs": 1e-3, "mhs": 1.0, "ghs": 1e3}


OFFICIAL_STATS_PATH = "/v1/miner/stats"


def _get_json(url: str):
    req = urllib.request.Request(url, headers={"Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=1.5) as r:
        return json.loads(r.read().decode("utf-8", errors="replace"))


def _parse_mmpos(d: dict) -> dict:
    f = _HASH_UNITS.get(str(d.get("units", "hs")).lower(), 1e-6)
    hashes = [float(h or 0) * f for h in (d.get("hash") or [])]
    bus = list(d.get("busid") or [])
    bus += [None] * (len(hashes) - len(bus))
    air = [int(float(x)) for x in (d.get("air") or [])[:3]] + [0, 0, 0]

    def _arr(key):   # optional per-GPU arrays some miners add (temp, fan); missing -> None
        vals = list(d.get(key) or [])
        out = []
        for k in range(len(hashes)):
            try:
                out.append(float(vals[k]))
            except (IndexError, TypeError, ValueError):
                out.append(None)
        return out
    temps, fans = _arr("temp"), _arr("fan")
    return {"per_gpu": [{"busid": b, "mhs": h, "temp": t, "fan": f} for b, h, t, f in zip(bus, hashes, temps, fans)],
            "total_mhs": sum(hashes),
            "accepted": air[0], "invalid": air[1], "rejected": air[2],   # mmpOS order: accepted, invalid, rejected
            "name": str(d.get("miner_name") or ""), "version": str(d.get("miner_version") or "").lstrip("vV")}


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _parse_official(d: dict) -> dict:
    """Stats API of the official Keryx Labs keryx-miner (--stats-bind 127.0.0.1 --stats-port 4067)."""
    gpus = []
    for dev in d.get("devices") or []:
        if not isinstance(dev, dict):
            continue
        gpus.append({"busid": None, "mhs": (_num(dev.get("hashrate_hs")) or 0.0) * 1e-6,
                     "temp": _num(dev.get("temp_c")), "fan": _num(dev.get("fan_percent"))})
    total = _num(d.get("total_hashrate_hs"))
    out = {"per_gpu": gpus, "total_mhs": total * 1e-6 if total is not None else sum(g["mhs"] for g in gpus),
           "accepted": int(_num(d.get("accepted_blocks")) or 0), "invalid": 0,
           "rejected": int(_num(d.get("rejected_blocks")) or 0),
           "name": "keryx-miner", "version": str(d.get("version") or d.get("miner_version") or "").lstrip("vV")}
    sompi = _num(d.get("escrow_pending_sompi"))
    if sompi is not None:
        out["escrow_krx"] = sompi / 1e8
    return out


def _parse_miner_json(d) -> dict:
    if not isinstance(d, dict):
        raise ValueError("unexpected miner API answer")
    if "total_hashrate_hs" in d or ("devices" in d and "hash" not in d):
        return _parse_official(d)
    return _parse_mmpos(d)



def parse_miner_api(d):
    """mmpOS JSON or the official miner's stats -> {"per_gpu", "total_mhs", ...}, or None if unreadable."""
    try:
        return _parse_miner_json(d)
    except Exception:
        return None


@cached(4)
def fetch_miner_api(url: str):
    """Local miner API. Understands both miners:
    - Suprnova fork, mmpOS format (keryx-miner-supr --api-bind 127.0.0.1:4067, path /mmpos).
      Example: {"busid":[0],"hash":[1718630.4],"units":"hs","air":["3","0","0"],"miner_name":"keryx-miner-supr","miner_version":"0.18.4"}
    - official Keryx Labs miner (keryx-miner --stats-bind 127.0.0.1 --stats-port 4067, path /v1/miner/stats).
      Example: {"total_hashrate_hs":1485429,"accepted_blocks":3,"devices":[{"hashrate_hs":1485429,"temp_c":58,"fan_percent":61}]}
    If the mmpOS address does not answer, the official path on the same host and port is tried too, so the default
    address works for both miners. Returns None if the API is off or unreadable, so the dashboard falls back to the log."""
    if not url:
        return None
    try:
        return _parse_miner_json(_get_json(url))
    except Exception:
        pass
    u = urllib.parse.urlparse(url)
    if u.path.rstrip("/").endswith("/mmpos"):
        try:
            return _parse_miner_json(_get_json(u._replace(path=OFFICIAL_STATS_PATH, query="").geturl()))
        except Exception:
            pass
    return None


@cached(30)
def fetch_pool_stats(url_tpl: str, address: str):
    """Optional pool API (JSON). Returns (dict | None, info). Field names are guesses -> tolerant."""
    if not url_tpl:
        return None, "No pool API URL entered (settings)."
    url = url_tpl.replace("{address}", urllib.parse.quote(address, safe=""))
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=5) as r:
            raw = r.read().decode("utf-8", errors="replace")
        d = json.loads(raw)
    except urllib.error.HTTPError as e:
        return None, f"HTTP {e.code} {e.reason} – {url}"
    except ValueError:
        return None, f"No JSON response from {url}"
    except Exception as e:
        return None, f"{type(e).__name__}: {e} – {url}"

    def pick(names, coins=False):
        for n in names:
            v = find_key(d, n)
            try:
                f = float(v)
            except (TypeError, ValueError):
                continue
            return f / 1e8 if coins and f >= 1e10 else f  # Sompi -> KRX
        return None

    res = {"pending": pick(("pending", "pendingBalance", "unpaid", "unpaidBalance", "balance"), True),
           "paid": pick(("paid", "totalPaid", "paidTotal"), True),
           "hashrate": pick(("hashrate", "hashRate", "currentHashrate"))}
    if all(v is None for v in res.values()):
        return None, f"No known fields found. Response: {raw[:200]}"
    return res, f"OK ({', '.join(k + '=' + str(v) for k, v in res.items() if v is not None)})"


# --- LOG FILES of the miner and the own node: found through the running programs, so a new version in a new folder needs no setup ---
LOG_FRESH_S = 300        # a log that was not written for this long belongs to a stopped program
_LOG_CHECK_S = 15


def _option(args: list, *names) -> str:
    """Value of a command line option, written as "--name value" or "--name=value"; "" if it is not set."""
    for i, a in enumerate(args):
        name, eq, value = a.partition("=")
        if name in names:
            return value if eq else args[i + 1] if i + 1 < len(args) else ""
    return ""


def _node_logs(args: list, cwd: str, exe_dir: str) -> list:
    if "--nologfiles" in args:
        return []
    path = lambda p: os.path.normpath(os.path.join(cwd, os.path.expanduser(p)))  # noqa: E731 – an absolute p wins
    log_dir, app_dir = _option(args, "--logdir"), _option(args, "--appdir", "-b")
    if log_dir:
        return [os.path.join(path(log_dir), "keryx.log")]
    if not app_dir:
        app_dir = os.path.join(os.getenv("LOCALAPPDATA", ""), "keryx-labs") if os.name == "nt" else "~/.keryx-labs"
    # the last one helps if the node runs as administrator and Windows hides its command line
    return [os.path.join(path(app_dir), "keryx-mainnet", "logs", "keryx.log"), os.path.join(exe_dir, "keryx.log")]


def _miner_logs(args: list, cwd: str, exe_dir: str) -> list:
    return [os.path.join(cwd, _option(args, "--plain-log-file") or "keryx-miner.log"), os.path.join(exe_dir, "keryx-miner.log")]


def running_logs() -> dict:
    """Possible log files of the running node and miner programs: {"node": [...], "miner": [...]}."""
    out = {"node": [], "miner": []}

    def ask(fn, default):
        try:
            return fn() or default
        except (psutil.Error, OSError):      # belongs to another user or has just ended
            return default
    for p in psutil.process_iter(["name"]):
        name = (p.info["name"] or "").lower()
        kind = "miner" if name.startswith(("keryx-miner", "keryx_miner")) else "node" if name.startswith("keryxd") else None
        if kind:
            exe_dir = os.path.dirname(ask(p.exe, ""))
            args, cwd = ask(p.cmdline, []), ask(p.cwd, exe_dir)
            if cwd or exe_dir:
                out[kind] += (_miner_logs if kind == "miner" else _node_logs)(args, cwd, exe_dir)
    return out


def pick_log(current, candidates):
    """The log that is being written: the current one as long as it is, then the first candidate that is, then the newest file."""
    age = {}
    for path in [current, *candidates]:
        try:
            if path and os.path.isfile(path):
                age[path] = time.time() - os.path.getmtime(path)
        except OSError:
            pass
    return next((p for p in age if age[p] <= LOG_FRESH_S), min(age, key=age.get, default=None))


miner_log_file = node_log_file = None
_logs_checked = 0.0


def refresh_logs(force: bool = False) -> None:
    """Looks for the log files again. Called all the time by the background service, so read them as sources.node_log_file."""
    global miner_log_file, node_log_file, _logs_checked
    if not force and time.time() - _logs_checked < _LOG_CHECK_S:
        return
    _logs_checked = time.time()
    found, here = running_logs(), os.getcwd()
    miner_log_file = pick_log(miner_log_file, [os.getenv("KERYX_MINER_LOG", ""), *found["miner"], os.path.join(here, "keryx-miner.log")])
    node_log_file = pick_log(node_log_file, [os.getenv("KERYX_NODE_LOG", ""), *found["node"], os.path.join(here, "keryx.log")])


refresh_logs(force=True)



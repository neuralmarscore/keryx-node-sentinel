# Keryx Node Sentinel – Copyright (c) 2026 raran88 – GPL-3.0-only (see LICENSE)
"""Log parsers, SQLite history (Recorder), webhook alerts (Alerter) and the farm poller."""
import collections
import functools

from sentinel import sources
from sentinel.core import *  # noqa: F401,F403
from sentinel.sources import *  # noqa: F401,F403
from sentinel.hardware import *  # noqa: F401,F403
from sentinel.inference_log import RE_COMPLETE, InferenceTracker, summarize as ai_summarize
from sentinel import watch


# --- 6. LOG-PARSER ---
RE_ESCROW = re.compile(r"Escrow pending:.*,\s+([\d.]+)\s+KRX")
RE_ANY_TS = re.compile(r"(\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2})")
RE_TS = re.compile(r"Timestamp:\s+([\d\-]+\s+[\d:]+)")
RE_HASH = re.compile(r"Current hashrate is ([\d.]+ \w*hash/s)", re.IGNORECASE)
# Pool mode: shares (pool miner log format unverified, hence tolerant)
RE_SHARE_OK = re.compile(r"share.*\baccepted\b|\baccepted\b.*share", re.IGNORECASE)
RE_SHARE_BAD = re.compile(r"share.*\b(?:rejected|stale|invalid)\b|\b(?:rejected|stale|invalid)\b.*share", re.IGNORECASE)


def read_tail(path: str, nbytes: int):
    with open(path, "rb") as f:
        try:
            f.seek(-nbytes, os.SEEK_END)
            partial = True
        except OSError:
            f.seek(0)
            partial = False
        lines = f.read().decode("utf-8", errors="ignore").splitlines()
    return lines[1:] if partial and lines else lines  # discard the truncated first line


@functools.lru_cache(maxsize=8192)
def _miner_line(line: str) -> tuple:
    """What one line of the miner log says: (pending escrow, block found, block submitted, its time, hashrate, AI request answered, kind of share).
    The end of the log is read every few seconds and hardly changes in between, so each line is only examined once."""
    m = RE_ESCROW.search(line)
    pending = float(m.group(1)) if m else None
    found, submitted, when = "Found a block:" in line, "block submitted successfully!" in line, None
    if found or submitted:
        m = RE_TS.search(line)
        if m:
            try:
                when = datetime.strptime(m.group(1), "%Y-%m-%d %H:%M:%S").timestamp()
            except ValueError:
                pass
    m = RE_HASH.search(line)
    share = "shares_bad" if RE_SHARE_BAD.search(line) else "shares_ok" if RE_SHARE_OK.search(line) else ""
    return pending, found, submitted, when, m.group(1) if m else "", bool(RE_COMPLETE.search(line)), share


def get_miner_stats(log_path):
    stats = {"escrow": 0.0, "sec_per_block": 0.0, "blocks": 0,
             "hashrate": "–", "ai_requests": 0, "shares_ok": 0, "shares_bad": 0, "ok": False}
    if not log_path or not os.path.exists(log_path):
        return stats
    try:
        lines = read_tail(log_path, LOG_TAIL_BYTES)
    except OSError:
        return stats

    escrow, block_ts, found, submitted = None, [], 0, 0
    for line in lines:
        pending, is_found, is_submitted, when, rate, answered, share = _miner_line(line)
        escrow = escrow if pending is None else pending
        found += is_found
        submitted += is_submitted
        if when is not None:
            block_ts.append(when)
        stats["hashrate"] = rate or stats["hashrate"]
        stats["ai_requests"] += answered
        if share:
            stats[share] += 1

    # Both messages usually belong to the same block -> do not count twice
    stats["blocks"] = max(found, submitted)
    if escrow is not None:
        stats["escrow"] = escrow
    block_ts = sorted(set(block_ts))
    diffs = [b - a for a, b in zip(block_ts, block_ts[1:]) if 0 < b - a < 3600]
    if diffs:
        stats["sec_per_block"] = sum(diffs) / len(diffs)
    stats["ok"] = True
    return stats


# --- 6b. NODE-LOG (Peers, Blockrate, Orphans) ---
RE_N_TS = re.compile(r"^(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})")
RE_N_PROC = re.compile(r"Processed (\d+) blocks and \d+ headers in the last ([\d.]+)s \((\d+) transactions;.*?([\d.]+) TPB")
RE_N_HEALTH = re.compile(r"P2P health: outbound=(\d+)/(\d+).*?inbound=(\d+)/(\d+)\s*\|\s*addresses=(\d+) cooling_down=(\d+) banned=(\d+)")
RE_N_CONN = re.compile(r"has (\d+)/(\d+) outgoing P2P connections")
RE_N_ORPH = re.compile(r"Orphaned (\d+) block")


def _line_ts(line):
    m = RE_N_TS.match(line)
    if m:
        try:
            return datetime.strptime(m.group(1), "%Y-%m-%d %H:%M:%S")
        except ValueError:
            pass
    return None


def get_node_log_stats(path):
    """Parses the end of the node log. Returns a dict (ok=False if unreadable)."""
    out = {"ok": False, "out_peers": None, "out_max": None, "in_peers": None, "in_max": None,
           "addresses": None, "banned": None, "blocks_s": None, "tpb": None, "orphans": 0,
           "net_errors": 0, "last_block_age": None}
    if not path or not os.path.exists(path):
        return out
    try:
        lines = read_tail(path, 80 * 1024)
    except OSError:
        return out
    last_acc = None
    for line in lines:
        if "Accepted " in line and " blocks" in line:
            last_acc = line
            continue
        m = RE_N_PROC.search(line)
        if m:
            secs = float(m.group(2)) or 1.0
            out["blocks_s"], out["tpb"] = int(m.group(1)) / secs, float(m.group(4))
            continue
        m = RE_N_HEALTH.search(line)
        if m:
            out["out_peers"], out["out_max"], out["in_peers"], out["in_max"] = (int(m.group(i)) for i in range(1, 5))
            out["addresses"], out["banned"] = int(m.group(5)), int(m.group(7))
            continue
        m = RE_N_CONN.search(line)
        if m and out["out_peers"] is None:
            out["out_peers"], out["out_max"] = int(m.group(1)), int(m.group(2))
        m = RE_N_ORPH.search(line)
        if m:
            out["orphans"] += int(m.group(1))
        if "network error" in line:
            out["net_errors"] += 1
    # the last "Connection manager" peers line does not override older health values (health is more precise)
    if last_acc:
        ts = _line_ts(last_acc)
        if ts:
            out["last_block_age"] = max((datetime.now() - ts).total_seconds(), 0.0)
    out["ok"] = True
    return out


@cached(10)
def running_process_names():
    names = set()
    for p in psutil.process_iter(["name"]):
        try:
            names.add((p.info["name"] or "").lower())
        except Exception:
            pass
    return names


def file_age(path):
    try:
        return time.time() - os.path.getmtime(path) if path else None
    except OSError:
        return None


def health_checks(nd_fresh: bool, gpu_temp: float, have_gpu: bool, own_node: bool = True):
    """List of (key, English text, values for the text). A process counts as stopped if it is not running AND its log is old."""
    names = running_process_names()
    alerts = []
    miner_proc = any("keryx-miner" in n or n.startswith("keryx_miner") for n in names)
    age = file_age(sources.miner_log_file)
    if not miner_proc and (age is None or age > 300):
        alerts.append(("miner", "Miner is not running (no process, log unchanged for {m} min.).", {"m": f"{age / 60:.0f}"}) if age
                      else ("miner", "Miner is not running (no process, no log found).", {}))
    node_proc = any(n.startswith("keryx") and "miner" not in n for n in names)
    age = file_age(sources.node_log_file)
    if own_node and not nd_fresh and not node_proc and (age is None or age > 300):
        alerts.append(("node", "Node is not running (no wRPC response, no process, log is old).", {}))
    if have_gpu and gpu_temp >= 85:
        alerts.append(("hot", "GPU very hot: {t} °C.", {"t": f"{gpu_temp:.0f}"}))
    return alerts


def health_items(nd_fresh: bool, gpu_temp: float, have_gpu: bool, own_node: bool = True):
    """List of (key, warning text in the chosen language)."""
    return [(k, T(text, **kw)) for k, text, kw in health_checks(nd_fresh, gpu_temp, have_gpu, own_node)]


def health_alerts(nd_fresh: bool, gpu_temp: float, have_gpu: bool, own_node: bool = True):
    """Only the texts (for the banner)."""
    return [t for _, t in health_items(nd_fresh, gpu_temp, have_gpu, own_node)]


# --- 6c. HISTORY IN SQLITE (background thread, independent of the browser) ---
DB_FILE = os.getenv("KERYX_DB", os.path.join(HOME_DIR, "keryx_data.db"))
DB_KEEP_DAYS = 7
SAMPLE_SEK = 5
WRITE_EVERY = 6          # samples that are written to the disk together: every 30 s instead of every 5 s
UNSAVED_MAX = 720        # samples kept for later while the history file cannot be written (1 hour)


def addr_key(address: str) -> str:
    """Short hash of the address so the history never mixes wallets (the address itself is not stored)."""
    return hashlib.sha256((address or "").encode()).hexdigest()[:12]


class Recorder:
    def __init__(self, sampler, balance_fn=None):
        self.sampler = sampler
        self.balance_fn = balance_fn   # returns (address, krx) or None
        self._last_bal = {}            # addr_key -> (ts, krx)
        self._lock = threading.Lock()
        self._unsaved = collections.deque(maxlen=UNSAVED_MAX)
        self.error = ""
        self._ai_pos = None            # (path, byte offset) of the miner log already scanned for AI requests
        self.ai_track = InferenceTracker()   # timing of each AI request (fed once a second)
        self.gpu_sampler = None        # () -> [(idx, temp, power, mhs)], recorded every 30 s
        self._init_db()
        threading.Thread(target=self._loop, daemon=True).start()
        threading.Thread(target=self._ai_loop, daemon=True).start()

    def _conn(self):
        return sqlite3.connect(DB_FILE, timeout=5)

    def _init_db(self):
        try:
            with self._conn() as c:
                c.execute("CREATE TABLE IF NOT EXISTS metrics (ts REAL PRIMARY KEY, temp REAL, vram REAL, ram REAL, bpm REAL, mhs REAL)")
                try:  # older databases do not have the power column yet
                    c.execute("ALTER TABLE metrics ADD COLUMN power REAL")
                except sqlite3.OperationalError:
                    pass
                c.execute("CREATE TABLE IF NOT EXISTS balance (ts REAL, addr TEXT, krx REAL)")
                c.execute("CREATE INDEX IF NOT EXISTS balance_idx ON balance (addr, ts)")
                c.execute("CREATE TABLE IF NOT EXISTS gpu (ts REAL, idx INTEGER, temp REAL, power REAL, mhs REAL)")
                c.execute("CREATE INDEX IF NOT EXISTS gpu_ts ON gpu (ts)")
                c.execute("CREATE TABLE IF NOT EXISTS farm (ts REAL, rig TEXT, mhs REAL, ok INTEGER)")
                c.execute("CREATE INDEX IF NOT EXISTS farm_ts ON farm (ts)")
                c.execute("CREATE TABLE IF NOT EXISTS ai_req (k TEXT PRIMARY KEY, ts REAL)")
                c.execute("CREATE INDEX IF NOT EXISTS ai_req_ts ON ai_req (ts)")
                c.execute("CREATE TABLE IF NOT EXISTS ai_job (k TEXT PRIMARY KEY, t_end REAL, mode TEXT, kind TEXT, rid TEXT, "
                          "t_seen REAL, t_start REAL, t_done REAL, t_sent REAL, max_tokens INTEGER, retries INTEGER, outcome TEXT)")
                c.execute("CREATE INDEX IF NOT EXISTS ai_job_end ON ai_job (t_end)")
                c.execute("CREATE TABLE IF NOT EXISTS expect (ts REAL PRIMARY KEY, addr TEXT, krx_day REAL)")
                c.execute("CREATE TABLE IF NOT EXISTS gw_req (ts REAL, tier TEXT, secs REAL, cost_sompi INTEGER, ok INTEGER, code INTEGER)")
                c.execute("CREATE INDEX IF NOT EXISTS gw_req_ts ON gw_req (ts)")
                c.execute("CREATE TABLE IF NOT EXISTS tiers (ts REAL PRIMARY KEY, share TEXT, reserve REAL, need REAL)")
                c.execute("CREATE TABLE IF NOT EXISTS factors (ts REAL PRIMARY KEY, mhs REAL, net REAL, price REAL, subsidy REAL, fee REAL, paid REAL, holder REAL, tier TEXT)")
        except Exception as e:
            self.error = f"{type(e).__name__}: {e}"

    def _loop(self):
        n = 0
        while True:
            try:
                self._sample_once(n)
            except Exception as e:
                self.error = f"{type(e).__name__}: {e}"
            n += 1
            time.sleep(SAMPLE_SEK)

    def _sample_once(self, n: int):
        self._unsaved.append((time.time(), *self.sampler()))
        if n % WRITE_EVERY == 0:
            gpus, problem = [], ""
            try:
                gpus = [(time.time(), *r) for r in self.gpu_sampler()] if self.gpu_sampler else []
            except Exception as e:             # a card that does not answer must not hold back the rest
                problem = f"{type(e).__name__}: {e}"
            with self._conn() as c:
                c.executemany("INSERT OR REPLACE INTO metrics (ts,temp,vram,ram,bpm,mhs,power) VALUES (?,?,?,?,?,?,?)", self._unsaved)
                c.executemany("INSERT INTO gpu (ts,idx,temp,power,mhs) VALUES (?,?,?,?,?)", gpus)
                if n % 720 == 0:  # roughly hourly: delete old data
                    _old = time.time() - DB_KEEP_DAYS * 86400
                    c.execute("DELETE FROM metrics WHERE ts < ?", (_old,))
                    c.execute("DELETE FROM gpu WHERE ts < ?", (_old,))
                    c.execute("DELETE FROM farm WHERE ts < ?", (_old,))
            self._unsaved.clear()
            self.error = problem
        if self.balance_fn:
            b = self.balance_fn()
            if b:
                self.record_balance(*b)

    def _ai_loop(self):
        """Reads new miner log lines once a second, so every AI request is timed to about 1 s."""
        while True:
            try:
                self.poll_ai_requests()
            except Exception as e:
                self.error = f"AI log: {type(e).__name__}: {e}"
            time.sleep(1)

    def poll_ai_requests(self):
        """Writes every completed AI inference from the miner log into ai_req (time only, never any content).
        Reads only the new part of the log each time; on the first run it back-fills lines that carry their own time."""
        path = sources.miner_log_file
        if not path or not os.path.exists(path):
            return
        size = os.path.getsize(path)
        first = self._ai_pos is None or self._ai_pos[0] != path or size < self._ai_pos[1]  # new file or log restarted
        start = max(0, size - LOG_TAIL_BYTES) if first else self._ai_pos[1]
        if start >= size:
            self._ai_pos = (path, size)
            return
        with open(path, "rb") as fh:
            fh.seek(start)
            data = fh.read(size - start)
        end = start + data.rfind(b"\n") + 1          # only complete lines; the rest is read next time
        if end <= start:
            return
        rows, now, pos, seen, jobs = [], time.time(), start, {}, []
        for raw in data[:end - start].split(b"\n"):
            line = raw.decode("utf-8", errors="ignore")
            if not first or RE_ANY_TS.search(line):   # back-filled lines without their own time cannot be timed
                jobs += self.ai_track.feed(line, now)
            if RE_COMPLETE.search(line):
                tm = RE_ANY_TS.search(line)
                ts = None
                if tm:
                    try:
                        ts = datetime.strptime(tm.group(1).replace("T", " "), "%Y-%m-%d %H:%M:%S").timestamp()
                    except ValueError:
                        ts = None
                if ts is not None:   # line has its own time -> same key every time it is seen
                    n = seen[line] = seen.get(line, -1) + 1   # two identical lines in the same second still count twice
                    rows.append((hashlib.sha1(f"{line}#{n}".encode()).hexdigest(), ts))
                elif not first:      # no time in the line: only count lines that are really new
                    rows.append((hashlib.sha1(f"{path}|{size}|{pos}|{line}".encode()).hexdigest(), now))
            pos += len(raw) + 1
        self._ai_pos = (path, end)
        jobs += self.ai_track.expire(now)
        if rows or jobs:
            with self._conn() as c:
                c.executemany("INSERT OR IGNORE INTO ai_req (k, ts) VALUES (?, ?)", rows)
                c.executemany("INSERT OR IGNORE INTO ai_job (k, t_end, mode, kind, rid, t_seen, t_start, t_done, t_sent, max_tokens, retries, outcome) "
                              "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                              [(hashlib.sha1(f"{j['mode']}|{j['kind']}|{j['rid']}|{j['t_seen']:.3f}".encode()).hexdigest(), j["t_end"],
                                j["mode"], j["kind"], j["rid"], j["t_seen"], j["t_start"], j["t_done"], j["t_sent"],
                                j["max_tokens"], j["retries"], j["outcome"]) for j in jobs])
                c.execute("DELETE FROM ai_req WHERE ts < ?", (now - 90 * 86400,))
                c.execute("DELETE FROM ai_job WHERE t_end < ?", (now - 90 * 86400,))

    def ai_jobs(self, secs=86400, limit=None):
        """Finished AI requests of the last `secs` seconds, newest first (dicts like InferenceTracker's)."""
        cols = ("mode", "kind", "rid", "t_seen", "t_start", "t_done", "t_sent", "max_tokens", "retries", "outcome", "t_end")
        try:
            with self._conn() as c:
                rows = c.execute(f"SELECT {', '.join(cols)} FROM ai_job WHERE t_end >= ? ORDER BY t_end DESC"
                                 + (f" LIMIT {int(limit)}" if limit else ""), (time.time() - secs,)).fetchall()
        except Exception:
            return []
        return [dict(zip(cols, r)) for r in rows]

    def ai_timing(self, secs=86400):
        """Summary of request timing for the dashboard, plus the request on the GPU right now."""
        s = ai_summarize(self.ai_jobs(secs), window=secs)
        s["active"] = self.ai_track.active()
        return s

    def gw_record(self, tier, secs, cost_sompi, ok, code):
        """One request the Sentinel sent through the keryx-gateway (Ask tab): time, tier, answer time, cost. No text."""
        try:
            with self._conn() as c:
                c.execute("INSERT INTO gw_req (ts, tier, secs, cost_sompi, ok, code) VALUES (?,?,?,?,?,?)",
                          (time.time(), tier, secs, cost_sompi, 1 if ok else 0, code))
                c.execute("DELETE FROM gw_req WHERE ts < ?", (time.time() - 90 * 86400,))
        except Exception as e:
            self.error = f"{type(e).__name__}: {e}"

    def gw_requests(self, secs=30 * 86400):
        try:
            with self._conn() as c:
                rows = c.execute("SELECT ts, tier, secs, cost_sompi, ok, code FROM gw_req WHERE ts >= ? ORDER BY ts DESC",
                                 (time.time() - secs,)).fetchall()
        except Exception:
            return []
        return [dict(zip(("ts", "tier", "secs", "cost_sompi", "ok", "code"), r)) for r in rows]

    def ai_stats(self):
        """Recorded AI requests: counts for 1 h / 24 h / 7 d, time of the last one, and 24 hourly buckets."""
        now = time.time()
        try:
            with self._conn() as c:
                rows = [r[0] for r in c.execute("SELECT ts FROM ai_req WHERE ts >= ? ORDER BY ts", (now - 7 * 86400,))]
                last = c.execute("SELECT MAX(ts) FROM ai_req").fetchone()[0]
        except Exception:
            return None
        hours = [0] * 24
        for t in rows:
            age = now - t
            if 0 <= age < 86400:
                hours[23 - int(age // 3600)] += 1
        return {"h1": sum(1 for t in rows if now - t < 3600), "h24": sum(hours), "d7": len(rows),
                "last": last, "hours": hours}

    def record_balance(self, address: str, krx: float):
        """Stores a balance point when it changed (or every 10 min as a heartbeat)."""
        if not address or krx is None:
            return
        key, now = addr_key(address), time.time()
        with self._lock:
            last = self._last_bal.get(key)
            if last and abs(last[1] - krx) < 1e-9 and now - last[0] < 600:
                return
            self._last_bal[key] = (now, krx)
        try:
            with self._conn() as c:
                c.execute("INSERT INTO balance VALUES (?,?,?)", (now, key, float(krx)))
                c.execute("DELETE FROM balance WHERE ts < ?", (now - 90 * 86400,))
        except Exception as e:
            self.error = f"{type(e).__name__}: {e}"

    def record_tiers(self, share, reserve):
        """Block share per tier (24 h, from sources.fetch_tier_share) and state of the tier reserve, kept for 90 days."""
        if not share and not reserve:
            return
        now = time.time()
        try:
            with self._conn() as c:
                c.execute("INSERT OR REPLACE INTO tiers VALUES (?,?,?,?)", (now, json.dumps(share) if share else None,
                          reserve["krx"] if reserve else None, reserve["need"] if reserve else None))
                c.execute("DELETE FROM tiers WHERE ts < ?", (now - 90 * 86400,))
        except Exception as e:
            self.error = f"{type(e).__name__}: {e}"

    FACTORS = ("mhs", "net", "price", "subsidy", "fee", "paid", "holder")

    def record_factors(self, values: dict, tier):
        """Everything the expected earnings depend on, so a change can be explained later. Kept for 90 days."""
        now = time.time()
        try:
            with self._conn() as c:
                c.execute("INSERT OR REPLACE INTO factors VALUES (?,?,?,?,?,?,?,?,?)", (now, *(values.get(k) for k in self.FACTORS), tier))
                c.execute("DELETE FROM factors WHERE ts < ?", (now - 90 * 86400,))
        except Exception as e:
            self.error = f"{type(e).__name__}: {e}"

    def factors(self, seconds: int, offset: int = 0):
        """Averages of the factors for [now-offset-seconds, now-offset] plus n, the number of records. None without any."""
        end = time.time() - offset
        try:
            with self._conn() as c:
                r = c.execute(f"SELECT COUNT(*), {', '.join(f'AVG({k})' for k in self.FACTORS)} FROM factors WHERE ts >= ? AND ts < ?",
                              (end - seconds, end)).fetchone()
                tier = c.execute("SELECT tier FROM factors WHERE ts >= ? AND ts < ? AND tier IS NOT NULL ORDER BY ts DESC LIMIT 1", (end - seconds, end)).fetchone()
        except Exception:
            return None
        return {"n": r[0], **dict(zip(self.FACTORS, r[1:])), "tier": tier and tier[0]} if r[0] else None

    def record_expect(self, address: str, krx_day: float):
        """Stores the expected KRX per day at most every 5 minutes (for the luck view: expected vs. received)."""
        if not address or krx_day is None or krx_day < 0:
            return
        key, now = addr_key(address), time.time()
        with self._lock:
            if now - getattr(self, "_last_expect", 0.0) < 300:
                return
            self._last_expect = now
        try:
            with self._conn() as c:
                c.execute("INSERT OR REPLACE INTO expect VALUES (?,?,?)", (now, key, float(krx_day)))
                c.execute("DELETE FROM expect WHERE ts < ?", (now - 90 * 86400,))
        except Exception as e:
            self.error = f"{type(e).__name__}: {e}"

    def expected_krx(self, address: str, seconds: int):
        """(expected KRX, seconds) from the first stored sample in the last `seconds` until now: the average expected
        rate times that time (the rig is assumed to mine while the Sentinel is closed). None without samples."""
        now = time.time()
        try:
            with self._conn() as c:
                r = c.execute("SELECT MIN(ts), AVG(krx_day), COUNT(*) FROM expect WHERE addr = ? AND ts >= ?",
                              (addr_key(address), now - seconds)).fetchone()
        except Exception:
            return None
        if not r or not r[2]:
            return None
        secs = now - r[0]
        return r[1] * secs / 86400, secs

    def wallet_stats(self, address: str, seconds: int):
        """Real balance change over the last `seconds`. Returns dict or None if there is no history yet.
        change = latest - balance at window start; received = sum of all increases (includes any incoming transfer)."""
        try:
            with self._conn() as c:
                rows = c.execute("SELECT ts, krx FROM balance WHERE addr = ? AND ts >= ? ORDER BY ts",
                                 (addr_key(address), time.time() - seconds - 86400 * 7)).fetchall()
        except Exception:
            return None
        if len(rows) < 1:
            return None
        start = time.time() - seconds
        before = [r for r in rows if r[0] <= start]
        base = before[-1] if before else rows[0]
        window = [r for r in rows if r[0] >= base[0]]
        received = sum(max(b[1] - a[1], 0.0) for a, b in zip(window, window[1:]))
        return {"since": base[0], "full": bool(before), "start": base[1], "now": rows[-1][1],
                "change": rows[-1][1] - base[1], "received": received, "points": len(window)}

    def averages(self, seconds: int, offset: int = 0):
        """(avg MH/s, avg power W, number of samples) for [now-offset-seconds, now-offset]. Power ignores samples without a reading."""
        end = time.time() - offset
        try:
            with self._conn() as c:
                r = c.execute("SELECT AVG(mhs), AVG(CASE WHEN power > 0 THEN power END), COUNT(*) FROM metrics WHERE ts >= ? AND ts < ?",
                              (end - seconds, end)).fetchone()
        except Exception:
            return None, None, 0
        return r[0], r[1], r[2] or 0

    def series(self, seconds: int, maxpts: int = 120):
        try:
            with self._conn() as c:
                rows = c.execute("SELECT ts,temp,vram,ram,bpm,mhs,COALESCE(power,0) FROM metrics WHERE ts >= ? ORDER BY ts",
                                 (time.time() - seconds,)).fetchall()
        except Exception:
            return []
        if len(rows) > maxpts:  # split into equal blocks, average per block
            size = len(rows) / maxpts
            rows = [tuple(sum(col) / len(col) for col in zip(*rows[int(i * size):int((i + 1) * size)]))
                    for i in range(maxpts)]
        return [{"t": datetime.fromtimestamp(r[0]), "temp": r[1], "vram": r[2], "ram": r[3], "bpm": r[4], "mhs": r[5], "power": r[6]}
                for r in rows]

    def _grid(self, rows, seconds: int, points: int):
        """rows [(ts, key, value)] -> ({key: [value per time bucket]}, [bucket start datetimes]); empty buckets repeat the last value."""
        end = time.time()
        start = end - seconds
        step = seconds / points
        sums = {}
        for ts, key, v in rows:
            b = min(int((ts - start) / step), points - 1)
            if b >= 0 and v is not None:
                s = sums.setdefault(key, [[0.0, 0] for _ in range(points)])
                s[b][0] += v
                s[b][1] += 1
        out = {}
        for key, s in sums.items():
            vals, last = [], None
            for tot, cnt in s:
                last = tot / cnt if cnt else last
                vals.append(last)
            first = next((v for v in vals if v is not None), 0.0)
            out[key] = [first if v is None else v for v in vals]
        return out, [datetime.fromtimestamp(start + step * k) for k in range(points)]

    def gpu_series(self, seconds: int, points: int = 90):
        """Per-GPU temperature and hashrate on an even time grid: ({idx: temps}, {idx: mhs}, times)."""
        try:
            with self._conn() as c:
                rows = c.execute("SELECT ts, idx, temp, mhs FROM gpu WHERE ts >= ?", (time.time() - seconds,)).fetchall()
        except Exception:
            return {}, {}, []
        if len({r[0] for r in rows}) < 2:
            return {}, {}, []
        temps, times = self._grid([(r[0], r[1], r[2] or None) for r in rows], seconds, points)
        mhs, _ = self._grid([(r[0], r[1], r[3]) for r in rows], seconds, points)
        return temps, mhs, times

    def record_farm(self, rows):
        """rows: [(rig name, MH/s or None, ok)] – one round of the farm poller."""
        try:
            t = time.time()
            with self._conn() as c:
                c.executemany("INSERT INTO farm (ts,rig,mhs,ok) VALUES (?,?,?,?)", [(t, r, m, int(ok)) for r, m, ok in rows])
        except Exception as e:
            self.error = f"{type(e).__name__}: {e}"

    def farm_series(self, seconds: int, points: int = 90):
        """Total farm hashrate on an even time grid: ([MH/s], times). A rig that did not answer counts as 0."""
        try:
            with self._conn() as c:
                rows = c.execute("SELECT ts, SUM(CASE WHEN ok THEN COALESCE(mhs,0) ELSE 0 END) FROM farm WHERE ts >= ? GROUP BY ts",
                                 (time.time() - seconds,)).fetchall()
        except Exception:
            return [], []
        if len(rows) < 2:
            return [], []
        g, times = self._grid([(r[0], "all", r[1]) for r in rows], seconds, points)
        return g.get("all", []), times

    def balance_series(self, address: str, seconds: int, points: int = 96):
        """Balance over time as a step curve on an even time grid: [(datetime, krx)]. Empty if fewer than 2 data points."""
        try:
            with self._conn() as c:
                rows = c.execute("SELECT ts, krx FROM balance WHERE addr = ? AND ts >= ? ORDER BY ts",
                                 (addr_key(address), time.time() - seconds - 86400)).fetchall()
        except Exception:
            return []
        if len(rows) < 2:
            return []
        end = time.time()
        start = max(end - seconds, rows[0][0])
        out, j = [], 0
        for k in range(points):
            t = start + (end - start) * k / (points - 1)
            while j + 1 < len(rows) and rows[j + 1][0] <= t:
                j += 1
            out.append((datetime.fromtimestamp(t), rows[j][1]))
        return out


# --- 6d. WEBHOOK ALERTS (background thread, works without an open browser) ---
class Alerter:
    """Sends alerts (Discord/Slack webhook, push to the phone via ntfy, e-mail) when a problem starts, repeats it hourly while it lasts, and says when it is fixed.
    A problem must be seen twice in a row (~1 min) before it is reported, so short glitches do not spam you."""
    CHECK_SEK = 30
    REPEAT_SEK = 3600
    GRACE_SEK = 90                 # after start: give node/miner time to show up

    def __init__(self, state_fn, rec):
        self.state_fn = state_fn   # () -> (node_fresh, gpu_temp, have_gpu, own_node)
        self.rec = rec
        self.url = ""
        self.drop_pct = 30.0
        self.drop_on = True
        self.last_error = ""
        self.last_sent = 0.0
        self._seen = {}            # key -> consecutive checks
        self._active = {}          # key -> time of last message
        self._t0 = time.time()
        self.gpu_fn = None         # () -> merged GPU list (per-card alerts)
        self.farm = None           # FarmPoller (rig alerts)
        self.ntfy = ("", "", "")   # (server, topic, token)
        self.mail = {}
        self._ev_sent = set()      # watchdog events of paired rigs that were already reported
        threading.Thread(target=self._loop, daemon=True).start()

    def configure(self, url: str, drop_on: bool, drop_pct: float, ntfy=("", "", ""), mail=None):
        self.url, self.drop_on, self.drop_pct = (url or "").strip(), bool(drop_on), float(drop_pct)
        self.ntfy, self.mail = tuple(ntfy), dict(mail or {})

    def channels(self):
        """Names of the alert channels that are set up."""
        from sentinel import notify
        out = []
        if self.valid_url(self.url):
            out.append("webhook")
        if notify.ntfy_ok(self.ntfy[0], self.ntfy[1]):
            out.append("push")
        if notify.mail_ok(self.mail):
            out.append("e-mail")
        return out

    @staticmethod
    def valid_url(url: str) -> bool:
        return url.startswith("https://") and len(url) > 20

    def send(self, text: str, urgent: bool = True) -> str:
        """Sends to every channel that is set up. Returns "" if at least one worked, otherwise the error texts."""
        from sentinel import notify
        chans = self.channels() if hasattr(self, "ntfy") else (["webhook"] if self.valid_url(self.url) else [])
        if not chans:
            return T("No alert channel set up.")
        errs, ok = [], False
        for ch in chans:
            if ch == "webhook":
                e = self._send_webhook(text)
            elif ch == "push":
                e = notify.send_ntfy(self.ntfy[0], self.ntfy[1], "Keryx Sentinel", text, urgent=urgent, token=self.ntfy[2])
            else:
                e = notify.send_mail(self.mail, "Keryx Sentinel: " + text[:80], text)
            ok = ok or not e
            if e:
                errs.append(e)
        if ok:
            self.last_sent = time.time()
        return "" if ok else "; ".join(errs)

    def _send_webhook(self, text: str) -> str:
        if not self.valid_url(self.url):
            return T("Webhook URL must start with https://")
        try:
            body = json.dumps({"content": text, "text": text}).encode()   # Discord reads content, Slack reads text
            req = urllib.request.Request(self.url, data=body, method="POST",
                                         headers={"Content-Type": "application/json", "User-Agent": "KeryxSentinel"})
            urllib.request.urlopen(req, timeout=8).read()
            self.last_sent = time.time()
            return ""
        except urllib.error.HTTPError as e:
            return f"webhook: HTTP {e.code}"
        except Exception as e:
            return f"webhook: {type(e).__name__}"

    def watchdog_events(self):
        """New watchdog steps of paired Mining OS rigs (miner restarted, gave up, rig rebooted), each reported once."""
        out = []
        for r in (self.farm.snapshot() if self.farm else []):
            for ev in ((r.get("control") or {}).get("watchdog") or {}).get("events") or []:
                key = f"{r['name']}:{ev.get('id')}"
                if key in self._ev_sent:
                    continue
                self._ev_sent.add(key)
                if time.time() - float(ev.get("t") or 0) < 900:      # older ones happened while this PC was off
                    out.append(T("Rig {name}: {what}", name=r["name"], what=ev.get("detail") or ev.get("kind")))
        return out

    def drop_alert(self):
        """Hashrate of the last 10 min vs. the average of the 24 h before (needs >= 3 h of baseline data)."""
        if not self.drop_on:
            return None
        base, _, nb = self.rec.averages(86400, offset=600)
        rec_, _, nr = self.rec.averages(600)
        if nb < 3 * 3600 / SAMPLE_SEK or nr < 60 or not base or base < 0.05:
            return None
        if rec_ is not None and rec_ < base * (1 - self.drop_pct / 100):
            return ("drop", T("Hashrate dropped: {now} MH/s over the last 10 min vs. {base} MH/s usual ({pct} %).",
                              now=f"{rec_:.2f}", base=f"{base:.2f}", pct=f"{(rec_ / base - 1) * 100:+.0f}"))
        return None

    def card_and_rig_items(self):
        """Per-card problems (only with 2+ cards) and farm rigs that stop answering or hashing."""
        out = []
        gl = self.gpu_fn() if self.gpu_fn else []
        if len(gl) > 1:
            tot = sum(g["mhs"] or 0 for g in gl)
            for g in gl:
                name = f'GPU {g["index"]} ({short_gpu(g["name"])})'
                if (g.get("temp") or 0) >= GPU_HOT:
                    out.append((f"hot:{g['index']}", T("{gpu} very hot: {t} °C.", gpu=name, t=f'{g["temp"]:.0f}')))
                if g.get("mhs") is not None and g["mhs"] <= 0 and tot > 0:
                    out.append((f"gpu:{g['index']}", T("{gpu} delivers no hashrate while the other cards run.", gpu=name)))
        for r in (self.farm.snapshot() if self.farm else []):
            if r["local"]:
                continue   # this PC is covered by the miner/node alerts
            if not r["ok"]:
                out.append((f"rig:{r['name']}", T("Rig {name} is not answering ({url}).", name=r["name"],
                                                  url=T("encrypted connection") if r.get("secure") else r["url"])))
            elif r["data"] and r["data"]["total_mhs"] <= 0:
                out.append((f"rigzero:{r['name']}", T("Rig {name} reports 0 MH/s.", name=r["name"])))
        return out

    def _check(self):
        items = health_items(*self.state_fn())
        extra = self.card_and_rig_items()
        if any(k.startswith("hot:") for k, _ in extra):   # the per-card message says which card is hot
            items = [i for i in items if i[0] != "hot"]
        items += extra + watch.problems()
        keys = {k for k, _ in items}
        if "miner" not in keys:       # a stopped miner is already reported, a second "drop" message would be noise
            d = self.drop_alert()
            if d:
                items.append(d)
                keys.add("drop")
        now = time.time()
        for text in self.watchdog_events():
            self.last_error = self.send(f"🛠 Keryx Sentinel: {text}")
        for k, text in items:
            self._seen[k] = self._seen.get(k, 0) + 1
            if self._seen[k] < 2:
                continue
            if now - self._active.get(k, 0) >= self.REPEAT_SEK:
                err = self.send(f"🔴 Keryx Sentinel: {text}")
                self.last_error = err
                if not err:
                    self._active[k] = now
        for k in list(self._seen):
            if k not in keys:
                self._seen.pop(k)
                if k in self._active:
                    self._active.pop(k)
                    self.last_error = self.send("✅ Keryx Sentinel: " + T("problem resolved ({what}).", what=alert_name(k)), urgent=False)

    def _loop(self):
        while True:
            time.sleep(self.CHECK_SEK)
            try:
                if self.channels() and time.time() - self._t0 > self.GRACE_SEK:
                    self._check()
            except Exception as e:
                self.last_error = f"{type(e).__name__}"


ALERT_NAMES = {"miner": "miner running again", "node": "node running again", "hot": "GPU temperature back to normal",
               "drop": "hashrate back to normal", "watch": "Guardian Watch: this warning is over"}


def tier_news(tier, reserve, growing: list, told: dict):
    """Big changes that concern the miner's own tier, each told once: (texts, what was told). `reserve` comes from
    sources.fetch_tier_reserve, `growing` from calc.growing_tiers; None means unknown, then nothing changes."""
    texts, told = [], dict(told)
    if not tier:
        return texts, told
    reward = TIER_INFO[tier][4]
    if reward <= 100:
        told.pop("reserve", None)
    elif reserve:
        if reserve["fill"] < 1 and not told.get("reserve"):
            told["reserve"] = True
            texts.append("📉 " + T("The tier reserve is low: {t} now gets only about {p} % instead of {r} % tier reward. The reserve holds {k} KRX, the full bonus needs {n} KRX.",
                                  t=tier, p=f"{min(reward, 100) + (reward - 100) * reserve['fill']:.0f}", r=reward, k=f"{reserve['krx']:.0f}", n=f"{reserve['need']:.0f}"))
        elif told.get("reserve") and reserve["krx"] >= 1.2 * reserve["need"]:      # not at the line itself, or it would flip all the time
            told.pop("reserve")
            texts.append("✅ " + T("The tier reserve pays {t} the full bonus again ({r} %).", t=tier, r=reward))
    if growing is not None:
        mine = next((g for g in growing if g["tier"] == tier), None)
        if mine and told.get("growing") != tier:
            told["growing"] = tier
            texts.append("📈 " + T("Your tier {t} is filling up: {d} % of all blocks in the last 24 h, {w} % on average over 7 days. If these are new cards, everybody finds fewer blocks.",
                                  t=tier, d=f"{mine['day']:.0f}", w=f"{mine['week']:.0f}"))
        elif not mine:
            told.pop("growing", None)
    return texts, told


def alert_name(k: str) -> str:
    kind, _, who = k.partition(":")
    if who and kind == "hot":
        return T("GPU {i} temperature back to normal", i=who)
    if kind == "watch":
        return T(ALERT_NAMES["watch"])
    if kind == "gpu":
        return T("GPU {i} hashing again", i=who)
    if kind == "rig":
        return T("rig {name} answering again", name=who)
    if kind == "rigzero":
        return T("rig {name} hashing again", name=who)
    return T(ALERT_NAMES.get(k, k))


# --- 6e. FARM: other rigs via their miner API (polled from this PC, only the addresses you enter) ---
LOCAL_RIG = "This PC"


def parse_rigs(text: str):
    """Lines "name = address" (or just an address) -> [(name, url)]. http:// and /mmpos are added when missing."""
    rigs = []
    for line in (text or "").splitlines():
        line = line.split("#", 1)[0].strip()
        if not line:
            continue
        name, url = (p.strip() for p in line.split("=", 1)) if "=" in line else ("", line)
        if not url:
            continue
        if not re.match(r"https?://", url, re.I):
            url = "http://" + url
        try:
            u = urllib.parse.urlparse(url)
            no_port = u.port is None and u.hostname
        except ValueError:                  # a port above 65535 or a broken IPv6 address
            continue
        if no_port:   # keryx-miner's default API port
            url = url.replace(u.netloc, f"{u.netloc}:4067", 1)
        if urllib.parse.urlparse(url).path in ("", "/"):
            url = url.rstrip("/") + "/mmpos"
        name = (name or urllib.parse.urlparse(url).hostname or url)[:40]
        if name not in [r[0] for r in rigs]:
            rigs.append((name, url))
    return rigs[:64]


SECURE = "secure"   # url marker of a rig paired for farm control (asked over the encrypted, signed channel)


def farm_data(status):
    """Status of a paired Mining OS rig (keryx-control) -> the farm row format of fetch_miner_api."""
    d = parse_miner_api(status.get("stats")) if isinstance(status.get("stats"), dict) else None
    gpus = status.get("gpus") or []
    if d is None:
        d = {"per_gpu": [], "total_mhs": 0.0, "accepted": None, "invalid": None, "rejected": None, "name": "", "version": ""}
    if not d["per_gpu"] and gpus:
        d["per_gpu"] = [{"busid": g.get("index"), "mhs": None, "temp": g.get("temp"), "fan": g.get("fan")} for g in gpus]
    d["version"] = d.get("version") or str((status.get("miner") or {}).get("version") or "")
    return d


class FarmPoller:
    """Asks every rig's miner API every 15 s (in parallel) and stores the farm hashrate once a minute.
    Rigs paired for farm control are asked over their encrypted, signed channel instead (sentinel.control)."""
    POLL_SEK = 15
    RECORD_SEK = 60

    def __init__(self, rec, local_fn):
        self.rec, self.local_fn = rec, local_fn
        self.rigs, self.include_local, self.secure = [], True, []
        self.state = {}
        self.lock = threading.Lock()
        self._last_rec = 0.0
        self._wake = threading.Event()
        threading.Thread(target=self._loop, daemon=True).start()

    def configure(self, rigs, include_local: bool, secure=()):
        with self.lock:
            self.secure = [n for n in secure]
            self.rigs = [(n, u) for n, u in rigs if n not in self.secure]
            self.include_local = bool(include_local)

    def _poll(self, job):
        name, url, local = job
        status, err = None, ""
        try:
            if url == SECURE:
                from sentinel import control
                status = control.call(name, "status", timeout=10)
                data = farm_data(status)
            else:
                data = self.local_fn() if local else fetch_miner_api(url)
        except Exception as e:
            data, err = None, str(e)
        with self.lock:
            s = self.state.setdefault(name, {"name": name, "data": None, "last_ok": None})
            s["control"], s["error"] = status if status is not None else s.get("control"), err
        return name, url, local, data

    def _loop(self):
        time.sleep(3)   # configure() comes first
        while True:
            try:
                with self.lock:
                    jobs = (([(LOCAL_RIG, "", True)] if self.include_local else []) + [(n, u, False) for n, u in self.rigs]
                            + [(n, SECURE, False) for n in self.secure])
                if jobs:
                    with ThreadPoolExecutor(max_workers=min(16, len(jobs))) as ex:
                        res = list(ex.map(self._poll, jobs))
                    now = time.time()
                    with self.lock:
                        names = {j[0] for j in jobs}
                        for n in [n for n in self.state if n not in names]:
                            self.state.pop(n)
                        for name, url, local, data in res:
                            s = self.state.setdefault(name, {"name": name, "data": None, "last_ok": None})
                            s.update(url=url, local=local, ok=data is not None, secure=url == SECURE)
                            if data is not None:
                                s["data"], s["last_ok"] = data, now
                    if now - self._last_rec >= self.RECORD_SEK:
                        self._last_rec = now
                        self.rec.record_farm([(n, d["total_mhs"] if d else None, d is not None) for n, _, _, d in res])
            except Exception:
                pass
            self._wake.wait(self.POLL_SEK)
            self._wake.clear()

    def poll_now(self):
        """Ask all rigs again right away (after a command), instead of waiting for the next round."""
        self._wake.set()

    def snapshot(self):
        with self.lock:
            order = ([LOCAL_RIG] if self.include_local else []) + [n for n, _ in self.rigs] + list(self.secure)
            return [dict(self.state[n]) for n in order if n in self.state]



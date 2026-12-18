"""Timing of every AI request the miner answers, read from the miner log.

The official keryx-miner writes its plain log (keryx-miner.log) without a time stamp per line, so the Sentinel
stamps each line itself the moment it appears (the log is read once a second, so times are exact to about 1 s).
Lines that do carry their own time (other builds, or a log captured with time stamps) keep that time.

One request goes through these steps; each one is a log line of keryx-miner (src/client/grpc.rs, stratum.rs):

  solo (node, gRPC)                                   pool (stratum)
  ---------------------------------------------       ----------------------------------------------
  queued AiRequest id=X            -> seen            Inference task [X]: PoW suspended   -> seen
  spawning LLM inference (max_tokens=N) -> start      Inference [X]: starting LLM inference -> start
  inference complete, request_hash=…  -> done         Inference [X]: inference complete, IPFS CID=… -> done = sent
  AiResponse accepted by the mempool  -> sent
  challenge received … spawning inference -> audit start, sending challenge response -> audit done

The miner answers one request at a time, so a "spawning" line belongs to the oldest queued request and a
"complete" line to the request on the GPU. Only times, the short request id and max_tokens are kept – never a prompt
or an answer (the log does not contain them anyway).
"""
import calendar
import re
import time

RE_ANY_TS = re.compile(r"(\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2})(?:\.\d+)?(Z)?")
# completed inference, any build: "Inference: inference complete", "Inference [id]: inference complete", "OPoI: inference complete"
RE_COMPLETE = re.compile(r"(?:OPoI|Inference)(?: \[[^\]]*\])?: inference complete")

_S_QUEUED = re.compile(r"Inference: (?:queued AiRequest|resuming request) id=(\S+)")
_S_SPAWN = re.compile(r"Inference: spawning LLM inference \(max_tokens=(\d+)")
_S_DONE = re.compile(r"Inference: inference complete")
_S_NORESULT = re.compile(r"Inference: inference (?:returned|produced) no result")
_S_PUBLISHED = re.compile(r"Inference: (?:response published as CID|uploading response CID=)")
_S_SENT = re.compile(r"Inference: (?:AiResponse accepted by the mempool|AiResponse already known to the node|response \S+ sent again and admitted)")
_S_SEND_FAIL = re.compile(r"Inference: (?:IPFS upload failed|giving up on AiResponse|sealed answer of .* skipped|publish task dropped)")
_S_DROPPED = re.compile(r"Inference: request id=(\S+) (?:still failing after .* dropped|not retried)")
_S_RETRY = re.compile(r"Inference: request id=(\S+) retried in")
_S_GONE = re.compile(r"Inference: request id=(\S+) (?:no longer awaited|already answered)")
_S_CH_START = re.compile(r"Inference: challenge received model=")
_S_CH_SENT = re.compile(r"Inference: sending challenge response")
_S_CH_FAIL = re.compile(r"Inference: challenge inference (?:failed|task dropped)")

_P_SEEN = re.compile(r"Inference task \[([^\]]+)\]: PoW suspended")
_P_START = re.compile(r"Inference \[([^\]]+)\]: starting LLM inference \(max_tokens=(\d+)")
_P_DONE = re.compile(r"Inference \[([^\]]+)\]: inference complete")
_P_FAIL = re.compile(r"Inference \[([^\]]+)\]: (?:inference returned empty text|IPFS upload failed|response CID .* unreadable|model not ready)")

STALE_SEC = 15 * 60       # a request with no further line for this long is closed as "unknown"


def line_time(line: str):
    """The line's own time stamp as epoch seconds, or None."""
    m = RE_ANY_TS.search(line)
    if not m:
        return None
    try:
        t = time.strptime(m.group(1).replace("T", " "), "%Y-%m-%d %H:%M:%S")
        # "…Z" is UTC: env_logger writes it that way when the miner's output goes to a file (Mining OS rigs)
        return calendar.timegm(t) if m.group(2) else time.mktime(t)
    except ValueError:
        return None


def _job(mode, kind, rid, ts):
    return {"mode": mode, "kind": kind, "rid": (rid or "")[:16], "t_seen": ts, "t_start": None, "t_done": None,
            "t_sent": None, "max_tokens": None, "retries": 0, "outcome": "pending"}


class InferenceTracker:
    """Feeds miner log lines in order; returns finished requests. Pure state machine, no I/O (tested on its own)."""

    def __init__(self):
        self.queue = []         # solo: requests seen, not yet on the GPU (oldest first)
        self.gpu = None         # solo: the request on the GPU
        self.publishing = []    # solo: computed, waiting for the network to accept the answer
        self.pool = {}          # pool: id -> job

    def _close(self, job, outcome, ts, out):
        job["outcome"] = outcome
        if outcome == "ok" and job["t_sent"] is None:
            job["t_sent"] = ts
        job["t_end"] = ts
        out.append(job)

    def feed(self, line: str, ts: float):
        """Processes one line read at time ts (or carrying its own time). Returns a list of finished jobs."""
        if "nference" not in line and "OPoI" not in line:
            return self.expire(ts)
        ts = line_time(line) or ts
        out = []
        # --- pool (stratum): every line carries the request id ---
        m = _P_SEEN.search(line)
        if m:
            self.pool[m.group(1)] = _job("pool", "request", m.group(1), ts)
            return out
        m = _P_START.search(line)
        if m:
            j = self.pool.setdefault(m.group(1), _job("pool", "request", m.group(1), ts))
            j["t_start"], j["max_tokens"] = ts, int(m.group(2))
            return out
        m = _P_DONE.search(line)
        if m:
            j = self.pool.pop(m.group(1), None) or _job("pool", "request", m.group(1), ts)
            j["t_done"] = ts
            self._close(j, "ok", ts, out)
            return out
        m = _P_FAIL.search(line)
        if m:
            j = self.pool.pop(m.group(1), None)
            if j:
                j["t_done"] = j["t_done"] or ts
                self._close(j, "failed", ts, out)
            return out
        # --- solo (gRPC to the own node) ---
        m = _S_QUEUED.search(line)
        if m:
            rid = m.group(1)
            if not any(j["rid"] == rid[:16] for j in self.queue):
                self.queue.append(_job("solo", "request", rid, ts))
            return out
        m = _S_SPAWN.search(line)
        if m:
            if self.gpu:   # the previous one never reported back
                self._close(self.gpu, "unknown", ts, out)
            self.gpu = self.queue.pop(0) if self.queue else _job("solo", "request", "", ts)
            self.gpu["t_start"], self.gpu["max_tokens"] = ts, int(m.group(1))
            return out
        if _S_CH_START.search(line):
            if self.gpu:
                self._close(self.gpu, "unknown", ts, out)
            self.gpu = _job("solo", "audit", "", ts)
            self.gpu["t_start"] = ts
            return out
        if _S_CH_SENT.search(line):
            j = self.gpu if self.gpu and self.gpu["kind"] == "audit" else _job("solo", "audit", "", ts)
            self.gpu = None if j is self.gpu else self.gpu
            j["t_done"] = ts
            self._close(j, "ok", ts, out)
            return out
        if _S_CH_FAIL.search(line):
            if self.gpu and self.gpu["kind"] == "audit":
                self.gpu["t_done"] = ts
                self._close(self.gpu, "failed", ts, out)
                self.gpu = None
            return out
        if _S_NORESULT.search(line):
            if self.gpu:
                self.gpu["t_done"] = ts
                self._close(self.gpu, "failed", ts, out)
                self.gpu = None
            return out
        if _S_DONE.search(line):
            j, self.gpu = (self.gpu or _job("solo", "request", "", ts)), None
            j["t_done"] = ts
            self.publishing.append(j)
            return out
        if "OPoI: inference complete" in line:     # Suprnova fork: only the end is logged
            j = _job("supr", "request", "", ts)
            j["t_done"] = ts
            self._close(j, "ok", ts, out)
            return out
        if _S_PUBLISHED.search(line):
            return out
        if _S_SENT.search(line):
            if self.publishing:
                j = self.publishing.pop(0)
                j["t_sent"] = ts
                self._close(j, "ok", ts, out)
            return out
        if _S_SEND_FAIL.search(line):
            if self.publishing:
                self._close(self.publishing.pop(0), "failed", ts, out)
            return out
        m = _S_DROPPED.search(line)
        if m:
            for j in list(self.queue):
                if j["rid"] == m.group(1)[:16]:
                    self.queue.remove(j)
                    self._close(j, "failed", ts, out)
            return out
        m = _S_RETRY.search(line)
        if m:
            for j in self.queue + ([self.gpu] if self.gpu else []):
                if j["rid"] == m.group(1)[:16]:
                    j["retries"] += 1
            return out
        m = _S_GONE.search(line)
        if m:   # someone else answered or the request ended: not ours to time
            self.queue = [j for j in self.queue if j["rid"] != m.group(1)[:16]]
            return out
        return out + self.expire(ts)

    def expire(self, now: float):
        """Closes requests that have waited far too long for their next line."""
        out = []
        last = lambda j: max(t for t in (j["t_seen"], j["t_start"], j["t_done"]) if t is not None)  # noqa: E731
        for j in [j for j in self.queue if now - last(j) > 3600]:
            self.queue.remove(j)
        if self.gpu and now - last(self.gpu) > STALE_SEC:
            self._close(self.gpu, "unknown", now, out)
            self.gpu = None
        for j in [j for j in self.publishing if now - last(j) > STALE_SEC]:
            self.publishing.remove(j)
            self._close(j, "unknown", now, out)
        for k in [k for k, j in self.pool.items() if now - last(j) > STALE_SEC]:
            self._close(self.pool.pop(k), "unknown", now, out)
        return out

    def active(self, now=None):
        """The request on the GPU right now (solo or pool), or None. Ignores one that has gone silent."""
        now = now or time.time()
        running = ([self.gpu] if self.gpu else []) + [j for j in self.pool.values() if j["t_start"]]
        running = [j for j in running if now - (j["t_start"] or j["t_seen"]) <= STALE_SEC]
        return running[-1] if running else None


def durations(j):
    """wait (seen -> GPU start), gpu (start -> done), send (done -> accepted), total (seen -> accepted) in seconds."""
    d = lambda a, b: (j[b] - j[a]) if j.get(a) is not None and j.get(b) is not None and j[b] >= j[a] else None  # noqa: E731
    if j.get("kind") == "audit":   # an audit answer goes straight back to the node: one step
        return {"wait": None, "gpu": d("t_start", "t_done"), "send": None, "total": d("t_start", "t_done")}
    return {"wait": d("t_seen", "t_start"), "gpu": d("t_start", "t_done"), "send": d("t_done", "t_sent"),
            "total": d("t_seen", "t_sent") if j.get("t_sent") is not None else d("t_seen", "t_done")}


def summarize(jobs, now=None, window=86400):
    """Numbers for the dashboard from finished jobs (dicts as stored). Requests only; audits are counted apart."""
    now = now or time.time()
    win = [j for j in jobs if (j.get("t_end") or j.get("t_done") or j["t_seen"]) >= now - window]
    req = [j for j in win if j["kind"] == "request"]
    ok = [j for j in req if j["outcome"] == "ok"]
    dur = [durations(j) for j in ok]

    def stats(key):
        v = sorted(x[key] for x in dur if x[key] is not None)
        if not v:
            return None
        mid = len(v) // 2
        return {"avg": sum(v) / len(v), "med": v[mid] if len(v) % 2 else (v[mid - 1] + v[mid]) / 2,
                "min": v[0], "max": v[-1], "n": len(v)}
    gpu_busy = sum(durations(j)["gpu"] or 0 for j in win)
    return {"requests": len(req), "ok": len(ok), "failed": sum(1 for j in req if j["outcome"] == "failed"),
            "unknown": sum(1 for j in req if j["outcome"] == "unknown"),
            "audits": sum(1 for j in win if j["kind"] == "audit"),
            "audits_ok": sum(1 for j in win if j["kind"] == "audit" and j["outcome"] == "ok"),
            "wait": stats("wait"), "gpu": stats("gpu"), "send": stats("send"), "total": stats("total"),
            "gpu_busy_s": gpu_busy, "gpu_busy_pct": gpu_busy / window * 100}

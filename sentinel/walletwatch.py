# Keryx Node Sentinel – Copyright (c) 2026 raran88 – GPL-3.0-only (see LICENSE)
"""Wallet guard: notices when KRX leave your wallet, and helps if that was not you.

It looks at the balance once a minute (your own node, or the public explorer if you allow that lookup) and reads from the
public explorer where the coins went. It never sees a secret word or a private key, and it cannot stop or bring back coins.

If you press "That was not me", it writes a letter for an exchange. Only if you confirm once more, it also sends a report
to the Chain Review Guardian of raran88, which follows the coins and answers with where they went. The report holds the
addresses, the amounts and the transactions and nothing else. It is sealed, so that only the Guardian can read it, and goes
over a public notice board (ntfy). The answer comes back the same way, sealed with a key that only this PC and the Guardian know.
Without that press nothing about your wallet is sent there."""
import base64
import json
import logging
import os
import re
import secrets
import threading
import time
import urllib.request
import zlib

from sentinel import core
from sentinel.core import T

log = logging.getLogger("sentinel.wallet")
FILE = os.path.join(core.HOME_DIR, "wallet_watch.json")
API = os.getenv("KERYX_EXPLORER_API", "https://keryx-labs.com/api/v1").rstrip("/")
BOARD, TOPIC = "https://ntfy.sh", "raran88-guardian-thefts"
# public keys (hex) of the Guardians that can read a report. Empty: no report can be sent. First the server, then the spare
GUARDIANS = ("786ee09f1a05849b6be55480529724bc30dbff727b045f3eebdb16cd4f2c64c4", "56436c1333f7c7efd0ed01cf3863f5581bd90ee716a8608c93c848984039753d")
LETTER, ANSWER = b"keryx-guardian/theft-report/v1\0", b"keryx-guardian/theft-answer/v1\0"

EVERY, SURE = 60, 10                   # seconds between two looks / before a drop is believed
MIN_KRX, REPORT_KRX = 25, 1000         # smaller amounts give no warning / no report (the setting changes the first one)
TOGETHER = 1800                        # transfers this close together are one event
MARGIN = 600                           # so much older than the last look a transfer may be
PAGES, PAYS, LOOKS = 25, 10, 10        # pages of the history, transfers of one event, tries to find out where the coins went
KEPT, OLD = 30, 30 * 86400             # events that stay in the file, and for how long
ASK_FAST, ASK_SLOW, ASK_END = 60, 600, 8 * 86400       # how often the answer is looked for: first hour, later, at the end
AGAIN = 900                            # seconds between two reports about the same event
ADDRESS, TX = re.compile(r"keryx:[a-z0-9]{61,63}"), re.compile(r"[0-9a-f]{64}")
STOPS = ("", "named", "mixed", "far", "unseen")


def _open(url: str, body: bytes | None = None, limit: int = 1_000_000, headers: dict | None = None) -> bytes:
    req = urllib.request.Request(url, data=body, headers={"User-Agent": "KeryxSentinel", "Accept": "application/json", "Content-Type": "text/plain", **(headers or {})})
    with urllib.request.urlopen(req, timeout=10) as r:
        raw = r.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("answer too large")
    return raw


def valid(address: str) -> bool:
    return bool(ADDRESS.fullmatch(address))


# --- sealing ---
def _x25519(ed: bytes) -> bytes:
    """The key for letters that belongs to a signing key (the usual way from Edwards to Montgomery form)."""
    p = 2 ** 255 - 19
    y = int.from_bytes(ed, "little") & (2 ** 255 - 1)
    return ((1 + y) * pow(1 - y, -1, p) % p).to_bytes(32, "little")


def seal(text: bytes, guardians) -> dict:
    """A letter that only these Guardians can open: a fresh X25519 key for each letter, HKDF-SHA256, AES-256-GCM."""
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey, X25519PublicKey
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    from cryptography.hazmat.primitives.kdf.hkdf import HKDF
    mine, key, to = X25519PrivateKey.generate(), secrets.token_bytes(32), []
    eph = mine.public_key().public_bytes_raw()
    for g in guardians:
        theirs = _x25519(bytes.fromhex(g))
        lock = HKDF(hashes.SHA256(), 32, eph + theirs, LETTER).derive(mine.exchange(X25519PublicKey.from_public_bytes(theirs)))
        to.append(base64.b64encode(AESGCM(lock).encrypt(bytes(12), key, LETTER)).decode())        # each key is used once, so the nonce may be zero
    return {"v": 1, "eph": eph.hex(), "to": to, "box": base64.b64encode(AESGCM(key).encrypt(bytes(12), zlib.compress(text, 9), LETTER + eph)).decode()}


def opened(key: bytes, box: dict) -> dict:
    """What the Guardian sealed for this key, still unchecked. Raises ValueError if it does not fit."""
    from cryptography.exceptions import InvalidTag
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    try:
        z = zlib.decompressobj()
        text = z.decompress(AESGCM(key).decrypt(bytes.fromhex(box["iv"]), base64.b64decode(box["box"], validate=True), ANSWER), 65_536)
        if not z.eof:
            raise ValueError("too large")
        return json.loads(text)
    except (InvalidTag, KeyError, TypeError, ValueError, AttributeError, zlib.error, RecursionError) as e:
        raise ValueError("not a valid answer") from e


def unseal(key: bytes, box: dict) -> dict:
    """The Guardian's answer to a theft report with every field checked. Raises ValueError if anything is wrong."""
    try:
        d = opened(key, box)
        num = lambda v: v if type(v) is int and 0 <= v < 2 ** 63 else 1 / 0  # noqa: E731
        adr = lambda a: a if a == "" or valid(a) else 1 / 0  # noqa: E731
        way = [{"t": num(t), "tx": tx if tx == "" or TX.fullmatch(tx) else 1 / 0, "from": adr(source), "to": adr(to), "sompi": num(s), "hop": num(hop),
                "name": re.sub(r"[^\w .()-]", "", name)[:40], "stop": stop if stop in STOPS else 1 / 0, "left": num(left)}
               for t, tx, source, to, s, hop, name, stop, left in d["way"][:60]]
        return {"id": str(d["id"]), "time": num(d["time"]), "state": str(d["state"])[:12], "search": d["search"] is True, "gap": d["gap"] is True, "busy": d["busy"] is True,
                "more": num(d["more"]), "there": [[adr(a), num(s)] for a, s in d["there"][:5]], "way": way}
    except (KeyError, TypeError, ValueError, AttributeError, ZeroDivisionError) as e:
        raise ValueError("not a valid answer") from e


# --- the letter ---
def letter(e: dict) -> str:
    """For an exchange or a pool, in English. Only facts from the chain, and it says that it is a report."""
    utc = lambda t: time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime(t))  # noqa: E731
    krx = lambda s: f"{s / 1e8:,.2f} KRX"  # noqa: E731
    way = [w for w in (e.get("answer") or {}).get("way", ()) if w["to"]]
    ends = [w for w in way if w["stop"] in ("named", "mixed")]
    rows = ["Subject: Stolen Keryx (KRX), please check your deposits", "", "Hello,", "", "KRX were taken from my wallet without my permission.", "", f"My wallet: {e['address']}", "", "Transfers out of my wallet:"]
    for p in e["to"]:
        rows += [f"- {utc(p['t'])}: {krx(p['sompi'])} to {p['to']}", f"  transaction {p['tx']}"]
    if way:
        rows += ["", "Where the coins went from there:"]
        for w in way[:15]:
            rows += [f"- {utc(w['t'])}: {krx(w['sompi'])} to {w['to']}", f"  transaction {w['tx']}"]
    if ends:
        rows += ["", "Probable deposit addresses (the coins were collected from there together with coins of others):",
                 *(f"- {a}" for a in dict.fromkeys(w["from"] for w in ends if w["from"]))]
    rows += ["", "Could you please check whether one of these addresses belongs to an account at your service, and hold these coins until the matter is cleared up? I can file a police report and send you the case number.", "",
             "This is a report by the owner of the wallet. The owner of an address further down the line may have nothing to do with it.", "", "Thank you"]
    return "\n".join(rows)


class Watch:
    def __init__(self, tell, node=lambda: None, fetch=_open, clock=time.time, pause=time.sleep):
        """tell(text) sends an alert. node() gives the balance of the main address in KRX from the own node, or None."""
        self.tell, self.node, self.fetch, self.clock, self.pause = tell, node, fetch, clock, pause
        self.lock = threading.RLock()
        self.on, self.address, self.more, self.least = False, "", (), MIN_KRX
        self.marks, self.events, self.known = {}, [], []          # marks: "node|address" or "web|address" -> [highest balance in sompi, last look]
        self._load()

    def configure(self, on: bool, address: str, more, least: float):
        with self.lock:
            self.on, self.address, self.more, self.least = on, address, tuple(a for a in more if a != address)[:10], least

    # --- keep ---
    def _load(self):
        try:
            with open(FILE, encoding="utf-8") as f:
                d = json.load(f)
            self.marks, self.events, self.known = dict(d["marks"]), list(d["events"]), list(d["known"])
        except FileNotFoundError:
            pass
        except (OSError, ValueError, KeyError, TypeError):
            log.warning("wallet_watch.json cannot be read, the wallet guard starts afresh")

    def _save(self):
        with self.lock:
            text = json.dumps({"marks": self.marks, "events": self.events, "known": self.known}, indent=1)
        try:
            fd = os.open(FILE + ".tmp", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(text)
            os.replace(FILE + ".tmp", FILE)
        except OSError as e:
            log.warning("wallet_watch.json cannot be written: %s", type(e).__name__)

    # --- look ---
    def _get(self, path: str):
        return json.loads(self.fetch(f"{API}/{path}"))

    def _balance(self, address: str) -> tuple:
        """(where it comes from, sompi) or ("", None)."""
        own = self.node() if address == self.address else None
        if own is not None:
            return "node", round(own * 1e8)
        if core.ONLINE["wallet"]:
            try:
                s = self._get(f"addresses/{address}/balance")["balance_sompi"]
                return ("web", s) if type(s) is int and s >= 0 else ("", None)
            except (OSError, ValueError, KeyError, TypeError):
                pass
        return "", None

    def step(self):
        now = self.clock()
        if self.on:
            for address in filter(None, (self.address, *self.more)):
                self._look(address, now)
        for e in list(self.events):
            if not e["to"] and e["state"] == "new" and e["looks"] < LOOKS:
                self._find(e)
            if e.get("report") and e["state"] == "theft":
                self._listen(e, now)
        with self.lock:
            self.events = [e for e in self.events if now - e["time"] < OLD][-KEPT:]
            on = {self.address, *self.more}
            self.marks = {k: v for k, v in self.marks.items() if k.partition("|")[2] in on}
        self._save()

    def _look(self, address: str, now: float):
        source, have = self._balance(address)
        if have is None:
            return
        key, least = f"{source}|{address}", round(self.least * 1e8)
        high, seen = self.marks.get(key, (have, now))
        if high - have >= least:                               # look a second time: a node may just have been a block behind
            self.pause(SURE)
            again, second = self._balance(address)
            if again != source or second is None:
                return
            have = max(have, second)
        if high - have < least:                                # small amounts add up until they reach the limit
            self.marks[key] = [max(high, have), now]
            return
        self.marks[key] = [have, now]
        e = {"id": secrets.token_hex(8), "time": round(now), "address": address, "sompi": high - have, "to": [], "state": "new", "looks": 0, "since": round(seen), "told": False}
        self._find(e, fresh=True)

    def _own(self) -> set:
        return {self.address, *self.more, *self.known}

    def _spends(self, address: str, since: float, now: float) -> list:
        """What left the address since then: [{"tx", "t", "to", "sompi"}], without change and without transfers to own addresses."""
        rows, start = [], None
        for _ in range(PAGES):
            page = self._get(f"addresses/{address}?limit=100" + (f"&before_daa={rows[-1]['daa_score'] + 1}" if rows else ""))["transactions"]        # + 1: a transfer can lie on both sides of the cut
            new = [r for r in page if r not in rows[-100:]]
            if not new:                                        # a page can hold fewer than 100 rows although there are more
                break
            rows += new
            start = start or (page[0]["daa_score"] if page else 0)
            if page[-1]["daa_score"] < start - 10 * (now - since + MARGIN):       # ten steps of the DAA score are one second
                break
        net = {}
        for r in rows:
            n = net.setdefault(str(r["tx_id"]), [0, False])
            n[0], n[1] = n[0] + r["amount_sompi"], n[1] or r["is_spend"] is True
        told, out = {p["tx"] for e in self.events for p in e["to"]}, []
        for tx in sorted((tx for tx, (s, spent) in net.items() if spent and TX.fullmatch(tx) and tx not in told), key=lambda x: net[x][0])[:PAYS]:
            d = self._get(f"transactions/{tx}")
            t = d["block"]["timestamp_ms"] / 1000
            if d.get("is_accepted") is not True or t < since - MARGIN:
                continue
            to = {}
            for o in d["outputs"]:
                to[o["address"]] = to.get(o["address"], 0) + int(o["amount_sompi"])
            pays = [{"tx": tx, "t": round(t), "to": a, "sompi": s, "own": a in self._own()} for a, s in to.items() if a != address and valid(a)]
            out += pays or [{"tx": tx, "t": round(t), "to": address, "sompi": -net[tx][0], "own": True}]        # coins put together: only the fee left
        return out

    def _find(self, e: dict, fresh: bool = False):
        """Finds out where the coins went and warns. Transfers to own addresses are no reason to."""
        now, pays = self.clock(), None
        e["looks"] += 1
        if core.ONLINE["wallet"]:
            try:
                pays = self._spends(e["address"], e["since"], now)
            except (OSError, ValueError, KeyError, TypeError, AttributeError) as x:
                log.info("wallet guard: %s", type(x).__name__)
        explained = sum(p["sompi"] for p in pays or ())        # if the explorer does not show most of it yet, it is not over
        strange = sorted((p for p in pays or () if not p.pop("own")), key=lambda p: -p["sompi"])[:PAYS]
        if pays and len(strange) < len(pays) and sum(p["sompi"] for p in strange) < self.least * 1e8 and explained >= e["sompi"] / 2 or pays == [] and fresh and self._told_before(e):
            with self.lock:                                    # moved between own addresses, or the other source has told it already
                self.events = [x for x in self.events if x is not e]
            return
        with self.lock:
            near = next((x for x in reversed(self.events) if x is not e and x["address"] == e["address"] and x["state"] == "new" and now - x["time"] < TOGETHER), None)
            total = sum(p["sompi"] for p in strange)
            if fresh and near and strange:                     # somebody empties the wallet in several steps
                near["sompi"] = total + (near["sompi"] if near["to"] else 0)
                near["to"], near["time"] = (near["to"] + strange)[:PAYS], round(now)
                e = near
            else:
                if strange:
                    e["to"], e["sompi"] = strange, total
                if fresh:
                    self.events.append(e)
        if fresh or strange:
            self._warn(e, strange)

    def _told_before(self, e: dict) -> bool:
        return any(x["address"] == e["address"] and x is not e and abs(x["time"] - e["time"]) < 86400 and x["sompi"] >= e["sompi"] * .98 for x in self.events)

    def _warn(self, e: dict, pays: list):
        krx = f"{e['sompi'] / 1e8:,.2f}"
        text = T("{krx} KRX left your wallet. Was it you? Then all is well. If not: move the rest to a new wallet with new secret words at once, on a clean device.", krx=krx) if not e["told"] or not pays \
            else T("{krx} KRX left your wallet in the last minutes.", krx=krx)
        if pays:
            text += " " + T("They went to {to}.", to=", ".join(dict.fromkeys(p["to"] for p in pays[:3])))
        e["told"] = True
        self.tell("🚨 Keryx Sentinel: " + text + " " + T("Open the Sentinel for the next steps."))

    # --- orders of the owner ---
    def _event(self, id_: str) -> dict:
        e = next((x for x in self.events if x["id"] == id_), None)
        if not e:
            raise ValueError("This entry does not exist any more.")
        return e

    def mine(self, id_: str, remember: bool = False):
        with self.lock:
            e = self._event(id_)
            e["state"] = "mine"
            if remember:
                self.known = list(dict.fromkeys([*self.known, *(p["to"] for p in e["to"])]))[-100:]
        self._save()

    def close(self, id_: str):
        with self.lock:
            e = self._event(id_)
            e["state"] = "closed"
            e.pop("report", None)
        self._save()

    def theft(self, id_: str, send: bool):
        """That was not me. send: the owner has read what goes to the Guardian and agreed."""
        with self.lock:
            e = self._event(id_)
            e["state"] = "theft"
        try:
            if send:
                self._report(e)
        finally:
            self._save()

    def can(self, e: dict) -> str:
        """Why no report can be sent, or an empty text."""
        if not GUARDIANS or core._OFF:
            return "off"
        return "" if e["to"] and sum(p["sompi"] for p in e["to"]) >= REPORT_KRX * 10 ** 8 else "small" if e["to"] else "unknown"

    def _report(self, e: dict):
        why, now = self.can(e), self.clock()
        if why:
            raise ValueError({"off": "Reports cannot be sent right now.", "small": "Reports need at least 1,000 KRX. Your letter is ready below."}.get(why, "The Sentinel does not know yet where the coins went. Try again in a minute."))
        with self.lock:
            r = e.get("report")
            if r and now - r["sent"] < AGAIN:
                raise ValueError("The report was sent a moment ago. Please wait 15 minutes.")
            r = r or {"id": secrets.token_hex(16), "key": secrets.token_hex(32), "topic": "keryx-theft-" + "".join(secrets.choice("ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789") for _ in range(24)), "asked": 0, "first": round(now)}
        body = {"v": 1, "id": r["id"], "time": round(now), "network": "mainnet", "from": e["address"], "pays": [[p["tx"], p["to"], p["sompi"]] for p in e["to"]],
                "key": base64.b64encode(bytes.fromhex(r["key"])).decode(), "topic": r["topic"]}
        try:
            self.fetch(f"{BOARD}/{TOPIC}", json.dumps(seal(json.dumps(body, separators=(",", ":")).encode(), GUARDIANS), separators=(",", ":")).encode())
        except (OSError, ValueError) as x:
            log.info("report not sent: %s", type(x).__name__)
            raise ValueError("The report could not be sent. Your letter is ready below. Try again in a minute.") from x
        with self.lock:
            e["report"] = {**r, "sent": round(now)}

    def _listen(self, e: dict, now: float):
        r = e["report"]
        if now - r["sent"] > ASK_END or 0 <= now - r["asked"] < (ASK_FAST if now - r["sent"] < 3600 else ASK_SLOW) or core._OFF:
            return
        r["asked"] = round(now)
        try:
            lines = self.fetch(f"{BOARD}/{r['topic']}/json?poll=1&since=12h").splitlines()[-50:]
        except (OSError, ValueError) as x:
            log.info("no answer yet: %s", type(x).__name__)
            return
        for line in lines:
            try:
                m = json.loads(line)
                a = unseal(bytes.fromhex(r["key"]), json.loads(m["message"])) if m.get("event") == "message" else None
            except (ValueError, KeyError, TypeError, AttributeError):
                continue                                       # anybody who guesses the name could write there, only the Guardian has the key
            old = e.get("answer")
            if not a or a["id"] != r["id"] or old and a["time"] <= old["time"]:
                continue
            ends = lambda x: {(w["tx"], w["to"]) for w in (x or {}).get("way", ()) if w["stop"] in ("named", "mixed")}  # noqa: E731
            new = ends(a) - ends(old)
            with self.lock:
                e["answer"] = a
            if new:
                self.tell("🚨 Keryx Sentinel: " + T("The stolen KRX have reached an exchange or a pool. Open the Sentinel and send the finished letter there now."))

    # --- show ---
    def view(self) -> dict:
        """For the page: everything that still needs an answer, newest first. Without keys and topics."""
        with self.lock:
            rows = [e for e in reversed(self.events) if e["state"] in ("new", "theft")][:5]
            return {"on": self.on, "events": [{**{k: e[k] for k in ("id", "time", "address", "sompi", "to", "state")}, "can": self.can(e), "sent": (e.get("report") or {}).get("sent"),
                                               "wait": self.clock() - (e.get("report") or {}).get("sent", 0) < AGAIN, "answer": e.get("answer"),
                                               "letter": letter(e) if e["state"] == "theft" and e["to"] else ""} for e in rows]}

    def run(self):
        while True:
            try:
                self.step()
            except Exception:                                  # must never end: nobody would notice
                log.exception("wallet guard")
            time.sleep(EVERY)

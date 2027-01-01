# Keryx Node Sentinel – Copyright (c) 2026 raran88 – GPL-3.0-only (see LICENSE)
"""Coin check: facts about a new coin before you install its wallet or miner.

You enter the GitHub address of the coin. The question goes to the Chain Review Guardian of raran88, sealed like a
theft report (walletwatch.py), over a small mailbox that only holds what it cannot read. It holds the name of the project, a random number, and a key
and a name for the answer, nothing about you or your wallet. Nothing is sent before you press the button.
Before that this PC solves a small puzzle (see work). It is the spam protection of the mailbox: a few seconds for one question, a lot of work for thousands.

The Guardian reads the public source code and answers with facts only. It never says that a coin is good or bad, and neither
does this page. The answer also holds the checksums of the downloads. With them you can look up at VirusTotal whether a file is
known there. The Sentinel only makes the link: it downloads nothing, starts nothing and asks no virus service by itself."""
import base64
import hashlib
import json
import logging
import os
import re
import secrets
import threading
import time
from urllib.parse import quote, urlsplit

from sentinel import core, walletwatch

log = logging.getLogger("sentinel.coin")
FILE = os.path.join(core.HOME_DIR, "coin_checks.json")
BOX = "https://coin-check.chain-review.workers.dev/"      # address of the mailbox, https://.../ with / at the end. Empty: the tab says that questions cannot be sent
KEPT, A_DAY = 10, 3                    # results in the file / questions a day from one Sentinel, the Guardian answers only a few in all
ASK_FAST, ASK_SLOW, SOON, ASK_END = 20, 300, 900, 43_200       # seconds between two looks for the answer: first 15 minutes, later, at the end
PARTS, BITS = 16, 17                   # the puzzle: so many small ones, each with so many zero bits. The mailbox asks for the same (keryx-guardian, mailbox/worker.js)
REPO = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})/[A-Za-z0-9._-]{1,100}")
# the facts the page has sentences for -> their values. Everything else in an answer is left out
FACTS = {"fork": ("name",), "own": (), "copy": ("name",), "young": ("days",), "old": ("days",), "alone": ("share",), "team": ("n", "share"), "silent": ("days",), "busy": ("days",), "closed": (), "licence": ("name",),
         "nolicence": (), "norelease": (), "ahead": ("tag", "n"), "same": ("tag",), "proof": ("name",), "noproof": (), "ready": ()}
PLACES = ("early", "share", "rights", "supply")


def name_of(text: str) -> str:
    """owner/project from what somebody pastes: the name itself or any address at GitHub. "" if it is neither."""
    text = text.strip()
    if "github.com/" in text:
        text = "/".join(urlsplit(text if "://" in text else f"https://{text}").path.strip("/").split("/")[:2])
    text = text.removesuffix(".git")
    return text if REPO.fullmatch(text) and text.split("/")[1] not in (".", "..") else ""


def work(body: bytes, now: float) -> str:
    """Spam protection: numbers that make a SHA-256 begin with zeros. They only count for this letter and for ten minutes. About two million tries."""
    at, mark, out = int(now), hashlib.sha256(body).hexdigest(), []
    for i in range(PARTS):
        start, n = hashlib.sha256(f"keryx-coin-work/v1\n{at}\n{mark}\n{i}\n".encode()), 0
        while True:
            h = start.copy()
            h.update(b"%d" % n)
            if not int.from_bytes(h.digest()[:4], "big") >> 32 - BITS:
                break
            n += 1
        out.append(n)
    return ".".join(map(str, (at, *out)))


def read(d: dict) -> dict:
    """The Guardian's answer with every field checked. Raises ValueError if anything is wrong."""
    def num(v):
        if type(v) is not int or not 0 <= v < 2 ** 53:
            raise ValueError("not a number")
        return v

    def text(v, most=100):
        return "".join(c if c.isprintable() else " " for c in str(v))[:most].strip()
    try:
        out = {"id": str(d["id"]), "time": num(d["time"]), "state": d["state"]}
        if d["state"] in ("missing", "failed"):
            return out
        if d["state"] != "ok" or not re.fullmatch(r"[0-9a-f]{40}", d["sha"]):
            raise ValueError("not valid")
        facts = [{"level": min(num(level), 2), "fact": k, "values": {n: text(v[n]) if n in ("name", "tag") else num(v[n]) for n in FACTS[k]}} for level, k, v in d["points"][:30] if k in FACTS]
        base = f"https://github.com/{name_of(d['repo'])}/blob/{d['sha']}/"
        places = [{"about": k, "count": num(n), "files": num(files), "links": [[text(p.rsplit("/", 1)[-1]), num(line), f"{base}{quote(p)}#L{num(line)}"] for p, line in rows[:4]]}
                  for k, n, files, rows in d["places"][:10] if k in PLACES]
        files = [{"name": text(name), "size": num(size), "sum": mark if re.fullmatch(r"[0-9a-f]{64}", mark) else ""} for name, size, mark in d["files"][:20]]
        return {**out, "tag": text(d["tag"]), "facts": facts, "places": places, "read": [num(d["read"][0]), num(d["read"][1])], "files": files, "more": num(d["more"])}
    except (KeyError, TypeError, ValueError, AttributeError, IndexError) as e:
        raise ValueError("not a valid answer") from e


class Checks:
    def __init__(self, fetch=walletwatch._open, clock=time.time):
        self.fetch, self.clock, self.lock, self.rows = fetch, clock, threading.RLock(), []
        self.sending = threading.Lock()                        # one question at a time, and the page goes on while the puzzle is solved
        try:
            with open(FILE, encoding="utf-8") as f:
                self.rows = [r for r in json.load(f) if {"id", "key", "topic", "repo", "sent", "asked", "answer"} <= set(r)]
        except FileNotFoundError:
            pass
        except (OSError, ValueError, TypeError):
            log.warning("coin_checks.json cannot be read, the list starts afresh")

    def _save(self):
        with self.lock:
            text = json.dumps(self.rows, indent=1)
        try:
            fd = os.open(FILE + ".tmp", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(text)
            os.replace(FILE + ".tmp", FILE)
        except OSError as e:
            log.warning("coin_checks.json cannot be written: %s", type(e).__name__)

    def _waits(self, r: dict, now: float) -> bool:
        return not r["answer"] and 0 <= now - r["sent"] < ASK_END

    # --- orders of the owner ---
    def ask(self, text: str):
        """Sends one question. The page has shown before what goes out."""
        repo, now = name_of(text), self.clock()
        if not repo:
            raise ValueError("Please enter the GitHub address of the coin, for example https://github.com/name/project.")
        if core._OFF or not BOX or not walletwatch.GUARDIANS:
            raise ValueError("Questions cannot be sent right now.")
        with self.sending:
            self._ask(repo, now)
        self._save()

    def _ask(self, repo: str, now: float):
        with self.lock:
            if any(r["repo"].lower() == repo.lower() and self._waits(r, now) for r in self.rows):
                raise ValueError("This coin is already being checked.")
            if sum(0 <= now - r["sent"] < 86400 for r in self.rows) >= A_DAY:
                raise ValueError("You can check three coins a day. Try again tomorrow.")
        r = {"id": secrets.token_hex(16), "key": secrets.token_hex(32), "topic": "keryx-coin-" + "".join(secrets.choice("ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789") for _ in range(24)),
             "repo": repo, "sent": int(now), "asked": 0, "answer": None}
        body = {"v": 1, "kind": "coin", "id": r["id"], "time": r["sent"], "repo": repo, "key": base64.b64encode(bytes.fromhex(r["key"])).decode(), "topic": r["topic"]}
        try:
            letter = json.dumps(walletwatch.seal(json.dumps(body, separators=(",", ":")).encode(), walletwatch.GUARDIANS), separators=(",", ":")).encode()
            self.fetch(BOX + "questions", letter, headers={"X-Work": work(letter, now)})
        except (OSError, ValueError) as e:
            log.info("question not sent: %s", type(e).__name__)
            raise ValueError("The question could not be sent. Try again in a minute.") from e
        with self.lock:
            self.rows = [*self.rows, r][-KEPT:]

    def hide(self, id_: str):
        """Takes a result off the page. Its time stays, so it still counts for the day."""
        with self.lock:
            for r in self.rows:
                if r["id"] == id_ and not self._waits(r, self.clock()):
                    r["hidden"] = True
        self._save()

    # --- the answer ---
    def step(self):
        now = self.clock()
        for r in list(self.rows):
            if not self._waits(r, now) or core._OFF or 0 <= now - r["asked"] < (ASK_FAST if now - r["sent"] < SOON else ASK_SLOW):
                continue
            r["asked"] = round(now)
            try:
                text = self.fetch(f"{BOX}answers/{r['topic']}", limit=5000) if BOX else b""
                if not text:                                   # the mailbox: nothing there yet
                    continue
                d = walletwatch.opened(bytes.fromhex(r["key"]), json.loads(text))
                a = read(d) if d and d.get("id") == r["id"] and d.get("repo") == r["repo"] else None
            except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:          # only the Guardian has the key
                log.info("no answer yet: %s", type(e).__name__)
                continue
            if a:
                with self.lock:
                    r["answer"] = a
                self._save()

    # --- show ---
    def view(self) -> dict:
        """For the page, newest first. Without keys and topics."""
        now = self.clock()
        with self.lock:
            rows = [{"id": r["id"], "repo": r["repo"], "sent": r["sent"], "state": r["answer"]["state"] if r["answer"] else "wait" if self._waits(r, now) else "late", "slow": now - r["sent"] > SOON, "answer": r["answer"]}
                    for r in reversed(self.rows) if not r.get("hidden")]
        return {"checks": rows}

    def run(self):
        while True:
            try:
                self.step()
            except Exception:                                  # must never end: nobody would notice
                log.exception("coin check")
            time.sleep(5)

"""The coin check: what goes out, that only the Guardian's answer counts, and that every text is translated.
Run from the repository root:  python -m unittest discover -s tests -v"""
import base64
import hashlib
import json
import os
import re
import sys
import tempfile
import threading
import unittest
import zlib
from unittest import mock

HOME = tempfile.mkdtemp(prefix="sentinel-coin-test-")
os.environ.setdefault("KERYX_HOME", HOME)
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

try:
    from cryptography.hazmat.primitives import hashes, serialization as ser
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey, X25519PublicKey
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    from cryptography.hazmat.primitives.kdf.hkdf import HKDF
    from fastapi.testclient import TestClient
except ImportError as e:
    raise unittest.SkipTest(f"pip install -r requirements.txt httpx2 ({e})")

from i18n import TR  # noqa: E402
from sentinel import coincheck, core, service, walletwatch  # noqa: E402
from sentinel.web import server  # noqa: E402

NOW, SHA, SUM = 1_800_000_000, "a" * 40, "ab" * 32


class Case(unittest.TestCase):
    def setUp(self):
        self.now, self.sent, self.board, self.asked, self.down = NOW + .7, [], {}, 0, False
        self.guardian = Ed25519PrivateKey.generate()
        for p in (mock.patch.object(coincheck, "FILE", os.path.join(tempfile.mkdtemp(), "coin_checks.json")), mock.patch.object(core, "_OFF", False), mock.patch.object(coincheck, "BOX", "https://box.example/"), mock.patch.object(coincheck, "BITS", 4),
                  mock.patch.object(walletwatch, "GUARDIANS", (self.guardian.public_key().public_bytes_raw().hex(),))):
            p.start()
            self.addCleanup(p.stop)
        self.c = coincheck.Checks(self.fetch, lambda: self.now)

    def fetch(self, url, body=None, limit=0, headers=None):
        if self.down:
            raise OSError
        if body is not None:
            self.assertEqual(url, "https://box.example/questions")
            at, *numbers = headers["X-Work"].split(".")
            self.assertEqual((int(at), len(numbers)), (int(self.now), coincheck.PARTS))
            for i, n in enumerate(numbers):                                      # the same check as in the mailbox
                mark = hashlib.sha256(f"keryx-coin-work/v1\n{at}\n{hashlib.sha256(body).hexdigest()}\n{i}\n{n}".encode()).digest()
                self.assertLess(mark[0], 2 ** (8 - coincheck.BITS))
            self.sent.append(json.loads(body))
            return b""
        self.asked += 1
        self.assertTrue(url.startswith("https://box.example/answers/keryx-coin-"))
        return self.board.get(url.split("/")[4], b"")

    def opened(self, i=-1):
        """What the Guardian reads."""
        box, seed = self.sent[i], self.guardian.private_bytes(ser.Encoding.Raw, ser.PrivateFormat.Raw, ser.NoEncryption())
        mine, eph = X25519PrivateKey.from_private_bytes(hashlib.sha512(seed).digest()[:32]), bytes.fromhex(box["eph"])
        lock = HKDF(hashes.SHA256(), 32, eph + mine.public_key().public_bytes_raw(), walletwatch.LETTER).derive(mine.exchange(X25519PublicKey.from_public_bytes(eph)))
        key = AESGCM(lock).decrypt(bytes(12), base64.b64decode(box["to"][0]), walletwatch.LETTER)
        return json.loads(zlib.decompress(AESGCM(key).decrypt(bytes(12), base64.b64decode(box["box"]), walletwatch.LETTER + eph)))

    def answer(self, key=None, **more):
        q = self.opened()
        a = {"v": 1, "id": q["id"], "time": int(self.now), "repo": q["repo"], "state": "ok", "at": 1, "sha": SHA, "tag": "v1", "read": [40, 54], "more": 0,
             "points": [[2, "young", {"days": 14}], [1, "licence", {"name": "MIT\u202e"}], [1, "strange", {}]], "places": [["share", 2, 1, [["src/a b.py", 26]]], ["other", 1, 1, []]], "files": [["w.zip", 7, SUM], ["x.zip", 8, ""]], **more}
        text = AESGCM(key or base64.b64decode(q["key"])).encrypt(bytes(12), zlib.compress(json.dumps(a).encode()), walletwatch.ANSWER)
        self.board[q["topic"]] = json.dumps({"iv": "00" * 12, "box": base64.b64encode(text).decode()}).encode()

    def step(self, seconds=21):
        self.now += seconds
        self.c.step()
        return self.c.view()["checks"]


class Coin(Case):
    def test_from_the_question_to_the_answer(self):
        self.c.step()
        self.assertEqual((self.sent, self.asked), ([], 0))                       # nothing goes out by itself
        self.c.ask(" https://github.com/some/coin/tree/main?x=1 ")
        q = self.opened()
        self.assertEqual(set(q), {"v", "kind", "id", "time", "repo", "key", "topic"})        # and nothing else
        self.assertEqual((q["v"], q["kind"], q["repo"], q["time"]), (1, "coin", "some/coin", NOW))      # never from the future
        self.assertRegex(q["topic"], r"^keryx-coin-[A-Za-z0-9]{24}$")
        self.assertNotIn("some", json.dumps(self.sent))
        self.assertEqual(self.step()[0]["state"], "wait")
        self.answer()
        row = self.step()[0]
        a = row["answer"]
        self.assertEqual((row["state"], [f["fact"] for f in a["facts"]], [p["about"] for p in a["places"]]), ("ok", ["young", "licence"], ["share"]))
        self.assertEqual(a["facts"][1]["values"], {"name": "MIT"})
        self.assertEqual(a["places"][0]["links"], [["a b.py", 26, f"https://github.com/some/coin/blob/{SHA}/src/a%20b.py#L26"]])
        self.assertEqual([f["sum"] for f in a["files"]], [SUM, ""])
        self.assertNotIn(q["topic"], json.dumps(self.c.view()))
        asked = self.asked
        self.step()
        self.assertEqual(self.asked, asked)                                      # answered: nobody is asked any more
        self.assertEqual(coincheck.Checks(self.fetch, lambda: self.now).view(), self.c.view())           # still there after a restart

    def test_only_the_guardian_answers(self):
        self.c.ask("some/coin")
        for junk in (b"junk", b"[]", b"{}"):
            self.board[self.opened()["topic"]] = junk
            self.assertEqual(self.step()[0]["state"], "wait")
        self.answer(key=bytes(32))
        self.assertEqual(self.step()[0]["state"], "wait")
        for bad in ({"id": "0" * 32}, {"repo": "other/coin"}, {"sha": "main"}, {"state": "good"}, {"points": [[1, "old", {"days": "5"}]]}, {"places": [["share", 1, 1, [["a", "javascript:"]]]]}, {"files": 5}, {"read": [1]}, {"more": -1}):
            self.answer(**bad)
            self.assertEqual(self.step()[0]["state"], "wait")
        self.answer(state="missing")
        self.assertEqual(self.step()[0]["state"], "missing")

    def test_limits_and_errors(self):
        for bad in ("", "some", "https://gitlab.com/a/b", "../x", "a/..", "a/b/c", "https://github.com/a"):
            with self.assertRaisesRegex(ValueError, "Please enter"):
                self.c.ask(bad)
        self.down = True
        with self.assertRaisesRegex(ValueError, "could not be sent"):
            self.c.ask("a/b")
        self.down = False
        self.c.ask("a/b.git")
        with self.assertRaisesRegex(ValueError, "already"):
            self.c.ask("A/B")
        self.c.ask("a/c")
        self.c.hide(self.c.rows[0]["id"])                                         # still waiting: stays
        self.c.ask("a/d")
        self.assertEqual(len(self.c.view()["checks"]), 3)
        with self.assertRaisesRegex(ValueError, "three coins"):
            self.c.ask("a/e")
        self.assertEqual({r["state"] for r in self.step(43_300)}, {"late"})
        asked = self.asked
        self.step()
        self.assertEqual(self.asked, asked)
        self.c.hide(self.c.rows[0]["id"])
        self.assertEqual(len(self.c.view()["checks"]), 2)
        with mock.patch.object(core, "_OFF", True), self.assertRaisesRegex(ValueError, "right now"):
            self.now += 86_400
            self.c.ask("a/e")
        with mock.patch.object(coincheck, "BOX", ""), self.assertRaisesRegex(ValueError, "right now"):
            self.c.ask("a/e")

    def test_the_page_goes_on_while_the_puzzle_is_solved(self):
        seen = []
        with mock.patch.object(coincheck, "work", lambda *_: seen.append(self.look()) or "1"), mock.patch.object(self.c, "fetch", lambda *_, **__: b""):
            self.c.ask("a/b")
        self.assertEqual((seen, len(self.c.view()["checks"])), ([{"checks": []}], 1))

    def look(self):
        """From another thread, as the page does it."""
        out = []
        t = threading.Thread(target=lambda: out.append(self.c.view()), daemon=True)
        t.start()
        t.join(3)
        return out[0] if out else "blocked"

    def test_the_page(self):
        with mock.patch.object(service, "coins", self.c):
            web = TestClient(server.create_app(), base_url="http://localhost:8501", headers={"x-sentinel": "1"})
            self.assertEqual(web.get("/api/coin").json(), {"checks": []})
            self.assertEqual(web.post("/api/coin", json={"repo": "nothing"}).status_code, 409)
            self.assertEqual(web.post("/api/coin", json={"repo": "some/coin"}).json()["checks"][0]["state"], "wait")
            self.assertEqual(web.post("/api/coin", json={"repo": "some/coin2"}, headers={"x-sentinel": ""}).status_code, 403)

    def test_every_text_is_translated(self):
        def read(*p):
            with open(os.path.join(ROOT, "sentinel", *p), encoding="utf-8") as f:
                return f.read()
        js, page = read("web", "static", "coin.js"), read("web", "static", "index.html")
        page = page[page.index('<div id="coin"'):page.index('<div id="settings"')]
        texts = {x for x in re.findall(r'"([^"\n]+)"', js) if " " in x and re.search("[a-z]{3}", x) and x not in ("noopener noreferrer", "btn quiet", "panel coin")}
        texts |= set(re.findall(r'data-t="([^"]+)"', page)) | set(re.findall(r'raise ValueError\("([A-Z][^"]+)"\)', read("coincheck.py"))) | {"line", "Remove"}
        self.assertGreater(len(texts), 45)
        self.assertEqual({x for x in texts if x not in TR}, set())
        for x in texts:
            for lang, t in TR[x].items():
                self.assertEqual(sorted(re.findall(r"\{\w+\}", t)), sorted(re.findall(r"\{\w+\}", x)), (lang, x))
        facts = js[js.index("const FACTS"):js.index("const PLACES")]
        self.assertEqual(set(re.findall(r'(\w+): "', facts)), {*coincheck.FACTS, "today"})


if __name__ == "__main__":
    unittest.main()

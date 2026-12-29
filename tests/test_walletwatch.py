"""The wallet guard: when it warns, what stays quiet, and that nothing is sent without the owner's yes.
Run from the repository root:  python -m unittest discover -s tests -v"""
import json
import os
import sys
import tempfile
import unittest
import zlib
from unittest import mock

HOME = tempfile.mkdtemp(prefix="sentinel-wallet-test-")
os.environ.setdefault("KERYX_HOME", HOME)
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

try:
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    from fastapi.testclient import TestClient
except ImportError as e:
    raise unittest.SkipTest(f"pip install -r requirements.txt httpx2 ({e})")

from sentinel import core, service, walletwatch  # noqa: E402
from sentinel.web import server  # noqa: E402

ME, OTHER, THIEF, SHOP = ("keryx:q" + c * 60 for c in "2345")
KRX, NOW = 10 ** 8, 1_800_000_000


class Case(unittest.TestCase):
    def setUp(self):
        self.now, self.told, self.sent, self.board, self.down = NOW, [], [], {}, False
        self.balances, self.rows, self.transfers, self.own = {ME: 10_000 * KRX, OTHER: 0}, {}, {}, None
        file = os.path.join(tempfile.mkdtemp(), "wallet_watch.json")
        for p in (mock.patch.object(walletwatch, "FILE", file), mock.patch.dict(core.ONLINE, wallet=True), mock.patch.object(walletwatch, "GUARDIANS", (Ed25519PrivateKey.generate().public_key().public_bytes_raw().hex(),))):
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(core.set_lang, core.LANG)
        core.set_lang("en")
        self.w = self.make()

    def make(self):
        w = walletwatch.Watch(self.told.append, lambda: self.own, self.fetch, lambda: self.now, lambda s: None)
        w.configure(True, ME, [OTHER], 25)
        return w

    def fetch(self, url, body=None, limit=0):
        if body is not None:
            self.sent.append((url, body))
            return b"{}"
        if self.down:
            raise OSError
        if url.startswith(walletwatch.BOARD):
            return b"\n".join(json.dumps(m).encode() for m in self.board.get(url.split("/")[3], []))
        path = url.removeprefix(walletwatch.API + "/")
        if path.startswith("transactions/"):
            return json.dumps(self.transfers[path[13:]]).encode()
        a = path.split("/")[1].split("?")[0]
        return json.dumps({"balance_sompi": self.balances[a]} if path.endswith("/balance") else {"transactions": self.rows.get(a, [])}).encode()

    def pay(self, n, to, krx, source=ME, seen=True):
        tx, daa = f"{n:064x}", (self.now - NOW) * 10 + 10 ** 6
        if to in self.balances:
            self.balances[to] += krx * KRX
        self.balances[source] -= krx * KRX
        change = self.balances[source]
        self.transfers[tx] = {"is_accepted": True, "block": {"timestamp_ms": self.now * 1000}, "outputs": [{"address": to, "amount_sompi": krx * KRX}, {"address": source, "amount_sompi": change}]}
        rows = [{"tx_id": tx, "daa_score": daa, "amount_sompi": change, "is_spend": False}, {"tx_id": tx, "daa_score": daa, "amount_sompi": -(change + krx * KRX), "is_spend": True}]
        if seen:
            self.rows[source] = rows + self.rows.get(source, [])
        return rows

    def step(self, seconds=60):
        self.now += seconds
        self.w.step()

    def events(self):
        return self.w.view()["events"]


class Warning_(Case):
    def test_a_theft_is_told_once_with_the_receiver(self):
        self.step()
        self.pay(1, THIEF, 9_000)
        self.step()
        self.step()
        self.assertEqual(len(self.told), 1)
        self.assertIn("9,000.00 KRX left your wallet", self.told[0])
        self.assertIn(THIEF, self.told[0])
        e = self.events()[0]
        self.assertEqual([(p["to"], p["sompi"]) for p in e["to"]], [(THIEF, 9_000 * KRX)])
        self.assertEqual((e["state"], e["letter"], self.sent), ("new", "", []))           # nothing was sent anywhere

    def test_what_stays_quiet(self):
        self.step()
        self.pay(1, SHOP, 5)                          # small
        self.step()
        self.pay(2, OTHER, 3_000)                     # to an own address
        self.step()
        self.balances[ME] += 50 * KRX                 # income
        self.step()
        self.assertEqual((self.told, self.events()), ([], []))

    def test_coins_put_together_before_a_theft_hide_nothing(self):
        self.step()
        for n in range(50, 60):
            self.pay(n, ME, 100)                      # many small coins become one, only the fee is gone
        rows = self.pay(1, THIEF, 9_000, seen=False)
        self.step()                                   # the explorer does not show the theft yet
        self.assertEqual(len(self.told), 1)
        self.rows[ME] = rows + self.rows[ME]
        self.step()
        self.assertEqual(self.events()[0]["to"][0]["to"], THIEF)

    def test_small_amounts_add_up(self):
        self.step()
        for n in range(1, 7):
            self.pay(n, THIEF, 5)
            self.step()
        self.assertEqual(len(self.told), 1)

    def test_a_node_that_is_a_block_behind(self):
        self.own = 10_000.0
        self.step()
        self.own = 100.0
        self.w.pause = lambda s: setattr(self, "own", 10_000.0)
        self.step()
        self.assertEqual(self.told, [])

    def test_stolen_while_the_sentinel_was_off(self):
        self.step()
        self.pay(1, THIEF, 9_000)
        self.now += 7200
        self.w = self.make()
        self.step()
        self.assertEqual((len(self.told), self.events()[0]["to"][0]["to"]), (1, THIEF))

    def test_several_steps_are_one_entry(self):
        self.step()
        for n in (1, 2, 3):
            self.pay(n, THIEF, 3_000)
            self.step()
        self.assertEqual((len(self.told), len(self.events()), self.events()[0]["sompi"]), (3, 1, 9_000 * KRX))

    def test_explorer_is_behind_and_node_and_explorer_do_not_tell_twice(self):
        self.step()                                   # the explorer's balance is remembered
        self.own = 10_000.0
        self.step()
        rows = self.pay(1, THIEF, 9_000, seen=False)
        self.own = 1_000.0
        self.step()
        self.assertEqual((len(self.told), self.events()[0]["to"], self.events()[0]["can"]), (1, [], "unknown"))
        self.rows[ME] = rows
        self.step()
        self.assertEqual((len(self.told), self.events()[0]["to"][0]["to"]), (2, THIEF))
        self.own = None                               # the node is off, now the explorer shows the same drop
        self.step()
        self.assertEqual((len(self.told), len(self.events())), (2, 1))

    def test_without_the_online_lookup(self):
        core.ONLINE["wallet"] = False
        self.down, self.own = True, 10_000.0
        self.step()
        self.own = 1.0
        self.step()
        self.assertEqual((len(self.told), self.events()[0]["to"]), (1, []))

    def test_switched_off(self):
        self.step()
        self.w.configure(False, ME, [], 25)
        self.pay(1, THIEF, 9_000)
        self.step()
        self.assertEqual(self.told, [])

    def test_that_was_me(self):
        self.step()
        self.pay(1, SHOP, 2_000)
        self.step()
        self.w.mine(self.events()[0]["id"], True)
        self.pay(2, SHOP, 2_000)
        self.step()
        self.assertEqual((len(self.told), self.events()), (1, []))


class Report(Case):
    def stolen(self):
        self.step()
        self.pay(1, THIEF, 9_000)
        self.step()
        return self.events()[0]["id"]

    def answer(self, key=None, at=None, **more):
        r = self.w.events[0]["report"]
        d = {"v": 1, "id": r["id"], "time": at or self.now, "state": "found", "search": False, "gap": False, "busy": False, "there": [[THIEF, 9_000 * KRX]], "more": 0, "way": [], **more}
        iv = os.urandom(12)
        box = {"iv": iv.hex(), "box": walletwatch.base64.b64encode(AESGCM(key or bytes.fromhex(r["key"])).encrypt(iv, zlib.compress(json.dumps(d).encode()), walletwatch.ANSWER)).decode()}
        self.board.setdefault(r["topic"], []).append({"event": "message", "message": json.dumps(box)})

    def test_the_letter_needs_no_report(self):
        id_ = self.stolen()
        self.w.theft(id_, False)
        self.step()
        e = self.events()[0]
        for part in (ME, THIEF, "9,000.00 KRX", "0" * 63 + "1", "report by the owner"):
            self.assertIn(part, e["letter"])
        self.assertEqual(self.sent, [])

    def test_report_and_answer(self):
        id_ = self.stolen()
        self.w.theft(id_, True)
        url, body = self.sent[0]
        self.assertEqual(url, "https://ntfy.sh/raran88-guardian-thefts")
        self.assertLess(len(body), 4096)
        for word in (ME, THIEF, str(9000 * KRX)):
            self.assertNotIn(word, body.decode())     # sealed
        with self.assertRaisesRegex(ValueError, "15 minutes"):
            self.w.theft(id_, True)
        self.answer(key=bytes(32))                    # written by somebody else
        self.step()
        self.assertIsNone(self.events()[0]["answer"])
        self.answer()
        self.step()
        self.assertEqual(self.events()[0]["answer"]["state"], "found")
        self.answer(at=self.now + 5, way=[[self.now, "a" * 64, THIEF, SHOP, 9_000 * KRX, 1, "", "", 0], [self.now, "b" * 64, SHOP, OTHER, 9_100 * KRX, 2, "", "mixed", 0]])
        self.step()
        self.assertIn("reached an exchange", self.told[-1])
        self.assertIn(f"Probable deposit addresses (the coins were collected from there together with coins of others):\n- {SHOP}", self.events()[0]["letter"])
        shown = json.dumps(self.w.view())
        self.assertNotIn(self.w.events[0]["report"]["key"], shown)
        self.assertNotIn(self.w.events[0]["report"]["topic"], shown)
        told = len(self.told)
        self.step()
        self.assertEqual(len(self.told), told)
        self.w.close(id_)
        self.assertEqual(self.events(), [])
        with open(walletwatch.FILE) as f:
            self.assertNotIn("keryx-theft-", f.read())

    def test_answers_that_are_not_right(self):
        self.w.theft(self.stolen(), True)
        for bad in ({"way": [[1, "x", THIEF, SHOP, 1, 1, "", "", 0]]}, {"way": [[1, "a" * 64, THIEF, "<b>", 1, 1, "", "", 0]]}, {"there": [["javascript:1", 1]]}, {"more": -1}, {"time": "now"}, {"way": 5}, {"id": "0" * 32}):
            self.answer(**bad)
        self.step()
        self.assertIsNone(self.events()[0]["answer"])

    def test_no_report_possible(self):
        id_ = self.stolen()
        with mock.patch.object(walletwatch, "GUARDIANS", ()), self.assertRaises(ValueError):
            self.w.theft(id_, True)
        self.assertEqual((self.sent, self.events()[0]["state"], self.events()[0]["can"]), ([], "theft", ""))
        self.assertNotEqual(self.events()[0]["letter"], "")

    def test_the_page(self):
        id_ = self.stolen()
        with mock.patch.object(service, "guard", self.w):
            c = TestClient(server.create_app(), base_url="http://localhost:8501", headers={"x-sentinel": "1"})
            self.assertEqual(c.post("/api/wallet", json={"id": id_, "do": "send everything"}).status_code, 422)
            self.assertEqual(c.post("/api/wallet", json={"id": id_, "do": "theft"}, headers={"x-sentinel": ""}).status_code, 403)
            self.assertEqual(c.post("/api/wallet", json={"id": "x", "do": "mine"}).status_code, 409)
            self.assertEqual(c.post("/api/wallet", json={"id": id_, "do": "theft"}).json()["events"][0]["state"], "theft")
            self.assertEqual(self.sent, [])
            self.assertTrue(c.post("/api/wallet", json={"id": id_, "do": "report"}).json()["events"][0]["sent"])
            self.assertEqual(len(self.sent), 1)


if __name__ == "__main__":
    unittest.main()

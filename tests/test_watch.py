"""Guardian Watch: only a fresh, signed signal counts, and nothing about this PC leaves it unasked."""
import json
import os
import sys
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest import mock

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from sentinel import core, monitor, watch  # noqa: E402

KEY = Ed25519PrivateKey.generate()
PUBLIC = KEY.public_key().public_bytes_raw().hex()
NODE = {"daa": 1000, "taken_back": 3, "peers": 8}


def signal(state="ok", at=None, key=KEY, groups=None, **more):
    raw = json.dumps({"v": 1, "network": "mainnet", "time": int(at or time.time()), "signal": state, "watch": groups or {"reorg": 0}, **more}, sort_keys=True, separators=(",", ":"))
    return json.dumps({"raw": raw, "key": key.public_key().public_bytes_raw().hex(), "sig": key.sign(watch.PURPOSE + raw.encode()).hex()}).encode()


def board(*messages):
    """What ntfy answers: one line for each message."""
    return b"\n".join(json.dumps({"event": "message", "message": m.decode("latin-1")}).encode() for m in messages) + b"\n"


@mock.patch.object(watch, "KEYS", (PUBLIC,))
class Signal(unittest.TestCase):
    def state(self, raw, newest=0):
        return watch.check(raw, newest, time.time())["state"]

    def test_good(self):
        for state, shown in (("ok", "ok"), ("wait", "wait"), ("pause", "pause"), ("unknown", "none")):
            self.assertEqual(self.state(signal(state)), shown)
        self.assertEqual(self.state(signal(groups={"hashrate": 1})), "notice")
        self.assertEqual(watch.check(signal(groups={"reorg": 9, "x": 1, "pool": True}), 0, time.time())["watch"].get("reorg"), None)

    def test_refused(self):
        now = time.time()
        a = json.loads(signal("pause"))
        a["raw"] = a["raw"].replace("pause", "ok")
        for bad in (signal(key=Ed25519PrivateKey.generate()), json.dumps(a).encode(), signal(at=now - 1600), signal(at=now + 1600), signal(network="testnet"), signal("calm"), b"", b"[]", b"null", b'{"raw":1}', b"\xff",
                    b"[" * 20_000, signal(groups=[1])):
            self.assertEqual(self.state(bad), "none", bad[:80])
        self.assertEqual(self.state(signal(at=now - 60), newest=int(now)), "none")        # an older "all quiet" replayed

    def test_board(self):
        """Anybody can write there: rubbish changes nothing, and the newest good signal wins, wherever it stands."""
        now = time.time()
        rubbish = [b"hello", b"[]", signal(key=Ed25519PrivateKey.generate()), signal("ok", at=now + 9999)]
        lines = board(*rubbish, signal("pause", at=now - 5), signal("ok", at=now - 600), *rubbish) + b'null\n{"event":"open"}\n\xff\n' + b"[" * 9000
        self.assertEqual(watch.newest_of(lines, 0, now)["state"], "pause")
        self.assertEqual(watch.newest_of(board(*rubbish), 0, now)["state"], "none")
        self.assertEqual(watch.newest_of(b"", 0, now)["state"], "none")


class Round(unittest.TestCase):
    def setUp(self):
        self.got, home = [], self

        class Page(BaseHTTPRequestHandler):
            body = board(signal("pause"))

            def do_GET(self):
                home.got.append(("GET", self.path, b""))
                self.send_response(200)
                self.end_headers()
                self.wfile.write(self.body)

            def do_POST(self):
                home.got.append(("POST", dict(self.headers), self.rfile.read(int(self.headers["Content-Length"]))))
                self.send_response(200)
                self.end_headers()

            def log_message(self, *a):
                pass

        self.page = Page
        server = HTTPServer(("127.0.0.1", 0), Page)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        url = f"http://127.0.0.1:{server.server_port}/"
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.settings = {"pool_addr": "keryx:secret"}
        feed = mock.Mock(**{"snapshot.return_value": {"connected": True, "daa": 1010}, "miners.return_value": []})
        for p in (mock.patch.multiple(watch, BOARD=url + "signal", REPORTS=url + "reports", KEYS=(PUBLIC,), KEY_FILE=os.path.join(folder.name, "k"), _state={"on": False}), mock.patch.dict(core.ONLINE, watch=True),
                  mock.patch.object(core, "load_state", lambda: dict(self.settings)), mock.patch.object(watch.sources, "start_feed", return_value=feed),
                  mock.patch.object(watch.Node, "look", return_value=dict(NODE))):
            p.start()
            self.addCleanup(p.stop)
        self.watch = watch.Watch()

    def test_shown_and_told(self):
        self.watch.round(time.time())
        s = watch.last()
        self.assertEqual((s["on"], s["state"], s["share"], s["sent"]), (True, "pause", False, None))
        self.assertEqual(s["own"], [["reorg", 3, True], ["peers", 8, True], ["lag", 10, True]])
        self.assertEqual([k for k, _ in watch.problems()], ["watch:pause"])
        self.settings["watch_alert"] = False
        self.assertEqual(watch.problems(), [])
        self.assertEqual([m for m, *_ in self.got], ["GET"])               # nothing is sent unasked
        self.assertNotIn("secret", str(self.got))

    def test_an_old_signal_is_not_quiet(self):
        self.page.body = board(signal())
        self.watch.round(time.time())
        self.assertEqual(watch.last()["state"], "ok")
        self.page.body = b""
        self.watch.round(time.time())                                      # nothing new on the board: the last signal still counts
        self.assertEqual(watch.last()["state"], "ok")
        with mock.patch.object(watch.time, "time", return_value=time.time() + 1600):
            self.assertEqual(watch.last()["state"], "none")

    def posts(self):
        return [json.loads(b) for m, _, b in self.got if m == "POST"]

    def test_help_sends_exactly_what_is_shown(self):
        self.settings["watch_share"] = True
        now = time.time()
        self.watch.round(now)
        a, = self.posts()
        self.assertEqual(json.loads(a["raw"]), {"v": 1, "network": "mainnet", "time": int(now), "daa": 1000, "taken_back": 3})
        self.assertEqual(set(a), {"raw", "key", "sig"})
        self.assertTrue(watch.ed25519_verify(bytes.fromhex(a["key"]), b"mini-guardian/report/v1\0" + a["raw"].encode(), bytes.fromhex(a["sig"])))
        self.assertEqual(watch.offer(), {"on": True, "share": True, "report": a["raw"]})
        self.assertTrue(watch.last()["sent"])
        if os.name != "nt":
            self.assertEqual(os.stat(watch.KEY_FILE).st_mode & 0o777, 0o600)

    def test_how_often(self):
        h, now = watch.Helper(), time.time()
        for dt in range(0, 1201, 60):
            h.round(NODE, now + dt)
        self.assertEqual(len(self.posts()), 3)                             # at once, after 10 and after 20 minutes
        for dt in (1260, 1320, 1380):
            h.round({**NODE, "taken_back": 30}, now + dt)                  # many blocks taken back: once more, not again and again
        self.assertEqual(len(self.posts()), 4)
        self.assertEqual(len({a["key"] for a in self.posts()}), 1)
        again = watch.Helper()
        again.round(NODE, now)                                             # after a restart it is the same helper
        self.assertEqual(len({a["key"] for a in self.posts()}), 1)
        self.assertIsNone(h.round({}, now + 9999))                         # no synchronised node: nothing to say
        self.assertEqual(len(self.posts()), 5)

    def test_not_sent(self):
        h, now = watch.Helper(), time.time()
        with mock.patch.object(watch, "_send", side_effect=[False, True]) as send:
            self.assertIs(h.round(NODE, now), False)
            self.assertIs(h.round(NODE, now + 30), False)
            self.assertIs(h.round(NODE, now + 61), True)                   # tries again after a minute
        self.assertEqual(send.call_count, 2)

    def test_off(self):
        self.watch.round(time.time())
        n = len(self.got)
        self.settings["watch_share"] = True
        with mock.patch.dict(core.ONLINE, watch=False):
            self.watch.round(time.time())
        with mock.patch.object(watch, "BOARD", ""):
            self.watch.round(time.time())
        self.assertEqual((watch.last(), watch.problems(), len(self.got)), ({"on": False}, [], n))


class Own(unittest.TestCase):
    def test_limits(self):
        rows = {k: ok for k, _, ok in watch.own({**NODE, "taken_back": 60, "peers": 1}, 9000, 45)}
        self.assertEqual(rows, {"reorg": False, "peers": False, "lag": False, "pool": False})
        self.assertEqual(watch.own({}, 9000, None), [])
        self.assertEqual(watch.pool_share(["a"] * 500 + ["b"] * 1500, "a"), 25)
        self.assertIsNone(watch.pool_share(["a"] * 10, "a"))

    def test_node(self):
        answers = {"getServerInfo": {"isSynced": True, "networkId": "mainnet"}, "getBlockDagInfo": {"sink": "a", "virtualDaaScore": "5"}, "getConnectedPeerInfo": {"peerInfo": [{"is_outbound": True}, {}]},
                   "getVirtualChainFromBlock": {"removedChainBlockHashes": ["x"] * 7}}
        node = watch.Node()
        with mock.patch.object(watch.websocket, "create_connection"), mock.patch.object(node, "ask", side_effect=lambda m, p=None: answers[m]):
            self.assertEqual(node.look("ws://x", 100), {"daa": 5, "taken_back": 0, "peers": 1})
            answers["getBlockDagInfo"] = {"sink": "b", "virtualDaaScore": 9}
            self.assertEqual(node.look("ws://x", 160)["taken_back"], 7)
            self.assertEqual(node.look("ws://x", 160 + watch.MEMORY + 1)["taken_back"], 0)
            for info in ({"isSynced": False, "networkId": "mainnet"}, {"isSynced": True, "networkId": "testnet-10"}):
                answers["getServerInfo"] = info
                self.assertEqual(node.look("ws://x", 200), {})

    def test_words(self):
        self.assertTrue(monitor.ALERT_NAMES["watch"])


if __name__ == "__main__":
    unittest.main()

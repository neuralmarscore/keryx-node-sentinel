"""The server of the new dashboard: page, live values, translations, and who may talk to it.
Run from the repository root:  python -m unittest discover -s tests -v"""
import os
import re
import socket
import sys
import tempfile
import unittest
from unittest import mock

HOME = tempfile.mkdtemp(prefix="sentinel-web-test-")
os.environ.setdefault("KERYX_HOME", HOME)
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

try:
    from fastapi.testclient import TestClient
    from starlette.websockets import WebSocketDisconnect
except ImportError as e:
    raise unittest.SkipTest(f"pip install -r requirements-web.txt httpx2 ({e})")

from sentinel.web import server  # noqa: E402

BASE = "http://localhost:8510"
CARD = {"index": 0, "name": "NVIDIA GeForce RTX 5060 Ti", "temp": 58.0, "vram_pct": 80.0, "vram_gib": 16.0, "power": 165.0,
        "bus": 1, "fan": 55.0, "util": 99.0, "vendor": "NVIDIA"}


def api(*mhs, bus=(1, 2, 3)):
    return {"per_gpu": [{"busid": b, "mhs": m, "temp": None, "fan": None} for b, m in zip(bus, mhs)], "total_mhs": sum(mhs)}


class Server(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(server.create_app(), base_url=BASE)

    def test_page_and_headers(self):
        r = self.client.get("/")
        self.assertEqual(r.status_code, 200)
        self.assertIn("NODE SENTINEL", r.text)
        self.assertIn("default-src 'self'", r.headers["content-security-policy"])
        for f in ("app.js", "rig3d.js", "style.css", "favicon.svg", "icons.svg", "vendor/three.min.js", "fonts/rajdhani-latin-600-normal.woff2"):
            self.assertEqual(self.client.get("/" + f).status_code, 200, f)

    def test_config_does_not_give_away_settings(self):
        with mock.patch.object(server.core, "load_state", return_value={"address": "keryx:secret", "webhook_url": "x", "lang": "de"}):
            c = self.client.get("/api/config").json()
        self.assertEqual(set(c), {"version", "langs", "lang", "still", "classic_port"})
        self.assertEqual(c["lang"], "de")

    def test_translations(self):
        self.assertEqual(self.client.get("/api/i18n/de").json()["Hottest GPU"], "Heißeste GPU")
        self.assertEqual(self.client.get("/api/i18n/en").json(), {})
        self.assertEqual(self.client.get("/api/i18n/xx").status_code, 404)

    def test_only_this_pc_and_no_foreign_websites(self):
        for host in ("evil.example", "localhost.evil.example", "127.0.0.1.evil.example", socket.gethostname() + ".evil.example"):
            self.assertEqual(self.client.get("/api/live", headers={"host": host}).status_code, 403, host)
        for host in ("127.0.0.1:8510", "192.168.1.20:8443", "[::1]:8510", socket.gethostname()):
            self.assertEqual(self.client.get("/api/health", headers={"host": host}).status_code, 200, host)
        self.assertEqual(self.client.get("/api/health", headers={"origin": "https://evil.example"}).status_code, 403)

    def test_live_stream(self):
        with mock.patch.object(server, "snapshot", return_value={"mhs": 1.9}) as snap:
            with self.client.websocket_connect("/ws", headers={"host": "localhost:8510", "origin": BASE}) as ws:
                self.assertEqual(ws.receive_json(), {"mhs": 1.9})
                self.assertEqual(ws.receive_json(), {"mhs": 1.9})
            self.assertGreaterEqual(snap.call_count, 2)
            with self.assertRaises(WebSocketDisconnect):
                with self.client.websocket_connect("/ws", headers={"host": "localhost:8510", "origin": "https://evil.example"}):
                    pass


class Snapshot(unittest.TestCase):
    def take(self, cards, miner, log=None, age=None):
        with mock.patch.object(server.hardware, "gpu_readings", return_value=cards), \
             mock.patch.object(server.sources, "fetch_miner_api", return_value=miner), \
             mock.patch.object(server.monitor, "file_age", return_value=age), \
             mock.patch.object(server.monitor, "get_miner_stats", return_value=log or {"ok": False, "hashrate": "–"}):
            return server.snapshot()

    def test_values_from_the_miner_api(self):
        s = self.take([CARD, {**CARD, "index": 1, "bus": 2, "temp": 90.0, "power": 200.0, "vram_pct": 60.0}], {**api(1.92, 1.71), "accepted": 7})
        self.assertTrue(s["mining"])
        self.assertAlmostEqual(s["mhs"], 3.63)
        self.assertEqual((s["temp"], s["watt"], s["source"]), (90.0, 365.0, "api"))
        self.assertEqual((s["vram"], s["accepted"]), (70.0, 7))
        self.assertEqual([(g["name"], g["mhs"], g["tier"], g["level"]) for g in s["gpus"]],
                         [("RTX 5060 Ti", 1.92, "T2", "cool"), ("RTX 5060 Ti", 1.71, "T2", "hot")])

    def test_log_only_counts_while_it_is_written(self):
        log = {"ok": True, "hashrate": "1.737 Mhash/s"}
        s = self.take([CARD], None, log, age=10)
        self.assertEqual((s["source"], round(s["gpus"][0]["mhs"], 3)), ("log", 1.737))
        s = self.take([CARD], None, log, age=4000)
        self.assertEqual((s["source"], s["mhs"], s["mining"]), (None, None, False))

    def test_nothing_found(self):
        s = self.take([], None)
        self.assertEqual((s["gpus"], s["temp"], s["watt"], s["mhs"]), ([], None, None, None))


class PageTexts(unittest.TestCase):
    @staticmethod
    def read(name):
        with open(os.path.join(server.STATIC, name), encoding="utf-8") as f:
            return f.read()

    def test_every_text_of_the_page_is_translated(self):
        read = self.read
        js, html = read("app.js"), read("index.html")
        texts = {t.replace("&amp;amp;", "&amp;") for t in re.findall(r'data-t="([^"]+)"', html)}
        tabs = re.findall(r'\["\w+", "([^"]+)", "\w+", \d\]', js)
        cards = re.findall(r'^  \["([^"]+)", "\w+", "([^"]+)", \d,', js, re.M)
        self.assertEqual((len(tabs), len(cards)), (8, 6))
        texts |= set(tabs) | {name for name, _unit in cards} | {"kH/s per W"}
        for call in re.findall(r"\bT\((.*)", js):
            texts |= {t for t in re.findall(r'"([^"]{4,})"', call.split("), ")[0]) if " " in t or t[0].isupper()}
        self.assertGreater(len(texts), 30)
        self.assertEqual([t for t in sorted(texts) if t not in server.core.TR], [])

    def test_every_icon_exists(self):
        have = set(re.findall(r'<symbol id="(\w+)"', self.read("icons.svg")))
        js = self.read("app.js")
        used = set(re.findall(r'\["\w+", "[^"]+", "(\w+)", \d\]', js)) | set(re.findall(r'^  \["[^"]+", "(\w+)", "[^"]+", \d,', js, re.M))
        self.assertGreater(len(used), 8)
        self.assertEqual(used - have, set())


if __name__ == "__main__":
    unittest.main()

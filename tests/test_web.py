"""The server of the new dashboard: page, live values, translations, and who may talk to it.
Run from the repository root:  python -m unittest discover -s tests -v"""
import os
import re
import socket
import sqlite3
import sys
import tempfile
import time
import unittest
from html import unescape
from unittest import mock

HOME = tempfile.mkdtemp(prefix="sentinel-web-test-")
os.environ.setdefault("KERYX_HOME", HOME)
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

try:
    from fastapi.testclient import TestClient
    from starlette.websockets import WebSocketDisconnect
except ImportError as e:
    raise unittest.SkipTest(f"pip install -r requirements.txt httpx2 ({e})")

from sentinel import walletwatch  # noqa: E402
from sentinel.web import ai, earnings, farm, info, mining, server, settings  # noqa: E402

BASE = "http://localhost:8501"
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
        for f in ("app.js", "rig3d.js", "style.css", "favicon.svg", "icons.svg", "charts.js", "dom.js", "kit.js", "mining.js", "gpus.js", "earnings.js", "farm.js", "ai.js", "gateway.js", "info.js", "settings.js", "markdown.js", "vendor/three.min.js", "fonts/rajdhani-latin-600-normal.woff2"):
            self.assertEqual(self.client.get("/" + f).status_code, 200, f)

    def test_config_does_not_give_away_settings(self):
        with mock.patch.object(server.core, "load_state", return_value={"address": "keryx:secret", "webhook_url": "x", "lang": "de"}):
            c = self.client.get("/api/config").json()
        self.assertEqual(set(c), {"version", "langs", "lang", "still", "privacy_ack"})
        self.assertEqual(c["lang"], "de")

    def test_translations(self):
        self.assertEqual(self.client.get("/api/i18n/de").json()["Hottest GPU"], "Heißeste GPU")
        self.assertEqual(self.client.get("/api/i18n/en").json(), {})
        self.assertEqual(self.client.get("/api/i18n/xx").status_code, 404)

    def test_only_this_pc_and_no_foreign_websites(self):
        for host in ("evil.example", "localhost.evil.example", "127.0.0.1.evil.example", socket.gethostname() + ".evil.example"):
            self.assertEqual(self.client.get("/api/live", headers={"host": host}).status_code, 403, host)
        for host in ("127.0.0.1:8501", "192.168.1.20:8443", "[::1]:8501", socket.gethostname()):
            self.assertEqual(self.client.get("/api/health", headers={"host": host}).status_code, 200, host)
        self.assertEqual(self.client.get("/api/health", headers={"origin": "https://evil.example"}).status_code, 403)

    def test_live_stream(self):
        with mock.patch.object(server, "reading", return_value={"mhs": 1.9}) as snap, \
             mock.patch.object(server.mining, "details", side_effect=ValueError("broken")), self.assertLogs("sentinel.web"):
            with self.client.websocket_connect("/ws", headers={"host": "localhost:8501", "origin": BASE}) as ws:
                for _ in range(2):      # an error in the slower values does not stop the live values
                    self.assertEqual(ws.receive_json(), {"mhs": 1.9, "details": None})
            self.assertGreaterEqual(snap.call_count, 2)
            with self.assertRaises(WebSocketDisconnect):
                with self.client.websocket_connect("/ws", headers={"host": "localhost:8501", "origin": "https://evil.example"}):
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


WALLET = "keryx:" + "qpzry9x8gf2tvdw0s3jn54khce6mua7l" * 2


class Details(unittest.TestCase):
    """Wallet, earnings, holder reward and history of the MINING & RIG tab."""
    LOG = {"escrow": 12.0, "sec_per_block": 864.0, "blocks": 3, "hashrate": "–", "ai_requests": 1, "shares_ok": 90, "shares_bad": 10, "ok": True}
    LIVE = {"mhs": 2.0, "watt": 200.0, "gpus": [{"tier": "T1", "temp": 60}, {"tier": "T3", "temp": 70}]}

    def setUp(self):
        self.era()
        self.addCleanup(self.era)

    @staticmethod
    def era():
        """Back to the values before First Contact, whatever the date is."""
        mining.core._ERA.update(active=None, seen=False)
        mining.core.set_era(5)

    def take(self, state, reward=None, node=True, asked=None, daa=5):
        conn = {"connected": True, "daa": daa, "difficulty": 1e9, "bps": 10.0, "balance": 700.0, "fresh": node}

        def holder(address, on):
            if asked is not None:
                asked.append((address, on))
            return reward
        s = mining.sources
        with mock.patch.object(mining.core, "load_state", return_value=state), mock.patch.dict(mining.core.ONLINE), \
             mock.patch.object(mining.history, "_conn", side_effect=sqlite3.OperationalError), \
             mock.patch.multiple(s, start_feed=mock.DEFAULT, start_node=mock.DEFAULT, fetch_holder_reward=holder,
                                 fetch_miner_api=lambda u: None, fetch_krx_quote=lambda on: (0.001, "x", 1.0), fetch_fx_rate=lambda c, on: (0.5, True),
                                 fetch_wallet_balance=lambda a, on: (None, ""), fetch_service_status=lambda a, on: None,
                                 fetch_pool_stats=lambda u, a: ({"pending": 4.0}, ""), radar_entries=lambda *a: []) as m, \
             mock.patch.multiple(mining.monitor, get_miner_stats=lambda p: self.LOG, health_checks=lambda *a: [("hot", "GPU very hot: {t} °C.", {"t": "90"})]):
            m["start_feed"].return_value.snapshot.return_value = m["start_node"].return_value.snapshot.return_value = conn
            return mining.details(self.LIVE), mining.network()

    def test_solo(self):
        d, net = self.take({"address": WALLET + ".rig1", "kwh_price": 0.5, "currency": "EUR"})
        self.assertEqual((d["wallet"]["krx"], d["wallet"]["source"], d["tier"]), (700.0, "own node (wRPC)", "T3"))
        self.assertAlmostEqual(d["earn"]["blocks_day"], 100)
        # 100 blocks a day = 405 KRX miner cut, 700 KRX held = 1.7 days: lowest bracket, 5 %
        self.assertEqual((d["holder"]["pct"], d["holder"]["index"], d["holder"]["source"]), (5, 0, "estimate from hashrate"))
        self.assertAlmostEqual(d["earn"]["per_block"], 5.4 * 0.75 * 0.85 * 0.05 + 5.4 * 0.2)
        self.assertAlmostEqual(d["earn"]["cost_day"], 2.4)
        self.assertAlmostEqual(d["earn"]["net_day"], d["earn"]["krx_day"] * 0.0005 - 2.4)
        self.assertEqual((net["source"], net["mhs"], net["bpm"]), ("own node (wRPC)", 20000.0, 600.0))
        self.assertEqual(d["alerts"], [["GPU very hot: {t} °C.", {"t": "90"}]])

    def test_pool_and_explorer_values(self):
        reward = {"is_miner": True, "pct": 90.0, "ratio": 101.0, "production": 50.0, "counted": 50.0, "probation": False,
                  "next_pct": 95.0, "next_need": 450.0, "income": None}
        d, _ = self.take({"address": WALLET, "mode": "Pool", "pool_id": "p", "pool_addrs": {"p": "keryx:pool"}, "pool_fee": 1.0, "pool_api": "http://x"}, reward)
        self.assertEqual((d["wallet"]["pending"], d["holder"]["index"], d["holder"]["next_ratio"]), (4.0, 10, 110))
        self.assertAlmostEqual(d["earn"]["share"], 2 / 20000)
        self.assertAlmostEqual(d["earn"]["per_block"], (5.4 * 0.75 * 0.85 * 0.9 + 5.4 * 0.2) * 0.99)

    def test_first_contact_switches_the_page(self):
        core, state = mining.core, {"address": WALLET}
        before, _ = self.take(state, daa=core.FIRST_CONTACT_DAA - 1)
        self.assertEqual((before["first_contact"], before["tiers"][0]["reward"], before["tiers"][0]["price"]), (False, 45, 0.5))
        self.take(state, daa=core.FIRST_CONTACT_DAA)            # the quick values of this tick switch the tables
        after, _ = self.take(state, daa=core.FIRST_CONTACT_DAA)
        self.assertEqual((after["first_contact"], after["tiers"][0]["reward"], after["ladder"][-1][0]), (True, 25, 240))
        self.assertAlmostEqual(after["tiers"][0]["price"], core.INFERENCE_USD["T0"][0] / 0.001)     # at the live KRX price
        self.assertEqual(after["subsidy"], 4.88082855)
        self.assertAlmostEqual(after["earn"]["per_block"], 4.88082855 * (0.75 * core.TIER_INFO["T3"][4] / 100 * after["holder"]["pct"] / 100 + 0.2))

    def test_privacy_switch_counts(self):
        asked = []
        with mock.patch.object(mining.core, "_OFF", False):
            with mock.patch.dict(mining.core.ONLINE), mock.patch.object(mining.core, "load_state", return_value={"online_wallet": False}):
                mining.service.configure()
                self.take({"address": WALLET, "online_wallet": False}, asked=asked)
        self.assertEqual(asked, [(WALLET, False)])

    def test_no_address(self):
        d, _ = self.take({}, node=False)
        self.assertEqual((d["currency"], d["holder_address"]), ("USD", False))

    def test_history_is_read_only(self):
        path = os.path.join(tempfile.mkdtemp(), "keryx_data.db")
        with mock.patch.object(mining.monitor, "DB_FILE", path):
            self.assertEqual(mining.history.columns(900)["t"], [])      # no file yet, and none is made
            self.assertFalse(os.path.exists(path))
            c, now = sqlite3.connect(path), time.time()
            c.execute("CREATE TABLE metrics (ts REAL PRIMARY KEY, temp REAL, vram REAL, ram REAL, bpm REAL, mhs REAL, power REAL)")
            c.executemany("INSERT INTO metrics VALUES (?,?,?,?,?,?,?)", [(now - 2000, 1, 1, 1, 1, 1, 1), (now - 300, 60, 80, 50, 600, 2.0, 0), (now - 20, 62, 80, 50, 600, 2.2, 165)])
            c.commit()
            c.close()
            h = mining.history.columns(900)
            self.assertEqual((h["mhs"], h["watt"], h["temp"]), ([2.0, 2.2], [None, 165.0], [60.0, 62.0]))
            conn = mining.history._conn()
            with self.assertRaises(sqlite3.OperationalError):
                conn.execute("DELETE FROM metrics")
            conn.close()
        self.assertEqual(TestClient(server.create_app(), base_url=BASE).get("/api/history/rig/5").status_code, 404)


OWN = {"x-sentinel": "1"}         # what the page sends along with every change


class Earnings(unittest.TestCase):
    """Calculator and pool list."""
    ASK = {"mhs": 2.0, "net": 20000.0, "tier": "T3", "holder": 60, "pool": True, "fee": 1.0, "inference": 5.0, "subsidy": 5.4}
    LIVE = {"net": {"bpm": 600.0}, "gpus": [{"vram_gib": 24.0}], "details": {"tier": "T3", "price": {"fiat": 0.001}, "earn": {"watts": 200.0},
                                                                          "holder": {"pct": 60, "ratio": 63.0}}}

    def setUp(self):
        Details.era()
        self.addCleanup(Details.era)
        self.saved, self.reserve = {}, None
        self.state = {"address": WALLET, "kwh_price": 0.5, "pool_addrs": {"suprnova": WALLET}}
        for p in (mock.patch.object(mining.core, "load_state", side_effect=lambda: {**self.state, **self.saved}),
                  mock.patch.object(mining.core, "save_state", side_effect=lambda **kw: self.saved.update(kw)),
                  mock.patch.object(mining.sources, "fetch_holder_reward", return_value={"is_miner": True, "pct": 90.0}),
                  mock.patch.object(mining.sources, "fetch_tier_reserve", side_effect=lambda on: self.reserve if on else None),
                  mock.patch.object(mining.history, "expected_krx", return_value=(100.0, 86400.0)),
                  mock.patch.object(mining.history, "wallet_stats", return_value={"received": 90.0})):
            p.start()
            self.addCleanup(p.stop)
        self.client = TestClient(server.create_app(), base_url=BASE, headers=OWN)

    def test_same_formula_as_the_normal_sentinel(self):
        a = earnings.calculate(earnings.Question(**self.ASK), self.LIVE)
        e = earnings.calc.estimate(2.0, 20000.0, 85, 60, 5.4, 10.0, 1.0, True, 5.0, 0.001, 200.0, 0.5)
        self.assertEqual(a["now"], e)
        self.assertAlmostEqual(e["total"], 86.4 * (5.4 * .75 * .85 * .6 + 5.4 * .2) * .99 + 5)
        self.assertEqual([t["tier"] for t in a["tiers"]], [t[0] for t in mining.core.INFERENCE_TIERS])
        self.assertAlmostEqual(a["tiers"][3]["total"], e["total"])
        self.assertEqual((a["pools"]["suprnova"]["bracket"], a["pools"]["neuropool"]["bracket"], a["pools"]["keryxpool"]["krx_day"]), (90.0, None, None))
        self.assertGreater(a["pools"]["suprnova"]["krx_day"], a["pools"]["neuropool"]["krx_day"])
        self.assertEqual(a["luck"], {"expected": 100.0, "days": 1.0, "received": 90.0})
        self.assertEqual((a["first_contact"]["tier"], a["first_contact"]["holder"]), ("T3", 30))
        mining.core.set_era(mining.core.FIRST_CONTACT_DAA)
        self.assertIsNone(earnings.calculate(earnings.Question(**self.ASK), self.LIVE)["first_contact"])

    def test_tier_share(self):
        share = {"1h": {"T1": 47.0, "T4": 53.0}, "24h": {"T1": 59.0, "T4": 41.0}, "7d": {"T1": 70.0, "T4": 30.0}}
        online = {"tiers": {1: {"model": "x", "slots": 9, "miners": 4}}}
        with mock.patch.object(mining.sources, "fetch_tier_share", side_effect=lambda period, on: share[period] if on else None), \
             mock.patch.object(mining.sources, "fetch_providers", side_effect=lambda on: online if on else None):
            self.assertEqual(self.client.get("/api/tier-share").json(), {"on": True, "share": share, "miners": {"T1": 4}, "reserve": None, "growing": [{"tier": "T4", "day": 41.0, "week": 30.0}]})
            with mock.patch.dict(mining.core.ONLINE, keryx=False):
                self.assertEqual(self.client.get("/api/tier-share").json(), {"on": False, "share": dict.fromkeys(share), "miners": None, "reserve": None, "growing": []})

    def test_tier_history(self):
        import tempfile as tf
        from sentinel import monitor
        r = monitor.Recorder.__new__(monitor.Recorder)
        r.error = ""
        with tf.TemporaryDirectory() as d, mock.patch.object(monitor, "DB_FILE", os.path.join(d, "t.db")):
            self.assertEqual(self.client.get("/api/tier-history/1").json()["t"], [])        # nothing recorded yet
            r._init_db()
            now = (time.time() // 3600) * 3600 - 7200
            for ago, share, reserve in ((91 * 86400, {"T4": 1.0}, None), (1200, {"T4": 30.0}, {"krx": 9.0, "need": 5.0}), (600, None, {"krx": 8.0, "need": 5.0}), (0, {"T4": 41.0}, None), (0, None, None)):
                with mock.patch.object(monitor.time, "time", return_value=now - ago):
                    r.record_tiers(share, reserve)
            self.assertEqual(r.error, "")
            h = self.client.get("/api/tier-history/1").json()
            self.assertEqual((h["share"], h["reserve"], h["need"]), ({"T4": [30.0, None, 41.0]}, [9.0, 8.0, None], [5.0, 5.0, None]))
            with r._conn() as c:
                self.assertEqual(c.execute("SELECT COUNT(*) FROM tiers").fetchone()[0], 3)      # older than 90 days is gone
        self.assertEqual(self.client.get("/api/tier-history/3").status_code, 404)

    def test_reasons_and_what_brings_more(self):
        core = mining.core
        core.set_era(core.FIRST_CONTACT_DAA)
        day = {"n": 100, "mhs": 2.0, "net": 1000.0, "price": .001, "subsidy": 4.9, "fee": 0.0, "paid": 40.0, "holder": 95.0, "tier": "T1"}
        with mock.patch.object(mining.history, "factors", side_effect=lambda secs, offset=0: day if offset else {**day, "net": 1100.0}):
            w = earnings.why()
        self.assertAlmostEqual(w["result"]["change"], (1 / 1.1 - 1) * 100)
        self.assertEqual((w["result"]["parts"][0]["key"], w["tiers"], w["hours"]), ("net", ["T1", "T1"], [16.7, 16.7]))
        with mock.patch.object(mining.history, "factors", side_effect=lambda secs, offset=0: None if offset else day):
            self.assertEqual(earnings.why(), {"result": None, "tiers": None, "hours": [0.0, 16.7]})

        live = {"mhs": 2.0, "net": {"mhs": 1000.0, "bpm": 600.0}, "gpus": [{"vram_gib": 15.9, "tier": "T2"}],
                "details": {"tier": "T1", "pool": False, "pool_fee": 0.0, "price": {"fiat": .001}, "kwh": .5, "subsidy": 4.9, "earn": {"watts": 150.0},
                            "holder": {"pct": 90, "next_pct": 95, "missing": 500.0, "ratio": 210.0, "production": 50.0, "probation": False}}}
        b = earnings.better(live)
        full = 864000 * .002 * 4.9
        self.assertAlmostEqual(b["now"]["krx"], full * (.75 * .40 * .90 + .2))
        self.assertEqual([(h["pct"], h["missing"]) for h in b["holder"]], [(95, 500.0), (100, 1500.0)])
        self.assertAlmostEqual(b["holder"][1]["krx"], full * .75 * .40 * .10)
        self.assertEqual([(t["tier"], t["tight"]) for t in b["tiers"]], [("T2", True)])        # 15.9 GiB for a 16 GB model
        self.assertAlmostEqual(b["tiers"][0]["krx"], full * .75 * .15 * .90)
        self.assertAlmostEqual(b["power"]["saves"], .18)
        live["details"]["pool"], live["details"]["kwh"] = True, 0
        b = earnings.better(live)
        self.assertEqual((b["holder"], b["power"]), ([], None))
        self.assertIsNone(earnings.better({"mhs": None, "net": {"mhs": 1.0}, "gpus": [], "details": {"tier": "T1"}}))
        self.assertEqual(self.client.get("/api/insight").json()["better"], None)

    def test_records_of_the_earnings_and_news_of_the_own_tier(self):
        from sentinel import monitor
        s, core = mining.service, mining.core
        core.set_era(core.FIRST_CONTACT_DAA)
        r = monitor.Recorder.__new__(monitor.Recorder)
        r.error, r.averages = "", lambda secs: (2.0, 150.0, 100)
        sent, self.reserve = [], {"krx": 50.0, "need": 100.0, "fill": .5, "max": 360000}
        alerter = mock.Mock(**{"channels.return_value": ["push"], "send.side_effect": lambda text, urgent: sent.append(text) or ""})
        net = {"daa": core.FIRST_CONTACT_DAA, "difficulty": 5e7, "bps": 10.0}
        share = {"24h": {"T5": 20.0}, "7d": {"T5": 10.0}}
        with tempfile.TemporaryDirectory() as d, mock.patch.object(monitor, "DB_FILE", os.path.join(d, "t.db")), mock.patch.dict(core.ONLINE, keryx=True, wallet=True, price=True), \
             mock.patch.multiple(s, recorder=r, alerter=alerter, connections=lambda: (net, {**net, "fresh": False, "balance": None})), \
             mock.patch.object(s.hardware, "gpu_readings", return_value=[{"vram_gib": 96.0}]), \
             mock.patch.multiple(s.sources, fetch_tier_share=lambda p, on: share[p], fetch_krx_quote=lambda on: (.001, "x", None),
                                 fetch_holder_reward=lambda a, on: {"is_miner": True, "pct": 90.0, "tier": "T5"}):
            r._init_db()
            s._log_round()
            s._log_round()
            f = r.factors(60)
        self.assertEqual(r.error, "")
        self.assertEqual((f["n"], f["mhs"], f["net"], f["price"], f["paid"], f["holder"], f["tier"]), (2, 2.0, 1000.0, .001, 150.0, 90.0, "T5"))    # not T7, which the card could run
        self.assertEqual([t.split()[2] for t in sent], ["📉", "📈"])                  # both once, not in the second round
        self.assertEqual(self.saved["tier_told"], {"reserve": True, "growing": "T5"})

    def test_short_reserve_cuts_only_the_bonus(self):
        mining.core.set_era(mining.core.FIRST_CONTACT_DAA)
        full = {t["tier"]: t["total"] for t in earnings.calculate(earnings.Question(**self.ASK), self.LIVE)["tiers"]}
        self.reserve = {"krx": 50.0, "need": 100.0, "fill": .5, "max": 360000}
        half = {t["tier"]: t["total"] for t in earnings.calculate(earnings.Question(**self.ASK), self.LIVE)["tiers"]}
        self.assertEqual([t for t in full if half[t] != full[t]], ["T5", "T6", "T7", "T8"])
        self.assertAlmostEqual(full["T5"] - half["T5"], 86.4 * 5.4 * .75 * .5 * .6 * .99)      # 200 % becomes 150 %

    def test_wrong_input(self):
        for change in ({"tier": "T99"}, {"mhs": -1}, {"holder": 101}, {"fee": "x"}):
            self.assertEqual(self.client.post("/api/calc", json={**self.ASK, **change}).status_code, 422, change)
        self.assertEqual(self.client.post("/api/calc", json=self.ASK).status_code, 200)      # also before the first live values

    def test_choose_a_pool(self):
        c = self.client
        for server_ in ("stratum+tcp://host:1 & calc", "", "http://x:1"):
            self.assertEqual(c.post("/api/pools/use", json={"id": "suprnova", "server": server_}).status_code, 422, server_)
        self.assertEqual(c.post("/api/pools/use", json={"id": "nope", "server": "host:1"}).status_code, 422)
        self.assertEqual(c.post("/api/pools/address", json={"id": "suprnova", "address": "bitcoin:1"}).status_code, 422)
        self.assertEqual(self.saved, {})
        r = c.post("/api/pools/use", json={"id": "suprnova", "server": "stratum+tcp://krx.suprnova.cc:4401"})
        self.assertEqual(r.json(), {"name": "Suprnova", "server": "stratum+tcp://krx.suprnova.cc:4401"})
        self.assertEqual((self.saved["mode"], self.saved["pool_id"], self.saved["pool_fee"], self.saved["pool_addr"]), ("Pool", "suprnova", 1.0, WALLET))
        self.assertEqual(c.get("/api/pools").json()["current"], "suprnova")

    def test_other_websites_cannot_change_anything(self):
        plain = TestClient(server.create_app(), base_url=BASE)
        for path in ("/api/pools/use", "/api/farm/unlock", "/api/farm/command"):
            self.assertEqual(plain.post(path, json={}).status_code, 403, path)
            self.assertEqual(plain.post(path, json={}, headers={**OWN, "origin": "https://evil.example"}).status_code, 403, path)


class Farm(unittest.TestCase):
    """Rigs, control password and commands. No rig is really asked."""
    STATUS = {"os_version": "0.4.0", "gpus": [{"index": 0}]}

    def setUp(self):
        farm._keys.clear()
        self.calls = []
        self.poller = mock.Mock()
        self.poller.snapshot.return_value = [
            {"name": "This PC", "local": True, "ok": True, "data": {**api(2.0), "accepted": 5, "rejected": 1, "invalid": 1}, "last_ok": time.time()},
            {"name": "Rig-2", "local": False, "secure": True, "ok": True, "data": {**api(3.0, 3.0), "accepted": None}, "last_ok": time.time(), "control": self.STATUS, "error": ""},
            {"name": "Rig-3", "local": False, "ok": False, "data": None, "last_ok": None}]
        home = tempfile.mkdtemp()
        for p in (mock.patch.object(farm, "poller", return_value=self.poller),
                  mock.patch.object(farm.control, "call", side_effect=lambda rig, op, args=None, **k: self.calls.append((rig, op, args)) or []),
                  *(mock.patch.object(farm.control, n, os.path.join(home, n)) for n in dir(farm.control) if n.endswith("_FILE"))):
            p.start()
            self.addCleanup(p.stop)
        self.client = TestClient(server.create_app(), base_url=BASE, headers=OWN)

    def test_everyone_sees_the_rigs_but_not_their_details(self):
        live = {"gpus": [{}], "net": {"mhs": 8000.0, "bpm": 600.0}, "details": {"earn": {"per_block": 2.0}, "price": {"fiat": 0.001}}}
        o = farm.overview(live, False)
        self.assertEqual([(r["name"], r["state"], r["mhs"], r["gpus"]) for r in o["rigs"]], [("This PC", "ok", 2.0, 1), ("Rig-2", "ok", 6.0, 2), ("Rig-3", "bad", None, 0)])
        self.assertEqual((o["mhs"], o["gpus"], o["rejected"]), (8.0, 3, 2))
        self.assertAlmostEqual(o["krx_day"], 0.001 * 864000 * 2.0)
        self.assertEqual(o["control"], {"unlocked": False, "password": False})

    def test_password(self):
        c = self.client
        self.assertEqual(c.post("/api/farm/command", json={"rig": "Rig-2", "op": "reboot"}).status_code, 401)
        self.assertEqual(c.post("/api/farm/password", json={"password": "short"}).status_code, 400)
        r = c.post("/api/farm/password", json={"password": "long enough"})
        self.assertEqual(r.status_code, 200)
        cookie = r.headers["set-cookie"].lower()
        self.assertTrue("httponly" in cookie and "samesite=strict" in cookie, cookie)
        self.assertEqual(c.get("/api/farm").json()["control"]["rigs"][0]["name"], "Rig-2")
        self.assertEqual(c.post("/api/farm/password", json={"password": "another one"}).status_code, 409)
        self.assertEqual(c.post("/api/farm/lock").status_code, 200)
        self.assertFalse(c.get("/api/farm").json()["control"]["unlocked"])
        self.assertEqual(c.post("/api/farm/unlock", json={"password": "wrong one"}).status_code, 403)
        self.assertEqual(c.post("/api/farm/unlock", json={"password": "long enough"}).status_code, 200)
        for key in farm._keys:
            farm._keys[key] = time.time() - 1       # 12 hours later
        self.assertEqual(c.post("/api/farm/command", json={"rig": "Rig-2", "op": "reboot"}).status_code, 401)
        self.assertEqual(self.calls, [])

    def test_every_change_needs_the_password(self):
        paths = [r.path for r in farm.router(dict).routes if "POST" in r.methods]
        self.assertGreater(len(paths), 11)
        for path in set(paths) - {"/api/farm/password", "/api/farm/unlock", "/api/farm/lock"}:
            self.assertEqual(self.client.post(path, json={}).status_code, 401, path)

    def test_commands(self):
        c = self.client
        c.post("/api/farm/password", json={"password": "long enough"})
        c.post("/api/farm/command", json={"rig": "Rig-2", "op": "miner_restart"})
        c.post("/api/farm/overclock", json={"rig": "Rig-2", "gpus": {"0": {"pl": 150, "fan": 0}, "1": {}}, "seconds": 60})
        c.post("/api/farm/watchdog", json={"rig": "Rig-2", "enabled": True, "stall_minutes": 10, "max_restarts_per_hour": 3, "reboot_on_gpu_lost": False})
        self.assertEqual(self.calls, [("Rig-2", "miner_restart", None), ("Rig-2", "oc_apply", {"gpus": {"0": {"pl": 150}, "1": {}}, "trial_seconds": 60}),
                                      ("Rig-2", "watchdog_set", {"enabled": True, "stall_minutes": 10, "max_restarts_per_hour": 3, "reboot_on_gpu_lost": False})])
        for path, body in (("command", {"rig": "Rig-2", "op": "unpair_me"}), ("overclock", {"rig": "Rig-2", "gpus": {"0": {"pl": 5000}}}),
                           ("watchdog", {"rig": "Rig-2", "enabled": True, "stall_minutes": 0, "max_restarts_per_hour": 3, "reboot_on_gpu_lost": True})):
            self.assertEqual(c.post(f"/api/farm/{path}", json=body).status_code, 422, path)
        self.assertEqual(len(self.calls), 3)

    def test_profiles_and_errors(self):
        c = self.client
        c.post("/api/farm/password", json={"password": "long enough"})
        self.assertEqual(c.post("/api/farm/profile/save", json={"name": "Quiet", "values": {}}).status_code, 400)
        self.assertEqual(c.post("/api/farm/profile/save", json={"name": "Quiet", "values": {"pl": 120}}).status_code, 200)
        self.assertEqual(c.post("/api/farm/profile/try", json={"name": "Quiet", "rigs": ["Rig-2"]}).json(), {"done": ["Rig-2"], "failed": []})
        self.assertEqual(self.calls[-1][1], "oc_apply")
        with mock.patch.object(farm.control, "call", side_effect=farm.control.ControlError("no address")):
            r = c.post("/api/farm/command", json={"rig": "Rig-2", "op": "reboot"})
            self.assertEqual((r.status_code, r.json()["detail"]), (400, "no address"))
        c.post("/api/farm/profile/delete", json={"name": "Quiet"})
        self.assertEqual(c.get("/api/farm").json()["control"]["profiles"], {})


class Ai(unittest.TestCase):
    """AI requests, keryx-gateway and paid questions. No gateway is really asked."""
    MODELS = {"base": "http://127.0.0.1:8788", "online": True, "ping_ms": 1.0, "auth": "ok", "models": [], "error": ""}

    def setUp(self):
        Details.era()
        self.addCleanup(Details.era)
        ai._keys.clear()
        ai._probes.clear()
        self.saved, self.probes, self.asked = {}, [], []
        path = os.path.join(tempfile.mkdtemp(), "keryx_data.db")
        answer = {"answer": "42", "secs": 2.0, "code": 200, "sources": [("a", "https://x")], "receipt": {"cost_sompi": 180_000_000, "network": "mainnet"}}

        def probe(url, key):
            self.probes.append((url, key))
            return self.MODELS

        def ask(*a):
            self.asked.append(a)
            return answer
        for p in (mock.patch.object(mining.core, "load_state", side_effect=lambda: dict(self.saved)),
                  mock.patch.object(mining.core, "save_state", side_effect=lambda **kw: self.saved.update(kw)),
                  mock.patch.object(mining.monitor, "DB_FILE", path), mock.patch.object(ai.gateway, "probe", side_effect=probe),
                  mock.patch.object(ai.assist, "ask_ai", side_effect=ask), mock.patch.object(ai.sources, "fetch_providers", return_value=None)):
            p.start()
            self.addCleanup(p.stop)
        self.path, self.app = path, server.create_app()
        self.client = TestClient(self.app, base_url=BASE, headers=OWN)

    def ask(self, client=None, **change):
        return (client or self.client).post("/api/ask", json={"question": "Why?", "tier": "T2", "context": "1K", **change})

    def test_the_key_stays_with_one_browser_and_one_gateway(self):
        c = self.client
        r = c.post("/api/gateway", json={"url": "http://127.0.0.1:8788", "daily": 20, "key": "secret"})
        cookie = r.headers["set-cookie"].lower()
        self.assertTrue("httponly" in cookie and "samesite=strict" in cookie and "secret" not in cookie, cookie)
        self.assertEqual(self.saved, {"ai_url": "http://127.0.0.1:8788", "ai_daily": 20.0})         # the key is not saved
        page = c.get("/api/gateway")
        self.assertTrue(page.json()["key"])
        self.assertNotIn("secret", page.text)
        self.ask()
        self.assertEqual(self.asked[-1][:2], ("http://127.0.0.1:8788/v1/chat/completions", "secret"))
        other = TestClient(self.app, base_url=BASE, headers=OWN)
        self.ask(other)
        self.assertEqual(self.asked[-1][1], "")
        other.post("/api/gateway", json={"url": "http://evil.example", "daily": 0})                 # somebody else changes the address
        self.probes.clear()
        self.assertFalse(c.get("/api/gateway").json()["key"])
        self.ask()
        self.assertEqual((self.probes, self.asked[-1][1]), ([("http://evil.example", "")], ""))

    def test_ask_and_costs(self):
        self.assertEqual(self.ask().status_code, 409)           # no gateway yet
        self.saved["ai_url"] = "http://127.0.0.1:8788/v1"
        for bad in ({"question": "  "}, {"tier": "T99"}, {"context": "2K"}):
            self.assertEqual(self.ask(**bad).status_code, 422, bad)
        self.assertEqual(TestClient(self.app, base_url=BASE).post("/api/ask", json={}).status_code, 403)
        self.assertEqual(self.asked, [])
        a = self.ask().json()
        self.assertEqual((a["answer"], a["cost"], a["network"], a["error"], a["sources"]), ("42", 1.8, "mainnet", None, [["a", "https://x"]]))
        g = self.client.get("/api/gateway").json()
        self.assertEqual((g["spent"]["today_n"], g["spent"]["today_krx"], g["requests"][0]["tier"]), (1, 1.8, "T2"))
        with open(self.path, "rb") as f:
            self.assertNotIn(b"Why?", f.read())                 # never the question

    def test_bad_address(self):
        self.assertEqual(self.client.post("/api/gateway", json={"url": "file:///etc/passwd"}).status_code, 422)
        self.assertEqual(self.saved, {})

    def test_overview(self):
        live = {"gpus": [{"name": "RTX 3090", "vram_gib": 24.0}], "details": {"pool": False, "holder": {"income": {"inference": 6.0}}}}
        now = time.time()
        c = sqlite3.connect(self.path)
        c.execute("CREATE TABLE ai_req (k TEXT PRIMARY KEY, ts REAL)")
        c.execute("CREATE TABLE ai_job (k TEXT PRIMARY KEY, t_end REAL, mode TEXT, kind TEXT, rid TEXT, t_seen REAL, t_start REAL, t_done REAL, "
                  "t_sent REAL, max_tokens INTEGER, retries INTEGER, outcome TEXT)")
        for i in range(3):
            c.execute("INSERT INTO ai_req VALUES (?,?)", (str(i), now - 60 * i - 5))
            c.execute("INSERT INTO ai_job VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", (str(i), now - 60 * i - 5, "solo", "request", "a" * 64, now - 60 * i - 30, now - 60 * i - 28,
                                                                              now - 60 * i - 8, now - 60 * i - 5, 1024, 0, "ok"))
        c.commit()
        c.close()
        log = os.path.join(tempfile.mkdtemp(), "miner.log")
        open(log, "w").close()
        with mock.patch.object(mining.sources, "miner_log_file", log):
            o = ai.overview(live)
        self.assertEqual((o["recorded"]["h24"], o["timing"]["ok"], o["per_request"], o["running"]), (3, 3, 2.0, None))
        self.assertAlmostEqual(o["jobs"][0]["gpu"], 20.0, places=3)
        self.assertEqual((len(o["jobs"][0]["id"]), o["after"]["tier"], o["after"]["tiers"][3]["model"]), (10, "T3", "Cerno-27B"))
        mining.core.set_era(mining.core.FIRST_CONTACT_DAA)
        self.assertIsNone(ai.overview(live)["after"])

    def test_prices_follow_first_contact(self):
        p = ai.prices()
        self.assertEqual((p["tiers"][2]["usd"][0], p["tiers"][2]["answer"], p["tiers"][3]["chat"]), (0.00001, 0, True))
        mining.core.set_era(mining.core.FIRST_CONTACT_DAA)
        p = ai.prices()
        self.assertAlmostEqual(p["tiers"][2]["usd"][0] + p["tiers"][2]["answer"] * 500, mining.core.request_usd("T2", "1K", 500))
        self.assertEqual((len(p["tiers"]), p["tiers"][3]["chat"]), (9, False))


class PageTexts(unittest.TestCase):
    @staticmethod
    def read(name):
        with open(os.path.join(server.STATIC, name), encoding="utf-8") as f:
            return f.read()

    def test_every_text_of_the_page_is_translated(self):
        read = self.read
        js, html = read("app.js"), read("index.html")
        texts = {unescape(t) for t in re.findall(r'data-t="([^"]+)"', html)}
        tabs = re.findall(r'\["\w+", "([^"]+)", "\w+"\]', js)
        cards = re.findall(r'^  \["([^"]+)", "\w+", "([^"]+)", \d,', js, re.M)
        self.assertEqual((len(tabs), len(cards)), (9, 6))
        texts |= set(tabs) | {name for name, _unit in cards} | {"kH/s per W"}
        for call in re.findall(r"\bT\((.*)", js):
            texts |= {t for t in re.findall(r'"([^"]{4,})"', call.split("), ")[0]) if " " in t or t[0].isupper()}
        for name in ("kit", "mining", "gpus", "earnings", "farm", "ai", "gateway", "info", "settings", "wallet", "coin"):
            tab = re.sub(r"^\s*//.*$|/\*.*?\*/", "", read(name + ".js"), flags=re.M)
            texts |= {t.replace("\\n", "\n") for t in re.findall(r'"([^"\n]*)"', tab) if len(t) > 3 and (" " in t or t[0].isupper())
                      and not re.search(r"^\d+ (min|h)$|\$\{|MH/s$|^(facts|hint|val|btn|card|cards|form|panel|say|seg) |^(POST|Arrow\w+|K7M2Q-XP9RT|Enter|/egg off|Language / .*|Sentinel|QR|F:.*|Rig-2 = .*|ONLINE|OFFLINE|Rig-2|NVIDIA GeForce | bad|noopener noreferrer)$", t)}
        for part in (farm, earnings, ai, info, settings):       # what the server answers when something is wrong
            with open(part.__file__, encoding="utf-8") as f:
                texts |= {t for t in re.findall(r'HTTPException\(\d+, "([^"]+)"', f.read()) if t not in ("unknown tier", "unknown pool", "unknown range")}
        texts |= {p["note"] for p in earnings.pools.POOLS if p.get("note")}
        with open(walletwatch.__file__, encoding="utf-8") as f:        # alerts of the wallet guard and what it answers
            guard = f.read()
        texts |= set(re.findall(r'\bT\("([^"]+)"', guard)) | set(re.findall(r'(?<!")"([A-Z][^"]+\.)"(?!")', guard[guard.index("# --- orders of the owner"):guard.index("# --- show ---")]))
        self.assertGreater(len(texts), 330)
        self.assertEqual([t for t in sorted(texts) if t not in server.core.TR], [])

    def test_every_icon_exists(self):
        have = set(re.findall(r'<symbol id="(\w+)"', self.read("icons.svg")))
        js = self.read("app.js")
        used = set(re.findall(r'\["\w+", "[^"]+", "(\w+)"\]', js + self.read("settings.js"))) | set(re.findall(r'^  \["[^"]+", "(\w+)", "[^"]+", \d,', js, re.M))
        self.assertGreater(len(used), 8)
        self.assertEqual(used - have, set())


if __name__ == "__main__":
    unittest.main()

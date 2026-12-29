"""Settings, diagnosis, support export, background service and the ways to start the Sentinel (0.33.0, without Streamlit).
Run from the repository root:  python -m unittest discover -s tests -v"""
import base64
import io
import json
import os
import re
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.request
import zipfile
from unittest import mock

HOME = tempfile.mkdtemp(prefix="sentinel-settings-test-")
os.environ.setdefault("KERYX_HOME", HOME)
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

try:
    from fastapi.testclient import TestClient
except ImportError as e:
    raise unittest.SkipTest(f"pip install -r requirements.txt httpx2 ({e})")

from sentinel import cache, core, notify, service  # noqa: E402
from sentinel.web import info, server, settings  # noqa: E402

BASE = "http://localhost:8501"
OWN = {"x-sentinel": "1"}
WALLET = "keryx:" + "qpzry9x8gf2tvdw0s3jn54khce6mua7l" * 2


class Home(unittest.TestCase):
    """Every test gets its own empty folder for the settings."""

    def setUp(self):
        self.home = tempfile.mkdtemp()
        for p in (mock.patch.object(core, "STATE_FILE", os.path.join(self.home, "sentinel_state.json")),
                  mock.patch.object(notify, "SECRETS_FILE", os.path.join(self.home, "notify_secrets.json")),
                  mock.patch.dict(core.ONLINE)):
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(core.set_lang, core.LANG)
        self.app = server.create_app()
        self.client = TestClient(self.app, base_url=BASE, headers=OWN)

    def change(self, **kw):
        return self.client.post("/api/settings", json=kw)


class Settings(Home):
    def test_only_the_sent_field_changes(self):
        core.save_state(kwh_price=0.3, something_else=[1])
        self.assertEqual(self.change(goal=5000).json()["values"]["goal"], 5000)
        self.assertEqual(core.load_state(), {"kwh_price": 0.3, "something_else": [1], "goal": 5000})

    def test_needs_the_header_of_the_page(self):
        self.assertEqual(TestClient(self.app, base_url=BASE).post("/api/settings", json={"goal": 1}).status_code, 403)
        self.assertEqual(core.load_state(), {})

    def test_secrets_go_in_but_never_out(self):
        secret = {"webhook_url": "https://discord.com/api/webhooks/geheim1", "ntfy_token": "geheim2", "mail_password": "geheim3", "ms_cert": "ab" * 40}
        r = self.change(**secret, ms_folder="/opt/miner", miner_build="official", address=WALLET)
        self.assertEqual(r.json()["secret"], dict.fromkeys(secret, True))
        for page in (r, self.client.get("/api/settings"), self.client.get("/api/config")):
            for value in ("geheim", "ab" * 40):
                self.assertNotIn(value, page.text)
        self.assertEqual(notify.load_secrets()["mail_password"], "geheim3")
        self.assertNotIn("mail_password", core.load_state())
        self.assertFalse(self.change(webhook_url="").json()["secret"]["webhook_url"])

    def test_wrong_values_are_refused(self):
        for bad in ({"address": "kaspa:abc"}, {"node_ws": "http://x"}, {"miner_api": "file:///etc/passwd"}, {"pool_api": "ftp://x"}, {"llm_url": "x"},
                    {"webhook_url": "http://x"}, {"ntfy_server": "http://x"}, {"ms_pool_server": "a b; rm"}, {"pool_id": "nobody"}, {"ai_body": "{"},
                    {"goal": 0}, {"currency": "XXX"}, {"mail_port": 0}, {"control_password": "x"}, {"kwh_price": "NaN"}):
            self.assertEqual(self.change(**bad).status_code, 422, bad)
        self.assertEqual(core.load_state(), {})

    def test_small_corrections(self):
        v = self.change(address=f" {WALLET}.rig1 ", miner_version="v0.6.4", ms_folder='"F:\\keryx miner"').json()["values"]
        self.assertEqual((v["address"], v["miner_version"], v["ms_folder"]), (WALLET, "0.6.4", "F:\\keryx miner"))

    def test_each_pool_keeps_its_address(self):
        self.change(mode="Pool", pool_id="suprnova")
        self.change(pool_addr=WALLET)
        v = self.change(pool_id="neuropool").json()["values"]
        self.assertEqual(v["pool_addr"], "")
        self.assertIn("neuropool", v["ms_pool_server"])
        self.assertEqual(self.change(pool_id="suprnova").json()["values"]["pool_addr"], WALLET)

    def test_push_makes_a_secret_topic(self):
        push = self.change(push=True).json()["push"]
        self.assertGreater(len(push["topic"]), 12)
        self.assertTrue(push["qr"].startswith("<svg"))
        self.assertNotEqual(self.client.post("/api/alerts/topic").json()["push"]["topic"], push["topic"])
        self.assertIsNone(self.change(push=False).json()["push"])

    def test_privacy_switches_count_at_once(self):
        with mock.patch.object(core, "_OFF", False):
            self.change(online_wallet=False)
            self.assertFalse(core.ONLINE["wallet"])
            self.change(online_wallet=True)
            self.assertTrue(core.ONLINE["wallet"])

    def test_a_folder_that_cannot_be_written(self):
        core.save_state(goal=7)
        with mock.patch.object(core.os, "replace", side_effect=PermissionError):
            self.assertEqual(self.change(goal=8).status_code, 500)
        self.assertEqual(core.load_state(), {"goal": 7})

    def test_start_file(self):
        self.assertTrue(self.client.get("/api/settings").json()["start_file"]["problems"])
        self.assertEqual(self.client.post("/api/startfile").status_code, 422)
        r = self.change(address=WALLET, ms_folder=self.home)
        self.assertIn(WALLET, r.json()["start_file"]["text"])
        path = self.client.post("/api/startfile").json()["path"]
        with open(path, encoding="utf-8") as f:
            self.assertIn(WALLET, f.read())

    def test_no_update_for_a_source_folder(self):
        with mock.patch.object(settings.sources, "radar_entries", return_value=[{"name": "Sentinel", "newer": True, "rel": {"tag": "v9"}}]):
            self.assertEqual(self.client.post("/api/update").status_code, 409)

    def test_every_field_has_its_place(self):
        """The page offers each setting, and offers no setting that the server does not know."""
        with open(os.path.join(server.STATIC, "settings.js"), encoding="utf-8") as f:
            js = f.read()
        used = set(re.findall(r'\b(?:text|number|check|pick|area|secret)\("(\w+)"', js)) | set(re.findall(r'\["(online_\w+)"', js))
        self.assertEqual(used, set(settings.Changes.model_fields) - {"lang", "privacy_ack", "watch_ack"})


class Info(Home):
    LIVE = {"mhs": 2.0, "watt": 200.0, "temp": 60.0, "vram": 80.0, "gpus": [{"index": 0, "name": "RTX 3090", "tier": "T3", "temp": 60.0}],
            "details": {"miner": {"version": "0.6.4"}, "price": {"usd": 0.001, "fiat": 0.001, "live": True, "change": -1.5}, "wallet": {"krx": 10.0, "escrow": 5.0, "source": "manual"}}}
    CONN = {"connected": True, "daa": 5, "difficulty": 1e9, "bps": 10.0, "balance": None, "balance_error": "", "fresh": False, "error": "", "url": "ws://x", "sub_info": "",
            "own_blocks": 0, "own_age": None, "pubkey_ok": True, "last_raw": ""}

    def setUp(self):
        super().setUp()
        core.save_state(address=WALLET, lang="en")
        s = info.sources
        for p in (mock.patch.object(info.service, "connections", return_value=(self.CONN, self.CONN)), mock.patch.object(info.service, "miner_api", return_value=None),
                  mock.patch.multiple(s, radar_entries=lambda *a: [], fetch_krx_quote=lambda on: (0.001, "x", -1.5), fetch_fx_rate=lambda c, on: (1.0, True),
                                      fetch_wallet_balance=lambda a, on: (10.0, "OK"), fetch_providers=lambda on: None),
                  mock.patch.object(info.assist, "llm_reachable", return_value=True)):
            p.start()
            self.addCleanup(p.stop)
        app = server.FastAPI()
        app.include_router(info.router(lambda: self.LIVE))
        app.add_middleware(server.Guard)
        self.client = TestClient(app, base_url=BASE, headers=OWN)

    def test_overview_in_the_language_of_the_window(self):
        en, de = (self.client.get("/api/info", headers={"x-lang": lang}).json() for lang in ("en", "de"))
        self.assertEqual((en["total"], en["goal"], en["network"]["bps"]), (15.0, core.DEFAULT_GOAL, 10.0))
        self.assertTrue(en["findings"] and en["sources"])
        self.assertNotEqual(en["findings"][0][1], de["findings"][0][1])
        self.assertTrue(en["issue"].startswith("https://github.com/"))
        self.assertNotIn(WALLET.split(":")[1], json.dumps(en))

    def test_explanation_gets_anonymized_facts(self):
        with mock.patch.object(info.assist, "llm_explain", return_value={"answer": "fine"}) as ask:
            self.assertEqual(self.client.post("/api/explain", json={"question": "Why?", "key": "k"}).json(), {"model": "qwen3:8b", "answer": "fine"})
        self.assertNotIn(WALLET.split(":")[1], str(ask.call_args))
        self.assertNotIn("k", core.load_state().values())

    def test_export_hides_private_things(self):
        log = os.path.join(self.home, "miner.log")
        with open(log, "w") as f:
            f.write(f"mining to {WALLET} for MyPoolName from 192.168.1.77\n")
        with mock.patch.object(info.sources, "miner_log_file", log), mock.patch.object(info.support.sources, "miner_log_file", log):
            e = self.client.post("/api/export", json={"logs": True, "terms": "MyPoolName"}).json()
        z = zipfile.ZipFile(io.BytesIO(base64.b64decode(e["zip"])))
        text = "".join(z.read(n).decode() for n in z.namelist())
        self.assertIn("miner_log_tail.txt", z.namelist())
        self.assertIn("mining to", text)
        for private in (WALLET.split(":")[1], "MyPoolName", "192.168.1.77"):
            self.assertNotIn(private, text)

    def test_not_ready_yet(self):
        self.assertEqual(TestClient(self.app, base_url=BASE).get("/api/info").status_code, 503)


class Cache(unittest.TestCase):
    def test_slow_work_is_done_once(self):
        calls = []

        @cache.cached(60)
        def slow(x):
            calls.append(x)
            time.sleep(.05)
            return {"x": [x]}
        threads = [threading.Thread(target=slow, args=(1,)) for _ in range(5)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        slow(1)["x"].append(99)                     # a caller that changes its copy
        self.assertEqual((slow(1), calls), ({"x": [1]}, [1]))
        slow.clear()
        slow(1)
        self.assertEqual(calls, [1, 1])


class Service(Home):
    def test_settings_reach_the_alerts(self):
        alerter, farm = mock.Mock(), mock.Mock()
        with mock.patch.object(service, "alerter", alerter), mock.patch.object(service, "farm", farm), mock.patch.object(service.control, "rigs", return_value={}):
            self.change(webhook_url="https://discord.com/api/webhooks/1", drop_pct=50, mail_host="smtp.example.com", mail_user="me", farm_rigs="Rig-2 = 192.168.1.21:4067\nTypo = 192.168.1.22:406700")
        url, on, pct, ntfy, mail = alerter.configure.call_args.args
        self.assertEqual((url, on, pct, mail["host"], mail["from"]), ("https://discord.com/api/webhooks/1", True, 50, "smtp.example.com", "me"))
        self.assertEqual([name for name, _url in farm.configure.call_args.args[0]], ["Rig-2"])

    def test_a_pool_login_is_not_an_address(self):
        core.save_state(address=WALLET + ".rig1")
        self.assertEqual(service.address(), WALLET)
        core.save_state(address="keryx:nonsense")
        self.assertEqual(service.address(), "")


class Start(unittest.TestCase):
    """The real programs, each in its own process."""

    @staticmethod
    def free_port():
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            return s.getsockname()[1]

    def run_it(self, *args):
        port, home = self.free_port(), tempfile.mkdtemp()
        env = {**os.environ, "KERYX_HOME": home, "KERYX_OFFLINE": "1", "KERYX_NO_WINDOW": "1", "KERYX_PORT": str(port), "KERYX_HTTPS_PORT": str(self.free_port())}
        args = [str(port) if a == "PORT" else a for a in args]
        p = subprocess.Popen([sys.executable, *args], cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.addCleanup(p.wait, 20)
        self.addCleanup(p.kill)
        web = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        for _ in range(100):
            try:
                return web.open(f"http://127.0.0.1:{port}/_stcore/health", timeout=2).read(), port, env, p
            except OSError:
                self.assertIsNone(p.poll(), "the program ended")
                time.sleep(.2)
        self.fail("no answer")

    def test_run_sentinel_and_a_second_start(self):
        answer, port, env, _ = self.run_it("run_sentinel.py")
        self.assertIn(core.APP_VERSION.encode(), answer)
        second = subprocess.run([sys.executable, "-m", "sentinel.web"], cwd=ROOT, env=env, capture_output=True, timeout=60)
        self.assertNotEqual(second.returncode, 0)

    def test_command_of_keryx_mining_os(self):
        """Mining OS 0.5 and older start the Sentinel with this exact command."""
        answer, *_ = self.run_it("-m", "streamlit", "run", "app.py", "--server.headless", "true", "--server.port", "PORT", "--server.address", "127.0.0.1",
                                 "--browser.gatherUsageStats", "false")
        self.assertIn(core.APP_VERSION.encode(), answer)


if __name__ == "__main__":
    unittest.main()

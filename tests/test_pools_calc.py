"""Tests for the pool list with ping (sentinel.pools) and the earnings calculator (sentinel.calc).
Run from the repository root:  python -m unittest discover -s tests -v"""
import os
import socket
import sys
import tempfile
import threading
import unittest

HOME = tempfile.mkdtemp(prefix="sentinel-pool-test-")
os.environ["KERYX_HOME"] = HOME
os.environ["KERYX_DB"] = os.path.join(HOME, "test.db")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sentinel import calc, minerstart, pools  # noqa: E402


class PoolList(unittest.TestCase):
    def test_seven_pools_with_sane_data(self):
        self.assertEqual(len(pools.POOLS), 7)
        self.assertEqual(len({p["id"] for p in pools.POOLS}), 7)
        for p in pools.POOLS:
            self.assertTrue(p["web"].startswith("https://"), p["name"])
            for label, url in p["servers"]:
                self.assertTrue(url.startswith(("stratum+tcp://", "stratum+ssl://")), url)
                self.assertIsNotNone(pools.host_port(url), url)
                # every listed server must pass the start file's own check
                self.assertEqual(minerstart.check("keryx:" + "q" * 60, "rig1", url, ""), [], url)
            if p["fee"] is not None:
                self.assertTrue(0 <= p["fee"] <= 5, p["name"])

    def test_default_pool_is_in_the_list(self):
        p, label = pools.find(minerstart.POOL_DEFAULT)
        self.assertEqual(p["id"], "suprnova")
        self.assertTrue(label)
        self.assertEqual(pools.find("stratum+tcp://unknown:1"), (None, None))

    def test_host_port(self):
        self.assertEqual(pools.host_port("stratum+ssl://nodvexa.eu:5555"), ("nodvexa.eu", 5555))
        self.assertEqual(pools.host_port("https://keryxpool.com/"), ("keryxpool.com", 443))
        self.assertEqual(pools.host_port("krx.suprnova.cc:4401"), ("krx.suprnova.cc", 4401))
        self.assertIsNone(pools.host_port(""))
        self.assertIsNone(pools.host_port("stratum+tcp://host:99999"))

    def test_ping_real_socket(self):
        srv = socket.socket()
        srv.bind(("127.0.0.1", 0))
        srv.listen(8)
        port = srv.getsockname()[1]
        stop = threading.Event()

        def accept():
            srv.settimeout(0.2)
            while not stop.is_set():
                try:
                    srv.accept()[0].close()
                except OSError:
                    pass
        th = threading.Thread(target=accept, daemon=True)
        th.start()
        try:
            ms = pools.ping("127.0.0.1", port, tries=2, timeout=1)
            self.assertIsNotNone(ms)
            self.assertLess(ms, 1000)
        finally:
            stop.set()
            th.join()
            srv.close()
        self.assertIsNone(pools.ping("127.0.0.1", port, tries=1, timeout=0.5))   # closed port: no answer

    def test_ping_all_and_best_server(self):
        fake = {("eu.neuropool.net", 10211): 40.0, ("us.neuropool.net", 10211): 120.0}
        res = pools.ping_all(pinger=lambda h, p: fake.get((h, p)))
        self.assertEqual(res["stratum+tcp://eu.neuropool.net:10211"], 40.0)
        self.assertIsNone(res["stratum+tcp://krx.suprnova.cc:4401"])
        self.assertIn("https://keryxpool.com/", res)   # no server known -> the website is tested
        lbl, url, ms = pools.best_server(pools.BY_ID["neuropool"], res)
        self.assertEqual((url, ms), ("stratum+tcp://eu.neuropool.net:10211", 40.0))
        # solo ports are never suggested as "fastest"
        lbl, url, ms = pools.best_server(pools.BY_ID["nushypool"], {"stratum+tcp://nushypool.com:45016": 1.0})
        self.assertNotIn("SOLO", lbl)


class Calculator(unittest.TestCase):
    def test_whole_network_t4_full_bracket(self):
        e = calc.estimate(100, 100, 95, 100, subsidy=5.4, bps=10)
        blocks = 10 * 86400
        self.assertAlmostEqual(e["blocks"], blocks)
        self.assertAlmostEqual(e["miner"], blocks * 5.4 * 0.75 * 0.95)
        self.assertAlmostEqual(e["escrow"], blocks * 5.4 * 0.20)
        self.assertAlmostEqual(e["burned"], blocks * 5.4 * 0.75 * 0.05)
        self.assertAlmostEqual(e["total"], e["miner"] + e["escrow"])
        # gross = kept + burned + dev
        self.assertAlmostEqual(e["gross"], e["miner"] + e["escrow"] + e["burned"] + e["dev"])

    def test_subsidy_follows_the_schedule_of_the_node(self):
        month = calc.MONTH_DAA
        for daa, krx in ((1, 5.4), (month - 1, 5.4), (month, 5.32258128), (7 * month, 4.88082855), (189_350_000, 4.88082855), (48 * month, 2.7)):
            self.assertAlmostEqual(calc.block_subsidy(daa), krx, places=8, msg=daa)
        eta = calc.core.FIRST_CONTACT_ETA
        self.assertEqual(calc.block_subsidy(None, eta), 4.88082855)                    # without a DAA score the date decides
        self.assertEqual(calc.block_subsidy(None, eta + 30 * 86400), 4.81085308)

    def test_one_block_matches_a_real_payout(self):
        b = calc.block_parts(60, 100, calc.block_subsidy(185_740_041))     # solo, T1, full bracket: the explorer shows +2.19637285
        self.assertEqual((round(b["instant"], 8), round(b["bond"], 8)), (2.19637285, 0.97616571))
        self.assertAlmostEqual(b["total"], b["instant"] + b["bond"])
        p = calc.block_parts(60, 100, 5.0, 1.0)
        self.assertAlmostEqual(p["total"], (p["instant"] + p["bond"]) * .99)
        self.assertAlmostEqual(p["fee"], (p["instant"] + p["bond"]) * .01)

    def test_holder_bracket_and_pool_fee(self):
        full = calc.estimate(10, 1000, 75, 100)
        half = calc.estimate(10, 1000, 75, 50)
        self.assertAlmostEqual(half["miner"], full["miner"] / 2)
        self.assertAlmostEqual(half["escrow"], full["escrow"])   # the bond does not depend on the bracket
        pool = calc.estimate(10, 1000, 75, 100, pool_fee=1)
        self.assertAlmostEqual(pool["total"], full["total"] * 0.99)
        self.assertAlmostEqual(pool["fee"], full["total"] * 0.01)

    def test_top_tiers_pay_more_than_the_cut(self):
        e = calc.estimate(1, 1, 540, 100, subsidy=1, bps=1)
        self.assertAlmostEqual(e["miner"], 86400 * 0.75 * 5.4)
        self.assertEqual(e["burned"], 0.0)

    def test_money_power_and_inference(self):
        e = calc.estimate(1, 1000, 75, 100, inference_day=3, krx_price=0.01, watts=250, kwh_price=0.3)
        self.assertAlmostEqual(e["power"], 250 * 24 / 1000 * 0.3)
        self.assertAlmostEqual(e["fiat"], e["total"] * 0.01)
        self.assertAlmostEqual(e["net"], e["fiat"] - e["power"])
        self.assertAlmostEqual(e["total"], e["miner"] + e["escrow"] + 3)

    def test_no_escrow_and_empty_inputs(self):
        e = calc.estimate(10, 1000, 75, 100, escrow_back=False)
        self.assertEqual(e["escrow"], 0.0)
        z = calc.estimate(0, 0, 75, 100)
        self.assertEqual((z["total"], z["effective"]), (0.0, 0.0))

    def test_hashrate_for_is_the_inverse(self):
        e = calc.estimate(12.5, 5000, 85, 90, pool_fee=1)
        need = calc.hashrate_for(e["total"], 5000, 85, 90, pool_fee=1)
        self.assertAlmostEqual(need, 12.5)

    def test_probation(self):
        self.assertEqual(calc.probation_loss(100, 45, 100, 45), 0)
        self.assertAlmostEqual(calc.probation_loss(24, 75, 100, 45, subsidy=1), 14 * 0.75 * 0.30)


if __name__ == "__main__":
    unittest.main()

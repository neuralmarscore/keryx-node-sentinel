"""Tests for the pool list with ping (sentinel.pools) and the earnings calculator (sentinel.calc).
Run from the repository root:  python -m unittest discover -s tests -v"""
import os
import socket
import sys
import tempfile
import threading
import unittest
from unittest import mock

HOME = tempfile.mkdtemp(prefix="sentinel-pool-test-")
os.environ["KERYX_HOME"] = HOME
os.environ["KERYX_DB"] = os.path.join(HOME, "test.db")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sentinel import calc, minerstart, pools, sources  # noqa: E402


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
        self.assertAlmostEqual(e["reserve"], blocks * 5.4 * 0.75 * 0.05)
        self.assertAlmostEqual(e["total"], e["miner"] + e["escrow"])
        # gross = kept + to the reserve + burned + dev
        self.assertAlmostEqual(e["gross"], e["miner"] + e["escrow"] + e["reserve"] + e["burned"] + e["dev"])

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


class TierShare(unittest.TestCase):
    def fetch(self, answer, on=True):
        sources.fetch_tier_share.clear()
        self.addCleanup(sources.fetch_tier_share.clear)
        with mock.patch.object(sources, "api_call", return_value=answer) as call:
            return sources.fetch_tier_share("24h", on), call

    def test_share_of_all_blocks(self):
        got, call = self.fetch({"total_blocks": 200, "tiers": [{"tier": 0, "blocks": 50, "pct": 25}, {"tier": 4, "blocks": 100, "pct": 50}]})
        self.assertEqual(got, {"T0": 25.0, "T4": 50.0})         # 50 blocks without a known tier
        self.assertTrue(call.call_args[0][0].endswith("period=24h"))

    def test_broken_answers(self):
        for answer in (None, [], {}, {"total_blocks": 0, "tiers": []}, {"total_blocks": 5, "tiers": []}, {"total_blocks": 5, "tiers": [{"tier": 0, "blocks": 9}]},
                       {"total_blocks": 5, "tiers": [{"tier": 0, "blocks": -1}]}, {"total_blocks": "x", "tiers": [{"tier": 0, "blocks": 1}]}):
            self.assertIsNone(self.fetch(answer)[0], answer)

    def test_switched_off_asks_nobody(self):
        got, call = self.fetch({"total_blocks": 1, "tiers": [{"tier": 0, "blocks": 1}]}, on=False)
        self.assertIsNone(got)
        call.assert_not_called()

    def test_growing_tier(self):
        day, week = {"T0": 20.0, "T4": 41.0, "T5": 9.2, "T8": 3.0}, {"T0": 25.7, "T4": 30.4, "T5": 7.7, "T8": 1.0}
        self.assertEqual([g["tier"] for g in calc.growing_tiers(day, week)], ["T4"])
        self.assertEqual(calc.growing_tiers({"T0": 46.0}, {"T0": 41.0}), [])      # a big tier that moves a little
        self.assertEqual(calc.growing_tiers({}, {}), [])


class WhereItGoes(unittest.TestCase):
    """The split of keryx-node coinbase.rs, in parts of the 75 % miner cut."""
    def parts(self, tier, holder):
        e = calc.estimate(2.0, 1000.0, tier, holder, 4.9)
        return [round(e[k] / (e["gross"] * .75), 6) for k in ("miner", "reserve", "burned")]

    def test_reserve_is_not_burned(self):
        self.assertEqual(self.parts(40, 100), [.4, .6, 0])
        self.assertEqual(self.parts(40, 50), [.2, .6, .2])
        self.assertEqual(self.parts(1200, 50), [6, 0, .5])

    def test_explorer_counts_both_as_burned(self):
        from sentinel import core
        core._ERA.update(active=None, seen=False)
        core.set_era(core.FIRST_CONTACT_DAA)
        d = {"is_miner": True, "bracket_bps": 5000, "income": {"base_sompi": 300e8, "paid_sompi": 65e8, "burned_sompi": 235e8, "tier_base_sompi": [200e8, 100e8, 0]}}
        sources.fetch_holder_reward.clear()
        self.addCleanup(sources.fetch_holder_reward.clear)
        with mock.patch.object(sources, "api_call", return_value=d):
            r = sources.fetch_holder_reward("keryx:x", True)
        self.assertEqual((r["tier"], r["income"]["reserve"], r["income"]["burned"]), ("T0", 210.0, 25.0))      # 75 % of 200 and 60 % of 100


class Why(unittest.TestCase):
    """The reasons must add up to what the calculator itself would say."""
    BEFORE = {"mhs": 2.0, "net": 1000.0, "price": .0007, "subsidy": 4.9, "fee": 0.0, "paid": 40.0, "holder": 95.0}

    def money(self, x):
        return calc.estimate(x["mhs"], x["net"], x["paid"], x["holder"], x["subsidy"], pool_fee=x["fee"])["total"] * x["price"]

    def test_adds_up(self):
        now = {"mhs": 1.9, "net": 1100.0, "price": .00068, "subsidy": 4.83, "fee": 1.0, "paid": 55.0, "holder": 50.0}
        w = calc.why(self.BEFORE, now)
        self.assertAlmostEqual(w["change"], (self.money(now) / self.money(self.BEFORE) - 1) * 100)
        self.assertAlmostEqual(sum(p["points"] for p in w["parts"]), w["change"])
        self.assertEqual({p["key"] for p in w["parts"] if p["points"] > 0}, {"paid"})
        self.assertEqual(len(w["parts"]), 7)

    def test_opposite_changes_and_unknown_values(self):
        w = calc.why(self.BEFORE, {**self.BEFORE, "mhs": 4.0, "net": 2000.0, "price": None, "holder": None})
        self.assertAlmostEqual(w["change"], 0)
        self.assertAlmostEqual({p["key"]: p["points"] for p in w["parts"]}["mhs"], 69.3, 1)
        self.assertEqual({p["key"] for p in w["parts"]}, {"mhs", "net", "subsidy", "fee", "paid"})
        self.assertIsNone(calc.why(self.BEFORE, {**self.BEFORE, "mhs": 0.0}))      # the miner did not run at all


class TierNews(unittest.TestCase):
    def setUp(self):
        from sentinel import core, monitor
        core._ERA.update(active=None, seen=False)
        core.set_era(core.FIRST_CONTACT_DAA)
        self.news = monitor.tier_news

    def test_reserve(self):
        low, line, full = ({"krx": k, "need": 100.0, "fill": min(k / 100, 1)} for k in (40.0, 105.0, 130.0))
        texts, told = self.news("T8", low, [], {})
        self.assertIn("about 540 % instead of 1200 %", texts[0])
        self.assertEqual(self.news("T8", low, [], told), ([], told))
        self.assertEqual(self.news("T8", line, [], told), ([], told))         # just above the line: wait
        self.assertEqual(self.news("T8", None, None, told), ([], told))       # no answer: nothing is known, nothing is told
        texts, told = self.news("T8", full, [], told)
        self.assertEqual((len(texts), told), (1, {}))
        self.assertEqual(self.news("T1", low, [], {}), ([], {}))              # below 100 % the reserve does not matter

    def test_only_the_own_tier(self):
        growing = [{"tier": "T4", "day": 41.0, "week": 30.0}]
        self.assertEqual(self.news("T1", None, growing, {}), ([], {}))
        texts, told = self.news("T4", None, growing, {})
        self.assertEqual((len(texts), told), (1, {"growing": "T4"}))
        self.assertEqual(self.news("T4", None, growing, told), ([], told))
        self.assertEqual(self.news("T4", None, [], told), ([], {}))


class TierReserve(unittest.TestCase):
    def fetch(self, **change):
        sources.fetch_tier_reserve.clear()
        self.addCleanup(sources.fetch_tier_reserve.clear)
        with mock.patch.object(sources, "api_call", return_value={"active": True, "reserve_sompi": 5811200000000, "ask_average_sompi": 1412000000, **change}):
            return sources.fetch_tier_reserve(True)

    def test_same_rule_as_the_node(self):
        r = self.fetch()
        self.assertAlmostEqual(r["need"], 8472)
        self.assertEqual((r["krx"], r["fill"]), (58112.0, 1.0))
        self.assertAlmostEqual(self.fetch(reserve_sompi=423600000000)["fill"], .5)
        self.assertEqual(self.fetch(ask_average_sompi=0)["fill"], 1.0)

    def test_unknown(self):
        for change in ({"active": False}, {"reserve_sompi": None}, {"reserve_sompi": -1}, {"ask_average_sompi": "x"}):
            self.assertIsNone(self.fetch(**change), change)

    def test_only_the_bonus_is_cut(self):
        self.assertEqual([calc.paid_tier(p, .5) for p in (25, 100, 200, 1200)], [25, 100, 150, 650])


if __name__ == "__main__":
    unittest.main()

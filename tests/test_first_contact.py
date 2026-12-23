"""First Contact (keryx-node v1.7.0): tiers, prices and holder brackets must switch at the activation DAA score, and every
module must see the new values. Numbers are those of the node source (H19 constants in params.rs).
Run from the repository root:  python -m unittest discover -s tests -v"""
import os
import sys
import tempfile
import unittest

HOME = tempfile.mkdtemp(prefix="sentinel-fc-test-")
os.environ.setdefault("KERYX_HOME", HOME)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import sentinel.core as core  # noqa: E402
from sentinel import calc, holder, minerstart  # noqa: E402
from sentinel.hardware import detect_tier  # noqa: E402

BEFORE, AFTER = core.FIRST_CONTACT_DAA - 1, core.FIRST_CONTACT_DAA


def reset(daa=BEFORE):
    core._ERA.update(active=None, seen=False)
    core.set_era(daa)


class FirstContact(unittest.TestCase):
    def setUp(self):
        reset()

    def tearDown(self):
        reset()

    def test_switches_exactly_at_the_activation(self):
        tiers, ladder = core.INFERENCE_TIERS, core.HOLDER_LADDER
        self.assertFalse(core.set_era(BEFORE))
        self.assertEqual([t[4] for t in tiers], [45, 60, 75, 85, 95, 250, 280, 540])
        self.assertEqual(ladder[-1][:2], (120, 100))
        self.assertTrue(core.set_era(AFTER))
        # the same list objects, so modules that imported them earlier see the new values
        self.assertIs(tiers, core.INFERENCE_TIERS)
        self.assertEqual([t[4] for t in tiers], [25, 40, 55, 60, 95, 200, 350, 400, 1200])
        self.assertEqual([t[3] for t in tiers], [8, 12, 16, 24, 32, 48, 80, 96, 141])
        self.assertEqual([b[0] for b in ladder], list(range(0, 241, 20)))
        self.assertEqual([b[1] for b in ladder], [5, 10, 20, 30, 40, 50, 60, 70, 80, 85, 90, 95, 100])
        self.assertEqual(set(core.TIER_INFO), set(core.INFERENCE_USD))

    def test_no_way_back_after_the_activation(self):
        core.set_era(AFTER)
        self.assertTrue(core.set_era(BEFORE))   # own node stuck before the fork
        self.assertTrue(core.set_era(None, now=0))

    def test_without_daa_the_date_decides_until_a_score_is_known(self):
        self.assertFalse(core.set_era(None, now=core.FIRST_CONTACT_ETA - 1))
        self.assertTrue(core.set_era(None, now=core.FIRST_CONTACT_ETA))
        self.assertFalse(core.set_era(BEFORE))  # the upgrade comes later than expected
        self.assertEqual(len(core.INFERENCE_TIERS), 8)
        self.assertNotIn("T8", core.TIER_INFO)
        self.assertNotIn("T8", core.INFERENCE_USD)

    def test_holder_reward_uses_the_new_ladder(self):
        self.assertEqual(holder.holder_reward(120, 1)["pct"], 100)
        core.set_era(AFTER)
        r = holder.holder_reward(120, 1)
        self.assertEqual((r["pct"], r["next"][:2], r["missing"]), (60, (140, 70), 20))
        self.assertEqual(holder.holder_reward(239.9, 1)["pct"], 95)
        self.assertEqual(holder.holder_reward(240, 1)["pct"], 100)

    def test_tier_by_vram(self):
        self.assertEqual(detect_tier(48)[0], "T4")
        self.assertEqual(detect_tier(48, core.TIERS_FIRST_CONTACT)[0], "T5")
        core.set_era(AFTER)
        self.assertEqual([detect_tier(v)[0] for v in (8, 16, 24, 48, 96, 141)], ["T0", "T2", "T3", "T5", "T7", "T8"])

    def test_prices_match_the_node(self):
        self.assertEqual(core.request_usd("T2", "1K", 1000), 0.00001)   # before: answer included
        core.set_era(AFTER)
        # node test: 64,000 prompt tokens on the top tier cost 0.0016 USD, 1,000 answer tokens as much as 6,000 more
        self.assertAlmostEqual(core.request_usd("T8", "64K"), 0.0016)
        self.assertAlmostEqual(core.request_usd("T8", "64K", 1000), 0.00175)
        self.assertIn("T3", core.decision_tiers())

    def test_probation_uses_the_current_t0_rate(self):
        core.set_era(AFTER)
        t0 = core.TIER_INFO["T0"][4]
        self.assertEqual(calc.probation_loss(100, t0, 100, t0), 0)
        self.assertAlmostEqual(calc.probation_loss(24, 55, 100, t0, subsidy=1), 14 * 0.75 * 0.30)

    def test_diagnosis_reports_miners_without_first_contact(self):
        from sentinel.assist import diagnose
        old = lambda v, official: any(t == "Miner version too old" for _, t, _ in diagnose({"miner_version": v, "official_miner": official}))  # noqa: E731
        self.assertFalse(old((0, 6, 4), True))
        core.set_era(AFTER)
        self.assertTrue(old((0, 6, 3), True))
        # v0.6.5 may report itself as 0.6.4, so this number is only a question and never "too old"
        self.assertFalse(old((0, 6, 4), True))
        self.assertIn(("warn", "Check your miner version"), [x[:2] for x in diagnose({"miner_version": (0, 6, 4), "official_miner": True})])
        self.assertNotIn("Check your miner version", [x[1] for x in diagnose({"miner_version": (0, 6, 5), "official_miner": True})])
        self.assertFalse(old((0, 7, 0), True))
        self.assertTrue(old((0, 18, 5), False))
        self.assertFalse(old((0, 19, 0), False))

    def test_every_tier_flag_can_be_picked(self):
        for tiers in (core._TIERS_BEFORE, core.TIERS_FIRST_CONTACT):
            for t in tiers:
                self.assertIn(t[1].lstrip("-").strip("()"), minerstart.TIERS)
        self.assertIn("--very-max", minerstart.miner_args(True, "keryx:x", "", False, "127.0.0.1:22110", "very-max", ""))


if __name__ == "__main__":
    unittest.main()

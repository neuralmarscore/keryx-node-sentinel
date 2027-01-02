# Keryx Node Sentinel – Copyright (c) 2026 raran88 – GPL-3.0-only (see LICENSE)
"""The Sentinel should cost next to nothing: a log line is examined once, and samples go to the disk together.
Run from the repository root:  python -m unittest discover -s tests -v"""
import collections
import os
import sqlite3
import sys
import tempfile
import threading
import unittest
from unittest import mock

os.environ.setdefault("KERYX_HOME", tempfile.mkdtemp(prefix="sentinel-rec-test-"))
os.environ.setdefault("KERYX_OFFLINE", "1")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sentinel import monitor  # noqa: E402


class MinerLog(unittest.TestCase):
    def setUp(self):
        monitor._miner_line.cache_clear()
        self.path = os.path.join(tempfile.mkdtemp(), "keryx-miner.log")

    def write(self, *lines):
        with open(self.path, "a", encoding="utf-8") as f:
            f.writelines(line + "\n" for line in lines)

    def test_same_lines_still_count_each_time_and_are_examined_once(self):
        self.write("[INFO] share accepted", "[INFO] share accepted", "[WARN] share rejected: stale", "[INFO] Current hashrate is 1.70 Mhash/s",
                   "Found a block: ab Timestamp: 2027-01-01 10:00:00", "block submitted successfully! Timestamp: 2027-01-01 10:02:00",
                   "Escrow pending: 3 blocks, 12.50 KRX", "[INFO] Inference: inference complete, request_hash=ab")
        for _ in range(3):
            s = monitor.get_miner_stats(self.path)
            self.assertEqual((s["shares_ok"], s["shares_bad"], s["blocks"], s["sec_per_block"], s["escrow"], s["ai_requests"], s["hashrate"], s["ok"]),
                             (2, 1, 1, 120.0, 12.5, 1, "1.70 Mhash/s", True))
        self.assertEqual(monitor._miner_line.cache_info().misses, 7)
        self.write("[INFO] Current hashrate is 1.80 Mhash/s")          # something new counts at once
        self.assertEqual(monitor.get_miner_stats(self.path)["hashrate"], "1.80 Mhash/s")


class Samples(unittest.TestCase):
    def setUp(self):
        patch = mock.patch.object(monitor, "DB_FILE", os.path.join(tempfile.mkdtemp(), "t.db"))
        patch.start()
        self.addCleanup(patch.stop)
        r = self.r = monitor.Recorder.__new__(monitor.Recorder)        # without its threads
        r._lock, r._last_bal, r._unsaved, r.error = threading.Lock(), {}, collections.deque(maxlen=monitor.UNSAVED_MAX), ""
        r.sampler, r.gpu_sampler, r.balance_fn = lambda: (60, 80, 50, 600, 1.7, 150), lambda: [(0, 60, 150, 1.7)], None
        r._init_db()
        self.now = monitor.time.time()

    def round(self, n):
        with mock.patch.object(monitor.time, "time", return_value=self.now + 5 * n):
            self.r._sample_once(n)

    def rows(self, table):
        with sqlite3.connect(monitor.DB_FILE) as c:
            return c.execute(f"SELECT ts FROM {table} ORDER BY ts").fetchall()

    def test_six_samples_are_written_together_and_none_is_lost(self):
        seen = []
        for n in range(13):
            self.round(n)
            seen.append(len(self.rows("metrics")))
        self.assertEqual(seen, [1] * 6 + [7] * 6 + [13])
        self.assertEqual([round(t - self.now) for t, in self.rows("metrics")], [5 * n for n in range(13)])
        self.assertEqual(len(self.rows("gpu")), 3)

    def test_samples_wait_while_the_file_cannot_be_written(self):
        with mock.patch.object(self.r, "_conn", side_effect=sqlite3.OperationalError("database is locked")), self.assertRaises(sqlite3.OperationalError):
            self.round(0)
        for n in range(1, 7):
            self.round(n)
        self.assertEqual(len(self.rows("metrics")), 7)

    def test_a_silent_card_does_not_hold_back_the_rest(self):
        self.r.gpu_sampler = mock.Mock(side_effect=RuntimeError("no card"))
        self.round(0)
        self.assertEqual((len(self.rows("metrics")), len(self.rows("gpu"))), (1, 0))
        self.assertIn("no card", self.r.error)


if __name__ == "__main__":
    unittest.main()

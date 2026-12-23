"""Tests for AI request timing (sentinel.inference_log), its storage in the Recorder and the keryx-gateway status.
Run from the repository root:  python -m unittest discover -s tests -v
The log lines are the ones keryx-miner writes (src/client/grpc.rs and stratum.rs, December 2026)."""
import json
import os
import sys
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HOME = tempfile.mkdtemp(prefix="sentinel-ai-test-")
os.environ["KERYX_HOME"] = HOME
os.environ["KERYX_DB"] = os.path.join(HOME, "test.db")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sentinel import gateway as gw  # noqa: E402
from sentinel.inference_log import RE_COMPLETE, InferenceTracker, durations, summarize  # noqa: E402

SOLO = [  # (seconds after start, line)
    (0, "[INFO] Inference: queued AiRequest id=a1b2c3d4e5f60718"),
    (2, "[INFO] Inference: spawning LLM inference (max_tokens=1024, traced)"),
    (2, "[INFO] Inference in progress — PoW paused, stand by"),
    (9, "[INFO] Inference: inference complete, request_hash=0011223344556677"),
    (10, "[INFO] Inference: response published as CID QmXyz"),
    (11, "[INFO] Inference: uploading response CID=QmXyz, challenge_window_end=123"),
    (12, "[INFO] Inference: AiResponse accepted by the mempool"),
]


def run(lines, t0=1_800_000_000.0, tr=None):
    tr = tr or InferenceTracker()
    out = []
    for dt, line in lines:
        out += tr.feed(line, t0 + dt)
    return out, tr


class TrackerTests(unittest.TestCase):
    def test_solo_request_is_timed_step_by_step(self):
        jobs, tr = run(SOLO)
        self.assertEqual(len(jobs), 1)
        j = jobs[0]
        self.assertEqual((j["mode"], j["kind"], j["outcome"], j["rid"], j["max_tokens"]), ("solo", "request", "ok", "a1b2c3d4e5f60718", 1024))
        self.assertEqual(durations(j), {"wait": 2, "gpu": 7, "send": 3, "total": 12})
        self.assertIsNone(tr.active())

    def test_two_queued_requests_are_served_in_order(self):
        lines = [(0, "[INFO] Inference: queued AiRequest id=first"), (1, "[INFO] Inference: queued AiRequest id=second"),
                 (2, "[INFO] Inference: spawning LLM inference (max_tokens=256)"), (5, "[INFO] Inference: inference complete, request_hash=aa"),
                 (6, "[INFO] Inference: spawning LLM inference (max_tokens=512)"), (6, "[INFO] Inference: AiResponse accepted by the mempool"),
                 (10, "[INFO] Inference: inference complete, request_hash=bb"), (12, "[INFO] Inference: AiResponse already known to the node — done")]
        jobs, _ = run(lines)
        self.assertEqual([j["rid"] for j in jobs], ["first", "second"])
        self.assertEqual(durations(jobs[0])["gpu"], 3)
        self.assertEqual(durations(jobs[1]), {"wait": 5, "gpu": 4, "send": 2, "total": 11})

    def test_pool_request_uses_its_id(self):
        lines = [(0, "[INFO] Inference task [job-77]: PoW suspended for GPU inference"),
                 (1, "[INFO] Inference [job-77]: starting LLM inference (max_tokens=2048)"),
                 (15, "[INFO] Inference [job-77]: inference complete, IPFS CID=QmA served by https://ipfs.io")]
        jobs, _ = run(lines)
        self.assertEqual((jobs[0]["mode"], jobs[0]["outcome"]), ("pool", "ok"))
        self.assertEqual(durations(jobs[0]), {"wait": 1, "gpu": 14, "send": 0, "total": 15})

    def test_failures_and_audits(self):
        lines = [(0, "[INFO] Inference: queued AiRequest id=x1"), (1, "[INFO] Inference: spawning LLM inference (max_tokens=64)"),
                 (4, "[WARN] Inference: inference returned no result for id=x1 — AiResponse will be skipped"),
                 (5, "[INFO] Inference: challenge received model=abcdef12 nonce=00112233 — spawning inference"),
                 (8, "[INFO] Inference: sending challenge response model=abcdef12"),
                 (9, "[INFO] Inference: queued AiRequest id=x2"), (9, "[INFO] Inference: spawning LLM inference (max_tokens=64)"),
                 (11, "[INFO] Inference: inference complete, request_hash=cc"),
                 (12, "[WARN] Inference: IPFS upload failed: timeout — AiResponse tx skipped")]
        jobs, _ = run(lines)
        self.assertEqual([(j["kind"], j["outcome"]) for j in jobs], [("request", "failed"), ("audit", "ok"), ("request", "failed")])
        s = summarize(jobs, now=1_800_000_100.0)
        self.assertEqual((s["requests"], s["ok"], s["failed"], s["audits"], s["audits_ok"]), (2, 0, 2, 1, 1))

    def test_own_time_stamps_win_and_silent_requests_expire(self):
        jobs, tr = run([(0, "2026-12-18 01:00:00 [INFO] Inference: queued AiRequest id=t1"),
                        (50, "2026-12-18 01:00:03 [INFO] Inference: spawning LLM inference (max_tokens=8)")],
                       t0=time.mktime(time.strptime("2026-12-18 02:00:00", "%Y-%m-%d %H:%M:%S")))
        self.assertEqual(tr.gpu["t_start"] - tr.gpu["t_seen"], 3)
        self.assertIsNone(tr.active(now=tr.gpu["t_start"] + 3600))   # silent for an hour: not shown as running
        out = tr.expire(tr.gpu["t_start"] + 3600)
        self.assertEqual(out[0]["outcome"], "unknown")

    def test_utc_stamp_of_env_logger(self):
        from sentinel.inference_log import line_time
        self.assertEqual(line_time("[2026-12-18T01:00:00Z INFO  keryx_miner::client::grpc] Inference: queued AiRequest id=a"), 1797555600)

    def test_completion_counter_matches_every_build(self):
        for line in ("[INFO] Inference: inference complete, request_hash=01", "Inference [7]: inference complete, IPFS CID=Q",
                     "2026-12-15 10:00:00 OPoI: inference complete"):
            self.assertTrue(RE_COMPLETE.search(line), line)
        self.assertFalse(RE_COMPLETE.search("[INFO] Inference: startup backfill complete (12 blocks scanned)"))

    def test_summary_numbers(self):
        jobs, _ = run(SOLO)
        jobs2, _ = run(SOLO, t0=1_800_000_100.0)
        s = summarize(jobs + jobs2, now=1_800_000_200.0)
        self.assertEqual((s["ok"], s["gpu"]["avg"], s["total"]["med"], s["gpu_busy_s"]), (2, 7, 12, 14))


class RecorderTests(unittest.TestCase):
    def test_log_is_read_once_a_second_and_stored(self):
        from sentinel import monitor, sources
        log = os.path.join(HOME, "keryx-miner.log")
        open(log, "w").write("[INFO] old line before the start\n")
        sources.miner_log_file = log
        self.addCleanup(setattr, sources, "miner_log_file", None)
        rec = monitor.Recorder.__new__(monitor.Recorder)
        rec._lock, rec.error, rec._ai_pos, rec._last_bal = threading.Lock(), "", None, {}
        rec.ai_track = InferenceTracker()
        rec._init_db()
        rec.poll_ai_requests()                       # first read: only remembers where the log ends
        with open(log, "a") as fh:
            for _, line in SOLO[:2]:
                fh.write(line + "\n")
        rec.poll_ai_requests()
        self.assertEqual(rec.ai_track.active()["rid"], "a1b2c3d4e5f60718")
        with open(log, "a") as fh:
            for _, line in SOLO[2:]:
                fh.write(line + "\n")
        rec.poll_ai_requests()
        jobs = rec.ai_jobs()
        self.assertEqual((len(jobs), jobs[0]["outcome"], jobs[0]["max_tokens"]), (1, "ok", 1024))
        self.assertEqual(rec.ai_stats()["h1"], 1)
        self.assertEqual(rec.ai_timing()["ok"], 1)
        rec.gw_record("T3", 5.5, 180_000_000, True, 200)
        rec.gw_record("T3", 0.2, None, False, 402)
        s = gw.spend_summary(rec.gw_requests())
        self.assertEqual((s["today_n"], s["today_krx"], s["week_ok"], s["avg_s"]), (2, 1.8, 1, 5.5))


class FakeGateway(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        if self.path == "/healthz":
            body, code = {"status": "ok"}, 200
        elif self.path == "/v1/models":
            if self.headers.get("Authorization") != "Bearer secret":
                body, code = {"error": {"code": "unauthorized"}}, 401
            else:
                body, code = {"object": "list", "data": [
                    {"id": "keryx-t7", "keryx": {"tier": 7, "name": "big", "cost_sompi": 430_000_000, "eligible_miners": 2}},
                    {"id": "keryx-t2", "keryx": {"tier": 2, "name": "small", "cost_sompi": 180_000_000, "eligible_miners": 9}}]}, 200
        else:
            body, code = {}, 404
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


class GatewayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), FakeGateway)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.url = f"http://127.0.0.1:{cls.srv.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()

    def test_base_url(self):
        self.assertEqual(gw.gateway_base("http://127.0.0.1:8788/v1/chat/completions"), "http://127.0.0.1:8788")
        self.assertEqual(gw.gateway_base("http://127.0.0.1:8788/v1/"), "http://127.0.0.1:8788")

    def test_probe_with_key(self):
        p = gw.probe(self.url + "/v1/chat/completions", "secret")
        self.assertTrue(p["online"])
        self.assertEqual(p["auth"], "ok")
        self.assertEqual([(m["tier"], m["cost_krx"], m["miners"]) for m in p["models"]], [(2, 1.8, 9), (7, 4.3, 2)])

    def test_probe_without_or_with_wrong_key(self):
        self.assertEqual(gw.probe(self.url, "")["auth"], "missing")
        self.assertEqual(gw.probe(self.url, "nope")["auth"], "wrong")

    def test_probe_offline(self):
        p = gw.probe("http://127.0.0.1:9", "x")
        self.assertFalse(p["online"])
        self.assertTrue(p["error"])


if __name__ == "__main__":
    unittest.main()

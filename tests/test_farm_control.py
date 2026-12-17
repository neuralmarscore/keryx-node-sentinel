"""Tests for farm control (sentinel.control), Ed25519 signing, push/e-mail alerts and the HTTPS gateway.
Run from the repository root:  python -m unittest discover -s tests -v
The rig side (keryx-control) lives in the keryx-mining-os repository and has its own tests; here a small stand-in rig
speaks the same protocol so the PC side can be checked on its own."""
import base64
import hashlib
import json
import os
import socket
import ssl
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest import mock

HOME = tempfile.mkdtemp(prefix="sentinel-test-")
os.environ["KERYX_HOME"] = HOME
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sentinel import control, lan_https, notify  # noqa: E402
from sentinel.signing import ed25519_public, ed25519_sign, ed25519_verify  # noqa: E402


class FakeRig:
    """Minimal keryx-control: hello, pair, signed status/miner_restart with a growing counter."""

    def __init__(self):
        self.dir = tempfile.mkdtemp(prefix="fake-rig-")
        self.cert, self.key = os.path.join(self.dir, "c.pem"), os.path.join(self.dir, "k.pem")
        subprocess.run(["openssl", "req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:secp384r1", "-nodes",
                        "-days", "2", "-subj", "/CN=fake", "-keyout", self.key, "-out", self.cert], check=True, capture_output=True)
        with open(self.cert) as f:
            self.fp = hashlib.sha256(ssl.PEM_cert_to_DER_cert(f.read())).hexdigest()
        self.code, self.keys, self.last = "K7M2QXP9RT", {}, 0
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(self.cert, self.key)
        self.sock = socket.create_server(("127.0.0.1", 0))
        self.port = self.sock.getsockname()[1]
        threading.Thread(target=self._serve, args=(ctx,), daemon=True).start()

    def _serve(self, ctx):
        while True:
            raw, _ = self.sock.accept()
            try:
                with ctx.wrap_socket(raw, server_side=True) as s:
                    buf = b""
                    while b"\n" not in buf:
                        buf += s.recv(65536)
                    s.sendall((json.dumps(self.handle(json.loads(buf))) + "\n").encode())
            except (OSError, ssl.SSLError, ValueError):
                pass

    def handle(self, r):
        if r["op"] == "hello":
            return {"ok": True, "fp": self.fp}
        if r["op"] == "pair":
            if r["mac"] != control.pair_mac(self.code, "pc", self.fp, r["pub"]):
                return {"ok": False, "error": "wrong pairing code"}
            self.keys[r["pub"]] = r["name"]
            return {"ok": True, "rig": "fake-rig", "mac": control.pair_mac(self.code, "rig", self.fp, r["pub"])}
        if r["key"] not in self.keys:
            return {"ok": False, "error": "not paired"}
        if not ed25519_verify(base64.b64decode(r["key"]), control.canonical(self.fp, r["n"], r["op"], r["args"]),
                              base64.b64decode(r["sig"])):
            return {"ok": False, "error": "bad signature"}
        if r["n"] <= self.last:
            return {"ok": False, "error": "replay"}
        self.last = r["n"]
        return {"ok": True, "result": {"op": r["op"], "args": r["args"]}}


class SigningTest(unittest.TestCase):
    def test_rfc8032_vectors(self):
        sk = bytes.fromhex("9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60")
        self.assertEqual(ed25519_public(sk).hex(), "d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a")
        self.assertEqual(ed25519_sign(sk, b"").hex(), "e5564300c360ac729086e2cc806e828a84877f1eb8e5d974d873e065224901555f"
                                                      "b8821590a33bacc61e39701cf9b46bd25bf5f0595bbe24655141438e7a100b")
        sk2 = bytes.fromhex("4ccd089b28ff96da9db6c346ec114e0f5b8a319f35aba624da8cf6ed4fb8a6fb")
        self.assertEqual(ed25519_sign(sk2, b"\x72").hex(), "92a009a9f0d4cab8720e820b5f642540a2b27b5416503f8fb3762223ebdb69da"
                                                           "085ac1e43e15996e458f3613d0f11d8c387b2eaeb4302aeeb00d291612bb0c00")

    def test_openssl_accepts_our_signature(self):
        sk, msg = os.urandom(32), b"keryx-control-v1\nabc\n1\nstatus\n{}"
        d = tempfile.mkdtemp()
        der = bytes.fromhex("302a300506032b6570032100") + ed25519_public(sk)
        with open(os.path.join(d, "k.pem"), "w") as f:
            f.write("-----BEGIN PUBLIC KEY-----\n" + base64.b64encode(der).decode() + "\n-----END PUBLIC KEY-----\n")
        for name, data in (("m", msg), ("s", ed25519_sign(sk, msg))):
            with open(os.path.join(d, name), "wb") as f:
                f.write(data)
        p = subprocess.run(["openssl", "pkeyutl", "-verify", "-pubin", "-inkey", os.path.join(d, "k.pem"), "-rawin",
                            "-in", os.path.join(d, "m"), "-sigfile", os.path.join(d, "s")], capture_output=True, text=True)
        self.assertIn("Signature Verified Successfully", p.stdout)


class ControlTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rig = FakeRig()

    def test_pair_and_call(self):
        with self.assertRaises(control.ControlError):
            control.pair(f"127.0.0.1:{self.rig.port}", "AAAAA-AAAAA")
        name = control.pair(f"127.0.0.1:{self.rig.port}", "k7m2q-xp9rt", "Rig-T")
        self.assertEqual(name, "Rig-T")
        self.assertEqual(control.rigs()["Rig-T"]["fp"], self.rig.fp)
        self.assertEqual(control.call("Rig-T", "miner_restart")["op"], "miner_restart")
        self.assertEqual(control.call("Rig-T", "oc_apply", {"gpus": {"0": {"pl": 200}}})["args"], {"gpus": {"0": {"pl": 200}}})
        # the PC's key file is private
        if os.name == "posix":
            self.assertEqual(os.stat(control.KEY_FILE).st_mode & 0o077, 0)

    def test_pinned_certificate(self):
        control.pair(f"127.0.0.1:{self.rig.port}", self.rig.code, "Rig-P")
        d = control.rigs()
        d["Rig-P"]["fp"] = "00" * 32
        control._save(control.RIGS_FILE, d)
        with self.assertRaises(control.ControlError) as e:
            control.call("Rig-P", "status")
        self.assertIn("certificate changed", str(e.exception))

    def test_counter_grows(self):
        a, b = control._counter(), control._counter()
        self.assertGreater(b, a)

    def test_split_addr(self):
        self.assertEqual(control.split_addr("192.168.1.21"), ("192.168.1.21", 4443))
        self.assertEqual(control.split_addr("https://rig.local:5000/x"), ("rig.local", 5000))
        self.assertEqual(control.split_addr("[fe80::1]:4443"), ("fe80::1", 4443))

    def test_password(self):
        self.assertFalse(control.check_password("x"))
        with self.assertRaises(control.ControlError):
            control.set_password("short")
        control.set_password("long enough pw")
        self.assertTrue(control.check_password("long enough pw"))
        with mock.patch("time.sleep"):
            self.assertFalse(control.check_password("wrong one!"))

    def test_profiles(self):
        control.save_profile("Eco", {"pl": 180, "core": 0, "fan": 60})
        self.assertEqual(control.profiles()["Eco"], {"pl": 180, "fan": 60})
        self.assertEqual(control.profile_for({"gpus": [{"index": 0}, {"index": 1}]}, {"pl": 180}),
                         {"0": {"pl": 180}, "1": {"pl": 180}})


class NotifyTest(unittest.TestCase):
    def test_ntfy_json(self):
        sent = {}

        class R:
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def read(self):
                return b"{}"

        def fake_open(req, timeout):
            sent.update(url=req.full_url, body=json.loads(req.data), headers=dict(req.header_items()))
            return R()
        topic = notify.new_topic()
        with mock.patch("urllib.request.urlopen", fake_open):
            self.assertEqual(notify.send_ntfy("https://ntfy.sh", topic, "Keryx Sentinel", "Rig Ü: Miner neu gestartet", urgent=True), "")
        self.assertEqual(sent["url"], "https://ntfy.sh/")
        self.assertEqual(sent["body"]["topic"], topic)
        self.assertEqual(sent["body"]["message"], "Rig Ü: Miner neu gestartet")
        self.assertEqual(sent["body"]["priority"], 4)
        self.assertNotEqual(notify.send_ntfy("http://ntfy.sh", topic, "t", "x"), "")      # never without https
        self.assertTrue(notify.subscribe_link("https://ntfy.sh", topic).startswith(f"ntfy://ntfy.sh/{topic}"))

    def test_mail_needs_settings(self):
        self.assertNotEqual(notify.send_mail({}, "s", "t"), "")

    def test_secrets_private(self):
        notify.save_secrets(mail_password="geheim")
        self.assertEqual(notify.load_secrets()["mail_password"], "geheim")
        if os.name == "posix":
            self.assertEqual(os.stat(notify.SECRETS_FILE).st_mode & 0o077, 0)


class HttpsGatewayTest(unittest.TestCase):
    def test_gateway_forwards_over_tls(self):
        app = socket.create_server(("127.0.0.1", 0))

        def answer():
            c, _ = app.accept()
            c.recv(1024)
            c.sendall(b"HTTP/1.1 200 OK\r\nContent-Length: 2\r\n\r\nok")
            c.close()
        threading.Thread(target=answer, daemon=True).start()
        ready = []
        with mock.patch.object(lan_https, "APP_PORT", app.getsockname()[1]), mock.patch.object(lan_https, "LISTEN", "127.0.0.1"):
            threading.Thread(target=lan_https.serve, kwargs={"ready": ready, "port": 0}, daemon=True).start()
            for _ in range(100):
                if ready:
                    break
                threading.Event().wait(0.05)
            ctx = ssl.create_default_context()
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE        # self-signed: the test compares the fingerprint below instead
            with socket.create_connection(("127.0.0.1", ready[0])) as raw, ctx.wrap_socket(raw) as s:
                self.assertEqual(s.version(), "TLSv1.3")
                fp = hashlib.sha256(s.getpeercert(binary_form=True)).hexdigest().upper()
                s.sendall(b"GET / HTTP/1.1\r\nHost: x\r\n\r\n")
                data = b""
                while not data.endswith(b"ok"):
                    chunk = s.recv(1024)
                    if not chunk:
                        break
                    data += chunk
        self.assertTrue(data.endswith(b"ok"))
        self.assertEqual(lan_https.fingerprint().replace(":", ""), fp)


if __name__ == "__main__":
    unittest.main()

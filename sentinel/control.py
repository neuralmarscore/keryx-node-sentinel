# Keryx Node Sentinel – Copyright (c) 2026 RaRan88 – MIT License (see LICENSE)
"""Farm control: steer Keryx Mining OS rigs from this PC over an end-to-end encrypted, signed connection.

Each rig runs keryx-control (port 4443). This PC talks to it directly over TLS 1.3, no server in between.
  * Pairing: you type the rig's address and the one-time pairing code from its screen. Both sides prove they know the
    code and saw the same rig certificate (HMAC over its fingerprint). From then on this PC only accepts that exact
    certificate (pinning), and the rig only accepts commands signed with this PC's key.
  * Every command is signed (Ed25519) over the rig's fingerprint, a counter that always grows, the command and its
    arguments, so it cannot be changed or replayed. Status requests are signed too: only paired PCs can read a rig.
  * This PC's key lives in control_key.json next to the settings. Treat that file like a password.
The rig decides what is allowed (fixed command list, limits per card); this module only asks."""
import base64
import hashlib
import hmac
import json
import os
import socket
import ssl
import threading
import time

from sentinel.signing import ed25519_public, ed25519_sign

# same folder as the other settings (sentinel.core.HOME_DIR), without importing Streamlit here
HOME_DIR = os.getenv("KERYX_HOME") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROTO = "keryx-control-v1"
PORT = 4443
KEY_FILE = os.path.join(HOME_DIR, "control_key.json")
RIGS_FILE = os.path.join(HOME_DIR, "control_rigs.json")
PROFILES_FILE = os.path.join(HOME_DIR, "oc_profiles.json")
_lock = threading.Lock()
_last_n = [0]


class ControlError(Exception):
    pass


def _load(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
            return d if isinstance(d, type(default)) else default
    except (OSError, ValueError):
        return default


def _save(path, data, private=False):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    if private:
        try:
            os.chmod(tmp, 0o600)
        except OSError:
            pass
    os.replace(tmp, path)


# --- this PC's key ---
def _key():
    with _lock:
        d = _load(KEY_FILE, {})
        if not d.get("secret"):
            d = {"secret": base64.b64encode(os.urandom(32)).decode(), "made": int(time.time())}
            _save(KEY_FILE, d, private=True)
        secret = base64.b64decode(d["secret"])
        return secret, base64.b64encode(ed25519_public(secret)).decode()


def public_key():
    return _key()[1]


def pc_name():
    return (socket.gethostname() or "PC")[:40]


def _counter():
    """Always grows, also across restarts and after the settings were lost: milliseconds since 1970."""
    with _lock:
        n = max(_last_n[0] + 1, int(time.time() * 1000))
        _last_n[0] = n
        return n


def canonical(fp, counter, op, args):
    return f"{PROTO}\n{fp}\n{int(counter)}\n{op}\n{json.dumps(args, sort_keys=True, separators=(',', ':'))}".encode()


def norm_code(code):
    return "".join(c for c in str(code).upper() if c.isalnum())


def pair_mac(code, label, fp, pub_b64):
    return hmac.new(norm_code(code).encode(), f"{PROTO}|{label}|{fp}|{pub_b64}".encode(), hashlib.sha256).hexdigest()


# --- transport ---
def split_addr(addr):
    addr = str(addr).strip()
    for pre in ("https://", "http://", "keryx://"):
        if addr.lower().startswith(pre):
            addr = addr[len(pre):]
    addr = addr.split("/", 1)[0]
    if addr.startswith("["):                       # [ipv6]:port
        host, _, rest = addr[1:].partition("]")
        port = rest.lstrip(":")
    elif addr.count(":") == 1:
        host, port = addr.split(":")
    else:
        host, port = addr, ""
    if not host:
        raise ControlError("no address")
    try:
        port = int(port) if port else PORT
    except ValueError:
        raise ControlError("the port must be a number")
    return host, port


def _exchange(host, port, req, pin=None, timeout=10):
    """One request over TLS 1.3. With `pin` the rig's certificate must have exactly that SHA-256 fingerprint.
    Returns (answer dict, fingerprint seen)."""
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_3
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE                 # no certificate authority: the fingerprint is checked below
    try:
        with socket.create_connection((host, port), timeout=timeout) as raw:
            with ctx.wrap_socket(raw) as s:
                fp = hashlib.sha256(s.getpeercert(binary_form=True)).hexdigest()
                if pin is not None and not hmac.compare_digest(fp, pin):
                    raise ControlError("the rig's certificate changed – this is not the rig you paired with "
                                       "(or it was set up again). Pair it again if you are sure.")
                s.sendall((json.dumps(req) + "\n").encode())
                buf = b""
                while b"\n" not in buf:
                    chunk = s.recv(65536)
                    if not chunk:
                        break
                    buf += chunk
                    if len(buf) > 8 * 1024 * 1024:
                        raise ControlError("answer too large")
    except ControlError:
        raise
    except (OSError, ssl.SSLError) as e:
        raise ControlError(f"rig not reachable: {e}")
    try:
        return json.loads(buf.split(b"\n", 1)[0].decode()), fp
    except ValueError:
        raise ControlError("the rig sent no valid answer")


# --- paired rigs ---
def rigs():
    """{name: {"addr", "fp", "paired"}}"""
    return _load(RIGS_FILE, {})


def pair(addr, code, name=""):
    host, port = split_addr(addr)
    code = norm_code(code)
    if len(code) != 10:
        raise ControlError("the pairing code has 10 characters (like ABCDE-FGH23)")
    pub = public_key()
    # first contact: we do not know the rig's certificate yet, the HMAC below proves both sides saw the same one
    _, fp = _exchange(host, port, {"v": 1, "op": "hello"})
    ans, fp2 = _exchange(host, port, {"v": 1, "op": "pair", "pub": pub, "name": pc_name(),
                                      "mac": pair_mac(code, "pc", fp, pub)}, pin=fp)
    if not ans.get("ok"):
        raise ControlError(ans.get("error") or "pairing refused")
    if not hmac.compare_digest(str(ans.get("mac", "")), pair_mac(code, "rig", fp, pub)):
        raise ControlError("the rig could not prove it knows the code – not paired")
    rig_name = (name or ans.get("rig") or host).strip()[:40]
    with _lock:
        d = rigs()
        d = {n: r for n, r in d.items() if not (r.get("addr") == f"{host}:{port}")}   # pairing again replaces the old entry
        d[rig_name] = {"addr": f"{host}:{port}", "fp": fp, "paired": int(time.time())}
        _save(RIGS_FILE, d)
    return rig_name


def forget(name, tell_rig=True):
    r = rigs().get(name)
    if r and tell_rig:
        try:
            call(name, "unpair_me")
        except ControlError:
            pass
    with _lock:
        d = rigs()
        d.pop(name, None)
        _save(RIGS_FILE, d)


def call(name, op, args=None, timeout=15):
    """Signed command to a paired rig. Returns the rig's result or raises ControlError with its reason."""
    r = rigs().get(name)
    if not r:
        raise ControlError(f"{name} is not paired")
    host, port = split_addr(r["addr"])
    secret, pub = _key()
    args = args or {}
    n = _counter()
    sig = ed25519_sign(secret, canonical(r["fp"], n, op, args))
    ans, _ = _exchange(host, port, {"v": 1, "op": op, "args": args, "key": pub, "n": n,
                                    "sig": base64.b64encode(sig).decode()}, pin=r["fp"], timeout=timeout)
    if not ans.get("ok"):
        raise ControlError(ans.get("error") or "refused")
    return ans.get("result")


# --- overclock profiles (kept on this PC; the same values go to every card of the chosen rigs) ---
def profiles():
    return _load(PROFILES_FILE, {})


def save_profile(name, values):
    name = str(name).strip()[:40]
    if not name:
        raise ControlError("the profile needs a name")
    clean = {k: int(v) for k, v in values.items() if k in ("pl", "core", "mem", "fan") and v}
    if not clean:
        raise ControlError("the profile has no values")
    with _lock:
        d = profiles()
        d[name] = clean
        _save(PROFILES_FILE, d)


def delete_profile(name):
    with _lock:
        d = profiles()
        d.pop(name, None)
        _save(PROFILES_FILE, d)


def profile_for(status, values):
    """Profile values -> per-card settings for one rig (every card gets the same values)."""
    return {str(g["index"]): dict(values) for g in (status or {}).get("gpus", [])}


# --- control password: everyone in the home network can open the dashboard, only you may steer the rigs ---
AUTH_FILE = os.path.join(HOME_DIR, "control_auth.json")
_ITER = 300_000


def has_password():
    return bool(_load(AUTH_FILE, {}).get("hash"))


def set_password(pw):
    if len(pw or "") < 8:
        raise ControlError("the control password needs at least 8 characters")
    salt = os.urandom(16)
    h = hashlib.pbkdf2_hmac("sha512", pw.encode(), salt, _ITER)
    _save(AUTH_FILE, {"salt": base64.b64encode(salt).decode(), "hash": base64.b64encode(h).decode(), "iter": _ITER}, private=True)


def check_password(pw):
    d = _load(AUTH_FILE, {})
    if not d.get("hash"):
        return False
    h = hashlib.pbkdf2_hmac("sha512", (pw or "").encode(), base64.b64decode(d["salt"]), int(d.get("iter", _ITER)))
    ok = hmac.compare_digest(h, base64.b64decode(d["hash"]))
    if not ok:
        time.sleep(1.5)                            # slows down guessing from another device
    return ok

"""Shared helpers for Keryx Mining OS (stage 1): paths, config, profile, GitHub releases, safe downloads."""
import hashlib
import json
import os
import shutil
import socket
import subprocess
import tarfile
import tempfile
import time
import urllib.parse
import urllib.request

ROOT = os.environ.get("KERYX_ROOT", "")            # only set by the tests, to run everything inside a temp folder
OPT = ROOT + "/opt/keryx"
ETC = ROOT + "/etc/keryx"
VAR = ROOT + "/var/lib/keryx"
RIG_FILE = ETC + "/rig.json"
STATE_FILE = VAR + "/os-state.json"
UPDATE_FILE = VAR + "/update.json"                 # read by humans and (later) by Sentinel for the update notice
LOCAL_PROFILE = OPT + "/miner-profile.json"
MODELS = VAR + "/models"
LOGS = VAR + "/logs"
MINER_LOG = LOGS + "/keryx-miner.log"
MINER_DIR = OPT + "/miner"
SENTINEL_DIR = OPT + "/sentinel"

PROFILE_URL = os.environ.get(
    "KERYX_PROFILE_URL",
    "https://raw.githubusercontent.com/neuralmarscore/keryx-node-sentinel/main/mining-os/miner-profile.json")
API = os.environ.get("KERYX_GITHUB_API", "https://api.github.com")
ALLOWED_HOSTS = {"github.com", "api.github.com", "objects.githubusercontent.com",
                 "release-assets.githubusercontent.com", "raw.githubusercontent.com", "codeload.github.com"}
UA = {"User-Agent": "KeryxMiningOS", "Accept": "application/vnd.github+json"}


def log(msg):
    print(f"[keryx-os] {msg}", flush=True)


def load_json(path, default=None):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {} if default is None else default


def save_json(path, data, mode=0o644):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    os.chmod(tmp, mode)
    os.replace(tmp, path)


def _check_host(url):
    u = urllib.parse.urlparse(url)
    if os.environ.get("KERYX_TEST_ALLOW_LOCAL") == "1" and u.hostname in ("127.0.0.1", "localhost"):
        return
    if u.scheme != "https" or u.hostname not in ALLOWED_HOSTS:
        raise RuntimeError(f"refusing to download from {u.hostname or url} (only GitHub is allowed)")


def fetch(url, timeout=30):
    _check_host(url)
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        _check_host(r.geturl())                     # redirects must stay on GitHub too
        return r.read()


def profile():
    """Remote profile (so a miner change only needs one edited file), falling back to the last good local copy."""
    try:
        p = json.loads(fetch(PROFILE_URL, timeout=15).decode())
        if isinstance(p, dict) and isinstance(p.get("miner"), dict) and p["miner"].get("repo"):
            save_json(LOCAL_PROFILE, p)
            return p
    except Exception as e:
        log(f"profile: using local copy ({e})")
    return load_json(LOCAL_PROFILE)


def rig():
    return load_json(RIG_FILE)


def state():
    return load_json(STATE_FILE)


def latest_release(repo):
    d = json.loads(fetch(f"{API}/repos/{repo}/releases/latest").decode())
    if not d.get("tag_name"):
        raise RuntimeError(f"{repo}: no release found")
    return d


def version_of(tag):
    return tag[1:] if tag[:1] in "vV" else tag


def vtuple(v):
    out = []
    for part in v.replace("-", ".").split("."):
        if not part.isdigit():
            break
        out.append(int(part))
    return tuple(out)


def gpus():
    """[(name, compute_cap float, driver major int)] from nvidia-smi; [] if there is none."""
    fake = os.environ.get("KERYX_TEST_GPUS")      # tests: "RTX 3070,8.6,595;GTX 1080,6.1,595"
    if fake is not None:
        return [(n, float(c), int(d)) for n, c, d in (g.split(",") for g in fake.split(";") if g)]
    try:
        out = subprocess.run(["nvidia-smi", "--query-gpu=name,compute_cap,driver_version", "--format=csv,noheader"],
                             capture_output=True, text=True, timeout=20).stdout
    except (OSError, subprocess.SubprocessError):
        return []
    res = []
    for line in out.strip().splitlines():
        parts = [p.strip() for p in line.split(",")]
        if len(parts) == 3:
            try:
                res.append((parts[0], float(parts[1]), int(parts[2].split(".")[0])))
            except ValueError:
                pass
    return res


def miner_line(prof, rigcfg):
    """'modern' for sm_75+ (RTX 20 and newer), 'legacy' if any card is older. The rig config can force one."""
    if rigcfg.get("line") in ("modern", "legacy"):
        return rigcfg["line"]
    limit = float(prof["miner"].get("legacy_below_compute", 7.5))
    caps = [c for _, c, _ in gpus()]
    return "legacy" if caps and min(caps) < limit else "modern"


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def expected_sha(release, asset, checksums_name):
    """GitHub's own asset digest first, else the release's SHA256SUMS file. None = no checksum available."""
    dg = (asset.get("digest") or "").lower()
    if dg.startswith("sha256:") and len(dg) == 71:
        return dg[7:]
    for a in release.get("assets", []):
        if a.get("name") == checksums_name:
            for line in fetch(a["browser_download_url"]).decode(errors="replace").splitlines():
                parts = line.split()
                if len(parts) >= 2 and parts[-1].lstrip("*") == asset["name"]:
                    return parts[0].lower()
    return None


def download_verified(release, asset_name, checksums_name, dest_dir):
    asset = next((a for a in release.get("assets", []) if a.get("name") == asset_name), None)
    if not asset:
        raise RuntimeError(f"release {release.get('tag_name')} has no file {asset_name}")
    want = expected_sha(release, asset, checksums_name)
    if not want:
        raise RuntimeError(f"no checksum published for {asset_name}, refusing to install it")
    path = os.path.join(dest_dir, asset_name)
    _check_host(asset["browser_download_url"])
    log(f"downloading {asset_name} ({asset.get('size', 0) / 1e6:.0f} MB)")
    with urllib.request.urlopen(urllib.request.Request(asset["browser_download_url"], headers={"User-Agent": UA["User-Agent"]}),
                                timeout=60) as r, open(path, "wb") as f:
        _check_host(r.geturl())
        shutil.copyfileobj(r, f, 1 << 20)
    got = sha256_file(path)
    if got != want:
        os.remove(path)
        raise RuntimeError(f"checksum mismatch for {asset_name}: expected {want[:12]}…, got {got[:12]}…")
    log("checksum OK")
    return path


def safe_extract(tar_path, dest):
    """Extract without letting any entry escape dest (no absolute paths, no '..', no links pointing outside)."""
    dest = os.path.realpath(dest)
    with tarfile.open(tar_path) as t:
        for m in t.getmembers():
            target = os.path.realpath(os.path.join(dest, m.name))
            if not (target == dest or target.startswith(dest + os.sep)):
                raise RuntimeError(f"unsafe path in archive: {m.name}")
            if m.issym() or m.islnk():
                link = os.path.realpath(os.path.join(os.path.dirname(target), m.linkname))
                if not link.startswith(dest + os.sep):
                    raise RuntimeError(f"unsafe link in archive: {m.name}")
            elif not (m.isfile() or m.isdir()):
                raise RuntimeError(f"unsupported entry in archive: {m.name}")
        t.extractall(dest)


def lan_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


def write_rig(cfg):
    """Save the rig settings and pre-fill Sentinel (wallet, mode, node). Used by keryx-setup and the web setup."""
    save_json(RIG_FILE, cfg, mode=0o640)
    path = os.path.join(VAR, "sentinel", "sentinel_state.json")
    st = load_json(path)
    st.update(address=cfg["wallet"], mode="Pool" if cfg["mode"] == "pool" else "Solo", miner_build="fork",
              miner_api="http://127.0.0.1:4067/mmpos", no_node=cfg["mode"] == "pool")
    if cfg.get("node_ws"):
        st["node_ws"] = cfg["node_ws"]
    save_json(path, st)
    if not ROOT:
        subprocess.run(["chgrp", "keryx", RIG_FILE], check=False)
        subprocess.run(["chown", "-R", "keryx:keryx", os.path.dirname(path)], check=False)


def systemctl(*args):
    if os.environ.get("KERYX_TEST_NO_SYSTEMD") == "1":
        return _fake_systemctl(*args)
    return subprocess.run(["systemctl", *args], capture_output=True, text=True).returncode == 0


def _fake_systemctl(action, unit="keryx-miner", *_):
    """Tests only: run the miner as a plain child process instead of a systemd service."""
    pidf = VAR + "/test-miner.pid"
    if action in ("restart", "stop"):
        old = load_json(pidf).get("pid")
        if old:
            try:
                os.kill(old, 2)
                time.sleep(0.5)
            except OSError:
                pass
        if action == "restart":
            os.makedirs(LOGS, exist_ok=True)
            p = subprocess.Popen([OPT + "/bin/keryx-miner-run"], stdout=open(MINER_LOG, "ab"), stderr=subprocess.STDOUT)
            save_json(pidf, {"pid": p.pid})
        return True
    if action == "is-active":
        pid = load_json(pidf).get("pid")
        if not pid:
            return False
        try:
            r = os.waitpid(pid, os.WNOHANG)
            return r == (0, 0)
        except ChildProcessError:
            try:
                os.kill(pid, 0)
                return True
            except OSError:
                return False
    return True

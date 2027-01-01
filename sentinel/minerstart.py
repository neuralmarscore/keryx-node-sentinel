# Keryx Node Sentinel – Copyright (c) 2026 raran88 – GPL-3.0-only (see LICENSE)
"""Writes a ready start file (start-miner.bat on Windows, start-miner.sh on Linux) into the miner's folder.

The miner itself is not downloaded or changed. The start file just runs it with the right options, including the
local stats API (official miner: --stats-bind 127.0.0.1 --stats-port 4067, Suprnova fork: --api-bind 127.0.0.1:4067)
so the Sentinel gets live hashrate per GPU, and starts it again if it stops."""
import os
import re
import sys
import urllib.parse

POOL_DEFAULT = "stratum+tcp://krx.suprnova.cc:4401"
SOLO_PORT = 22110
# Tier flags of the miner. With the First Contact miner ultra, very-ultra and max each mean a smaller card than before
# (48, 80, 96 GB instead of 80, 96, 141 GB), and very-max is new.
TIERS = ["auto", "very-light", "light", "default", "high", "very-high", "ultra", "very-ultra", "max", "very-max"]
FILE_WIN, FILE_LINUX = "start-miner.bat", "start-miner.sh"

_RE_WALLET = re.compile(r"^keryx:[a-z0-9]{20,120}$")
_RE_WORKER = re.compile(r"^[A-Za-z0-9_-]{0,32}$")
_RE_SERVER = re.compile(r"^((stratum\+tcp|stratum\+ssl|grpc)://)?[A-Za-z0-9.\-]+(:\d{1,5})?$")
_RE_CERT = re.compile(r"^[0-9a-fA-F]{64,512}$")
_BAD_PATH = set("&|<>^%`$;'\"\r\n")
_BAD_EXTRA = set("&|<>^%`$;'\r\n")   # extra options are plain flags and "quoted paths", nothing a shell could run


def windows() -> bool:
    return sys.platform.startswith("win")


def solo_server(node_ws: str) -> str:
    """gRPC address of the node, from the Sentinel's node address (ws://host:24110 -> host:22110)."""
    host = urllib.parse.urlparse(node_ws or "").hostname or "127.0.0.1"
    if host in ("localhost", "::1"):
        host = "127.0.0.1"
    return f"{host}:{SOLO_PORT}"


def find_exe(folder: str, official: bool, win: bool) -> str:
    """Name of the miner program in the folder (keryx-miner.exe, keryx-miner, run.sh ...), or the usual name."""
    names = []
    try:
        names = sorted(os.listdir(folder))
    except OSError:
        pass
    if win:
        exes = [n for n in names if n.lower().endswith(".exe") and n.lower().startswith("keryx-miner")]
        return exes[0] if exes else "keryx-miner.exe"
    if not official and "run.sh" in names:
        return "run.sh"
    return "keryx-miner" if official or "keryx-miner" in names else "keryx-miner-supr"


def check(wallet: str, worker: str, server: str, extra: str, cert: str = "", models: str = "") -> list:
    """English problems with the inputs (shown translated); empty if all is fine."""
    errs = []
    if not _RE_WALLET.match(wallet or ""):
        errs.append("Enter your wallet address (keryx:…) in the settings first.")
    if not _RE_WORKER.match(worker or ""):
        errs.append("Worker name: letters, digits, - and _ only (max. 32).")
    if not _RE_SERVER.match(server or ""):
        errs.append("Server must look like stratum+tcp://host:port or host:port.")
    if cert and not _RE_CERT.match(cert):
        errs.append("The escrow certificate is the long hex code from your wallet (letters a-f and digits only).")
    if set(models or "") & _BAD_PATH:
        errs.append("The models folder must not contain quotes or & | < > ^ % ` $ ;")
    if set(extra or "") & _BAD_EXTRA or (extra or "").count('"') % 2:
        errs.append("Extra options must not contain & | < > ^ % ` $ ; or '")
    return errs


def miner_args(official: bool, wallet: str, worker: str, pool: bool, server: str, tier: str, extra: str,
               cert: str = "", models: str = "") -> list:
    address = f"{wallet}.{worker}" if pool and worker else wallet
    if official:
        args = ["-s", server, "--mining-address", address]
        if cert:
            args += ["--escrow-cert", cert.lower()]
        if models:
            args += ["--models-dir", f'"{models}"']
        args += ["--stats-bind", "127.0.0.1", "--stats-port", "4067"]
        if tier not in ("auto", "default", ""):
            args.append("--" + tier)
    else:
        args = ["-a", address, "-s", server]
        if models:
            args += ["--model-dir", f'"{models}"']
        args += ["--api-bind", "127.0.0.1:4067"]
        if tier not in ("auto", ""):
            args += ["--tier", tier]
    return args + ([" ".join(extra.split())] if extra and extra.strip() else [])


def build(folder: str, official: bool, wallet: str, worker: str, pool: bool, server: str, tier: str, extra: str,
          win: bool = None, cert: str = "", models: str = "") -> tuple:
    """(file name, file content). Raises ValueError with the problems if an input is not valid."""
    win = windows() if win is None else win
    errs = check(wallet, worker, server, extra, cert, models)
    if tier not in TIERS:
        errs.append("Unknown tier.")
    if errs:
        raise ValueError(errs)
    exe = find_exe(folder, official, win)
    args = " ".join(miner_args(official, wallet, worker, pool, server, tier, extra, cert, models))
    what = "official keryx-miner" if official else "keryx-miner-supr (Suprnova fork)"
    if win:
        return FILE_WIN, (
            "@echo off\r\n"
            f"rem Made by Keryx Node Sentinel for the {what}. Starts the miner with its stats API for the Sentinel\r\n"
            "rem and starts it again if it stops. Close this window (or press Ctrl+C) to stop mining.\r\n"
            "title Keryx miner\r\n"
            'cd /d "%~dp0"\r\n'
            ":start\r\n"
            f'"{exe}" {args}\r\n'
            "echo.\r\n"
            "echo Miner stopped. Starting it again in 10 seconds (close this window to stop) ...\r\n"
            "timeout /t 10 /nobreak >nul\r\n"
            "goto start\r\n")
    return FILE_LINUX, (
        "#!/bin/sh\n"
        f"# Made by Keryx Node Sentinel for the {what}. Starts the miner with its stats API for the Sentinel\n"
        "# and starts it again if it stops. Ctrl+C twice to stop mining.\n"
        'cd "$(dirname "$0")" || exit 1\n'
        "while true; do\n"
        f'  "./{exe}" {args}\n'
        '  echo "Miner stopped. Starting it again in 10 seconds (Ctrl+C to stop) ..."\n'
        "  sleep 10\n"
        "done\n")


def write(folder: str, name: str, content: str) -> str:
    if not folder or not os.path.isdir(folder):
        raise ValueError(["The miner folder does not exist."])
    path = os.path.join(folder, name)
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(content)
    if not name.endswith(".bat"):
        os.chmod(path, 0o755)
    return path

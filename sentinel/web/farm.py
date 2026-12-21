# Keryx Node Sentinel – Copyright (c) 2026 RaRan88 – MIT License (see LICENSE)
"""The FARM tab: all rigs, and control of paired Keryx Mining OS rigs (sentinel/control.py).

Everyone who can open the page sees the rigs. Steering them needs the control password: it gives this browser a random key in
a cookie that scripts cannot read. The keys only live in memory, so a restart locks the farm control again."""
import secrets
import threading
import time
from typing import Annotated, Literal

from fastapi import APIRouter, Cookie, Depends, HTTPException, Response
from pydantic import BaseModel, Field

from sentinel import control, core, monitor, sources
from sentinel.web import mining

COOKIE, HOURS = "ks_farm", 12
_keys = {}                       # key of an unlocked browser -> valid until
_guess = threading.Lock()        # one password try at a time, so the pause after a wrong one cannot be avoided
_start, _poller = threading.Lock(), None


class _NoRecords:
    """The normal Sentinel records the farm history; the preview must not write it a second time."""

    def record_farm(self, rows):
        pass


def _local_rig():
    api = sources.fetch_miner_api(core.load_state().get("miner_api", sources.MINER_API_DEFAULT))
    if api:
        return api
    log, age = monitor.get_miner_stats(sources.miner_log_file), monitor.file_age(sources.miner_log_file)
    if not log["ok"] or age is None or age > 300:
        return None
    return {"per_gpu": [], "total_mhs": sources.parse_mhs(log["hashrate"]), "accepted": None, "invalid": None, "rejected": None,
            "name": "", "version": core.load_state().get("miner_version", "")}


def poller() -> monitor.FarmPoller:
    """Starts asking the rigs when the tab is opened for the first time."""
    global _poller
    s = core.load_state()
    with _start:
        if _poller is None:
            _poller = monitor.FarmPoller(_NoRecords(), _local_rig)
        _poller.configure(monitor.parse_rigs(s.get("farm_rigs", "")), bool(s.get("farm_local", True)), list(control.rigs()))
        return _poller


# --- password ---
def _unlocked(key) -> bool:
    now = time.time()
    for k in [k for k, until in _keys.items() if until < now]:
        _keys.pop(k, None)
    return bool(key) and key in _keys


def _unlock(response: Response):
    key = secrets.token_urlsafe(32)
    _keys[key] = time.time() + HOURS * 3600
    response.set_cookie(COOKIE, key, max_age=HOURS * 3600, path="/api/farm", httponly=True, samesite="strict")
    return {"ok": True}


def _need_key(ks_farm: Annotated[str | None, Cookie()] = None):
    if not _unlocked(ks_farm):
        raise HTTPException(401, "Farm control is locked.")


class Password(BaseModel):
    password: str = Field(max_length=500)


class Pairing(BaseModel):
    address: str = Field(max_length=200)
    code: str = Field(max_length=40)
    name: str = Field("", max_length=40)


class Rig(BaseModel):
    rig: str = Field(max_length=40)


class Values(BaseModel):
    """Overclock values; 0 = default of the driver. The rig checks the limits of each card itself."""
    pl: int = Field(0, ge=0, le=1000)
    core: int = Field(0, ge=0, le=5000)
    mem: int = Field(0, ge=0, le=15000)
    fan: int = Field(0, ge=0, le=100)

    def used(self):
        return {k: v for k, v in self.model_dump().items() if v}


class Simple(Rig):
    op: Literal["miner_restart", "miner_stop", "miner_start", "reboot", "oc_confirm", "oc_reset"]


class Overclock(Rig):
    gpus: dict[str, Values] = Field(max_length=64)
    seconds: Literal[60, 120, 300, 600] = 120


class Watchdog(Rig):
    enabled: bool
    stall_minutes: int = Field(ge=3, le=120)
    max_restarts_per_hour: int = Field(ge=1, le=10)
    reboot_on_gpu_lost: bool


class Profile(BaseModel):
    name: str = Field(max_length=40)
    values: Values = Values()
    rigs: list[str] = Field([], max_length=64)


# --- rigs ---
def _row(r: dict, live: dict) -> dict:
    d = r["data"] if r["ok"] else None
    state, text = (("bad", "Miner not running" if r["local"] else "Not answering") if not r["ok"]
                   else ("warn", "0 MH/s") if d and d["total_mhs"] <= 0 else ("ok", "Online"))
    counted = d and d.get("accepted") is not None
    return {"name": r["name"], "local": r["local"], "secure": bool(r.get("secure")), "state": state, "status": text, "mhs": d["total_mhs"] if d else None,
            "gpus": len(live.get("gpus") or []) if r["local"] else len(r["data"]["per_gpu"]) if r["data"] else 0,
            "accepted": d["accepted"] if counted else None,
            "rejected": (d.get("rejected") or 0) + (d.get("invalid") or 0) if counted else None,
            "version": (d.get("version") or None) if d else None, "age": time.time() - r["last_ok"] if r["last_ok"] else None}


def overview(live: dict, open_: bool) -> dict:
    rigs = poller().snapshot()
    rows = [_row(r, live) for r in rigs]
    mhs = sum(r["mhs"] or 0 for r in rows)
    net, d = live.get("net") or {}, live.get("details") or {}
    share = mhs / net["mhs"] if mhs and net.get("mhs") else None
    day = share * net["bpm"] * 1440 * d["earn"]["per_block"] if share and d.get("earn") else None
    out = {"rigs": rows, "mhs": mhs, "gpus": sum(r["gpus"] for r in rows), "rejected": sum(r["rejected"] or 0 for r in rows), "share": share,
           "krx_day": day, "fiat_day": day * d["price"]["fiat"] if day else None,
           "control": {"unlocked": open_, "password": control.has_password()}}
    if open_:        # details of the rigs, overclocks and the addresses are only for the owner
        out["control"].update(
            rigs=[{"name": r["name"], "ok": r["ok"], "error": r.get("error") or "", "status": r.get("control")} for r in rigs if r.get("secure")],
            paired=[{"name": n, "addr": r["addr"]} for n, r in control.rigs().items()], profiles=control.profiles())
    return out


def _call(rig, op, args=None):
    try:
        return control.call(rig, op, args)
    except control.ControlError as e:
        raise HTTPException(400, str(e))
    finally:
        if op != "log":
            poller().poll_now()


def router(last) -> APIRouter:
    r = APIRouter(prefix="/api/farm")
    key = [Depends(_need_key)]

    @r.get("")
    def rigs(ks_farm: Annotated[str | None, Cookie()] = None):
        return overview(last(), _unlocked(ks_farm))

    @r.post("/password")
    def new_password(p: Password, response: Response):
        with _guess:
            if control.has_password():
                raise HTTPException(409, "There is already a control password.")
            try:
                control.set_password(p.password)
            except control.ControlError as e:
                raise HTTPException(400, str(e))
        return _unlock(response)

    @r.post("/unlock")
    def unlock(p: Password, response: Response):
        with _guess:
            if not control.check_password(p.password):
                raise HTTPException(403, "Wrong password.")
        return _unlock(response)

    @r.post("/lock")
    def lock(response: Response, ks_farm: Annotated[str | None, Cookie()] = None):
        _keys.pop(ks_farm, None)
        response.delete_cookie(COOKIE, path="/api/farm")
        return {"ok": True}

    @r.post("/pair", dependencies=key)
    def pair(p: Pairing):
        try:
            name = control.pair(p.address, p.code, p.name)
        except control.ControlError as e:
            raise HTTPException(400, str(e))
        poller().poll_now()
        return {"name": name}

    @r.post("/forget", dependencies=key)
    def forget(p: Rig):
        control.forget(p.rig)
        poller()
        return {"ok": True}

    @r.post("/command", dependencies=key)
    def command(c: Simple):
        _call(c.rig, c.op)
        return {"ok": True}

    @r.post("/overclock", dependencies=key)
    def overclock(c: Overclock):
        _call(c.rig, "oc_apply", {"gpus": {i: v.used() for i, v in c.gpus.items()}, "trial_seconds": c.seconds})
        return {"ok": True}

    @r.post("/watchdog", dependencies=key)
    def watchdog(c: Watchdog):
        _call(c.rig, "watchdog_set", c.model_dump(exclude={"rig"}))
        return {"ok": True}

    @r.post("/log", dependencies=key)
    def log(c: Rig):
        return _call(c.rig, "log", {"limit": 30}) or []

    @r.post("/profile/save", dependencies=key)
    def save_profile(p: Profile):
        try:
            control.save_profile(p.name, p.values.used())
        except control.ControlError as e:
            raise HTTPException(400, str(e))
        return {"ok": True}

    @r.post("/profile/delete", dependencies=key)
    def delete_profile(p: Profile):
        control.delete_profile(p.name)
        return {"ok": True}

    @r.post("/profile/try", dependencies=key)
    def try_profile(p: Profile):
        values = control.profiles().get(p.name)
        if not values:
            raise HTTPException(404, "unknown profile")
        status, done, failed = {x["name"]: x.get("control") for x in poller().snapshot()}, [], []
        for rig in p.rigs:
            try:
                control.call(rig, "oc_apply", {"gpus": control.profile_for(status.get(rig), values), "trial_seconds": 120})
                done.append(rig)
            except control.ControlError as e:
                failed.append(f"{rig}: {e}")
        poller().poll_now()
        return {"done": done, "failed": failed}
    return r

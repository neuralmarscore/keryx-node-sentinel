# Keryx Node Sentinel – Copyright (c) 2026 raran88 – GPL-3.0-only (see LICENSE)
"""The settings half of the SETTINGS & INFO tab, plus phone access, the miner's start file and the one-click update.

The page sends only the fields that were changed. Passwords and the like go in but never out: the page only learns
whether one is saved."""
import json
import os
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException
from pydantic import AfterValidator, BaseModel, ConfigDict, Field

from sentinel import assist, core, lan_https, minerstart, monitor, notify, pools, service, sources, updater, walletwatch, watch

HTTP = ("http://", "https://")


def _text(limit: int):
    return Annotated[str, Field(max_length=limit), AfterValidator(str.strip)]


Number = Annotated[float, Field(ge=0, le=1e12, allow_inf_nan=False)]


class Changes(BaseModel):
    """Every setting the page can change. Names are the ones in sentinel_state.json."""
    model_config = ConfigDict(extra="forbid")
    lang: _text(5) = ""
    currency: Literal["USD", "EUR", "GBP"] = "USD"
    kwh_price: Number = 0
    goal: Annotated[int, Field(ge=1, le=10**12)] = core.DEFAULT_GOAL
    privacy_ack: bool = False
    # wallet and mining
    address: _text(200) = ""
    manual_wallet: Number = 0
    wallet_watch: bool = True
    wallet_min: Annotated[float, Field(ge=1, le=1e12, allow_inf_nan=False)] = walletwatch.MIN_KRX
    wallet_more: Annotated[str, Field(max_length=1000)] = ""
    mode: Literal["Solo", "Pool"] = "Solo"
    pool_id: _text(40) = ""
    ms_pool_server: _text(200) = ""
    pool_fee: Annotated[float, Field(ge=0, le=100, allow_inf_nan=False)] = 0
    pool_addr: _text(200) = ""
    pool_api: _text(500) = ""
    # miner and node
    miner_build: Literal["fork", "official"] = "fork"
    miner_version: _text(40) = ""
    miner_api: _text(300) = ""
    no_node: bool = False
    node_ws: _text(300) = ""
    # start file
    ms_folder: _text(500) = ""
    ms_tier: Literal[tuple(minerstart.TIERS)] = "auto"
    ms_worker: _text(40) = ""
    ms_node: _text(200) = ""
    ms_models: _text(500) = ""
    ms_extra: _text(1000) = ""
    ms_cert: _text(600) = ""
    # farm
    farm_rigs: Annotated[str, Field(max_length=10_000)] = ""
    farm_local: bool = True
    # alerts
    webhook_url: _text(500) = ""
    drop_on: bool = True
    tier_alert: bool = True
    watch_alert: bool = True
    watch_share: bool = False
    watch_ack: bool = False
    drop_pct: Annotated[int, Field(ge=10, le=80)] = 30
    push: bool = False
    ntfy_server: _text(300) = ""
    ntfy_token: _text(500) = ""
    mail: bool = False
    mail_host: _text(300) = ""
    mail_port: Annotated[int, Field(ge=1, le=65535)] = 587
    mail_user: _text(300) = ""
    mail_password: Annotated[str, Field(max_length=500)] = ""
    mail_to: _text(500) = ""
    # AI
    ai_fmt: Literal["openai", "custom"] = "openai"
    ai_model: _text(200) = ""
    ai_body: Annotated[str, Field(max_length=20_000)] = ""
    llm_url: _text(300) = ""
    llm_model: _text(200) = ""
    # online lookups
    online_price: bool = True
    online_keryx: bool = True
    online_wallet: bool = True
    online_updates: bool = True
    online_watch: bool = True


SECRET = ("ms_cert", "webhook_url", "ntfy_token", "mail_password")         # never sent to the page
NOTIFY = ("ntfy_server", "ntfy_token", "mail_host", "mail_port", "mail_user", "mail_password", "mail_to")   # kept in notify_secrets.json


def _need(ok, text: str):
    if not ok:
        raise HTTPException(422, text)


def _check(c: dict) -> None:
    """Refuses values that cannot work. An empty value always clears the setting."""
    given = lambda k: c.get(k) or ""  # noqa: E731
    for k in ("address", "pool_addr"):
        _need(not given(k) or sources.address_to_pubkey_hex(given(k)), "Address should start with “keryx:”.")
    _need(all(walletwatch.valid(a) for a in given("wallet_more").split()), "Address should start with “keryx:”.")
    _need(not given("node_ws") or given("node_ws").startswith(("ws://", "wss://")), "The address must start with ws:// (or wss://).")
    for k in ("miner_api", "pool_api", "llm_url"):
        _need(not given(k) or given(k).startswith(HTTP), "URL must start with http:// or https://")
    _need(not given("webhook_url") or monitor.Alerter.valid_url(given("webhook_url")), "Webhook URL must start with https://")
    _need(not given("ntfy_server") or given("ntfy_server").startswith("https://"), "The ntfy server must start with https://")
    _need(not given("ms_pool_server") or minerstart._RE_SERVER.match(given("ms_pool_server")),
          "The server address does not look right (e.g. stratum+tcp://host:4401).")
    _need("pool_id" not in c or c["pool_id"] in pools.BY_ID or c["pool_id"] == pools.OTHER, "unknown pool")
    if given("ai_body"):
        try:
            json.loads(c["ai_body"])
        except ValueError:
            raise HTTPException(422, "The request body is not valid JSON.")


def save(changes: dict) -> None:
    c, s = dict(changes), core.load_state()
    if c.get("address"):
        c["address"] = c["address"].split(".", 1)[0]           # "address.worker" is a pool login
    _check(c)
    for k in ("ms_folder", "ms_models"):
        if k in c:
            c[k] = c[k].strip("\"'")                            # Windows copies a path with quotes
    if "miner_version" in c:
        c["miner_version"] = c["miner_version"].lstrip("vV")
    addrs = dict(s.get("pool_addrs") or {})
    pool = pools.BY_ID.get(c.get("pool_id"))
    if pool and c["pool_id"] != s.get("pool_id"):              # another pool: its fee, first server and address
        c.setdefault("pool_fee", pool["fee"] or 0)
        c.setdefault("ms_pool_server", pool["servers"][0][1] if pool["servers"] else "")
        c.setdefault("pool_addr", addrs.get(c["pool_id"], ""))
    elif "pool_addr" in c:
        pid = c.get("pool_id") or s.get("pool_id")
        if pid in pools.BY_ID:
            addrs[pid] = c["pool_addr"]
            c["pool_addrs"] = {k: v for k, v in addrs.items() if v}
    secret = {k: c.pop(k) for k in NOTIFY if k in c}
    if "push" in c:                                             # the topic is the switch: without one nothing is pushed
        secret["ntfy_topic"] = (notify.load_secrets().get("ntfy_topic") or notify.new_topic()) if c.pop("push") else ""
    if c.pop("mail", None) is False:
        secret.update(mail_host="", mail_password="")
    try:
        if secret:
            notify.save_secrets(**secret)
        done = core.save_state(**c) if c else True
    except OSError:
        done = False
    if not done:
        raise HTTPException(500, "The settings could not be saved. Is the Sentinel's folder writable?")
    service.configure()


def _pool(s: dict) -> str:
    return s.get("pool_id") or (pools.find(s.get("ms_pool_server"))[0] or {}).get("id") or pools.POOLS[0]["id"]


def current() -> dict:
    """The saved settings, with the value in use where nothing was saved yet."""
    s, secret = core.load_state(), notify.load_secrets()
    node = s.get("node_ws") or sources.NODE_WS_URL
    use = {"address": service.address(), "currency": "USD", "goal": core.DEFAULT_GOAL, "pool_id": _pool(s), "ms_pool_server": minerstart.POOL_DEFAULT,
           "miner_api": sources.MINER_API_DEFAULT, "node_ws": node, "ms_worker": "rig1", "ms_node": minerstart.solo_server(node), "ntfy_server": notify.NTFY_DEFAULT,
           "ai_model": "auto", "ai_body": assist.AI_BODY_DEFAULT, "llm_url": "http://localhost:11434", "llm_model": "qwen3:8b"}
    saved = {k: v for k, v in {**s, **secret}.items() if k in Changes.model_fields and v is not None}
    values = {**Changes().model_dump(), **use, **{k: v for k, v in saved.items() if k not in ("address", "ms_node") or v}}
    values["address"] = service.address()
    values.update(push=bool(secret.get("ntfy_topic")), mail=bool(secret.get("mail_host")))
    has = {k: bool(values.pop(k)) for k in SECRET}
    return {"values": values, "secret": has}


def start_file():
    """(name, text, certificate) of the start file, or raises ValueError with the problems."""
    s = core.load_state()
    official, pool = s.get("miner_build") == "official", s.get("mode") == "Pool"
    cert = s.get("ms_cert", "") if official else ""
    server = (s.get("ms_pool_server") or minerstart.POOL_DEFAULT) if pool else s.get("ms_node") or minerstart.solo_server(s.get("node_ws") or sources.NODE_WS_URL)
    name, text = minerstart.build(s.get("ms_folder", ""), official, service.address(), s.get("ms_worker", "rig1") if pool else "", pool, server,
                                  s.get("ms_tier") or "auto", s.get("ms_extra", ""), cert=cert, models=s.get("ms_models", ""))
    return name, text, cert


def _start_file_view() -> dict:
    name = minerstart.FILE_WIN if minerstart.windows() else minerstart.FILE_LINUX
    try:
        name, text, cert = start_file()
    except ValueError as e:
        return {"name": name, "text": None, "problems": e.args[0]}
    return {"name": name, "text": text.replace(cert.lower(), "…") if cert else text, "problems": []}


def _push() -> dict | None:
    secret = notify.load_secrets()
    topic = secret.get("ntfy_topic")
    return {"topic": topic, "qr": lan_https.qr_svg(notify.subscribe_link(secret.get("ntfy_server", notify.NTFY_DEFAULT), topic))} if topic else None


def _tiers() -> list:
    """The miner's tier flags with model and card size, as far as they are known."""
    rows = {t[1]: t for t in [*core.TIERS_FIRST_CONTACT, *core.INFERENCE_TIERS]}
    out = []
    for name in minerstart.TIERS:
        t = rows.get("(default)" if name == "default" else "--" + name)
        out.append([name, f"{name} · {t[2]} · {t[3]} GB+" if t else name])
    return out


def overview() -> dict:
    url = lan_https.url()
    s = core.load_state()
    return {**current(), "start_file": _start_file_view(), "push": _push(),
            "rigs": len(monitor.parse_rigs(s.get("farm_rigs", ""))),
            "phone": {"url": url, "qr": lan_https.qr_svg(url), "fingerprint": lan_https.fingerprint()} if url else None,
            "options": {"currencies": list(core.CURRENCIES), "tiers": _tiers(), "windows": minerstart.windows(), "offline": core._OFF, "watch": watch.offer(),
                        "pools": [{k: p[k] for k in ("id", "name", "servers", "note", "web")} for p in pools.POOLS], "other": pools.OTHER}}


def router() -> APIRouter:
    r = APIRouter(prefix="/api")

    @r.get("/settings")
    def settings():
        return overview()

    @r.post("/settings")
    def change(c: Changes):
        save(c.model_dump(exclude_unset=True))
        return overview()

    @r.post("/alerts/test")
    def test_alert():
        if service.alerter is None:
            raise HTTPException(503, "The Sentinel is still starting.")
        return {"error": service.alerter.send("🔔 Keryx Sentinel: " + core.T("test message – alerts are working."), urgent=False)}

    @r.post("/alerts/topic")
    def new_topic():
        notify.save_secrets(ntfy_topic=notify.new_topic())
        service.configure()
        return overview()

    @r.post("/startfile")
    def write_start_file():
        try:
            name, text, _ = start_file()
            return {"path": minerstart.write(core.load_state().get("ms_folder", ""), name, text)}
        except ValueError as e:
            raise HTTPException(422, e.args[0][0])
        except OSError as e:
            raise HTTPException(500, core.T("Could not write the file: {err}", err=os.strerror(e.errno) if e.errno else str(e)))

    @r.post("/update")
    def update():
        """Installs the newest signed release. Only the packaged program can replace itself."""
        new = next((x for x in sources.radar_entries() if x["name"] == "Sentinel" and x["newer"]), None)
        if not new or not updater.start_update(new["rel"]["tag"], new["rel"].get("assets") or []):
            raise HTTPException(409, "No update to install right now.")
        return {"ok": True}
    return r

# Keryx Node Sentinel – Copyright (c) 2026 raran88 – MIT License (see LICENSE)
"""The part of the Sentinel that works without an open window: records the history, watches for problems, sends alerts and
asks the other rigs. The web server starts it once; configure() reads the saved settings again after every change."""
import os
import threading
import time

import psutil

from sentinel import coincheck, control, core, hardware, monitor, notify, sources, updater, walletwatch, watch

recorder = alerter = farm = guard = coins = None        # set by start()
_lock = threading.Lock()


def address() -> str:
    """The saved wallet address without a pool's ".worker" part, or "" if it is not a real address."""
    addr = str(core.load_state().get("address", core.WALLET_ADDRESS)).split(".", 1)[0].strip()
    return addr if sources.address_to_pubkey_hex(addr) else ""


def miner_api():
    return sources.fetch_miner_api(core.load_state().get("miner_api", sources.MINER_API_DEFAULT))


def local_rig():
    """The miner on this PC in the format of the miner API, None if it is not running."""
    api = miner_api()
    if api:
        return api
    log, age = monitor.get_miner_stats(sources.miner_log_file), monitor.file_age(sources.miner_log_file)
    if not log["ok"] or age is None or age > 300:      # a log that is not written any more belongs to a stopped miner
        return None
    return {"per_gpu": [], "total_mhs": sources.parse_mhs(log["hashrate"]), "accepted": None, "invalid": None, "rejected": None,
            "name": "", "version": core.load_state().get("miner_version", "")}


def connections():
    """Live stream and own node with the saved settings: (feed values, node values)."""
    s, addr = core.load_state(), address()
    feed, node = sources.start_feed(), sources.start_node()
    feed.set_address(addr)
    node.configure(s.get("node_ws") or sources.NODE_WS_URL, not s.get("no_node", False))
    node.set_address(addr)
    net, nd = feed.snapshot(), node.snapshot()
    core.set_era(max(nd["daa"] or 0, net["daa"] or 0) or None)      # First Contact: tiers and brackets switch at the DAA score
    return net, nd


def _cards():
    return hardware.merge_gpus(hardware.gpu_readings(), miner_api())


def _sample():
    sources.refresh_logs()          # finds the logs of a miner or node that was started or updated in the meantime
    temp, vram, watts = hardware.gpu_totals(hardware.gpu_readings()) or (0.0, 0.0, 0.0)
    rig, net = local_rig(), connections()[0]
    return temp, vram, psutil.virtual_memory().percent, net["bps"] * 60, rig["total_mhs"] if rig else 0.0, watts


def _balance():
    addr, nd = address(), connections()[1]
    return (addr, nd["balance"]) if addr and nd["balance"] is not None else None


def _node_balance():
    nd = connections()[1]
    return nd["balance"] if nd["fresh"] else None


def _alert_state():
    temp = (hardware.gpu_totals(hardware.gpu_readings()) or (0.0,))[0]
    return connections()[1]["fresh"], temp, temp > 0, not core.load_state().get("no_node", False)


def mail_settings(secret: dict) -> dict:
    return {"host": secret.get("mail_host", ""), "port": secret.get("mail_port", 587), "user": secret.get("mail_user", ""),
            "password": secret.get("mail_password", ""), "to": secret.get("mail_to", ""), "from": secret.get("mail_user", "")}


TIER_LOG = 600      # seconds between two records of the tiers


def log_tiers():
    """Records how full the tiers are and the state of the tier reserve, because the website only knows the present."""
    while True:
        on = core.ONLINE["keryx"]
        recorder.record_tiers(sources.fetch_tier_share("24h", on), sources.fetch_tier_reserve(on))
        time.sleep(TIER_LOG)


def configure():
    """Applies the saved settings to everything that runs in the background."""
    s, secret = core.load_state(), notify.load_secrets()
    core.set_lang(s.get("lang") or core._default_lang())
    for k in core.ONLINE:      # the privacy switches
        core.ONLINE[k] = bool(s.get(f"online_{k}", True)) and not core._OFF
    if farm:
        farm.configure(monitor.parse_rigs(s.get("farm_rigs", "")), bool(s.get("farm_local", True)), list(control.rigs()))
    if guard:
        guard.configure(bool(s.get("wallet_watch", True)), address(), str(s.get("wallet_more", "")).split(), float(s.get("wallet_min") or walletwatch.MIN_KRX))
    if alerter:
        alerter.configure(s.get("webhook_url", os.getenv("KERYX_WEBHOOK", "")), s.get("drop_on", True), s.get("drop_pct", 30),
                          (secret.get("ntfy_server", notify.NTFY_DEFAULT), secret.get("ntfy_topic", ""), secret.get("ntfy_token", "")),
                          mail_settings(secret))
    watch.soon()


def start():
    """Starts the background work, once per program."""
    global recorder, alerter, farm, guard, coins
    with _lock:
        if recorder:
            return
        updater.cleanup_leftovers()
        configure()
        connections()
        recorder = monitor.Recorder(_sample, _balance)
        recorder.gpu_sampler = lambda: [(g["index"], g["temp"], g["power"], g["mhs"]) for g in _cards()]
        farm = monitor.FarmPoller(recorder, local_rig)
        alerter = monitor.Alerter(_alert_state, recorder)
        alerter.gpu_fn, alerter.farm = _cards, farm
        guard = walletwatch.Watch(alerter.send, _node_balance)
        watch.start()
        configure()
        threading.Thread(target=guard.run, daemon=True, name="wallet guard").start()
        threading.Thread(target=log_tiers, daemon=True, name="tier log").start()
        coins = coincheck.Checks()
        threading.Thread(target=coins.run, daemon=True, name="coin check").start()

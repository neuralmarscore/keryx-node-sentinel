# Keryx Node Sentinel – Copyright (c) 2026 raran88 – GPL-3.0-only (see LICENSE)
"""The info half of the SETTINGS & INFO tab: diagnosis, forecast, wallet history, node, data sources and support.

The page formats the numbers. Whole sentences (diagnosis, data sources) come translated, in the language of the window."""
import base64
import time
from datetime import datetime

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from sentinel import assist, core, inference_log, monitor, service, sources, support
from sentinel.core import T, tr_info
from sentinel.web import mining

DAY = 86400


class Question(BaseModel):
    question: str = Field("", max_length=500)
    key: str = Field("", max_length=500)           # only for a cloud service, never saved


class Export(BaseModel):
    logs: bool = True
    terms: str = Field("", max_length=1000)


class Reading:
    """Everything the diagnosis, the info page and the support export look at."""

    def __init__(self, live: dict):
        self.live, self.d = live, live["details"]
        self.cfg = mining.Settings()
        self.net, self.node = service.connections()
        self.node_log = monitor.get_node_log_stats(sources.node_log_file) if self.cfg.own_node else {**monitor.get_node_log_stats(None), "ok": False}
        self.miner_log, self.api = monitor.get_miner_stats(sources.miner_log_file), service.miner_api()
        self.miner_ver = self.d["miner"]["version"]
        self.radar = sources.radar_entries(self.miner_ver or "", self.cfg.official)
        self.trend = assist.trends(mining.history.series(DAY, 288))
        self.day, self.week = (mining.history.wallet_stats(self.cfg.address, n * DAY) if self.cfg.address else None for n in (1, 7))
        self.error = service.recorder.error if service.recorder else ""

    def facts(self) -> dict:
        h, live, nl, m, own = mining.history, self.live, self.node_log, self.miner_log, self.cfg.own_node
        gpus, temp, fresh = live["gpus"], live["temp"] or 0, self.node["fresh"]
        down = {k for k, _ in monitor.health_items(fresh, temp, bool(gpus), own)}
        m10, _, _ = h.averages(600)
        m24, _, n24 = h.averages(DAY, offset=600)
        rec, ai = h.ai_stats(), inference_log.summarize(h.ai_jobs(DAY))
        rnd = lambda v, n: round(v, n) if v is not None else None  # noqa: E731
        return {"miner_down": "miner" in down, "node_down": "node" in down, "node_fresh": fresh if own else None,
                "gpu_temp": temp if gpus else None, "vram_pct": round(live["vram"] or 0, 1), "power_w": rnd(live["watt"], 0),
                "have_gpu": bool(gpus), "gpu_count": len(gpus), "mhs_now": round(live["mhs"] or 0, 3), "miner_log_ok": m["ok"],
                "mhs_10m": rnd(m10, 3), "mhs_24h": rnd(m24, 3) or None, "mhs_24h_samples": n24,
                **{k: nl[k] for k in ("out_peers", "out_max", "in_peers", "in_max", "orphans", "net_errors", "last_block_age")},
                "blocks_s": rnd(nl["blocks_s"] or None, 2), "pool_mode": self.cfg.pool, "shares_ok": m["shares_ok"], "shares_bad": m["shares_bad"],
                "updates": [r["name"] for r in self.radar if r["newer"]], "recorder_error": self.error,
                "miner_version": sources.parse_ver(self.miner_ver), "official_miner": self.cfg.official,
                "ai_req_7d": rec["d7"] if rec else None, "ai_req_idle_h": round((time.time() - rec["last"]) / 3600, 1) if rec and rec["last"] else None,
                "ai_24h": ai["requests"], "ai_failed_24h": ai["failed"], "ai_audits_24h": ai["audits"], "ai_audits_ok_24h": ai["audits_ok"],
                "trend_mhs_pct": self.trend["mhs_pct"], "trend_temp": self.trend["temp_delta"],
                "history_text": assist.history_text(h.series(DAY, 12), self.day, self.week)}

    def secret_words(self) -> list:
        return [self.cfg.address.split(":")[-1]] if self.cfg.address else []

    def issue_url(self, findings) -> str:
        vendors = "no sensors" if not self.live["gpus"] else ", ".join(sorted({g["name"] for g in self.live["gpus"]}))
        return assist.issue_url(findings=findings, extra={
            "Mining mode": "Pool" if self.cfg.pool else "Solo", "Miner": f"{'official' if self.cfg.official else 'fork'} {self.miner_ver or '?'}",
            "Miner API": "answers" if self.api else "off / no answer", "GPUs": f"{len(self.live['gpus'])} ({vendors})",
            "Node wRPC": "connected" if self.node["fresh"] else "not connected", "Live stream": "connected" if self.net["connected"] else "not connected"})


def _sources(r: Reading) -> list:
    """Where every value comes from and whether it answers: [state, sentence, [[link text, url], ...]]."""
    cfg, on, d, out = r.cfg, core.ONLINE, r.d, []

    def row(ok, text, *links, soft=True):
        out.append(["ok" if ok else "warn" if soft else "bad", text, list(links)])
    row(sources.miner_log_file, T("Miner log: {p}", p=sources.miner_log_file) if sources.miner_log_file
        else T("Miner log not found. The Sentinel finds it by itself while the miner runs (or set the path via KERYX_MINER_LOG)."), soft=bool(r.api))
    if cfg.own_node:
        row(sources.node_log_file, T("Node log: {p}", p=sources.node_log_file) if sources.node_log_file
            else T("Node log not found. The Sentinel finds it by itself while the node runs (or set the path via KERYX_NODE_LOG)."), soft=r.node["fresh"])
    price = d["price"]
    src, usd = sources.fetch_krx_quote(on["price"])[1], f"{price['usd']:.6f}"
    row(price["live"], (T("KRX price live ({src}): {v} USD", src=src, v=usd) + (f" ({price['change']:+.2f} % / 24 h)" if price["change"] is not None else ""))
        if price["live"] else T("KRX price unavailable – last/default value {v} USD", v=usd), ["Powered by CoinPaprika", "https://coinpaprika.com/coin/krx-keryx"])
    fx, fx_live = sources.fetch_fx_rate(cfg.currency, on["price"])
    row(fx_live, T("{c} per USD live: {v}", c=cfg.currency, v=f"{fx:.4f}") if fx_live
        else T("Exchange rate unavailable – last/default value {v}", v=f"{price['fiat'] / price['usd']:.4f}"))
    names = sorted({g["name"] for g in r.live["gpus"]})
    row(names, T("GPU sensors: {n} card(s) ({v})", n=len(r.live["gpus"]), v=", ".join(names)) if names
        else T("No GPU sensors (NVIDIA driver, or AMD under Linux, needed)"))
    if cfg.address:
        krx, info = sources.fetch_wallet_balance(cfg.address, on["wallet"])
        row(krx is not None, T("Wallet balance via API – {i}", i=tr_info(info)) if krx is not None
            else T("Wallet API failed (source now: {s}): {i}", s=T(d["wallet"]["source"]), i=tr_info(info)))
    nd = r.node
    if not cfg.own_node:
        row(True, T("No own node – network data comes from the keryx-labs.com live stream"))
    elif nd["fresh"]:
        row(True, T("Node wRPC connected ({u}) – {i}", u=nd["url"], i=nd["sub_info"]))
        if nd["balance"] is None and nd["balance_error"]:
            row(False, T("Node balance: {e} (node started with UTXO index?)", e=nd["balance_error"]))
    else:
        row(False, T("Node wRPC unavailable ({u}): {e}", u=nd["url"], e=tr_info(nd["error"]) or T("no response to getBlockDagInfo")))
    row(r.net["connected"], T("Live stream connected") if r.net["connected"]
        else T("Live stream not connected") + (": " + tr_info(r.net["error"]) if r.net["error"] else " (" + T("waiting for data") + ")"))
    for x in r.radar:
        if x["name"] == "Node" and not cfg.own_node:
            continue
        rel, repo = x["rel"], x["repo"]
        github = (T("check off") if rel.get("off") else rel["tag"] or T("no release yet")) if rel else T("unavailable")
        row(x["local"] and rel and not x["newer"], f"{x['name']}: {T('local')} {x['local'] or '?'} · GitHub {github}" + (" → " + T("update available") if x["newer"] else ""),
            [repo, f"https://github.com/{repo}/releases"])
    prov = sources.fetch_providers(on["keryx"])
    row(prov, T("AI providers: {m} miners / {s} slots (keryx-labs.com)", m=prov["miners"], s=prov["slots"]) if prov
        else T("AI providers: keryx-labs.com/api/v1/ai/providers did not answer"))
    if cfg.pool:
        pool, info = sources.fetch_pool_stats(cfg.pool_api, cfg.address)
        row(pool, T("Pool API: {i}", i=tr_info(info)))
    row(not r.error, T("History database error: {e}", e=r.error) if r.error else T("History: {p}", p=monitor.DB_FILE))
    return out


def overview(live: dict) -> dict:
    r = Reading(live)
    findings = assist.diagnose(r.facts())
    s, d, nl = core.load_state(), r.d, r.node_log
    points = mining.history.balance_series(r.cfg.address, 7 * DAY) if r.cfg.address else []
    stats = lambda w: w and {k: w[k] for k in ("change", "received", "since", "full")}  # noqa: E731
    pool = sources.fetch_pool_stats(r.cfg.pool_api, r.cfg.address)[0] if r.cfg.pool else None
    return {
        "findings": findings, "llm": {"url": s.get("llm_url", "http://localhost:11434"), "model": s.get("llm_model", "qwen3:8b"),
                                      "up": assist.llm_reachable(s.get("llm_url", "http://localhost:11434"))},
        "goal": int(s.get("goal") or core.DEFAULT_GOAL), "total": (d["wallet"]["krx"] or 0) + (d["wallet"]["escrow"] or 0),
        "network": {"bps": r.net["bps"] or None, "own_blocks": r.net["own_blocks"] if r.net["pubkey_ok"] else None, "own_age": r.net["own_age"],
                    "pool_paid": (pool or {}).get("paid")},
        "wallet": {"day": stats(r.day), "week": stats(r.week), "t": [p[0].timestamp() for p in points], "krx": [p[1] for p in points]},
        "trend": {"mhs": r.trend["mhs_pct"], "temp": r.trend["temp_delta"]},
        "node": {k: nl[k] for k in ("out_peers", "out_max", "in_peers", "in_max", "addresses", "banned", "blocks_s", "tpb", "orphans", "net_errors",
                                    "last_block_age")} if nl["ok"] else None,
        "own_node": r.cfg.own_node, "sources": _sources(r), "issue": r.issue_url(findings), "discord": assist.DEV_DISCORD}


def router(last) -> APIRouter:
    r = APIRouter(prefix="/api")

    def ready() -> dict:
        live = last()
        if not live.get("details"):
            raise HTTPException(503, "The Sentinel is still starting.")
        return live

    @r.get("/info")
    def info():
        return overview(ready())

    @r.post("/explain")
    def explain(q: Question):
        """Lets the language model from the settings explain the anonymized facts (default: local Ollama)."""
        s, reading = core.load_state(), Reading(ready())
        facts, model = reading.facts(), s.get("llm_model", "qwen3:8b")
        text = assist.facts_text(facts, assist.diagnose(facts), reading.secret_words())
        return {"model": model, **assist.llm_explain(s.get("llm_url", "http://localhost:11434"), model, q.key.strip(), text, q.question.strip())}

    @r.post("/export")
    def export(q: Export):
        reading = Reading(ready())
        data, report = support.build_export(q.logs, [*(t.strip() for t in q.terms.split(",") if t.strip()), *reading.secret_words()],
                                            mining.history.series(DAY, 288), reading.miner_ver, "Pool" if reading.cfg.pool else "Solo", reading.node)
        return {"name": f"keryx_sentinel_export_{datetime.now():%Y%m%d_%H%M}.zip", "zip": base64.b64encode(data).decode(), "report": report}
    return r

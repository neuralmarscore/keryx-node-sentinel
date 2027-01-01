# Keryx Node Sentinel – Copyright (c) 2026 raran88 – GPL-3.0-only (see LICENSE)
"""Support export: a ZIP with an anonymized report, the history of the last 24 h and, if wanted, the ends of the logs.
It is only made on this PC, nothing is uploaded."""
import io
import json
import os
import platform
import zipfile
from datetime import datetime, timezone

import psutil

from sentinel import core, hardware, monitor, sources
from sentinel.assist import anonymize


def _driver():
    try:
        v = core.pynvml.nvmlSystemGetDriverVersion()
        return v.decode() if isinstance(v, bytes) else str(v)
    except Exception:  # noqa: BLE001 – no NVIDIA card or driver
        return None


def _range(history, key):
    v = [h[key] for h in history if h[key] is not None]
    return {"min": round(min(v), 2), "avg": round(sum(v) / len(v), 2), "max": round(max(v), 2)} if v else None


def build_export(include_logs: bool, extra_terms, history, miner_version, mode: str, node: dict) -> tuple:
    """Returns (zip bytes, report text). `history` comes from Recorder.series, `node` is the node's snapshot."""
    gpu = hardware.get_gpu_info()
    tier = hardware.detect_tier(gpu[1]) if gpu else None
    miner, log = monitor.get_miner_stats(sources.miner_log_file), monitor.get_node_log_stats(sources.node_log_file)
    report = {
        "created_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "sentinel_version": core.APP_VERSION,
        "system": {"os": f"{platform.system()} {platform.release()}", "python": platform.python_version(),
                   "ram_gb": round(psutil.virtual_memory().total / 1024 ** 3, 1)},
        "gpus": [{"name": g["name"], "vram_gib": round(g["vram_gib"], 1)} for g in hardware.gpu_readings()],
        "gpu": {"name": gpu[0] if gpu else None, "vram_gib": round(gpu[1], 1) if gpu else None, "driver": _driver(),
                "tier_by_vram": tier[0] if tier else None},
        "software": {"miner_local": miner_version or None, "mode": mode,
                     "node_local": sources.local_version(sources.node_log_file, "node", os.getenv("KERYX_NODE_VERSION", ""))},
        "miner_log_window": {k: miner[k] for k in ("hashrate", "blocks", "sec_per_block", "ai_requests", "shares_ok", "shares_bad")},
        "node": {"wrpc_connected": node["fresh"], "daa_score": node["daa"], "difficulty": node["difficulty"], "error": node["error"] or None,
                 **{k: log[k] for k in ("out_peers", "out_max", "in_peers", "in_max", "addresses", "banned",
                                        "blocks_s", "tpb", "orphans", "net_errors", "last_block_age")}},
        "history_24h": {"samples": len(history), "gpu_temp": _range(history, "temp"), "vram_pct": _range(history, "vram"),
                        "ram_pct": _range(history, "ram"), "blocks_per_min": _range(history, "bpm"), "hashrate_mhs": _range(history, "mhs")},
        "note": "Anonymized: no wallet address, no IPs, no user/computer names, no balance.",
    }
    text = anonymize(json.dumps(report, indent=2, ensure_ascii=False), extra_terms)
    csv = ["time,gpu_temp,vram_pct,ram_pct,blocks_per_min,hashrate_mhs"] + [
        f'{h["t"]:%Y-%m-%d %H:%M:%S},{h["temp"]:.1f},{h["vram"]:.1f},{h["ram"]:.1f},{h["bpm"]:.2f},{h["mhs"]:.3f}' for h in history]
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("report.json", text)
        z.writestr("history_24h.csv", "\n".join(csv))
        for name, path in (("miner_log_tail.txt", sources.miner_log_file), ("node_log_tail.txt", sources.node_log_file)) if include_logs else ():
            if path and os.path.exists(path):
                try:
                    z.writestr(name, anonymize("\n".join(monitor.read_tail(path, 60 * 1024)[-300:]), extra_terms))
                except OSError:
                    pass
    return buf.getvalue(), text

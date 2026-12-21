# Keryx Node Sentinel – Copyright (c) 2026 RaRan88 – MIT License (see LICENSE)
"""GPU sensors: NVIDIA (NVML) and AMD on Linux (sysfs), merged with the miner API."""
from sentinel.core import *  # noqa: F401,F403


# --- 5. HARDWARE ---
@st.cache_resource
def init_nvml():
    """List of NVML handles for all NVIDIA GPUs (empty if there is none / no driver)."""
    if pynvml is None:
        return []
    try:
        pynvml.nvmlInit()
        return [pynvml.nvmlDeviceGetHandleByIndex(i) for i in range(pynvml.nvmlDeviceGetCount())]
    except Exception:
        return []


def _txt(x) -> str:
    return x.decode("utf-8", errors="ignore") if isinstance(x, bytes) else str(x)


def gpu_readings():
    """One dict per GPU: index, name, temp, vram_pct, vram_gib, power (W). Broken readings become 0 instead of failing."""
    out = []
    for i, h in enumerate(init_nvml()):
        d = {"index": i, "name": f"GPU {i}", "temp": 0.0, "vram_pct": 0.0, "vram_gib": 0.0, "power": 0.0, "bus": None,
             "fan": None, "util": None, "vendor": "NVIDIA"}
        try:
            d["bus"] = int(pynvml.nvmlDeviceGetPciInfo(h).bus)
        except Exception:
            pass
        try:
            d["name"] = _txt(pynvml.nvmlDeviceGetName(h))
        except Exception:
            pass
        try:
            d["temp"] = float(pynvml.nvmlDeviceGetTemperature(h, pynvml.NVML_TEMPERATURE_GPU))
        except Exception:
            pass
        try:
            mem = pynvml.nvmlDeviceGetMemoryInfo(h)
            d["vram_pct"], d["vram_gib"] = mem.used / mem.total * 100, mem.total / 1024 ** 3
        except Exception:
            pass
        try:
            d["power"] = pynvml.nvmlDeviceGetPowerUsage(h) / 1000.0
        except Exception:
            pass
        try:
            d["fan"] = float(pynvml.nvmlDeviceGetFanSpeed(h))
        except Exception:
            pass
        try:
            d["util"] = float(pynvml.nvmlDeviceGetUtilizationRates(h).gpu)
        except Exception:
            pass
        out.append(d)
    for d in amd_readings():   # AMD cards (Linux amdgpu driver) follow the NVIDIA cards
        d["index"] = len(out)
        out.append(d)
    return out


DRM_DIR = "/sys/class/drm"   # Linux: amdgpu exposes temperature, power, fan and VRAM here (no extra library needed)


def _sysfs(path: str):
    try:
        with open(path, encoding="utf-8", errors="ignore") as f:
            return f.read().strip()
    except OSError:
        return None


def _sysfs_num(path: str):
    v = _sysfs(path)
    try:
        return float(v) if v not in (None, "") else None
    except ValueError:
        return None


def amd_readings():
    """AMD GPUs on Linux via sysfs (amdgpu). Windows has no simple open interface for AMD sensors, so there the list stays empty."""
    out = []
    if not sys.platform.startswith("linux") or not os.path.isdir(DRM_DIR):
        return out
    for card in sorted(os.listdir(DRM_DIR), key=lambda n: (len(n), n)):
        if not re.fullmatch(r"card\d+", card):
            continue
        dev = os.path.join(DRM_DIR, card, "device")
        if (_sysfs(os.path.join(dev, "vendor")) or "").lower() != "0x1002":
            continue
        d = {"index": 0, "name": _sysfs(os.path.join(dev, "product_name")) or "AMD Radeon GPU", "temp": 0.0, "vram_pct": 0.0,
             "vram_gib": 0.0, "power": 0.0, "bus": None, "fan": None, "util": None, "vendor": "AMD"}
        try:
            d["bus"] = int(os.path.basename(os.path.realpath(dev)).split(":")[-2], 16)   # 0000:03:00.0 -> 3
        except (ValueError, IndexError):
            pass
        used, total = _sysfs_num(os.path.join(dev, "mem_info_vram_used")), _sysfs_num(os.path.join(dev, "mem_info_vram_total"))
        if used is not None and total:
            d["vram_pct"], d["vram_gib"] = used / total * 100, total / 1024 ** 3
        d["util"] = _sysfs_num(os.path.join(dev, "gpu_busy_percent"))
        hw_root = os.path.join(dev, "hwmon")
        for hw in (sorted(os.listdir(hw_root)) if os.path.isdir(hw_root) else []):
            h = os.path.join(hw_root, hw)
            t = _sysfs_num(os.path.join(h, "temp1_input"))
            if t is not None:
                d["temp"] = t / 1000.0
            p = _sysfs_num(os.path.join(h, "power1_average"))
            if p is None:
                p = _sysfs_num(os.path.join(h, "power1_input"))
            if p is not None:
                d["power"] = p / 1e6
            pwm, pmax = _sysfs_num(os.path.join(h, "pwm1")), _sysfs_num(os.path.join(h, "pwm1_max")) or 255.0
            if pwm is not None:
                d["fan"] = pwm / pmax * 100
            break
        out.append(d)
    return out


def merge_gpus(gpus, api):
    """Adds the miner-API hashrate to every sensor card (matched by PCI bus, else by order) and appends cards
    only the miner API knows (e.g. AMD on Windows). Every entry gets "mhs" (None = unknown) and "sensors"."""
    api_gpus = (api or {}).get("per_gpu") or []
    out, used = [], set()
    for g in gpus:
        a = next((k for k, x in enumerate(api_gpus) if k not in used and x["busid"] is not None and x["busid"] == g["bus"]), None)
        if a is None and len(api_gpus) == len(gpus) and g["index"] not in used:
            a = g["index"]
        if a is not None:
            used.add(a)
        out.append({**g, "mhs": api_gpus[a]["mhs"] if a is not None else None, "sensors": True})
    for k, x in enumerate(api_gpus):
        if k not in used:
            out.append({"index": len(out), "name": f'Bus {x["busid"]}' if x["busid"] is not None else f"GPU {k}",
                        "temp": x.get("temp"), "vram_pct": None, "vram_gib": None, "power": None, "bus": x["busid"],
                        "fan": x.get("fan"), "util": None, "vendor": "", "mhs": x["mhs"], "sensors": False})
    return out


GPU_HOT, GPU_WARM = 85, 78


def gpu_status(g, total_mhs: float):
    """(ok|warn|bad, English text) for one card."""
    if g.get("mhs") is not None and g["mhs"] <= 0 and total_mhs > 0:
        return "bad", "No hashrate"
    t = g.get("temp") or 0
    if t >= GPU_HOT:
        return "bad", "Very hot"
    if t >= GPU_WARM:
        return "warn", "Warm"
    return "ok", "OK"


def short_gpu(name: str) -> str:
    for p in ("NVIDIA GeForce ", "NVIDIA ", "AMD Radeon ", "AMD "):
        name = name.replace(p, "")
    return name


def gpu_totals(gpus):
    """Hottest temperature, average VRAM use, total power of all GPUs (what the cards, alerts and history use)."""
    if not gpus:
        return None
    return (max(g["temp"] for g in gpus), sum(g["vram_pct"] for g in gpus) / len(gpus), sum(g["power"] for g in gpus))


def get_gpu_stats():
    return gpu_totals(gpu_readings())


@st.cache_data(ttl=600, show_spinner=False)
def get_gpu_info():
    """(name, VRAM in GiB) of the GPU with the most VRAM, or None. Names of several GPUs are joined for the header."""
    gpus = gpu_readings()
    if not gpus:
        return None
    main = max(gpus, key=lambda g: g["vram_gib"])
    return main["name"], main["vram_gib"]


def detect_tier(vram_gib: float, tiers=None):
    """Highest tier whose VRAM requirement the card meets (5 % tolerance, as cards report slightly less)."""
    best = None
    for t in tiers or INFERENCE_TIERS:
        if vram_gib >= t[3] * 0.95:
            best = t
    return best



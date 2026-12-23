# Keryx Node Sentinel – Copyright (c) 2026 RaRan88 – MIT License (see LICENSE)
"""Ask Keryx AI client, support export, issue link, rule-based diagnosis and the optional diagnosis AI."""
from sentinel.core import *  # noqa: F401,F403
from sentinel.sources import *  # noqa: F401,F403
from sentinel.hardware import *  # noqa: F401,F403
from sentinel.monitor import *  # noqa: F401,F403
import sentinel.core as core


# --- 7b. ASK KERYX AI (generic client; the official query API is not published yet) ---
AI_BODY_DEFAULT = '{"prompt": "{question}", "tier": "{tier}", "context": "{context}"}'
ANSWER_KEYS = ("answer", "text", "response", "output", "content", "result", "message")
SOURCE_KEYS = ("sources", "citations", "references", "results", "web_results")


def _fill(obj, mapping):
    if isinstance(obj, str):
        for k, v in mapping.items():
            obj = obj.replace("{" + k + "}", v)
        return obj
    if isinstance(obj, list):
        return [_fill(x, mapping) for x in obj]
    if isinstance(obj, dict):
        return {k: _fill(v, mapping) for k, v in obj.items()}
    return obj


def _extract_answer(d):
    """Tolerant: top-level key, OpenAI-style choices[0].message.content, or nested dicts."""
    if isinstance(d, str):
        return d
    if isinstance(d, dict):
        ch = d.get("choices")
        if isinstance(ch, list) and ch and isinstance(ch[0], dict):
            msg = ch[0].get("message") or ch[0]
            if isinstance(msg, dict) and isinstance(msg.get("content") or msg.get("text"), str):
                return msg.get("content") or msg.get("text")
        for k in ANSWER_KEYS:
            v = d.get(k)
            if isinstance(v, str) and v.strip():
                return v
            if isinstance(v, dict):
                r = _extract_answer(v)
                if r:
                    return r
        for v in d.values():
            if isinstance(v, dict):
                r = _extract_answer(v)
                if r:
                    return r
    return None


def _extract_sources(d):
    """List of (title, url) – accepts strings or dicts with url/link/href and title/name/source."""
    found = None
    if isinstance(d, dict):
        for k in SOURCE_KEYS:
            if isinstance(d.get(k), list):
                found = d[k]
                break
        if found is None:
            for v in d.values():
                if isinstance(v, dict):
                    r = _extract_sources(v)
                    if r:
                        return r
    out = []
    for it in found or []:
        if isinstance(it, str):
            title, url = it, it
        elif isinstance(it, dict):
            url = next((str(it[k]) for k in ("url", "link", "href", "uri") if it.get(k)), "")
            title = next((str(it[k]) for k in ("title", "name", "source", "site") if it.get(k)), url)
        else:
            continue
        out.append((title, url if url.startswith(("http://", "https://")) else ""))
    return out


def ask_ai(url: str, token: str, body_tpl: str, question: str, tier: str, ctx: str):
    """POSTs the question. Returns dict(answer, sources, raw, error)."""
    if not url.startswith(("http://", "https://")):
        return {"error": "Gateway URL must start with http:// or https://"}
    try:
        body = _fill(json.loads(body_tpl), {"question": question, "tier": tier, "context": ctx, "model": f"keryx-{tier.lower()}"})
    except json.JSONDecodeError as e:
        return {"error": f"Request body template is not valid JSON: {e}"}
    headers = {"Content-Type": "application/json", "Accept": "application/json", "User-Agent": "KeryxSentinel",
               # same question within 10 min -> same key: keryx-gateway returns the saved answer instead of paying twice
               "Idempotency-Key": hashlib.sha256(f"{json.dumps(body, sort_keys=True)}|{int(time.time() // 600)}".encode()).hexdigest()[:40]}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    t0 = time.perf_counter()
    try:
        req = urllib.request.Request(url, data=json.dumps(body).encode(), headers=headers, method="POST")
        with urllib.request.urlopen(req, timeout=90) as r:
            raw = r.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        extra = {401: "wrong or missing API key", 402: "above the gateway's per-request spending limit, or payment required",
                 429: "daily limit reached or gateway busy", 503: "Keryx requests paused or web search unavailable – nothing was paid",
                 504: "answer is late – ask the same question again within 10 minutes to get it without paying twice"}.get(e.code)
        return {"error": f"HTTP {e.code}{' (' + extra + ')' if extra else ''}: {e.read().decode('utf-8', errors='replace')[:300]}",
                "code": e.code, "secs": time.perf_counter() - t0}
    except Exception as e:
        return {"error": f"{type(e).__name__}: {e}", "secs": time.perf_counter() - t0}
    secs = time.perf_counter() - t0   # question sent -> whole answer received
    try:
        d = json.loads(raw)
    except json.JSONDecodeError:
        return {"answer": raw[:6000], "sources": [], "raw": raw[:500], "secs": secs, "code": 200}
    ans = _extract_answer(d)
    if ans is None:
        return {"error": f"No answer field found. Raw response: {raw[:400]}", "secs": secs, "code": 200}
    srcs = []
    try:   # OpenAI-style url_citation annotations (keryx-gateway web search)
        for a in d["choices"][0]["message"].get("annotations") or []:
            c = a.get("url_citation") or {}
            if c.get("url"):
                srcs.append((str(c.get("title") or c["url"]), str(c["url"])))
    except (KeyError, IndexError, TypeError, AttributeError):
        pass
    receipt = d.get("keryx") if isinstance(d, dict) and isinstance(d.get("keryx"), dict) else None
    return {"answer": ans, "sources": srcs or _extract_sources(d), "raw": raw[:500], "receipt": receipt, "secs": secs, "code": 200}


# --- 8b. SUPPORT EXPORT (anonymized, created locally only) ---
RE_ADDR = re.compile(r"keryx(?:test|dev)?:[a-z0-9]{20,}", re.I)
RE_IPV4 = re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}\b")
RE_IPV6 = re.compile(r"\[?(?:[0-9a-fA-F]{1,4}:){3,7}[0-9a-fA-F]{0,4}\]?")
RE_UNIXHOME = re.compile(r"(/(?:home|Users)/)[^/\\s\"']+")
RE_WINUSER = re.compile(r"([A-Za-z]:\\Users\\)[^\\/\s\"']+", re.I)


def anonymize(text: str, extra=()) -> str:
    """Removes wallet addresses, IPs, Windows user/computer names and custom extra terms."""
    text = RE_ADDR.sub("keryx:<ADRESSE>", text)
    text = RE_IPV6.sub("<IPv6>", text)
    text = RE_IPV4.sub("x.x.x.x", text)
    text = RE_WINUSER.sub(r"\1<user>", text)
    text = RE_UNIXHOME.sub(r"\1<user>", text)
    names = [n for n in (*extra, socket.gethostname()) if n and len(n) >= 3]
    try:
        names.append(getpass.getuser())
    except Exception:
        pass
    for n in names:
        text = re.sub(re.escape(n), "<name>", text, flags=re.I)
    return text


DEV_DISCORD = "raran88"


def issue_url(error: str = "", findings=(), extra=None) -> str:
    """Link to a new GitHub issue with the error and anonymized system info filled in. Nothing is sent until the user submits it."""
    info = {"Sentinel": f"v{APP_VERSION} ({'standalone' if getattr(sys, 'frozen', False) else 'Python ' + platform.python_version()})",
            "OS": platform.platform(terse=True), "Language": core.lang()}
    info.update(extra or {})
    body = ["**What happened?**", "<!-- What did you do, what did you expect, what happened instead? -->", ""]
    if error:
        body += ["**Error message**", "```", anonymize(error)[-3500:], "```", ""]
    body += ["**System**"] + [f"- {k}: {anonymize(str(v))}" for k, v in info.items()]
    if findings:
        body += ["", "**Diagnosis**"] + [f"- {anonymize(t)}" for _, t, _ in findings]
    body += ["", "_If you can, attach the support ZIP (tab Settings & Info → Support export, anonymized). "
                 "Never post your private key or seed phrase – nobody needs it._", f"_Developer on Discord: {DEV_DISCORD}_"]
    title = "Bug: " + (anonymize(error.strip().splitlines()[-1])[:90] if error else "")
    q = urllib.parse.urlencode({"title": title, "body": "\n".join(body)[:6000], "labels": "bug"})
    return f"https://github.com/{SENTINEL_REPO}/issues/new?{q}"


# --- DIAGNOSIS (rules always; optional local LLM only explains the facts) ---
def linfit(xs, ys):
    """Least squares line through (xs, ys). Returns (slope, intercept) or None if it cannot be fitted."""
    n = len(xs)
    if n < 3:
        return None
    mx, my = sum(xs) / n, sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    if sxx <= 0:
        return None
    slope = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx
    return slope, my - slope * mx


def trends(series):
    """Trends of the last ~24 h from Recorder.series. Hashrate: % change over 24 h (only samples with hashrate).
    Temperature: change in degrees over 24 h. Needs at least 6 h of data, otherwise the values are None."""
    out = {"mhs_pct": None, "temp_delta": None, "hours": 0.0}
    if len(series) < 3:
        return out
    t0 = series[0]["t"].timestamp()
    hours = (series[-1]["t"].timestamp() - t0) / 3600
    out["hours"] = hours
    if hours < 6:
        return out
    day = lambda h: (h["t"].timestamp() - t0) / 86400  # noqa: E731
    pts = [(day(h), h["mhs"]) for h in series if (h["mhs"] or 0) > 0.05]
    fit = linfit([x for x, _ in pts], [y for _, y in pts]) if len(pts) >= 6 else None
    if fit and fit[1] > 0.05:
        out["mhs_pct"] = fit[0] * 1.0 / fit[1] * 100          # slope per day relative to the start value = % per 24 h
    pts = [(day(h), h["temp"]) for h in series if (h["temp"] or 0) > 0]
    fit = linfit([x for x, _ in pts], [y for _, y in pts]) if len(pts) >= 6 else None
    if fit:
        out["temp_delta"] = fit[0]                              # degrees per 24 h
    return out


def diagnose(f: dict):
    """Rule-based findings from a facts dict. Returns a list of (level, title, detail); level is bad | warn | info."""
    out = []
    add = lambda lvl, t, d: out.append((lvl, t, d))  # noqa: E731
    if f.get("miner_down"):
        add("bad", T("Miner is not running"), T("No miner process and the miner log has not changed for several minutes. Check the miner window for errors and restart it."))
    if f.get("node_down"):
        add("bad", T("Node is not running"), T("No wRPC answer, no node process and an old log. Start the node; the miner needs it."))
    elif f.get("node_fresh") is False:
        add("warn", T("Node not reachable via wRPC"), T("The node process seems to run, but the dashboard gets no answer on the wRPC port. Check the node's wRPC settings (default port 24110)."))
    idle = f.get("ai_req_idle_h")
    if f.get("ai_req_7d") and idle is not None and idle >= 6 and not f.get("miner_down"):
        add("info", T("No AI request for {h} h", h=f"{idle:.0f}"), T("Your miner served AI requests in the last 7 days, but none recently. Demand may just be low; "
            "if it lasts, check that the miner still runs with the right tier flag and that the model is loaded."))
    n, bad = f.get("ai_24h") or 0, f.get("ai_failed_24h") or 0
    if n >= 3 and bad / n >= 0.25:
        add("warn", T("{b} of {n} AI requests not delivered (24 h)", b=bad, n=n),
            T("The miner computed answers that never reached the network. Look in the miner log for 'IPFS upload failed' or "
              "'AiResponse rejected': often the IPFS node (port 4001) is not reachable or the node is not synced. "
              "Undelivered answers can give strikes."))
    au, au_ok = f.get("ai_audits_24h") or 0, f.get("ai_audits_ok_24h") or 0
    if au and au_ok < au:
        add("bad", T("{m} audit challenge(s) not answered (24 h)", m=au - au_ok),
            T("The network checked your model and the miner did not answer every audit. Missed audits give strikes; three strikes suspend payouts for 24 h. "
              "Check that the model is fully loaded and the GPU has enough free VRAM."))
    t = f.get("gpu_temp") or 0
    if t >= 85:
        add("bad", T("GPU is very hot ({t} °C)", t=f"{t:.0f}"), T("Clean the dust filter, raise the fan curve or lower the power limit. Sustained heat above ~85 °C throttles the card and shortens its life."))
    elif t >= 80:
        add("warn", T("GPU is warm ({t} °C)", t=f"{t:.0f}"), T("Still OK, but little headroom. A slightly lower power limit often costs almost no hashrate."))
    if f.get("vram_pct", 0) >= 95:
        add("warn", T("VRAM almost full"), T("Other programs on the GPU can make mining or AI inference unstable. Close games, browsers with GPU acceleration, etc."))
    now, base, nb = f.get("mhs_10m"), f.get("mhs_24h"), f.get("mhs_24h_samples", 0)
    if not f.get("miner_down"):
        if f.get("mhs_now") == 0 and f.get("miner_log_ok"):
            add("warn", T("Hashrate reads 0"), T("The miner process runs, but the log shows no hashrate. After a start it downloads its AI model first "
                        "(minutes to hours, from a few GB up to more than 100 GB for the top tier) and shows 0 hash/s while preparing. If it stays at 0, check the miner window and the node."))
        elif now is not None and base and nb >= 720 and base > 0.05:
            drop = (1 - now / base) * 100
            if drop >= 30:
                add("bad", T("Hashrate dropped {p} %", p=f"{drop:.0f}"), T("{now} MH/s over the last 10 min vs. {base} MH/s usual. Typical causes: GPU throttling, another program using the GPU, node problems or a driver issue.", now=f"{now:.2f}", base=f"{base:.2f}"))
            elif drop >= 15:
                add("warn", T("Hashrate is {p} % below normal", p=f"{drop:.0f}"), T("{now} MH/s now vs. {base} MH/s usual. Watch temperature and other GPU load.", now=f"{now:.2f}", base=f"{base:.2f}"))
    op, om, ip, im = f.get("out_peers"), f.get("out_max"), f.get("in_peers"), f.get("in_max")
    if op is not None and om:
        if op == 0:
            add("bad", T("Node has no peers"), T("Without peers the node cannot sync. Check your internet connection, firewall and that the node was started with its normal settings."))
        elif op < om * 0.5:
            add("warn", T("Few outbound peers ({op}/{om})", op=op, om=om), T("The node finds fewer peers than usual. Often temporary; if it stays, check firewall/router and restart the node."))
    if ip is not None and im and ip == 0:
        add("info", T("No inbound peers"), T("Normal behind a home router (NAT). Only if you want to help the network: forward the node's P2P port to this PC."))
    if (f.get("orphans") or 0) >= 5:
        add("warn", T("{n} orphaned blocks in the node log", n=f['orphans']), T("Orphans can point to high latency or an out-of-sync node. A few are normal."))
    if (f.get("net_errors") or 0) >= 20:
        add("warn", T("{n} network errors in the node log", n=f['net_errors']), T("Frequent connection errors: check your internet connection and any VPN or firewall."))
    age = f.get("last_block_age")
    if age is not None and not f.get("node_down"):
        if age > 600:
            add("bad", T("No new block for {m} min", m=f"{age / 60:.0f}"), T("The node is probably stuck or disconnected. Restart it and check the peers."))
        elif age > 120:
            add("warn", T("Last block {s} s ago", s=f"{age:.0f}"), T("The node is receiving blocks slowly. Watch the peers."))
    if f.get("pool_mode"):
        ok_, bad_ = f.get("shares_ok", 0), f.get("shares_bad", 0)
        if ok_ + bad_ >= 20:
            rate = 100 * bad_ / (ok_ + bad_)
            if rate >= 10:
                add("bad", T("High reject rate ({r} %)", r=f"{rate:.1f}"), T("Many rejected/stale shares: check the connection to the pool, latency, and whether the miner is overloaded."))
            elif rate >= 5:
                add("warn", T("Reject rate {r} %", r=f"{rate:.1f}"), T("A bit high. Stale shares grow with latency; try a closer pool server."))
    tp = f.get("trend_mhs_pct")
    if tp is not None and tp <= -10 and not f.get("miner_down"):
        add("warn", T("Hashrate trend: {p} % per day", p=f"{tp:.0f}"), T("The hashrate is slowly sinking over the last day. Typical causes: rising GPU temperature (throttling), "
                    "dust, another program using the GPU, or a driver issue."))
    td = f.get("trend_temp")
    if td is not None and td >= 4 and (f.get("gpu_temp") or 0) >= 65:
        add("warn", T("GPU temperature is creeping up (+{t} °C per day)", t=f"{td:.0f}"), T("Check fans and dust filter and the room temperature before it reaches the throttling range."))
    for name in f.get("updates") or []:
        add("info", T("Update available: {name}", name=name), T("See the update banner at the top of the dashboard."))
    mv = f.get("miner_version")
    need = (0, 6, 3) if f.get("official_miner") else (0, 18, 0)
    if mv and mv < need:
        add("bad", T("Miner version too old"), T("Since the H18 hard fork you need {what}. Older miners produce invalid work. Update the miner.",
            what=T("the official keryx-miner v0.6.3 or newer") if f.get("official_miner") else "keryx-miner-supr v0.18.0 " + T("or newer")))
    # last releases without the First Contact tiers; whatever comes after them has to support the upgrade
    last_old = (0, 6, 4) if f.get("official_miner") else (0, 18, 5)
    if first_contact_active() and f.get("official_miner") and mv == last_old:
        # the source of the v0.6.5 release still carries the number 0.6.4, so the number alone does not prove an old miner
        add("warn", T("Check your miner version"), T("Your miner reports v{v}. The old release v{v} does not know the First Contact tiers, so its blocks can be rejected. "
                                                     "Release v0.6.5 may still report the old number: if you installed v0.6.5, everything is fine. If not, update now.",
                                                     v=".".join(map(str, mv))))
    elif first_contact_active() and mv and need <= mv <= last_old:
        add("bad", T("Miner version too old"), T("v{v} does not know the First Contact tiers, so its blocks can be rejected. Install the newest miner release.",
                                                 v=".".join(map(str, mv))))
    if f.get("recorder_error"):
        add("warn", T("History database problem"), T("The history could not be written:") + " " + str(f["recorder_error"])[:120])
    if not f.get("have_gpu"):
        add("info", T("No GPU sensors found"), T("GPU temperature, VRAM, power and efficiency need an NVIDIA card or an AMD card under Linux. Everything else works."))
    return out


@cached(15)
def llm_reachable(url: str) -> bool:
    """True if something answers at the endpoint (any HTTP answer counts, also 401/404)."""
    url = (url or "").strip().rstrip("/")
    if not url.startswith(("http://", "https://")):
        return False
    base = url.split("/v1/")[0] if "/v1/" in url else url
    try:
        urllib.request.urlopen(urllib.request.Request(base + "/v1/models", headers={"User-Agent": "KeryxSentinel"}), timeout=2).read(64)
        return True
    except urllib.error.HTTPError:
        return True
    except Exception:
        return False


LLM_SYSTEM = ("You are a support assistant for Keryx (KRX) miners. You get a list of measured facts and the findings of a rule-based check "
              "from a dashboard. Explain in plain English what is probably going on and what the user should do first. "
              "Use ONLY the facts given; never invent numbers, ports or settings. If something is unclear, say what to check. "
              "You also get a history table of the last 24 hours (2-hour averages) and the wallet balance change. "
              "Use it to answer questions about trends, and say so if the data cannot answer the question (e.g. history is still short). "
              "Be short: at most 6 bullet points, most important first. If there are no problems, say so in one sentence.")


def history_text(series, w24=None, w7=None) -> str:
    """Compact text table of the history (list of dicts from Recorder.series) plus the wallet change."""
    if not series:
        return "History: none recorded yet."
    out = ["History of the last 24 h (2-hour averages; time, MH/s, GPU temp C, power W):"]
    for h in series:
        out.append(f"- {h['t']:%H:%M}  {h['mhs'] or 0:.2f}  {h['temp']:.0f}  {h.get('power') or 0:.0f}")
    mh = [h["mhs"] or 0 for h in series]
    out.append(f"MH/s min/avg/max: {min(mh):.2f} / {sum(mh) / len(mh):.2f} / {max(mh):.2f}")
    if w24:
        out.append(f"Wallet change 24 h: {w24['change']:+,.2f} KRX" + ("" if w24["full"] else " (tracking started later)"))
    if w7:
        out.append(f"Wallet change 7 d: {w7['change']:+,.2f} KRX" + ("" if w7["full"] else " (tracking started later)"))
    return "\n".join(out)


def facts_text(f: dict, findings, extra_terms=()) -> str:
    keys = ["miner_down", "node_down", "node_fresh", "gpu_temp", "vram_pct", "power_w", "mhs_now", "mhs_10m", "mhs_24h",
            "out_peers", "out_max", "in_peers", "in_max", "orphans", "net_errors", "last_block_age", "blocks_s",
            "shares_ok", "shares_bad", "pool_mode", "gpu_count"]
    lines = [f"{k}: {f[k]}" for k in keys if f.get(k) is not None]
    if f.get("trend_mhs_pct") is not None:
        lines.append(f"Hashrate trend over 24 h: {f['trend_mhs_pct']:+.1f} %")
    if f.get("trend_temp") is not None:
        lines.append(f"GPU temperature trend over 24 h: {f['trend_temp']:+.1f} C")
    if f.get("history_text"):
        lines.append(f["history_text"])
    lines.append("Rule-based findings:")
    lines += [f"- [{lvl}] {t}: {d}" for lvl, t, d in findings] or ["- none"]
    return anonymize("\n".join(lines), extra_terms)


def llm_explain(url: str, model: str, token: str, facts: str, question: str = ""):
    """Calls an OpenAI-compatible chat endpoint (Ollama, LM Studio, llama.cpp, cloud). Returns dict(answer | error)."""
    url = (url or "").strip().rstrip("/")
    if not url.startswith(("http://", "https://")):
        return {"error": T("URL must start with http:// or https://")}
    if not url.endswith("/chat/completions"):
        url += "/v1/chat/completions"
    lang_hint = {"de": "German", "ru": "Russian", "zh": "Simplified Chinese"}.get(core.lang())
    system = LLM_SYSTEM.replace("in plain English", "in plain " + lang_hint) + f" Answer in {lang_hint}." if lang_hint else LLM_SYSTEM
    msgs = [{"role": "system", "content": system},
            {"role": "user", "content": "Facts:\n" + facts + ("\n\nUser question: " + question[:500] if question else "")}]
    headers = {"Content-Type": "application/json", "User-Agent": "KeryxSentinel"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    try:
        req = urllib.request.Request(url, headers=headers, method="POST",
                                     data=json.dumps({"model": model, "messages": msgs, "stream": False, "temperature": 0.2}).encode())
        with urllib.request.urlopen(req, timeout=240) as r:
            d = json.loads(r.read().decode("utf-8", errors="replace"))
        txt = d["choices"][0]["message"]["content"]
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")[:200]
        hint = " – " + T("is the model installed? Try: ollama pull {model}", model=model) if e.code == 404 else ""
        return {"error": f"HTTP {e.code}{hint} {body}"}
    except (urllib.error.URLError, ConnectionError, TimeoutError) as e:
        return {"error": T("Cannot reach {url} ({err}). Is Ollama running? (start it, then: ollama pull {model})", url=url, err=type(e).__name__, model=model)}
    except (KeyError, IndexError, TypeError, json.JSONDecodeError):
        return {"error": T("Unexpected answer format (expected an OpenAI-compatible /v1/chat/completions response).")}
    txt = re.sub(r"<think>.*?</think>", "", txt, flags=re.S).strip()   # reasoning models (e.g. Qwen3) add this
    return {"answer": txt or T("(empty answer)")}



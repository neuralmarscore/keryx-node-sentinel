# Keryx Node Sentinel – Copyright (c) 2026 RaRan88 – MIT License (see LICENSE)
"""Keryx Node Sentinel – dashboard for miners & nodes.

Start:  streamlit run app.py
Requires: streamlit>=1.37, psutil, nvidia-ml-py (pynvml), websocket-client
"""
import os
import sys

if os.path.dirname(os.path.abspath(__file__)) not in sys.path:   # the sentinel/ package and i18n.py sit next to app.py (also in the .exe)
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import streamlit as st  # noqa: E402

# --- 1. SEITEN-KONFIGURATION ---
st.set_page_config(page_title="Keryx Node Sentinel", page_icon="🛡️",
                   layout="wide", initial_sidebar_state="collapsed")

from sentinel.core import *  # noqa: F401,F403
from sentinel.sources import *  # noqa: F401,F403
from sentinel.hardware import *  # noqa: F401,F403
from sentinel.monitor import *  # noqa: F401,F403
from sentinel.ui import *  # noqa: F401,F403
from sentinel.assist import *  # noqa: F401,F403
import sentinel.core as core  # noqa: E402
from sentinel.core import _default_lang, _OFF  # noqa: E402
from sentinel.ui import _nice_int  # noqa: E402
import sentinel.updater as updater  # noqa: E402
import sentinel.minerstart as minerstart  # noqa: E402
from sentinel import pools, earnings, calc  # noqa: E402
import sentinel.control as control  # noqa: E402
import sentinel.notify as notify  # noqa: E402
from sentinel import lan_https  # noqa: E402
from sentinel import gateway as gw  # noqa: E402
from sentinel.inference_log import durations as ai_durations  # noqa: E402

updater.cleanup_leftovers()

set_lang(st.session_state.get("lang") or load_state().get("lang") or _default_lang())   # so the start-up screen is in the right language
inject_page_assets()


# --- 8. SIDEBAR (settings) ---
with st.sidebar:
    _lang_saved = load_state().get("lang") or _default_lang()
    LANG = st.selectbox("🌐 Language / Sprache / Язык / 语言", list(LANGS), format_func=LANGS.get,
                        index=list(LANGS).index(_lang_saved) if _lang_saved in LANGS else 0, key="lang")
    set_lang(LANG)
    save_state(lang=LANG)
    st.markdown("### ⚙️ " + T("Settings"))
    goal_coins = st.number_input(T("Goal (KRX)"), min_value=1, value=DEFAULT_GOAL, step=100_000)
    subsidy = st.number_input(T("Block subsidy (KRX)"), min_value=0.0, value=calc.SUBSIDY_DEFAULT,
                              step=0.01, format="%.4f",
                              help=T("5.4 KRX per block in year 1 (until May 2027), then it slowly gets smaller (keryx-labs.com/emission)."))
    wallet_address = st.text_input(
        T("Wallet address"), value=load_state().get("address", WALLET_ADDRESS),
        help=T("Starts with keryx: – the balance is fetched from the blockchain API for it. "
               "A pool login like keryx:ADDRESS.rig01 also works – the worker name is ignored."),
    ).strip()
    if wallet_address.startswith("keryx:") and "." in wallet_address:   # pool login "address.worker"
        wallet_address = wallet_address.split(".", 1)[0]
    if wallet_address and not wallet_address.startswith("keryx:"):
        st.warning(T("Address should start with “keryx:”."))
    manual_wallet = st.number_input(
        T("Wallet manual (KRX, fallback)"), min_value=0.0,
        value=float(load_state().get("manual_wallet", 0.0)), step=1000.0,
        help=T("Only used if the wallet API does not respond."),
    )
    _st = load_state()
    mode = st.radio(T("Mining mode"), ["Solo", "Pool"], index=1 if _st.get("mode") == "Pool" else 0, format_func=T,
                    horizontal=True, help=T("Pool: rewards come via shares from the pool, not from your own blocks."))
    pool_api = ""
    pool_fee = 0.0
    pool_addr = _st.get("pool_addr", "")
    pool_id = _st.get("pool_id") or ((pools.find(_st.get("ms_pool_server", ""))[0] or {}).get("id")
                                     if _st.get("ms_pool_server") else "suprnova") or pools.OTHER
    pool_server = _st.get("ms_pool_server") or minerstart.POOL_DEFAULT
    pool_addrs = dict(_st.get("pool_addrs") or {})   # pool id -> its mining address (for the pool's holder bracket)
    if pool_addr and pool_id and pool_id not in pool_addrs:
        pool_addrs[pool_id] = pool_addr
    if mode == "Pool":
        _pids = [p["id"] for p in pools.POOLS] + [pools.OTHER]
        pool_id = st.selectbox(T("Your pool"), _pids, index=_pids.index(pool_id) if pool_id in _pids else 0,
                               format_func=lambda i: pools.BY_ID[i]["name"] if i in pools.BY_ID else T("Other pool (enter yourself)"),
                               help=T("Pick your pool. Fee and server are filled in. The EARNINGS & POOLS tab compares all pools and measures their ping."))
        _pool = pools.BY_ID.get(pool_id)
        if _pool and _pool["servers"]:
            _labels = [s[0] for s in _pool["servers"]]
            _cur = pools.find(pool_server)[1]
            _lbl = st.selectbox(T("Server"), _labels, index=_labels.index(_cur) if _cur in _labels else 0, format_func=T)
            pool_server = dict(_pool["servers"])[_lbl]
        else:
            pool_server = st.text_input(T("Pool server"), value="" if (_pool and pools.find(pool_server)[0]) else pool_server,
                                        placeholder="stratum+tcp://host:port",
                                        help=T("Copy it from the pool website.")).strip()
        if _pool:
            st.caption(T(_pool["note"]) + f" · [{_pool['web']}]({_pool['web']})")
        _fee_default = _pool["fee"] if (_pool and _pool["fee"] is not None and pool_id != _st.get("pool_id")) else _st.get("pool_fee", 0.0)
        pool_api = st.text_input(T("Pool API URL (optional)"), value=_st.get("pool_api", os.getenv("KERYX_POOL_API", "")),
                                 help=T("JSON URL of your pool for your wallet, {address} is replaced. "
                                        "Recognized e.g.: pending/unpaid, paid, hashrate.")).strip()
        pool_fee = st.number_input(T("Pool fee (%)"), min_value=0.0, max_value=100.0,
                                   value=float(_fee_default), step=0.1,
                                   help=T("Filled in from the pool list. Check the pool website, fees can change."))
        pool_addr = st.text_input(T("Mining address of the pool (optional)"), value=pool_addrs.get(pool_id, ""),
                                  help=T("The keryx: address that receives the pool's block rewards (see the pool website or its blocks in the explorer). "
                                         "Shows the pool's holder reward bracket and inference service, which decide how much of each block the pool keeps.")).strip()
        if pool_id and pool_id != pools.OTHER:
            if pool_addr:
                pool_addrs[pool_id] = pool_addr
            else:
                pool_addrs.pop(pool_id, None)
    miner_build = st.radio(T("Miner build"), ["Suprnova fork (keryx-miner-supr)", "Official (keryx-miner)"],
                           index=1 if _st.get("miner_build") == "official" else 0, format_func=T,
                           help=T("The two builds have different version numbers (fork 0.18.x, official 0.6.x). "
                                  "Pick yours so the update check and the diagnosis compare against the right releases."))
    official_miner = miner_build.startswith("Official")
    miner_version = st.text_input(
        T("Miner version (local)"), value=_st.get("miner_version", os.getenv("KERYX_MINER_VERSION", "0.6.3" if official_miner else "0.18.4")),
        help=T("Version of your miner (e.g. 0.18.4 for the fork, 0.6.3 for the official build). "
               "The update banner only appears if GitHub has a higher version."),
    ).strip().lstrip("vV")
    with st.expander("🖧 " + T("Node")):
        no_node = st.checkbox(T("I don't run my own node"), value=bool(_st.get("no_node", False)),
                              help=T("For example when you mine in a pool. The Sentinel then stops looking for a node and shows "
                                     "no node warning; network data comes from keryx-labs.com."))
        node_ws = st.text_input(T("Node address (JSON wRPC)"), value=_st.get("node_ws", NODE_WS_URL), disabled=no_node,
                                help=T("ws://127.0.0.1:24110 when the node runs on this PC. For a node on another PC in your "
                                       "home network enter its address, e.g. ws://192.168.1.20:24110 – that node must be started "
                                       "with --rpclisten-json=0.0.0.0:24110. Never open this port to the internet.")).strip()
        if node_ws and not node_ws.startswith(("ws://", "wss://")):
            st.warning(T("The address must start with ws:// (or wss://)."))
            node_ws = NODE_WS_URL
    own_node = not no_node
    still = st.checkbox("🎞 " + T("Power saving look (less GPU load)"), value=bool(_st.get("still", False)),
                        help=T("Stops the moving logo and globe and switches off the glow around the windows. Without this the animations already pause by themselves after 20 s without mouse or keyboard."))
    if still:
        st.markdown("<style>.alogo, .alogo *, .aglobe * { animation:none !important; } .pw, .cw { filter:none !important; }</style>", unsafe_allow_html=True)
    with st.expander("⛏ " + T("Advanced: miner API (optional)")):
        st.caption(T("Start the miner with --api-bind 127.0.0.1:4067 (Suprnova fork) or --stats-bind 127.0.0.1 --stats-port 4067 "
                     "(official miner) to get live hashrate per GPU. If the API does not answer, the values come from the log as before."))
        miner_api = st.text_input(T("Miner API URL"), value=_st.get("miner_api", MINER_API_DEFAULT),
                                  help=T("Suprnova fork: …/mmpos, official miner: …/v1/miner/stats (found by itself on the same port). Leave empty to disable.")).strip()
    with st.expander("🚀 " + T("Start file for the miner")):
        st.caption(T("Writes {name} into your miner's folder. It starts the miner with the right options, including the "
                     "stats API for live hashrate, and starts it again if it stops. The miner itself is not changed.",
                     name=minerstart.FILE_WIN if minerstart.windows() else minerstart.FILE_LINUX))
        ms_folder = st.text_input(T("Miner folder"), value=_st.get("ms_folder", ""),
                                  placeholder=r"F:\keryx-miner" if minerstart.windows() else "/home/me/keryx-miner").strip().strip('"')
        def _ms_tier_label(name):
            flag = "(default)" if name == "default" else "--" + name
            t = next((x for x in [*INFERENCE_TIERS, *TIERS_FIRST_CONTACT] if x[1] == flag), None)
            return f"{name} · {t[2]} · {t[3]} GB+" if t else name
        ms_tier = st.selectbox(T("AI tier"), minerstart.TIERS,
                               index=minerstart.TIERS.index(_st.get("ms_tier", "auto")) if _st.get("ms_tier") in minerstart.TIERS else 0,
                               format_func=_ms_tier_label,
                               help=T("auto lets the miner pick the biggest model that fits your card."))
        if ms_tier in ("ultra", "very-ultra", "max", "very-max"):
            st.caption("⚠ " + T("With the First Contact miner these flags mean other cards: ultra 48 GB, very-ultra 80 GB, max 96 GB, very-max 141 GB "
                                "(very-max does not exist in older miners). Check your choice after the miner update, or use auto."))
        ms_worker = ""
        if mode == "Pool":
            ms_worker = st.text_input(T("Worker name"), value=_st.get("ms_worker", "rig1")).strip()
            ms_server = pool_server
            st.caption(T("Pool server: {s} (change it under “Your pool” above).", s=pool_server or "–"))
        else:
            ms_server = st.text_input(T("Node for solo mining"), value=minerstart.solo_server(node_ws),
                                      help=T("The miner talks to your node over gRPC (port 22110).")).strip()
        ms_models = st.text_input(T("Models folder (optional)"), value=_st.get("ms_models", ""),
                                  help=T("Where the miner keeps its AI models. Empty: the miner's own default.")).strip().strip('"')
        ms_cert = ""
        if official_miner:
            ms_cert = st.text_input(T("Escrow certificate (optional)"), value=_st.get("ms_cert", ""), type="password",
                                    help=T("The long hex code your wallet gave you for --escrow-cert. Stays on this PC.")).strip()
        ms_extra = st.text_input(T("Extra options (optional)"), value=_st.get("ms_extra", ""),
                                 help=T("Anything else your miner needs.")).strip()
        save_state(ms_folder=ms_folder, ms_tier=ms_tier, ms_models=ms_models, ms_cert=ms_cert if official_miner else _st.get("ms_cert", ""), ms_worker=ms_worker or _st.get("ms_worker", "rig1"), ms_extra=ms_extra,
                   **({"ms_pool_server": ms_server} if mode == "Pool" else {}))
        try:
            _ms_name, _ms_text = minerstart.build(ms_folder, official_miner, wallet_address, ms_worker, mode == "Pool",
                                                  ms_server, ms_tier, ms_extra, cert=ms_cert, models=ms_models)
        except ValueError as e:
            for _err in e.args[0]:
                st.warning(T(_err))
        else:
            st.code(_ms_text.replace(ms_cert.lower(), "…") if ms_cert else _ms_text,
                    language="batch" if _ms_name.endswith(".bat") else "bash")
            if st.button(T("Create {name} in the miner folder", name=_ms_name), key="ms_write"):
                try:
                    _ms_path = minerstart.write(ms_folder, _ms_name, _ms_text)
                    st.success(T("Saved: {path}. Start the miner with a double-click on it.", path=_ms_path))
                except ValueError as e:
                    st.error(T(e.args[0][0]))
                except OSError as e:
                    st.error(T("Could not write the file: {err}", err=str(e)))
    with st.expander("🏭 " + T("Farm: other rigs (optional)")):
        st.caption(T("One rig per line: name = miner API address. On each rig start the miner with --api-bind 0.0.0.0:4067 "
                     "so this PC can reach it. Only do this inside your home network and never forward port 4067 in your router."))
        farm_text = st.text_area(T("Rigs"), value=_st.get("farm_rigs", ""), height=120,
                                 placeholder="Rig-2 = 192.168.1.21:4067\nRig-3 = 192.168.1.22:4067")
        farm_local = st.checkbox(T("Include this PC"), value=bool(_st.get("farm_local", True)))
        farm_rigs = parse_rigs(farm_text)
        if farm_text.strip():
            st.caption(T("{n} rigs recognized.", n=len(farm_rigs)))
    with st.expander("🛡 " + T("Farm control (Mining OS rigs)")):
        st.caption(T("Steer Keryx Mining OS rigs from the FARM tab: miner, reboot, power limit, clocks and fans. "
                     "End-to-end encrypted (TLS 1.3 straight to the rig) and every command signed with this PC's key."))
        if not control.has_password():
            st.caption(T("First set a control password. Anyone in your home network can open the dashboard, "
                         "but only someone with this password can steer your rigs."))
            _p1 = st.text_input(T("New control password"), type="password", key="ctl_new1")
            _p2 = st.text_input(T("Repeat the password"), type="password", key="ctl_new2")
            if st.button(T("Set password"), key="ctl_setpw"):
                if _p1 != _p2:
                    st.error(T("The two passwords are not the same."))
                else:
                    try:
                        control.set_password(_p1)
                        st.session_state["ctl_ok"] = True
                        st.rerun()
                    except control.ControlError as e:
                        st.error(T("Failed: {err}", err=e))
        elif not st.session_state.get("ctl_ok"):
            _pw = st.text_input(T("Control password"), type="password", key="ctl_pw")
            if st.button(T("Unlock"), key="ctl_unlock"):
                if control.check_password(_pw):
                    st.session_state["ctl_ok"] = True
                    st.rerun()
                else:
                    st.error(T("Wrong password."))
        else:
            for _rn, _ri in control.rigs().items():
                _c1, _c2 = st.columns([3, 1])
                _c1.markdown(f"🔒 **{esc(_rn)}** · {esc(_ri['addr'])}")
                if _c2.button(T("Forget"), key=f"ctl_forget_{_rn}"):
                    control.forget(_rn)
                    st.rerun()
            st.caption(T("Pair a rig: on its screen (under Control) you see its address and a pairing code. "
                         "The code is new every 10 minutes."))
            _addr = st.text_input(T("Rig address"), key="ctl_addr", placeholder="192.168.1.21")
            _code = st.text_input(T("Pairing code"), key="ctl_code", placeholder="K7M2Q-XP9RT")
            _nm = st.text_input(T("Name (optional)"), key="ctl_name", placeholder="Rig-2")
            if st.button(T("Pair"), key="ctl_pair", disabled=not (_addr and _code)):
                try:
                    _new = control.pair(_addr, _code, _nm)
                    st.session_state["ctl_msg"] = ("ok", T("{name} is paired.", name=_new))
                    st.rerun()
                except control.ControlError as e:
                    st.error(T("Not paired: {err}", err=e))
            if st.button(T("Lock farm control"), key="ctl_lock"):
                st.session_state["ctl_ok"] = False
                st.rerun()
    secure_rigs = list(control.rigs())
    st.session_state.setdefault("currency", _st.get("currency", "USD") if _st.get("currency", "USD") in CURRENCIES else "USD")
    currency = st.selectbox(T("Currency"), list(CURRENCIES), key="currency",
                            help=T("Currency for balances and earnings. The KRX price is quoted in USD and converted."))
    kwh_price = st.number_input(T("Electricity price (per kWh, in your currency)"), min_value=0.0,
                                value=float(_st.get("kwh_price", 0.0)), step=0.01, format="%.3f",
                                help=T("Used for the power-cost and net-profit estimate. 0 = hide costs."))
    _sec = notify.load_secrets()
    with st.expander("🔔 " + T("Alerts: phone, e-mail, Discord (optional)")):
        st.caption(T("You get a message when the miner/node stops, a GPU gets too hot, the hashrate drops, a rig stops answering "
                     "or a rig's watchdog restarts its miner. Use one way or several."))
        st.markdown("**📱 " + T("Push to your phone (ntfy)") + "**")
        st.caption(T("Install the free ntfy app (Google Play, F-Droid or App Store), tap +, enter the topic below and subscribe. "
                     "The topic works like a password: anyone who knows it can read your alerts."))
        push_on = st.checkbox(T("Send push messages"), value=bool(_sec.get("ntfy_topic")), key="push_on")
        if push_on and not _sec.get("ntfy_topic"):
            notify.save_secrets(ntfy_topic=notify.new_topic())
            _sec = notify.load_secrets()
        ntfy_topic = _sec.get("ntfy_topic", "") if push_on else ""
        if push_on:
            st.code(ntfy_topic, language=None)
            _q = qr_svg(notify.subscribe_link(_sec.get("ntfy_server", notify.NTFY_DEFAULT), ntfy_topic))
            if _q:
                st.caption(T("Android: scan this code with the phone's camera, it opens the ntfy app and subscribes:"))
                st.markdown(f'<div style="display:flex;justify-content:center;margin:6px 0">{_q}</div>', unsafe_allow_html=True)
            ntfy_server = st.text_input(T("ntfy server"), value=_sec.get("ntfy_server", notify.NTFY_DEFAULT),
                                        help=T("ntfy.sh is free. You can also run your own ntfy server.")).strip()
            ntfy_token = st.text_input(T("Access token (only for your own protected server)"), value=_sec.get("ntfy_token", ""),
                                       type="password").strip()
            if st.button(T("New topic"), help=T("Makes a new secret topic, e.g. if someone else learned the old one.")):
                notify.save_secrets(ntfy_topic=notify.new_topic())
                st.rerun()
            notify.save_secrets(ntfy_server=ntfy_server, ntfy_token=ntfy_token)
        else:
            ntfy_server, ntfy_token = _sec.get("ntfy_server", notify.NTFY_DEFAULT), ""
            if _sec.get("ntfy_topic"):
                notify.save_secrets(ntfy_topic="")
        st.markdown("**✉ " + T("E-mail") + "**")
        mail_on = st.checkbox(T("Send e-mails"), value=bool(_sec.get("mail_host")), key="mail_on")
        mail_cfg = {}
        if mail_on:
            st.caption(T("Uses your mail provider's server (SMTP). Gmail: smtp.gmail.com, port 587, and an app password "
                         "(Google account → Security → App passwords). The password stays on this PC in notify_secrets.json."))
            _m1, _m2 = st.columns([3, 1])
            mail_cfg["host"] = _m1.text_input(T("SMTP server"), value=_sec.get("mail_host", ""), placeholder="smtp.gmail.com").strip()
            mail_cfg["port"] = _m2.number_input(T("Port"), 1, 65535, int(_sec.get("mail_port", 587)))
            mail_cfg["user"] = st.text_input(T("Login (usually your e-mail address)"), value=_sec.get("mail_user", "")).strip()
            mail_cfg["password"] = st.text_input(T("Password / app password"), value=_sec.get("mail_password", ""), type="password")
            mail_cfg["to"] = st.text_input(T("Send to"), value=_sec.get("mail_to", ""), placeholder="you@example.com").strip()
            mail_cfg["from"] = mail_cfg["user"]
            notify.save_secrets(mail_host=mail_cfg["host"], mail_port=int(mail_cfg["port"]), mail_user=mail_cfg["user"],
                                mail_password=mail_cfg["password"], mail_to=mail_cfg["to"])
        elif _sec.get("mail_host"):
            notify.save_secrets(mail_host="", mail_password="")
        st.markdown("**💬 " + T("Discord / Slack") + "**")
        webhook_url = st.text_input(T("Webhook URL"), value=_st.get("webhook_url", os.getenv("KERYX_WEBHOOK", "")),
                                    type="password", placeholder="https://discord.com/api/webhooks/…",
                                    help=T("Leave empty to disable. Works with any Discord or Slack webhook URL. Treat the URL like a password.")).strip()
        drop_on = st.checkbox(T("Hashrate-drop alert"), value=bool(_st.get("drop_on", True)),
                              help=T("Compares the last 10 min with the 24 h before. Needs at least 3 h of recorded history."))
        drop_pct = st.slider(T("Alert if hashrate is lower by (%)"), 10, 80, int(_st.get("drop_pct", 30)), 5, disabled=not drop_on)
        if st.button(T("Send test message")):
            _t = Alerter.__new__(Alerter)
            _t.url, _t.ntfy, _t.mail = webhook_url, (ntfy_server, ntfy_topic, ntfy_token), mail_cfg
            st.session_state["wh_test"] = Alerter.send(_t, "🔔 Keryx Sentinel: " + T("test message – alerts are working."), urgent=False)
        if "wh_test" in st.session_state:
            st.caption("✅ " + T("Sent.") if not st.session_state["wh_test"] else "❌ " + T("Failed: {err}", err=st.session_state['wh_test']))
        st.caption(T("Sent by a background thread, only while the Sentinel is running."))
    with st.expander("🧠 " + T("AI gateway (beta)")):
        st.caption(T("Works with the official keryx-gateway (github.com/Keryx-Labs/keryx-gateway): start it on this PC, "
                     "then enter http://127.0.0.1:8788 and the gateway's API key (KERYX_GATEWAY_API_KEY). "
                     "Requests are paid from the gateway's own wallet – the Sentinel never sees a key."))
        ai_url = st.text_input(T("Gateway URL"), value=_st.get("ai_url", os.getenv("KERYX_AI_URL", "")),
                               placeholder="http://127.0.0.1:8788").strip()
        ai_token = st.text_input(T("Bearer token (optional)"), type="password",
                                 help=T("Not saved to disk – you have to enter it again after a restart."))
        ai_daily = st.number_input(T("Daily limit of the gateway (KRX, 0 = none)"), min_value=0.0, step=5.0,
                                   value=float(_st.get("ai_daily", 0.0)),
                                   help=T("The value you gave the gateway as KERYX_GATEWAY_DAILY_LIMIT_SOMPI, in KRX (sompi ÷ 100,000,000). "
                                          "Only used to show how much of it the Sentinel's own requests used today."))
        ai_fmt = st.radio(T("Request format"), ["OpenAI-compatible", "Custom JSON"], horizontal=True, format_func=T,
                          index=1 if _st.get("ai_fmt") == "custom" else 0,
                          help=T("OpenAI-compatible fits a local keryx-gateway (…/v1/chat/completions). Use Custom for anything else."))
        if ai_fmt == "OpenAI-compatible":
            _m = _st.get("ai_model", "auto")
            ai_model = st.text_input(T("Model name"), value="auto" if _m in ("", "keryx") else _m,
                                     help=T("auto = the tier you pick in the Ask tab (keryx-t2 … keryx-t7, as keryx-gateway names them). "
                                            "Or enter a fixed model name."))
            ai_body = json.dumps({"model": "{model}" if ai_model.strip().lower() in ("", "auto") else ai_model,
                                  "messages": [{"role": "user", "content": "{question}"}], "max_tokens": 1024})
        else:
            ai_model = _st.get("ai_model", "auto")
            ai_body = st.text_area(T("Request body (JSON template)"),
                                   value=_st.get("ai_body", AI_BODY_DEFAULT), height=110,
                                   help=T("Placeholders {question}, {tier}, {context} and {model} are replaced in all string values."))
    ai_url_call = ai_url
    if ai_fmt == "OpenAI-compatible" and ai_url and not ai_url.rstrip("/").endswith("/chat/completions"):
        ai_url_call = ai_url.rstrip("/") + ("/chat/completions" if ai_url.rstrip("/").endswith("/v1") else "/v1/chat/completions")
    with st.expander("🩺 " + T("Diagnosis AI (optional)")):
        st.caption(T("The rule-based diagnosis always runs. This optionally lets a language model explain it in plain words. "
                     "Default is a local Ollama – the data (anonymized) never leaves your PC. "
                     "Note: a model on the mining GPU competes with the miner; use the CPU or another PC if the hashrate drops."))
        llm_url = st.text_input(T("Endpoint (OpenAI-compatible)"), value=_st.get("llm_url", "http://localhost:11434"))
        llm_model = st.text_input(T("Model"), value=_st.get("llm_model", "qwen3:8b"),
                                  help=T("Any model you have pulled, e.g. qwen3:8b, llama3.1:8b. 7–14 B parameters give useful answers."))
        llm_token = st.text_input(T("API key (only for cloud services)"), type="password",
                                  help=T("Not saved to disk. If you use a cloud endpoint, the anonymized facts are sent to that provider."))
    save_state(llm_url=llm_url, llm_model=llm_model, miner_build="official" if official_miner else "fork")
    save_state(address=wallet_address, manual_wallet=manual_wallet, mode=mode,
               pool_api=pool_api, pool_fee=pool_fee, pool_addr=pool_addr, pool_id=pool_id, pool_addrs=pool_addrs,
               **({"ms_pool_server": pool_server} if mode == "Pool" else {}), miner_version=miner_version, miner_api=miner_api,
               ai_url=ai_url, ai_body=ai_body if ai_fmt == "Custom JSON" else _st.get("ai_body", AI_BODY_DEFAULT),
               ai_fmt="custom" if ai_fmt == "Custom JSON" else "openai", ai_model=ai_model, ai_daily=ai_daily, currency=currency,
               webhook_url=webhook_url, drop_on=drop_on, drop_pct=drop_pct, kwh_price=kwh_price,
               farm_rigs=farm_text, farm_local=farm_local, no_node=no_node, node_ws=node_ws, still=still)
    hist_label = st.radio(T("History (charts)"), ["15 min", "1 h", "6 h", "24 h"], horizontal=True,
                          help=T("Saved to keryx_data.db every 5 s while Streamlit is running (even without an open browser)."))
    hist_secs = {"15 min": 900, "1 h": 3600, "6 h": 21600, "24 h": 86400}[hist_label]
    with st.expander("📱 " + T("Open on your phone")):
        _lan = lan_url()
        if _lan:
            st.caption(T("Watch the dashboard from your phone, tablet or laptop in the same Wi-Fi – then you can close the window "
                         "on the mining PC and it has almost no load. Scan the code or type the address:"))
            st.caption(T("The connection is encrypted (HTTPS). Your home network has no official certificate, so the browser "
                         "warns once (“not private”). Check that its certificate fingerprint starts like the one below, then "
                         "continue (Chrome: Advanced → Proceed)."))
            _qr = qr_svg(_lan)
            if _qr:
                st.markdown(f'<div style="display:flex;justify-content:center;margin:6px 0">{_qr}</div>', unsafe_allow_html=True)
            st.code(_lan, language=None)
            _fp = lan_https.fingerprint()
            if _fp:
                st.caption(T("Certificate fingerprint (SHA-256): {fp} …", fp=_fp[:23]))
            st.caption(T("Does not open? Allow the Sentinel in the Windows firewall for private networks. "
                         "Everyone in your home network can open this page – only use it at home, never forward the port in your router."))
        else:
            st.caption(T("No home network found on this PC."))
    _rf = int(_st.get("refresh", REFRESH_SEK)) if str(_st.get("refresh", REFRESH_SEK)).isdigit() else REFRESH_SEK
    refresh_sek = st.select_slider(T("Refresh every (seconds)"), options=[3, 5, 10, 30, 60], value=_rf if _rf in (3, 5, 10, 30, 60) else REFRESH_SEK,
                                   help=T("How often the open window redraws. Longer = less CPU/GPU load on the mining PC. "
                                          "History recording and alerts keep running every 5 s in the background either way."))
    save_state(refresh=refresh_sek)

SYM_PLAIN = CURRENCIES[currency]                  # for plain text / tables
SYM = SYM_PLAIN.replace("$", "&#36;")             # for HTML cards (a bare $ would trigger LaTeX)
SYM_MD = SYM_PLAIN.replace("$", "\\$")            # for st.caption / markdown

feed = start_feed()
feed.set_address(wallet_address)
node = start_node()
node.configure(node_ws, own_node)
node.set_address(wallet_address)


def _sample_metrics():
    tot = gpu_totals(gpu_readings()) or (0.0, 0.0, 0.0)
    api = fetch_miner_api(miner_api)
    mhs = api["total_mhs"] if api else parse_mhs(get_miner_stats(miner_log_file)["hashrate"])
    return tot[0], tot[1], psutil.virtual_memory().percent, feed.snapshot()["bps"] * 60, mhs, tot[2]


def _sample_balance():
    s = node.snapshot()
    return (node.address, s["balance"]) if node.address and s["balance"] is not None else None


@st.cache_resource
def start_recorder():
    return Recorder(_sample_metrics, _sample_balance)


recorder = start_recorder()


@st.cache_data(ttl=30, show_spinner=False)
def gw_status(url: str, token: str):
    """Health and model list of the local keryx-gateway (free, read-only routes), at most every 30 s."""
    return gw.probe(url, token)


def _alert_state():
    t = _sample_metrics()[0]
    return node.snapshot()["fresh"], t, t > 0


@st.cache_resource
def start_alerter():
    return Alerter(_alert_state, recorder)


alerter = start_alerter()
alerter.configure(webhook_url, drop_on, drop_pct, (ntfy_server, ntfy_topic, ntfy_token), mail_cfg)


def _merged_gpus():
    return merge_gpus(gpu_readings(), fetch_miner_api(miner_api))


def _sample_gpus():
    return [(g["index"], g["temp"], g["power"], g["mhs"]) for g in _merged_gpus()]


def _local_rig():
    api = fetch_miner_api(miner_api)
    if api:
        return api
    s = get_miner_stats(miner_log_file)
    if not s["ok"]:
        return None
    return {"per_gpu": [], "total_mhs": parse_mhs(s["hashrate"]), "accepted": None, "invalid": None, "rejected": None,
            "name": "", "version": miner_version}


@st.cache_resource
def start_farm():
    return FarmPoller(recorder, _local_rig)


recorder.gpu_sampler = _sample_gpus
farm = start_farm()
farm.configure(farm_rigs, farm_local, secure_rigs)
alerter.gpu_fn = _merged_gpus
alerter.farm = farm


# --- 8b. SUPPORT EXPORT (anonymized, created locally only) ---
def build_export(include_logs: bool, extra_terms) -> tuple:
    """Returns (zip_bytes, report_text)."""
    gi = get_gpu_info()
    driver = None
    if pynvml is not None:
        try:
            driver = pynvml.nvmlSystemGetDriverVersion()
            driver = driver.decode() if isinstance(driver, bytes) else str(driver)
        except Exception:
            pass
    hist24 = recorder.series(86400, 288)
    ms = get_miner_stats(miner_log_file)
    nls = get_node_log_stats(node_log_file)
    ndn = node.snapshot()
    vals = lambda k: [h[k] for h in hist24 if h[k] is not None]  # noqa: E731
    def agg(k):
        v = vals(k)
        return {"min": round(min(v), 2), "avg": round(sum(v) / len(v), 2), "max": round(max(v), 2)} if v else None
    tier = detect_tier(gi[1]) if gi else None
    report = {
        "created_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "sentinel_version": APP_VERSION,
        "system": {"os": f"{platform.system()} {platform.release()}", "python": platform.python_version(),
                   "ram_gb": round(psutil.virtual_memory().total / 1024 ** 3, 1)},
        "gpus": [{"name": g["name"], "vram_gib": round(g["vram_gib"], 1)} for g in gpu_readings()],
        "gpu": {"name": gi[0] if gi else None, "vram_gib": round(gi[1], 1) if gi else None, "driver": driver,
                "tier_by_vram": tier[0] if tier else None},
        "software": {"miner_local": miner_version or None, "node_local": local_version(node_log_file, "node", os.getenv("KERYX_NODE_VERSION", "")),
                     "mode": mode},
        "miner_log_window": {k: ms[k] for k in ("hashrate", "blocks", "sec_per_block", "ai_requests", "shares_ok", "shares_bad")},
        "node": {"wrpc_connected": ndn["fresh"], "daa_score": ndn["daa"], "difficulty": ndn["difficulty"], "error": ndn["error"] or None,
                 **{k: nls[k] for k in ("out_peers", "out_max", "in_peers", "in_max", "addresses", "banned",
                                        "blocks_s", "tpb", "orphans", "net_errors", "last_block_age")}},
        "history_24h": {"samples": len(hist24), "gpu_temp": agg("temp"), "vram_pct": agg("vram"), "ram_pct": agg("ram"),
                        "blocks_per_min": agg("bpm"), "hashrate_mhs": agg("mhs")},
        "note": "Anonymized: no wallet address, no IPs, no user/computer names, no balance.",
    }
    report_text = anonymize(json.dumps(report, indent=2, ensure_ascii=False), extra_terms)
    csv = ["time,gpu_temp,vram_pct,ram_pct,blocks_per_min,hashrate_mhs"] + [
        f'{h["t"]:%Y-%m-%d %H:%M:%S},{h["temp"]:.1f},{h["vram"]:.1f},{h["ram"]:.1f},{h["bpm"]:.2f},{h["mhs"]:.3f}' for h in hist24]
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("report.json", report_text)
        z.writestr("history_24h.csv", "\n".join(csv))
        if include_logs:
            for name, path in (("miner_log_tail.txt", miner_log_file), ("node_log_tail.txt", node_log_file)):
                if path and os.path.exists(path):
                    try:
                        z.writestr(name, anonymize("\n".join(read_tail(path, 60 * 1024)[-300:]), extra_terms))
                    except OSError:
                        pass
    return buf.getvalue(), report_text


with st.sidebar:
    st.markdown("---")
    st.markdown("### 🔒 " + T("Privacy: online lookups"))
    st.caption(T("Everything else runs locally. Switch off what you do not want; details in PRIVACY.md."))
    _ps = load_state()
    _labels = {"price": ("KRX price and exchange rate", "CoinPaprika, nonkyc.io, frankfurter.dev – no personal data is sent."),
               "keryx": ("Keryx network data", "keryx-labs.com live block stream and AI provider list – no personal data is sent."),
               "wallet": ("Wallet balance via keryx-labs.com", "Sends your wallet address to keryx-labs.com. Off: the balance comes from your own node."),
               "updates": ("Update check", "Asks api.github.com for new Node, Miner and Sentinel releases – no personal data is sent.")}
    for _k, (_lbl, _hlp) in _labels.items():
        ONLINE[_k] = st.checkbox(T(_lbl), value=bool(_ps.get(f"online_{_k}", True)) and not _OFF, disabled=_OFF, help=T(_hlp), key=f"online_{_k}")
    save_state(**{f"online_{_k}": ONLINE[_k] for _k in _labels})
    st.markdown("---")
    st.markdown("### 🐞 " + T("Problem with the Sentinel?"))
    st.caption(T("The button opens a new GitHub issue with version and system info already filled in (anonymized). "
                 "You see everything before you send it."))
    st.link_button(T("Report a problem on GitHub"), issue_url())
    st.caption(T("Or write to the developer on Discord: {name}", name=DEV_DISCORD))
    st.markdown("### 📦 " + T("Support export"))
    st.caption(T("Creates a ZIP **locally only** on your computer. Nothing is uploaded. "
                 "Wallet address, IPs, user name and computer name are removed."))
    exp_logs = st.checkbox(T("Include log excerpts (last 300 lines each)"), value=True)
    exp_terms = [t.strip() for t in st.text_input(T("Redact more terms (comma-separated)"), value="",
                                                   help=T("e.g. your Discord name or pool account")).split(",") if t.strip()]
    if st.button(T("Create ZIP")):
        st.session_state["export"] = build_export(exp_logs, [*exp_terms, wallet_address.split(":")[-1] if wallet_address else ""])
        st.session_state["export_name"] = f"keryx_sentinel_export_{datetime.now():%Y%m%d_%H%M}.zip"
    if "export" in st.session_state:
        st.download_button("⬇ " + T("Download ZIP"), st.session_state["export"][0],
                           file_name=st.session_state["export_name"], mime="application/zip")
        with st.expander(T("Preview: report.json")):
            st.code(st.session_state["export"][1], language="json")


def time_labels(hist, count: int = 5):
    fmt = "%H:%M:%S" if hist_secs <= 900 else "%H:%M"
    if len(hist) < 2:
        return []
    labels = []
    for k in range(count):
        frac = k / (count - 1)
        idx = round(frac * (len(hist) - 1))
        labels.append((frac, hist[idx]["t"].strftime(fmt)))
    return labels


# --- 10. LIVE DASHBOARD (refreshes itself, does not block the app) ---
def _egg_command():
    """Handles the hidden /egg and /egg off commands before the page is drawn (no extra rerun needed)."""
    v = st.session_state.get("diag_q", "").strip().lower()
    if v in ("/egg", "/egg off"):
        st.session_state["egg_on"] = v == "/egg"
        st.session_state["diag_q"] = ""


def dashboard():
    """Draws the live dashboard. If anything breaks, the user gets a one-click GitHub issue with the error filled in."""
    try:
        _dashboard()
    except Exception:
        import traceback
        err = traceback.format_exc()
        st.error(T("Something went wrong in the dashboard. Please report it – the button fills in the error message for you."))
        st.link_button("🐞 " + T("Report a problem on GitHub"), issue_url(err))
        st.caption(T("Or write to the developer on Discord: {name}", name=DEV_DISCORD))
        with st.expander(T("Error details")):
            st.code(anonymize(err))


def _ctl(name, op, args=None, ok_text=""):
    """Sends one signed command and keeps the outcome for the message line of the control panel."""
    try:
        res = control.call(name, op, args)
        st.session_state["ctl_msg"] = ("ok", ok_text or T("Done."))
        farm.poll_now()
        return res
    except control.ControlError as e:
        st.session_state["ctl_msg"] = ("bad", T("{rig}: {err}", rig=name, err=e))
        return None


def _oc_values(stat, idx):
    oc = (stat or {}).get("oc") or {}
    src = (oc.get("trial") or {}).get("settings") or oc.get("confirmed") or {}
    return src.get(str(idx), {})


def farm_control(rigs):
    """FARM tab: steer paired Mining OS rigs (encrypted, signed). Locked until the control password is entered."""
    st.markdown('<div style="height:12px"></div>', unsafe_allow_html=True)
    if not st.session_state.get("ctl_ok"):
        st.markdown(panel("FARM CONTROL", srow("warn", "Farm control is locked. Unlock it in the start menu under 🛡 Farm control.")),
                    unsafe_allow_html=True)
        return
    msg = st.session_state.pop("ctl_msg", None)
    if msg:
        (st.success if msg[0] == "ok" else st.error)(msg[1])
    names = [r["name"] for r in rigs if r.get("secure")]
    if not names:
        return
    name = st.selectbox(T("Rig to control"), names, key="ctl_rig")
    r = next(x for x in rigs if x["name"] == name)
    stat = r.get("control")
    if not r["ok"] or not stat:
        st.markdown(panel("FARM CONTROL · " + esc(name), srow("bad", T("Not answering: {err}", err=r.get("error") or "–"), raw=False)),
                    unsafe_allow_html=True)
        return
    mi = stat.get("miner") or {}
    oc = stat.get("oc") or {}
    trial = oc.get("trial")
    head = [srow("ok" if mi.get("active") else "bad", T("Miner {name}: {state}", name=" ".join(x for x in (mi.get("kind"), mi.get("version")) if x) or "–",
                                                      state=T("running") if mi.get("active") else T("stopped"))),
            srow("ok", T("Encrypted and signed connection · OS {v}", v=stat.get("os_version") or "?"))]
    if stat.get("gpu_error"):
        head.append(srow("bad", T("GPU driver: {err}", err=stat["gpu_error"])))
    lr = stat.get("last_revert")
    if lr and not trial and time.time() - lr["t"] < 1800:
        head.append(srow("warn", T("The last overclock trial was undone at {t}: {why}", t=datetime.fromtimestamp(lr["t"]).strftime("%H:%M"),
                                   why=lr.get("detail") or "")))
    if trial:
        left = max(0, int(trial["until"] - time.time()))
        head.append(srow("warn", T("New overclock on trial: it is undone in {s} s unless you keep it.", s=left)))
    st.markdown(panel("FARM CONTROL · " + esc(name), "".join(head)), unsafe_allow_html=True)
    if trial:
        c1, c2, _ = st.columns([1, 1, 3])
        if c1.button("✅ " + T("Keep the new overclock"), key="ctl_keep"):
            _ctl(name, "oc_confirm", ok_text=T("Overclock kept. It also comes back after a restart."))
            st.rerun()
        if c2.button("↩ " + T("Undo now"), key="ctl_undo"):
            _ctl(name, "oc_reset", ok_text=T("All cards are back on their default settings."))
            st.rerun()
    c1, c2, c3, c4 = st.columns(4)
    if c1.button("🔄 " + T("Restart miner"), key="ctl_mrestart"):
        _ctl(name, "miner_restart", ok_text=T("Miner restarts."))
    if c2.button("⏹ " + T("Stop miner"), key="ctl_mstop"):
        _ctl(name, "miner_stop", ok_text=T("Miner stopped."))
    if c3.button("▶ " + T("Start miner"), key="ctl_mstart"):
        _ctl(name, "miner_start", ok_text=T("Miner starts."))
    sure = c4.checkbox(T("Really reboot"), key="ctl_rb_sure")
    if c4.button("⏻ " + T("Reboot rig"), key="ctl_reboot", disabled=not sure):
        _ctl(name, "reboot", ok_text=T("The rig restarts. It answers again in 1–3 minutes."))
    gpus = stat.get("gpus") or []
    rows = [[g["index"], str(g.get("name", "")).replace("NVIDIA GeForce ", ""),
             f'{g["temp"]:.0f} °C' if g.get("temp") is not None else "–",
             f'{g["power"]:.0f} / {g["power_limit"]:.0f} W' if g.get("power") is not None and g.get("power_limit") else "–",
             f'{g["core"]:.0f} / {g["mem"]:.0f} MHz' if g.get("core") is not None and g.get("mem") is not None else "–",
             f'{g["fan"]:.0f} %' if g.get("fan") is not None else "–"] for g in gpus]
    st.markdown(panel("CARDS (LIVE)", html_table(["GPU", "Card", "Temp", "Power / limit", "Core / memory", "Fan"], rows)
                      if rows else srow("warn", "No cards found.")), unsafe_allow_html=True)
    if gpus:
        with st.form(f"ctl_oc_{name}"):
            st.markdown("**" + T("Overclock per card") + "** · " + T("0 = driver default. Clocks are locked to the value you enter."))
            settings = {}
            for g in gpus:
                i, cur = g["index"], _oc_values(stat, g["index"])
                cols = st.columns([2, 1, 1, 1, 1])
                cols[0].markdown(f"GPU {i} · {esc(str(g.get('name', '')).replace('NVIDIA GeForce ', ''))}")
                pl = cols[1].number_input(T("Power W ({lo}–{hi})", lo=f"{g.get('pl_min') or 0:.0f}", hi=f"{g.get('pl_max') or 0:.0f}"),
                                          0, int(g.get("pl_max") or 1000), int(cur.get("pl", 0)), 5, key=f"ctl_pl_{name}_{i}")
                core = cols[2].number_input(T("Core MHz (≤ {hi})", hi=f"{g.get('core_max') or 0:.0f}"), 0, int(g.get("core_max") or 5000),
                                            int(cur.get("core", 0)), 15, key=f"ctl_core_{name}_{i}")
                mem = cols[3].number_input(T("Memory MHz (≤ {hi})", hi=f"{g.get('mem_max') or 0:.0f}"), 0, int(g.get("mem_max") or 15000),
                                           int(cur.get("mem", 0)), 50, key=f"ctl_mem_{name}_{i}")
                fan = cols[4].number_input(T("Fan % ({lo}–{hi})", lo=g.get("fan_min") or "–", hi=g.get("fan_max") or "–"), 0, 100,
                                           int(cur.get("fan", 0)), 5, key=f"ctl_fan_{name}_{i}", disabled=g.get("fan_min") is None)
                settings[str(i)] = {k: v for k, v in (("pl", pl), ("core", core), ("mem", mem), ("fan", fan)) if v}
            tcol, acol, rcol = st.columns([2, 1, 1])
            trial_s = tcol.select_slider(T("Trial time"), [60, 120, 300, 600], 120, format_func=lambda s: f"{s // 60} min",
                                         key=f"ctl_trial_{name}")
            apply_ = acol.form_submit_button("🧪 " + T("Try it"))
            reset_ = rcol.form_submit_button("↺ " + T("All default"))
        if apply_:
            _ctl(name, "oc_apply", {"gpus": settings, "trial_seconds": trial_s},
                 ok_text=T("Running on trial. Watch temperature and hashrate, then press “Keep”."))
            st.rerun()
        if reset_:
            _ctl(name, "oc_reset", ok_text=T("All cards are back on their default settings."))
            st.rerun()
    wd = stat.get("watchdog") or {}
    wcfg = wd.get("config") or {}
    if wcfg:
        with st.expander("🐕 " + T("Watchdog: {state}", state=T("on") if wcfg.get("enabled") else T("off"))):
            st.caption(T("Restarts a miner that hashed and then hangs at 0 H/s, and reboots the rig when the driver loses a GPU. "
                         "Each step is sent to your alert channels (phone, e-mail, Discord)."))
            with st.form(f"ctl_wd_{name}"):
                w_on = st.checkbox(T("Watchdog on"), value=bool(wcfg.get("enabled")))
                w1, w2 = st.columns(2)
                w_min = w1.number_input(T("Restart after (minutes without hashrate)"), 3, 120, int(wcfg.get("stall_minutes", 10)))
                w_max = w2.number_input(T("At most restarts per hour"), 1, 10, int(wcfg.get("max_restarts_per_hour", 3)))
                w_rb = st.checkbox(T("Reboot the rig when the driver loses a GPU (at most once an hour)"),
                                   value=bool(wcfg.get("reboot_on_gpu_lost", True)))
                if st.form_submit_button(T("Save watchdog")):
                    _ctl(name, "watchdog_set", {"enabled": w_on, "stall_minutes": int(w_min), "max_restarts_per_hour": int(w_max),
                                                 "reboot_on_gpu_lost": w_rb}, ok_text=T("Watchdog settings saved on the rig."))
                    st.rerun()
            evs = wd.get("events") or []
            if evs:
                st.markdown(html_table(["Time", "Step"], [[datetime.fromtimestamp(e_["t"]).strftime("%d.%m. %H:%M"), e_.get("detail", "")]
                                                         for e_ in reversed(evs)]), unsafe_allow_html=True)
            else:
                st.caption(T("No watchdog steps so far."))
    with st.expander("📁 " + T("Overclock profiles (several rigs at once)")):
        profs = control.profiles()
        st.caption(T("A profile gives every card of the chosen rigs the same values, on trial like above. 0 = driver default."))
        pc = st.columns(5)
        p_name = pc[0].text_input(T("Profile name"), key="prof_name")
        p_vals = {"pl": pc[1].number_input(T("Power W"), 0, 1000, 0, 5, key="prof_pl"),
                  "core": pc[2].number_input(T("Core MHz"), 0, 5000, 0, 15, key="prof_core"),
                  "mem": pc[3].number_input(T("Memory MHz"), 0, 15000, 0, 50, key="prof_mem"),
                  "fan": pc[4].number_input(T("Fan %"), 0, 100, 0, 5, key="prof_fan")}
        if st.button(T("Save profile"), key="prof_save"):
            try:
                control.save_profile(p_name, p_vals)
                st.rerun()
            except control.ControlError as e:
                st.error(T("Failed: {err}", err=e))
        if profs:
            st.markdown(html_table(["Profile", "Power", "Core", "Memory", "Fan"],
                                   [[n, v.get("pl", "–"), v.get("core", "–"), v.get("mem", "–"), v.get("fan", "–")] for n, v in profs.items()]),
                        unsafe_allow_html=True)
            ac = st.columns([2, 3, 1, 1])
            which = ac[0].selectbox(T("Profile"), list(profs), key="prof_pick")
            targets = ac[1].multiselect(T("Rigs"), names, default=[name], key="prof_rigs")
            if ac[2].button("🧪 " + T("Try on rigs"), key="prof_apply", disabled=not targets):
                done, bad = [], []
                by_name = {x["name"]: x for x in rigs}
                for t in targets:
                    stt = (by_name.get(t) or {}).get("control")
                    try:
                        control.call(t, "oc_apply", {"gpus": control.profile_for(stt, profs[which]), "trial_seconds": 120})
                        done.append(t)
                    except control.ControlError as e:
                        bad.append(f"{t}: {e}")
                st.session_state["ctl_msg"] = (("bad", "; ".join(bad)) if bad else
                                               ("ok", T("Profile {p} on trial on: {rigs}. Keep it on each rig.", p=which, rigs=", ".join(done))))
                farm.poll_now()
                st.rerun()
            if ac[3].button("🗑 " + T("Delete"), key="prof_del"):
                control.delete_profile(which)
                st.rerun()
    with st.expander("📜 " + T("Command log of this rig")):
        try:
            entries = control.call(name, "log", {"limit": 30}) or []
        except control.ControlError as e:
            entries = []
            st.caption(T("Failed: {err}", err=e))
        st.markdown(html_table(["Time", "From", "Command", "Result"],
                               [[datetime.fromtimestamp(e_["t"]).strftime("%d.%m. %H:%M:%S"), str(e_.get("who", "")),
                                 str(e_.get("op", "")), ("✅ " if e_.get("ok") else "❌ ") + str(e_.get("detail") or "")]
                                for e_ in reversed(entries)]) if entries else "", unsafe_allow_html=True)


def _dashboard():
    now = datetime.now()
    # collect data
    gpus = gpu_readings()
    gpu = gpu_totals(gpus)       # hottest temp, average VRAM, total power across all GPUs
    gpu_temp, vram_pct, power = gpu if gpu else (0, 0.0, 0.0)
    ram_pct = psutil.virtual_memory().percent
    m = get_miner_stats(miner_log_file)
    mapi = fetch_miner_api(miner_api)
    if mapi and mapi.get("escrow_krx") is not None and not m["escrow"]:   # official miner: escrow straight from its API
        m["escrow"] = mapi["escrow_krx"]
    ai_rec = recorder.ai_stats()
    ai_t = recorder.ai_timing(86400)     # every AI request of the last 24 h, timed
    miner_ver = mapi["version"] if mapi and mapi["version"] else miner_version   # the API knows the real version

    price_raw, price_src, price_chg = fetch_krx_quote(ONLINE["price"])
    price_ok = bool(price_src)
    fx_raw, fx_ok = fetch_fx_rate(currency, ONLINE["price"])
    price_usd, price_live = last_good("last_krx_usd", price_raw, FALLBACK_KRX_USD)
    fx_rate, fx_live = last_good(f"last_fx_{currency}", fx_raw, FALLBACK_FX[currency])
    fiat_per_krx = price_usd * fx_rate

    api_wallet, wallet_info = fetch_wallet_balance(wallet_address, ONLINE["wallet"])
    if api_wallet is not None:
        recorder.record_balance(wallet_address, api_wallet)
    net = feed.snapshot()
    nd = node.snapshot()
    if api_wallet is not None:
        wallet_coins, wallet_src = api_wallet, "API"
    elif nd["balance"] is not None:
        wallet_coins, wallet_src = nd["balance"], "Node-wRPC"
    elif manual_wallet > 0:
        wallet_coins, wallet_src = manual_wallet, "manual"
    else:
        wallet_coins, wallet_src = 0.0, "unknown"

    # Berechnungen
    total_coins = m["escrow"] + wallet_coins
    total_fiat = total_coins * fiat_per_krx
    blocks_per_day = 86400 / m["sec_per_block"] if m["sec_per_block"] > 0 else 0.0
    pool_mode = mode == "Pool"
    # First Contact: tiers, prices and holder brackets switch at the activation DAA score. The higher score counts,
    # because an own node that is too old or still syncing stays behind the network.
    chain_daa = max(nd["daa"] or 0, net["daa"] or 0) or None
    fc_active = set_era(chain_daa)
    gi = get_gpu_info()
    my_tier = detect_tier(gi[1]) if gi else None

    def min_price(t):   # cheapest request of a tier
        return f"{INFERENCE_USD[t[0]][0] / price_usd:.3f} KRX" if fc_active else f"{fmt_min(t[5])} KRX"
    my_mhs = mapi["total_mhs"] if mapi else parse_mhs(m["hashrate"])
    dv = nd["difficulty"] if nd["fresh"] and nd["difficulty"] else net["difficulty"]
    net_mhs = dv * 2 * net["bps"] / 1e6 if dv and net["bps"] else 0.0
    share = my_mhs / net_mhs if my_mhs and net_mhs else 0.0
    pool, pool_info = fetch_pool_stats(pool_api, wallet_address) if pool_mode else (None, "")
    if pool_mode:  # estimate via hashrate share of the network (shares do not show up as blocks in the log)
        blocks_per_day = share * net["bps"] * 86400
    # what one block brings: 75 % miner cut x tier reward x holder bracket + 20 % service bond, minus the pool fee
    # (the same formula as the EARNINGS & POOLS tab, so every tab shows the same numbers)
    tier_pct = my_tier[4] if my_tier else TIER_INFO["T2"][4]
    gross_prod = blocks_per_day * subsidy * calc.MINER_SHARE      # base miner cut per day: yardstick of the holder bracket
    _hr_addr0 = pool_addr if pool_mode else wallet_address
    _hr_live = fetch_holder_reward(_hr_addr0, ONLINE["wallet"]) if _hr_addr0.startswith("keryx") else None
    if _hr_live and _hr_live["is_miner"]:
        holder_pct = _hr_live["pct"]
    elif not pool_mode and gross_prod:
        holder_pct = (holder_reward(wallet_coins, gross_prod) or {}).get("pct", 100)
    else:
        holder_pct = 100
    per_block = calc.per_block(tier_pct, holder_pct, subsidy, pool_fee if pool_mode else 0.0)
    krx_day = blocks_per_day * per_block
    if wallet_address.startswith("keryx:") and krx_day > 0:
        recorder.record_expect(wallet_address, krx_day)
    fiat_day = krx_day * fiat_per_krx
    fiat_block = per_block * fiat_per_krx
    rest = max(goal_coins - total_coins, 0)
    days_to_goal = rest / krx_day if krx_day > 0 else None
    daa_val = nd["daa"] if nd["fresh"] else net["daa"]
    diff_val = nd["difficulty"] if nd["fresh"] and nd["difficulty"] else net["difficulty"]
    bpm_now = net["bps"] * 60

    # Verlauf (letzte ~5 Minuten)
    hist = recorder.series(hist_secs)
    if not hist:  # database still empty / unreadable -> at least show the current point
        hist = [{"t": now, "temp": gpu_temp, "vram": vram_pct, "ram": ram_pct, "bpm": bpm_now, "mhs": my_mhs}]
    nl = get_node_log_stats(node_log_file)
    alerts = health_alerts(nd["fresh"], gpu_temp, bool(gpu), own_node)
    node_ver = local_version(node_log_file, "node", os.getenv("KERYX_NODE_VERSION", "")) if own_node else None
    node_old = bool(parse_ver(node_ver) and parse_ver(node_ver) < FIRST_CONTACT_NODE)
    if fc_active and node_old:
        alerts.append(T("Your node v{v} is too old: since First Contact the network disconnects nodes older than 1.7.0. Update it now.", v=node_ver))

    # efficiency and power costs (average power of the last hour, falls back to the live reading)
    _, avg_w, _n = recorder.averages(3600)
    watts = avg_w or (power if gpu and power else 0.0)
    eff_cards = []
    if watts and my_mhs:
        eff_cards.append(card("EFFICIENCY", f"{num(my_mhs / watts * 1000, 2)} <span class=\"u\">kH/s per W</span>", T("{w} W avg (1 h)", w=num(watts, 0)), "gauge",
                              "Hashrate divided by average GPU power draw. Higher is better – compare before/after changing power limit or clocks."))
    if watts and kwh_price > 0:
        cost_day = watts * 24 / 1000 * kwh_price
        eff_cards.append(card("POWER COST / DAY", f"{SYM}{num(cost_day)}", "≈ " + T("{v} / month (GPU only)", v=f"{SYM}{num(cost_day * 30, 0)}"), "bolt",
                              "Only the GPU power draw is counted, not the rest of the PC."))
        eff_cards.append(card("NET / DAY", f"{'-' if fiat_day - cost_day < 0 else ''}{SYM}{num(abs(fiat_day - cost_day))}",
                              "estimate minus power", "coins", "Estimated earnings per day minus GPU power cost."))

    st.markdown(header_html(nd["fresh"] or net["connected"], now), unsafe_allow_html=True)
    _egg_slot = st.container()   # always present, so the page layout never shifts when the egg toggles
    if st.session_state.get("egg_on") or st.query_params.get("egg") is not None:
        _f = [T(x) for x in ["Blocks are found one hash at a time.", "A GPU that holds a whole model in VRAM is a proud GPU.",
              "Hashrate goes up, electricity bill goes up – the circle of mining.", "The best optimization is a clean dust filter.",
              "Every answer is a public on-chain transaction from a proven model.", "Patience is a proof-of-work too.",
              "Today's forecast: 100 % chance of blocks (somewhere).", "Keep calm and keep mining."]]
        _who = SENTINEL_REPO.split("/")[0]
        _egg_slot.markdown('<div class="alert" style="border-color:var(--neon);background:linear-gradient(180deg,rgba(61,255,95,.14),rgba(2,14,7,.9));'
                    'box-shadow:0 0 22px rgba(61,255,95,.3)"><h4 style="color:var(--neon)">// EASTER EGG</h4>'
                    '<div style="font-family:Orbitron,sans-serif;font-size:26px;letter-spacing:.2em;color:var(--neon);text-shadow:0 0 12px var(--neon);margin:2px 0 8px">⛏ K R X ⛏</div>'
                    f'{esc(_f[int(time.time() // 10) % len(_f)])}<br><span style="color:var(--mute)">'
                    f'Keryx Node Sentinel v{esc(APP_VERSION)} · {esc(T("made by RaRan88 (GitHub: {who}) with too much coffee ☕", who=_who))}</span></div>', unsafe_allow_html=True)
    radar = radar_entries(miner_ver, official_miner)
    news = [r for r in radar if r["newer"]]
    _keys = {k for k, _ in health_items(nd["fresh"], gpu_temp, bool(gpu), own_node)}
    _m10, _, _ = recorder.averages(600)
    _m24, _, _n24 = recorder.averages(86400, offset=600)
    _tr = trends(recorder.series(86400, 288))
    facts = {"miner_down": "miner" in _keys, "node_down": "node" in _keys, "node_fresh": nd["fresh"] if own_node else None,
             "gpu_temp": gpu_temp if gpu else None, "vram_pct": round(vram_pct, 1) if gpu else 0, "power_w": round(power) if gpu else None,
             "have_gpu": bool(gpu), "gpu_count": len(gpus), "mhs_now": round(my_mhs, 3), "miner_log_ok": m["ok"],
             "mhs_10m": round(_m10, 3) if _m10 is not None else None, "mhs_24h": round(_m24, 3) if _m24 else None, "mhs_24h_samples": _n24,
             "out_peers": nl["out_peers"], "out_max": nl["out_max"], "in_peers": nl["in_peers"], "in_max": nl["in_max"],
             "orphans": nl["orphans"], "net_errors": nl["net_errors"], "last_block_age": nl["last_block_age"],
             "blocks_s": round(nl["blocks_s"], 2) if nl["blocks_s"] else None,
             "pool_mode": pool_mode, "shares_ok": m["shares_ok"], "shares_bad": m["shares_bad"],
             "updates": [r["name"] for r in news], "recorder_error": recorder.error,
             "miner_version": parse_ver(miner_ver), "miner_api": bool(mapi),
             "ai_req_7d": ai_rec["d7"] if ai_rec else None,
             "ai_req_idle_h": round((time.time() - ai_rec["last"]) / 3600, 1) if ai_rec and ai_rec["last"] else None, "official_miner": official_miner,
             "ai_24h": ai_t["requests"], "ai_failed_24h": ai_t["failed"], "ai_gpu_s_avg": round(ai_t["gpu"]["avg"], 1) if ai_t["gpu"] else None,
             "ai_audits_24h": ai_t["audits"], "ai_audits_ok_24h": ai_t["audits_ok"],
             "trend_mhs_pct": _tr["mhs_pct"], "trend_temp": _tr["temp_delta"],
             "history_text": history_text(recorder.series(86400, 12), recorder.wallet_stats(wallet_address, 86400),
                                          recorder.wallet_stats(wallet_address, 7 * 86400))}
    findings = diagnose(facts)
    if news:
        lines = "<br>".join(
            esc(T("{name}: local v{local} → new {new}", name=r["name"], local=r["local"], new=r["rel"]["tag"])) + " "
            f'<a href="{esc(r["rel"]["url"])}" target="_blank" rel="noopener">{esc(T("Open release"))}</a>' for r in news)
        st.markdown(f'<div class="update"><h4>// {esc(T("UPDATE AVAILABLE"))}</h4>{lines}</div>', unsafe_allow_html=True)
        _own = next((r for r in news if r["name"] == "Sentinel"), None)
        if _own and updater.can_self_update() and updater.status()["state"] in ("idle", "error"):
            if st.button("⬇ " + T("Update now to {tag}", tag=_own["rel"]["tag"]), key="self_update", type="primary",
                         help=T("Downloads the new version from GitHub, checks it, replaces the program and restarts it. "
                                "Settings and history stay.")):
                updater.start_update(_own["rel"]["tag"], _own["rel"].get("assets") or [])
    _up = updater.status()
    if _up["state"] == "downloading":
        st.info("⬇ " + T("Downloading update {tag} … {pct} %", tag=_up["tag"], pct=_up["pct"]))
    elif _up["state"] == "unpacking":
        st.info("📦 " + T("Checking and unpacking update {tag} …", tag=_up["tag"]))
    elif _up["state"] == "restarting":
        st.success("🔄 " + T("Update {tag} is ready. The Sentinel restarts now – this window reloads by itself in a few seconds.", tag=_up["tag"]))
        try:
            st.html("<script>(function(){if(window.__ksReload)return;window.__ksReload=1;var down=false;"
                    "var t=setInterval(function(){fetch('/_stcore/health',{cache:'no-store'}).then(function(r){"
                    "if(r.ok&&down){clearInterval(t);location.reload();}}).catch(function(){down=true;});},1500);})();</script>",
                    unsafe_allow_javascript=True)
        except TypeError:   # older Streamlit: reload the window by hand
            pass
    elif _up["state"] == "error":
        st.error("⚠ " + T("Update failed, your current version keeps running: {err}", err=_up["error"]))
    if not fc_active:
        _left = (FIRST_CONTACT_DAA - chain_daa) / calc.BPS_DEFAULT if chain_daa else FIRST_CONTACT_ETA - time.time()
        _when = datetime.now() + timedelta(seconds=max(_left, 0))
        _node_txt = ("" if not own_node else " " + (T("Your node is v{v}: update it to v1.7.0 or newer before that, older nodes are disconnected.", v=node_ver) if node_old
                     else T("Your node v{v} is ready.", v=node_ver) if parse_ver(node_ver)
                     else T("Your node must be v1.7.0 or newer by then, older nodes are disconnected.")))
        st.markdown(f'<div class="update"><h4>// {esc(T("FIRST CONTACT: NETWORK UPGRADE"))}</h4>'
                    + esc(T("Active from DAA {d}, about {t}. New tiers, tier rewards and holder brackets; the Sentinel switches by itself.",
                            d=f"{FIRST_CONTACT_DAA:,}", t=f"{_when:%d.%m. %H:%M}") + _node_txt + " "
                          + T("Your miner needs its First Contact release too.")) + "</div>", unsafe_allow_html=True)
    if alerts:
        st.markdown(f'<div class="alert"><h4>// {esc(T("WARNING"))}</h4>' + "<br>".join(esc(a) for a in alerts) + "</div>",
                    unsafe_allow_html=True)
    # wallet history, holder reward and inference service (shown on MINING & RIG and AI & INFERENCE)
    w24, w7 = recorder.wallet_stats(wallet_address, 86400), recorder.wallet_stats(wallet_address, 7 * 86400)
    # miner holder reward: from the explorer when available, otherwise estimated locally
    _hr_pool = mode == "Pool"
    _hr_addr = pool_addr if _hr_pool else wallet_address
    _hr_title = "POOL HOLDER REWARD (24 H WINDOW)" if _hr_pool else "MINER HOLDER REWARD (24 H WINDOW)"
    _api_hr = fetch_holder_reward(_hr_addr, ONLINE["wallet"]) if _hr_addr.startswith("keryx") else None
    _api_hr = _api_hr if (_api_hr and _api_hr["is_miner"]) else None
    _measured = bool(w24 and w24["full"] and w24["received"] > 0)
    if _api_hr:
        _prod = _api_hr["production"] or 0.0
        _prod_src = T("keryx-labs.com, last 24 h")
        _idx = max(i for i, (_, pct, _) in enumerate(HOLDER_LADDER) if _api_hr["pct"] >= pct)
        _nx = HOLDER_LADDER[_idx + 1] if _idx + 1 < len(HOLDER_LADDER) else None
        _hr = {"ratio": _api_hr["ratio"], "bracket": _idx, "pct": _api_hr["pct"],
               "next": (_nx[0], _api_hr["next_pct"] or _nx[1]) if (_nx and _api_hr["next_need"] is not None) else None,
               "missing": _api_hr["next_need"] or 0.0,
               "headroom": (_api_hr["ratio"] - HOLDER_LADDER[_idx][0]) * (_api_hr["counted"] or _prod) if _idx else None}
    else:
        _prod = w24["received"] if _measured else gross_prod
        _prod_src = T("measured, last 24 h") if _measured else T("estimate from hashrate")
        _hr = holder_reward(wallet_coins, _prod) if mode == "Solo" else None
        if _hr and _hr["next"]:
            _hr["next"] = (_hr["next"][0], _hr["next"][1])
    if _hr:
        _ladder = [(str(i), (f"< {HOLDER_LADDER[1][0]}×" if not need else f"≥ {need}×"), T(held), f"{pct} %") for i, (need, pct, held) in enumerate(HOLDER_LADDER)]
        _pct_txt = f"{_hr['pct']:g} %"
        _income = ""
        _inc = _api_hr["income"] if _api_hr else None
        if _inc and _inc.get("base") is not None:
            _income = ('<div style="height:9px"></div>' + cards(
                card("PAID TO WALLET 24 H", f"{num(_inc['paid'] or 0)} <span class=\"u\">KRX</span>",
                     T("{n} blocks", n=_inc["blocks"]) if _inc.get("blocks") is not None else "", "wallet",
                     "Part of the block rewards that reached your wallet directly"),
                card("TO ESCROW 24 H", f"{num(_inc['escrow'] or 0)} <span class=\"u\">KRX</span>", "", "coins",
                     "Part held in escrow (service bond). It is released later, which is why rewards show up with a delay."),
                card("BURNED 24 H", f"{num(_inc['burned'] or 0)} <span class=\"u\">KRX</span>",
                     T("{p} % of base", p=f"{(_inc['burned'] or 0) / _inc['base'] * 100:.0f}") if _inc["base"] else "", "bolt",
                     "Part of the base reward you did not keep (bracket below 100 %, tier multiplier or strike burns)"),
                card("AI INFERENCE 24 H", f"{num(_inc['inference'] or 0)} <span class=\"u\">KRX</span>", "", "brain",
                     "Inference rewards paid to this address")))
        _probation = (srow("warn", "Probation: your production more than doubled within the 24 h window, so keryx-labs counts 7.2 × your last 3 h as daily production. It clears within 24 h.")
                      if _api_hr and _api_hr["probation"] else "")
        holder_panel = panel(_hr_title, (
            (srow("ok", "Values of your pool's mining address. A bracket below 100 % means part of every pool block is burned, so all pool miners get less.") if _hr_pool else "")
            + cards(card("BRACKET", _pct_txt, T("bracket {n} of {m}", n=_hr["bracket"], m=len(HOLDER_LADDER) - 1), "target",
                       "Share of the base reward you keep on each block. The rest is burned."),
                  card("HOLDING RATIO", f"{num(_hr['ratio'], 1)}×", T("{r}× = full reward", r=HOLDER_LADDER[-1][0]), "gauge",
                       "Wallet balance divided by your gross production of one day"),
                  card("GROSS PRODUCTION 24 H", f"{num(_prod)} <span class=\"u\">KRX</span>", _prod_src, "coins",
                       "Base miner cut of your blocks in the last 24 h. This is the yardstick for the bracket, not what reached the wallet."),
                  card("NEXT BRACKET", (T("+{n} KRX", n=num(_hr["missing"], 0)) if _hr["next"] else "✓ " + T("Full reward")),
                       (T("for {p} % at {r}×", p=f"{_hr['next'][1]:g}", r=_hr["next"][0]) if _hr["next"]
                        else T("{n} KRX buffer before {r}×", n=num(_hr["headroom"] or 0, 0), r=HOLDER_LADDER[-2][0])), "wallet",
                       "How many KRX you would need to hold additionally (or how many you could move without dropping a bracket)"))
            + _income + _probation
            + '<div style="height:9px"></div>'
            + html_table(["Bracket", "Holding ratio", "≈ holding time", "Reward"], _ladder, highlight=_hr["bracket"])
            + '<div class="srow" style="color:#8fb59a">' + esc(T("Live values from keryx-labs.com (refreshed every 2 minutes)." if _api_hr else
                "Calculated locally from your wallet balance and your production. keryx-labs.com uses the effective balance of the chain, so the numbers can differ slightly. More rigs raise the production and lower the ratio.")) + '</div>'))
    elif _hr_pool:
        holder_panel = panel(_hr_title, srow("ok", "In pool mode the bracket belongs to the pool's mining address. Enter it in the start menu (Pool) to see how much of each block your pool keeps.")
                             if not pool_addr else srow("warn", "keryx-labs.com reports no mining in the last 24 h for this pool address, or the lookup is switched off."))
    else:
        holder_panel = panel("MINER HOLDER REWARD (24 H WINDOW)", srow("ok", "Needs your wallet balance and a hashrate or 24 h of wallet history."))
    # inference service (strikes) from the explorer
    _svc = fetch_service_status(_hr_addr, ONLINE["wallet"]) if _hr_addr.startswith("keryx") else None
    service_panel = ""
    if _svc and _svc["is_miner"]:
        _note = (srow("bad", T("Suspended until DAA {d}: the miner cut of your blocks is burned until then.", d=f"{_svc['suspended_until']:,}"))
                 if _svc["suspended_until"] is not None else
                 srow("warn", T("Last strike at DAA {d}. Answering the next request resets the misses to 0.", d=f"{_svc['last_strike']:,}"))
                 if _svc["last_strike"] is not None else
                 srow("ok", "No open strike") if _svc["standing"] else "")
        service_panel = '<div style="height:12px"></div>' + panel("POOL INFERENCE SERVICE" if _hr_pool else "INFERENCE SERVICE", (
            cards(card("INFERENCES ANSWERED", str(_svc["answered"]) if _svc["answered"] is not None else "–", "", "brain",
                       "Requests this address answered, first or not. Each valid answer clears strikes."),
                  card("PAID ANSWERS", str(_svc["paid"]) if _svc["paid"] is not None else "–", "", "coins",
                       "Answers that were paid an inference reward (counted about 12 h after the request)"),
                  card("STANDING", T(_svc["standing"]) if _svc["standing"] else "–", "", "gauge",
                       "Serving: no open miss. Struck: missed a request assigned to its tier. Suspended: miner cut and service bond of its blocks are burned until the suspension ends."
                       if fc_active else
                       "Serving: no open miss. Struck: missed a request assigned to its tier. Suspended: the miner cut of its blocks is burned until the suspension ends."),
                  card("MISSES IN A ROW", str(_svc["misses"]) if _svc["misses"] is not None else "–",
                       T("{n} strikes logged", n=_svc["strikes"]) if _svc["strikes"] is not None else "", "bolt",
                       "1st miss burns 10 % of the pending escrow claims (at least 20), 2nd burns all pending claims, 3rd suspends. Counted per tier. Answering a request resets it to 0."
                       if fc_active else
                       "1st miss burns a few escrow claims, 2nd burns all pending claims, 3rd suspends. Answering any request resets it to 0."))
            + ('<div style="height:9px"></div>' + srow("warn", T("{n} escrow claims sentenced to burn ({k} KRX)", n=_svc["burns"], k=num(_svc["burned"])))
               if _svc["burns"] else "")
            + _note))

    def _nice(v):  # chart ceiling with ~20 % headroom, in sensible steps (shared by several tabs)
        v = max(v * 1.2, 0.5)
        mag = 10 ** math.floor(math.log10(v))
        return next(m_ * mag for m_ in (1, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10) if m_ * mag >= v)

    prov = fetch_providers(ONLINE["keryx"])  # used by the AI tab and the status list in Settings (tabs render lazily)
    _tab_names = [T("MINING & RIG"), T("EARNINGS & POOLS"), T("GPUS"), T("FARM"), T("AI & INFERENCE"),
                  T("GATEWAY"), T("ASK KERYX AI"), T("SETTINGS & INFO")]
    try:   # Streamlit 1.50+: only the open tab is drawn on each refresh (much less work for the browser and the CPU)
        _tabs, _lazy = st.tabs(_tab_names, key=f"main_tabs_{core.LANG}", on_change="rerun"), True
    except TypeError:   # older Streamlit: every tab is drawn
        _tabs, _lazy = st.tabs(_tab_names), False
    tab1, tab_earn, tab_gpu, tab_farm, tab2, tab_gw, tab_ask, tab3 = _tabs

    def _open(t):
        return not _lazy or getattr(t, "open", True) is not False

    # KERYX brand box with the animated globe: bottom right on every tab
    foot_brand = ('<div class="pw"><section class="panel brandp"><div class="in">' + ANIM_GLOBE + '<div class="brandbox"><div>'
                  '<div class="n">KERYX</div><div class="t">DECENTRALIZED AI<br>FOR A SMARTER TOMORROW</div>'
                  '</div></div></div></section></div>')

    # ---------- Tab 1: Mining & Rig ----------
    with tab1:
        if _open(tab1):
            hr_parts = m["hashrate"].split()
            hr_val = hr_parts[0] if hr_parts and hr_parts[0] != "–" else "–"
            hr_unit = " ".join(hr_parts[1:]).replace("Mhash/s", "MH/s").replace("mhash/s", "MH/s")
            hr_html = f'{esc(hr_val)} <span class="u">{esc(hr_unit)}</span>' if hr_unit else esc(hr_val)
            if mapi:
                hr_html = f'{num(mapi["total_mhs"], 3)} <span class="u">MH/s</span>'
            blk_min = 60 / m["sec_per_block"] if m["sec_per_block"] > 0 else None

            p_net = panel("NETWORK &amp; WALLET", cards(
                card("WALLET BALANCE", f'{num(wallet_coins)} <span class="u">KRX</span>',
                     f"≈ {SYM}{num(wallet_coins * fiat_per_krx)}", "wallet", T("Source: {src}", src=T(wallet_src))),
                (card("POOL PENDING", (f'{num(pool["pending"])} <span class="u">KRX</span>' if pool and pool["pending"] is not None else "–"),
                      (f"≈ {SYM}{num(pool['pending'] * fiat_per_krx)}" if pool and pool["pending"] is not None else ""), "coins",
                      "Not yet paid out (per pool API). Unknown without an API URL in the start menu.")
                 if pool_mode else
                 card("ESCROW", f'{num(m["escrow"])} <span class="u">KRX</span>',
                      f"≈ {SYM}{num(m['escrow'] * fiat_per_krx)}", "coins", "Share not yet released (bond)")),
                card("DAA SCORE", num(daa_val, 0) if daa_val else "–", "", "cube",
                     T("Source: {src}", src=T("own node (wRPC)") if nd["fresh"] else T("live stream keryx-labs.com"))),
                card("NETWORK DIFF", f"{num(diff_val / 1e6)} M" if diff_val else "–", "", "gauge")))

            bpm_vals = [h["bpm"] for h in hist]
            chart_net = svg_chart([("Blocks/min", NEON, bpm_vals)], nice_ymax(max(bpm_vals or [0])), time_labels(hist))
            p_live = panel("LIVE NETWORK", (
                '<div class="netwrap"><div class="chartbox">' + legend([("Blocks/min", NEON)]) + chart_net + "</div>"
                f'<div class="cur"><div class="lbl">{esc(T("Current"))}</div><div class="val">{num(bpm_now, 1) if net["bps"] else "–"}</div></div></div>'
                + (f'<div class="nodeline">NODE · Peers {nl["out_peers"] if nl["out_peers"] is not None else "–"}/{nl["out_max"] or "–"} · '
                   f'{num(nl["blocks_s"], 1) if nl["blocks_s"] else "–"} Blk/s · {num(nl["tpb"], 2) if nl["tpb"] else "–"} TPB · '
                   f'Orphans {nl["orphans"]}</div>' if nl["ok"] else "")))

            p_hw = panel("HARDWARE &amp; MINING", cards(
                card("GPU TEMP" + (" (MAX)" if len(gpus) > 1 else ""), f"{gpu_temp:.0f} °C" if gpu else "n/a", "", "thermo"),
                card("VRAM USAGE", f"{num(vram_pct, 1)} %" if gpu else "n/a", "", "chip"),
                card("POWER DRAW" + (" (TOTAL)" if len(gpus) > 1 else ""), f"{num(power, 1)} W" if gpu else "n/a", "", "bolt"),
                card("SYSTEM RAM", f"{num(ram_pct, 1)} %", "", "ram"))
                + (f'<div style="height:9px"></div>{cards(*eff_cards)}' if eff_cards else ""))

            p_miner = panel("MINER STATISTICS", cards(
                card("HASHRATE", hr_html, "live (miner API)" if mapi else "", "pick",
                     "From the miner API" if mapi else "From the miner log"),
                *((card("SHARES (LOG)", str(m["shares_ok"]), T("{n} rejected", n=m["shares_bad"]), "cube",
                        "Accepted shares in the log window read"),
                   card("REJECT-RATE", f"{num(100 * m['shares_bad'] / max(m['shares_ok'] + m['shares_bad'], 1), 1)} %", "", "clock",
                        "Share of rejected/stale shares"))
                  if pool_mode else
                  (card("BLOCKS (LOG)", str(m["blocks"]), "", "cube", "Blocks found in the log window read"),
                   card("BLOCKS / MIN", num(blk_min, 2) if blk_min else "–", "", "clock"))),
                card("AI REQUESTS", str(m["ai_requests"]), "", "brain", "Completed inferences in the log window"), vert=True))

            perf_series = [("GPU Temp", NEON, [h["temp"] for h in hist]),
                           ("VRAM Usage %", BLUE, [h["vram"] for h in hist]),
                           ("System RAM %", PINK, [h["ram"] for h in hist])]
            p_perf = panel("PERFORMANCE CHART",
                           legend([(n, c) for n, c, _ in perf_series]) + svg_chart(perf_series, 100, time_labels(hist)))

            rows = "".join(
                f'<tr class="{"me" if my_tier and my_tier[0] == t[0] else ""}"><td class="t">{t[0]}</td><td>{esc(t[2])}</td>'
                f'<td class="r">{t[3]} GB</td><td class="r">{t[4]}%</td><td class="r">{esc(min_price(t))}</td></tr>'
                for t in INFERENCE_TIERS)
            p_price = panel("AI &amp; INFERENCE PRICES (SOURCE: KERYX-LABS.COM)", f'<table class="tbl">{rows}</table>')

            def stat(state, label, word):
                return (f'<div class="stat {"" if state == "ok" else state}"><span class="led {"" if state == "ok" else state}"></span>'
                        f'<div>{esc(T(label))}<br><b>{esc(T(word))}</b></div></div>')

            log_name = os.path.basename(miner_log_file) if miner_log_file else T("not found")
            foot_status = panel("SYSTEM STATUS", '<div class="stats">' + "".join([
                f'<div class="stat {"" if m["ok"] else "bad"}">{icon("file")}<div>{esc(T("Miner Log:"))}<br><b>{esc(log_name)}</b></div></div>',
                (stat("ok" if nd["fresh"] else "bad", "Node connection:", "Connected" if nd["fresh"] else "Disconnected") if own_node
                 else stat("ok", "Node connection:", "Not used")),
                stat("ok" if net["connected"] else "bad", "Feed connection:", "Connected" if net["connected"] else "Disconnected"),
            ]) + "</div>")
            foot_earn = panel("EARNINGS ESTIMATE", '<div class="earn">' +
                              (f'<div class="e">{icon("coins_gold")}<div>≈ {esc(T("{p} % network share", p=num(share * 100, 3)))}<br>≈ {esc(T("{n} blocks/day (pro rata)", n=num(blocks_per_day, 0)))}</div></div>'
                               if pool_mode else
                               f'<div class="e">{icon("coins_gold")}<div>≈ {per_block:.4f} {T("KRX/block")}<br>≈ {SYM}{num(fiat_block, 2 if fiat_block >= 1 else 4)} {T("/ block")}</div></div>') +
                              f'<div class="e">{icon("cal")}<div>≈ {num(krx_day, 1)} {T("KRX/day")}<br>≈ {SYM}{num(fiat_day)} {T("/ day")}</div></div></div>')
            hp_note = f'<div class="srow" style="color:#8fb59a">{esc(T("Recorded every 5 s while Streamlit runs. Averaged over the selected history range."))}</div>'
            hp_panel = '<div style="height:12px"></div><div class="layout">'
            hr_vals = [h["mhs"] or 0.0 for h in hist]
            pw_vals = [h.get("power") or 0.0 for h in hist]
            hp_panel += panel("HASHRATE (MH/S)", legend([("MH/s", NEON)]) + (
                svg_chart([("MH/s", NEON, hr_vals)], _nice(max(hr_vals)), time_labels(hist), nd=1) if len(hist) > 1 and max(hr_vals) > 0
                else f'<div class="srow">{esc(T("Not enough data yet."))}</div>'))
            hp_panel += panel("POWER DRAW (W)", legend([("Watt", BLUE)]) + (
                svg_chart([("W", BLUE, pw_vals)], _nice(max(pw_vals)), time_labels(hist)) if len(hist) > 1 and max(pw_vals) > 0
                else f'<div class="srow">{esc(T("No power data (GPU sensors needed) or not enough history yet."))}</div>'))
            hp_panel += "</div>"

            st.markdown(f'<div class="layout">{p_net}{p_live}{p_hw}{p_miner}{p_perf}{p_price}</div>{hp_panel}'
                        f'<div style="height:12px"></div>{holder_panel}'
                        f'<div class="foot f2">{foot_status}{foot_earn}</div>'
                        f'<div class="brandrow">{foot_brand}</div>', unsafe_allow_html=True)

    # ---------- Tab: GPUs (one row per card) ----------
    _pal = [NEON, BLUE, PINK, "#ffb020", "#b26bff", "#00e0c6", "#ff7a45", "#c6ff3d"]
    _dot = {"ok": "🟢", "warn": "🟠", "bad": "🔴"}

    def _xl(times):
        return [(k / 4, times[round(k / 4 * (len(times) - 1))].strftime("%H:%M")) for k in range(5)] if times else []

    with tab_earn:
        if _open(tab_earn):
            _inc_day = (_api_hr.get("income") or {}).get("inference") if _api_hr else None
            _pool_br = {}
            for _pid, _pa in pool_addrs.items():
                _h = fetch_holder_reward(_pa, ONLINE["wallet"]) if str(_pa).startswith("keryx:") else None
                if _h and _h["is_miner"]:
                    _pool_br[_pid] = _h["pct"]
            _luck = None
            _ex = recorder.expected_krx(wallet_address, 7 * 86400) if wallet_address.startswith("keryx:") else None
            if _ex and _ex[1] >= 3600:
                _ws = recorder.wallet_stats(wallet_address, int(_ex[1]))
                _luck = {"expected": _ex[0], "secs": _ex[1], "received": _ws["received"] if _ws else None}
            earnings.render({"my_mhs": my_mhs, "net_mhs": net_mhs, "bps": net["bps"], "tier": my_tier[0] if my_tier else None,
                             "holder_pct": _hr["pct"] if _hr else holder_pct, "mode": mode, "pool_fee": pool_fee, "pool_id": pool_id,
                             "fiat_per_krx": fiat_per_krx, "sym": SYM, "sym_plain": SYM_PLAIN, "watts": watts, "kwh_price": kwh_price,
                             "vram_gib": gi[1] if gi else None, "holder_ratio": _hr["ratio"] if _hr else None,
                             "inference_day": _inc_day or 0.0, "save_state": save_state,
                             "pool_addrs": pool_addrs, "pool_brackets": _pool_br, "luck": _luck, "subsidy": subsidy})
            st.markdown(f'<div class="brandrow">{foot_brand}</div>', unsafe_allow_html=True)

    with tab_gpu:
        if _open(tab_gpu):
            mg = merge_gpus(gpus, mapi)
            tot_mhs = sum(g["mhs"] or 0 for g in mg) if mapi else my_mhs
            if not mg:
                st.markdown(panel("GPUS", srow("warn", "No GPU found. Temperature, power and VRAM need an NVIDIA card (driver installed) or an AMD card under Linux. "
                                                       "Hashrate per card needs the miner API (start the miner with --api-bind 127.0.0.1:4067).")),
                            unsafe_allow_html=True)
            else:
                sts = [gpu_status(g, tot_mhs) for g in mg]
                n_bad, n_warn = sum(s_ == "bad" for s_, _ in sts), sum(s_ == "warn" for s_, _ in sts)
                hot = max((g for g in mg if g.get("temp")), key=lambda g: g["temp"], default=None)
                pw_sum = sum(g["power"] or 0 for g in mg)
                st.markdown(cards(
                    card("GPUS", str(len(mg)), T("{a} OK · {w} warm · {b} problem", a=len(mg) - n_bad - n_warn, w=n_warn, b=n_bad), "chip"),
                    card("TOTAL HASHRATE", f'{num(tot_mhs, 3)} <span class="u">MH/s</span>' if tot_mhs else "–",
                         "live (miner API)" if mapi else "", "pick"),
                    card("HOTTEST GPU", f'{hot["temp"]:.0f} °C' if hot else "n/a",
                         f'GPU {hot["index"]} · {short_gpu(hot["name"])}' if hot else "", "thermo"),
                    card("TOTAL POWER", f'{num(pw_sum, 0)} W' if pw_sum else "n/a",
                         f'{num(tot_mhs / pw_sum * 1000, 2)} kH/s per W' if pw_sum and tot_mhs else "", "bolt")), unsafe_allow_html=True)

                def _v(x, fmt):
                    return fmt.format(x) if x is not None else "–"
                rows = [[g["index"], short_gpu(g["name"]), f"{_dot[s_]} {T(t_)}",
                         _v(g["mhs"], "{:.3f} MH/s"), _v(g["temp"] or None, "{:.0f} °C"), _v(g.get("fan"), "{:.0f} %"),
                         _v(g["power"] or None, "{:.0f} W"),
                         f'{g["mhs"] / g["power"] * 1000:.2f}' if g["mhs"] and g["power"] else "–",
                         T("{p} % of {g} GiB", p=f'{g["vram_pct"]:.0f}', g=f'{g["vram_gib"]:.0f}') if g["vram_gib"] else "–",
                         _v(g["util"], "{:.0f} %")] for g, (s_, t_) in zip(mg, sts)]
                st.markdown('<div style="height:12px"></div>' + panel(T("GPUS ({n})", n=len(mg)), html_table(
                    ["#", "GPU", "Status", "Hashrate", "Temp", "Fan", "Power", "kH/s per W", "VRAM", "Load"], rows)
                    + srow("ok", "Hashrate per card comes from the miner API; temperature, fan, power and VRAM from the driver (NVIDIA, or AMD under Linux).")
                    + ("" if mapi else srow("warn", "Hashrate per GPU needs the miner API (start the miner with --api-bind 127.0.0.1:4067)."))),
                    unsafe_allow_html=True)
                g_t, g_m, g_times = recorder.gpu_series(hist_secs)
                if g_times:
                    ts_ = [(f"GPU {k}", _pal[n_ % len(_pal)], v) for n_, (k, v) in enumerate(sorted(g_t.items()))]
                    ms_ = [(f"GPU {k}", _pal[n_ % len(_pal)], v) for n_, (k, v) in enumerate(sorted(g_m.items()))]
                    _tmax = max([max(v) for _, _, v in ts_] + [0])
                    _mmax = max([max(v) for _, _, v in ms_] + [0])
                    st.markdown('<div style="height:12px"></div><div class="layout">'
                                + panel("TEMPERATURE PER GPU (°C)", legend([(n_, c_) for n_, c_, _ in ts_]) + (
                                    svg_chart(ts_, 100 if _tmax <= 95 else _nice(_tmax), _xl(g_times)) if _tmax > 0
                                    else srow("ok", "No temperature readings (no NVIDIA/AMD sensors).")))
                                + panel("HASHRATE PER GPU (MH/S)", legend([(n_, c_) for n_, c_, _ in ms_]) + (
                                    svg_chart(ms_, _nice(_mmax), _xl(g_times), nd=2) if _mmax > 0
                                    else srow("ok", "Hashrate per GPU needs the miner API (start the miner with --api-bind 127.0.0.1:4067).")))
                                + "</div>", unsafe_allow_html=True)
                else:
                    st.markdown('<div style="height:12px"></div>' + panel("HISTORY PER GPU", srow(
                        "ok", "Per-card charts appear after a few minutes of recording (one point every 30 s).")), unsafe_allow_html=True)
            st.markdown(f'<div class="brandrow">{foot_brand}</div>', unsafe_allow_html=True)

    # ---------- Tab: Farm (all rigs) ----------
    with tab_farm:
        if _open(tab_farm):
            rigs = farm.snapshot()
            online = [r for r in rigs if r["ok"] and r["data"]]
            farm_mhs = sum(r["data"]["total_mhs"] for r in online)

            def _ngpu(r):
                if r["local"]:
                    return len(merge_gpus(gpus, mapi))
                return len(r["data"]["per_gpu"]) if r["data"] else 0
            farm_gpus = sum(_ngpu(r) for r in rigs)
            farm_krx = farm_mhs / net_mhs * net["bps"] * 86400 * per_block if net_mhs else None
            acc = sum(r["data"].get("accepted") or 0 for r in online)
            rej = sum((r["data"].get("rejected") or 0) + (r["data"].get("invalid") or 0) for r in online)
            st.markdown(cards(
                card("RIGS ONLINE", f"{len(online)} / {len(rigs)}" if rigs else "–", "", "gauge"),
                card("FARM HASHRATE", f'{num(farm_mhs, 3)} <span class="u">MH/s</span>' if farm_mhs else "–",
                     T("{p} % network share", p=num(farm_mhs / net_mhs * 100, 3)) if farm_mhs and net_mhs else "", "pick"),
                card("GPUS (FARM)", str(farm_gpus) if farm_gpus else "–", T("{n} rejected", n=rej) if acc or rej else "", "chip"),
                card("ESTIMATE / DAY (FARM)", f'{num(farm_krx)} <span class="u">KRX</span>' if farm_krx else "–",
                     f"≈ {SYM}{num(farm_krx * fiat_per_krx)}" if farm_krx else "", "cal",
                     "Network share of the whole farm × blocks per second × what one block brings you (tier, holder bracket, bond, fee). A rough estimate.")), unsafe_allow_html=True)
            rows = []
            for r in rigs:
                d = r["data"] if r["ok"] else None
                if r["local"] and not r["ok"]:
                    s_, t_ = "bad", "Miner not running"
                elif not r["ok"]:
                    s_, t_ = "bad", "Not answering"
                elif d and d["total_mhs"] <= 0:
                    s_, t_ = "warn", "0 MH/s"
                else:
                    s_, t_ = "ok", "Online"
                age = time.time() - r["last_ok"] if r["last_ok"] else None
                rows.append([f"{_dot[s_]} {T(t_)}", T(r["name"]) if r["local"] else ("🔒 " if r.get("secure") else "") + r["name"],
                             f'{d["total_mhs"]:.3f} MH/s' if d else "–", _ngpu(r) or "–",
                             d.get("accepted") if d and d.get("accepted") is not None else "–",
                             (d.get("rejected") or 0) + (d.get("invalid") or 0) if d and d.get("accepted") is not None else "–",
                             (d.get("version") or "–") if d else "–",
                             ("–" if age is None else T("{n} s ago", n=f"{age:.0f}"))])
            st.markdown('<div style="height:12px"></div>' + panel("RIGS", (html_table(
                ["Status", "Rig", "Hashrate", "GPUs", "Accepted", "Rejected", "Miner", "Last answer"], rows) if rows else "")
                + (srow("ok", "Add your other rigs in the start menu under 🏭 Farm. On each rig start the miner with --api-bind 0.0.0.0:4067; "
                              "the Sentinel then asks it every 15 s over your home network. Only inside your home network – never forward port 4067.")
                   if not farm_rigs else srow("ok", "Webhook alerts also report a rig that stops answering or drops to 0 MH/s."))),
                unsafe_allow_html=True)
            if secure_rigs:
                farm_control(rigs)
            f_vals, f_times = recorder.farm_series(hist_secs)
            st.markdown('<div style="height:12px"></div>' + panel("FARM HASHRATE (MH/S)", legend([("MH/s", NEON)]) + (
                svg_chart([("MH/s", NEON, f_vals)], _nice(max(f_vals)), _xl(f_times), w=1300, h=150, nd=1) if f_vals and max(f_vals) > 0
                else srow("ok", "Farm history builds up while the Sentinel runs (one point per minute)."))), unsafe_allow_html=True)
            st.markdown(f'<div class="brandrow">{foot_brand}</div>', unsafe_allow_html=True)

    # ---------- Tab 2: KI & Inference ----------
    with tab2:
        if _open(tab2):
            st.markdown(f'<div class="sec">// {esc(T("YOUR TIER (by VRAM)"))}</div>', unsafe_allow_html=True)
            st.markdown(cards(
                card("GPU", esc(gi[0].replace("NVIDIA GeForce ", "")) if gi else "n/a", "", "chip",
                     f"{gi[1]:.1f} GiB VRAM" if gi else ""),
                card("TIER (BY VRAM)", my_tier[0] if my_tier else "–", "", "target",
                     "Derived from the website's VRAM table. Which tier your miner really runs is determined by the miner flag."),
                card("MODEL", esc(my_tier[2]) if my_tier else "–", "", "brain"),
                card("TIER REWARD", f"{my_tier[4]} %" if my_tier else "–", "", "coins",
                     "Scales the miner share (75 % of the block reward)."),
                card("INFERENCE REQUESTS", str(m["ai_requests"]), "", "pick", "In the log window")), unsafe_allow_html=True)
            st.markdown(html_table(
                ["Tier", "Flag", "Model", "VRAM", "Tier reward", "Minimum price (current)"],
                [[t[0], t[1], t[2], f"{t[3]} GB+", f"{t[4]} %", min_price(t) if fc_active else T("{p} KRX + 0.3 fee", p=f"{t[5]:.2f}")] for t in INFERENCE_TIERS],
                highlight=next((i for i, t in enumerate(INFERENCE_TIERS) if my_tier and t[0] == my_tier[0]), None)),
                unsafe_allow_html=True)
            if fc_active:
                st.caption(T("Source: keryx-node v1.7.0. Minimum price: 1,000 prompt tokens, network fee included, at the live KRX price. The network uses the rate published on chain, so the KRX amount can differ a little."))
            else:
                st.caption(T("Source: keryx-labs.com (as of integration, 2026-12-15)."))
                st.markdown(f'<div class="sec">// {esc(T("TIERS FROM FIRST CONTACT"))}</div>', unsafe_allow_html=True)
                _fc_tier = detect_tier(gi[1], TIERS_FIRST_CONTACT) if gi else None
                st.markdown(html_table(["Tier", "Flag", "Model", "VRAM", "Tier reward"],
                                       [[t[0], t[1], t[2], f"{t[3]} GB+", f"{t[4]} %"] for t in TIERS_FIRST_CONTACT],
                                       highlight=TIERS_FIRST_CONTACT.index(_fc_tier) if _fc_tier else None), unsafe_allow_html=True)
                st.caption(T("Source: keryx-node v1.7.0. The flags are those of the First Contact miner."))
            if ai_rec is not None:
                _last = ai_rec["last"]
                _ago = time.time() - _last if _last else None
                _ago_txt = ("–" if _ago is None else T("{n} min ago", n=f"{_ago / 60:.0f}") if _ago < 3600
                            else T("{n} h ago", n=f"{_ago / 3600:.1f}") if _ago < 172800 else T("{n} days ago", n=f"{_ago / 86400:.0f}"))
                _hrs = ai_rec["hours"]
                _now_h = datetime.now()
                _xl_ai = [(k / 4, (_now_h.replace(minute=0, second=0) - timedelta(hours=24 - 6 * k)).strftime("%H:%M")) for k in range(5)]
                st.markdown(panel("AI REQUESTS (RECORDED)", cards(
                    card("LAST HOUR", str(ai_rec["h1"]), "", "brain"),
                    card("LAST 24 H", str(ai_rec["h24"]), "", "brain"),
                    card("LAST 7 DAYS", str(ai_rec["d7"]), "", "cal"),
                    card("LAST REQUEST", _ago_txt, "", "clock", "Time of the newest completed inference in the miner log")) +
                    ('<div style="height:9px"></div>' + legend([("Requests per hour (24 h)", NEON)]) +
                     svg_chart([("req/h", NEON, _hrs)], _nice_int(max(_hrs)), _xl_ai) if any(_hrs) else
                     srow("ok", "No AI requests recorded in the last 24 hours yet. Every completed inference in the miner log is stored with its time (never its content) while the Sentinel runs."))), unsafe_allow_html=True)
            # timing of each request, measured from the miner log (sentinel/inference_log.py)
            _jobs = recorder.ai_jobs(86400, limit=40)
            st.markdown(f'<div class="sec">// {esc(T("EVERY AI REQUEST, TIMED (24 H)"))}</div>', unsafe_allow_html=True)
            _act = ai_t["active"]
            if _act:
                st.markdown(srow("warn", T("An AI request is on the GPU right now: {s} so far. Mining pauses until it is answered.",
                                           s=fmt_secs(time.time() - (_act["t_start"] or _act["t_seen"])))), unsafe_allow_html=True)
            _st_sub = lambda x: (T("median {a} · fastest {b} · slowest {c}", a=fmt_secs(x["med"]), b=fmt_secs(x["min"]), c=fmt_secs(x["max"]))  # noqa: E731
                                 if x else "")
            _inf24 = ((_api_hr or {}).get("income") or {}).get("inference") if not _hr_pool else None
            _per_req = (_inf24 / ai_t["ok"]) if (_inf24 and ai_t["ok"]) else None
            st.markdown(panel("HOW LONG EACH REQUEST TAKES", cards(
                card("ON THE GPU", fmt_secs(ai_t["gpu"]["avg"]) if ai_t["gpu"] else "–", _st_sub(ai_t["gpu"]), "chip",
                     "Average time the model needed to write the answer (start of the inference until it is complete)"),
                card("WAITING", fmt_secs(ai_t["wait"]["avg"]) if ai_t["wait"] else "–", _st_sub(ai_t["wait"]), "clock",
                     "From the moment the miner saw the request until the GPU started on it (solo mining only)"),
                card("TO THE NETWORK", fmt_secs(ai_t["send"]["avg"]) if ai_t["send"] else "–", _st_sub(ai_t["send"]), "cube",
                     "From the finished answer until the network accepted it (upload and AiResponse transaction, solo mining only)"),
                card("IN TOTAL", fmt_secs(ai_t["total"]["avg"]) if ai_t["total"] else "–", _st_sub(ai_t["total"]), "target",
                     "From the moment the request arrived until the answer was delivered")) +
                '<div style="height:9px"></div>' + cards(
                card("ANSWERED", f'{ai_t["ok"]} <span class="u">/ {ai_t["requests"]}</span>',
                     T("{p} % delivered", p=f'{ai_t["ok"] / ai_t["requests"] * 100:.0f}') if ai_t["requests"] else "", "brain",
                     "Requests whose answer the network accepted, of all requests the miner started on"),
                card("MINING PAUSED FOR AI", fmt_secs(ai_t["gpu_busy_s"]) if ai_t["gpu_busy_s"] else "–",
                     T("{p} % of 24 h", p=f'{ai_t["gpu_busy_pct"]:.2f}'), "pick",
                     "While the GPU answers a request it does not mine. Sum of all inference times in the last 24 h."),
                card("EARNED PER REQUEST", f'{num(_per_req, 3)} <span class="u">KRX</span>' if _per_req else "–",
                     f"≈ {SYM}{num(_per_req * fiat_per_krx, 4)}" if _per_req else "", "coins",
                     "Estimate: inference rewards of the last 24 h (keryx-labs.com) ÷ answered requests of the last 24 h. "
                     "Rewards are counted about 12 h after the request, so this evens out over a few days."),
                card("AUDITS", f'{ai_t["audits_ok"]} <span class="u">/ {ai_t["audits"]}</span>' if ai_t["audits"] else "–", "", "shield",
                     "Audit challenges of the network that your miner answered (solo mining). A missed audit can give a strike."))),
                unsafe_allow_html=True)
            _done = [j for j in reversed(_jobs) if j["kind"] == "request" and j["outcome"] == "ok" and ai_durations(j)["gpu"] is not None][-30:]
            if len(_done) >= 2:
                _gv = [ai_durations(j)["gpu"] for j in _done]
                _tv = [ai_durations(j)["total"] or ai_durations(j)["gpu"] for j in _done]
                st.markdown(legend([("On the GPU (s)", NEON), ("In total (s)", BLUE)]) +
                            svg_chart([("gpu", NEON, _gv), ("total", BLUE, _tv)], _nice_int(max(_tv)),
                                      [(0, T("older")), (1, T("newest"))]), unsafe_allow_html=True)
            if _jobs:
                _out = {"ok": "✅ " + T("delivered"), "failed": "❌ " + T("failed"), "unknown": "⏳ " + T("no reply in the log")}
                _kind = {"request": T("Request"), "audit": T("Audit")}
                st.markdown(html_table(
                    ["Time", "Type", "ID", "Waiting", "On the GPU", "To the network", "In total", "max_tokens", "Result"],
                    [[datetime.fromtimestamp(j["t_start"] or j["t_seen"]).strftime("%d.%m. %H:%M:%S"),
                      _kind.get(j["kind"], j["kind"]) + (" · " + T("pool") if j["mode"] == "pool" else ""),
                      (j["rid"] or "–")[:10], fmt_secs(ai_durations(j)["wait"]), fmt_secs(ai_durations(j)["gpu"]),
                      fmt_secs(ai_durations(j)["send"]), fmt_secs(ai_durations(j)["total"]),
                      str(j["max_tokens"] or "–"), (("✅ " + T("answered")) if j["kind"] == "audit" and j["outcome"] == "ok" else _out.get(j["outcome"], j["outcome"])) + (f' · {j["retries"]}× ' + T("retried") if j["retries"] else "")]
                     for j in _jobs[:15]]), unsafe_allow_html=True)
                st.caption(T("Measured from the miner log while the Sentinel runs: each step is stamped the second its line appears "
                             "(accurate to about 1 s). Only times and the short request ID are stored, never a question or an answer."))
            else:
                st.markdown(srow("ok", "No timed AI request yet. From now on every request your miner answers is timed here: waiting, GPU time, "
                                       "delivery to the network and the total."), unsafe_allow_html=True)

            _g = lambda lvl, t: srow(lvl, t)  # noqa: E731
            if service_panel:
                st.markdown(service_panel, unsafe_allow_html=True)
            st.markdown(panel("GOOD TO KNOW", "".join([
                _g("ok", "Proof-of-model: your GPU must hold a full model in VRAM to win blocks. Your tier is set by your VRAM."),
                _g("ok", "Block reward: 75 % miner, 20 % service bond (locked about 22 h / 792,000 blocks – this is why rewards arrive late), 5 % R&D."),
                _g("warn", T("New payout addresses start on probation: about 14 h at the tier 0 rate ({p} %), whatever your tier.", p=TIER_INFO["T0"][4])),
                _g("warn", "Strikes: failing audits or refusing requests gives strikes. Three strikes suspend payouts for 24 h. "
                           "Strikes do not appear in any log the Sentinel reads."),
                _g("ok", T("Tiers 5–{n} pay more than 100 % from the tier reserve. The bonus shrinks if the reserve runs short.", n=INFERENCE_TIERS[-1][0][1:])),
                *([_g("ok", "Request prices are set in USD and paid in KRX at a rate published on chain. An answer token costs as much as 6 prompt tokens."),
                   _g("ok", "Each request goes to 3 miners of its tier, drawn at random. If none answers in time, 3 more are drawn."),
                   _g("ok", "Every tier reads up to 64k tokens and answers with up to 4,096 tokens.")] if fc_active else
                  [_g("ok", "100 % of transaction fees are burned. Every request costs at least its tier price plus 0.3 KRX network fee.")]),
                _g("ok", "After the first start the miner downloads its model (minutes, up to ~28 GB for the top tier) and shows 0 hash/s while preparing."),
            ])), unsafe_allow_html=True)

            st.markdown(f'<div class="sec">// {esc(T("AI PROVIDERS ONLINE (LIVE)"))}</div>', unsafe_allow_html=True)
            if prov:
                st.markdown(cards(
                    card("MINERS SERVING AI", str(prov["miners"]), "", "chip", "Unique miner identities in the current provider cohort"),
                    card("PROVIDER SLOTS", str(prov["slots"]), "", "cube", "One miner can serve several tiers/models"),
                    card("YOUR TIER", (T("{n} miners", n=prov['tiers'].get(int(my_tier[0][1:]), {}).get('miners', 0)) if my_tier else "–"), "", "target",
                         "Miners currently serving the model of your tier (by VRAM)")), unsafe_allow_html=True)
                st.markdown(html_table(
                    ["Tier", "Model", "Miners", "Provider slots"],
                    [[f"T{k}", v["model"], v["miners"], v["slots"]] for k, v in sorted(prov["tiers"].items())],
                    highlight=next((i for i, k in enumerate(sorted(prov["tiers"])) if my_tier and f"T{k}" == my_tier[0]), None)),
                    unsafe_allow_html=True)
                st.caption(T("Source: keryx-labs.com/api/v1/ai/providers (public, read-only). Refreshed every 60 s. Only counts are shown – no identities or keys."))
            else:
                st.info(T("Provider list not available right now (keryx-labs.com/api/v1/ai/providers did not answer)."))

            st.markdown(f'<div class="sec">// {esc(T("PRICE PER REQUEST (FIXED USD PRICE)" if fc_active else "PRICE DRAFT PER REQUEST (FIXED USD PRICE)"))}</div>', unsafe_allow_html=True)
            st.caption(T("Prices from keryx-node v1.7.0, network fee included, for the prompt alone. Every requested answer token costs as much as 6 prompt tokens and comes on top. The USD prices are fixed, the KRX amount follows from the rate.") if fc_active else
                       T("Draft from the Keryx Discord (2026-12-13), not an official tariff. The mapping of T0–T7 to the website tiers is assumed. Price per request incl. response. The USD prices are fixed, the KRX amount follows from the exchange rate."))
            o = st.columns(2)
            unit = o[0].radio(T("Display"), ["KRX", "USD"] + ([currency] if currency != "USD" else []), horizontal=True, key="inf_unit")
            basis = o[1].radio(T("KRX price"), ["Live", f"Reference (${INFERENCE_REF_KRX_USD})"],
                               horizontal=True, key="inf_price", format_func=lambda v: T("Live") if v == "Live" else T("Reference") + f" (${INFERENCE_REF_KRX_USD})")
            price_inf = price_usd if basis == "Live" else INFERENCE_REF_KRX_USD

            def preis(usd: float) -> str:
                if unit == "USD":
                    return f"${usd:.6f}"
                if unit == currency:
                    return f"{SYM_PLAIN}{usd * fx_rate:.6f}"
                return f"{usd / price_inf:.2f} KRX"

            tiers = list(INFERENCE_USD)
            st.markdown(html_table(
                ["Tier"] + INFERENCE_CONTEXTS,
                [[f"{t} · {TIER_INFO[t][2]}"] + [preis(u) for u in INFERENCE_USD[t]] for t in tiers]),
                unsafe_allow_html=True)

            st.markdown(f'<div class="sec">// {esc(T("COST CALCULATOR"))}</div>', unsafe_allow_html=True)
            r = st.columns(4 if fc_active else 3)
            tier_sel = r[0].selectbox(T("Tier"), tiers, key="inf_tier",
                                      format_func=lambda t: f"{t} · {TIER_INFO[t][2]}")
            ctx_sel = r[1].selectbox(T("Context"), INFERENCE_CONTEXTS, key="inf_ctx")
            n_req = r[2].number_input(T("Requests / day"), min_value=0, value=1000, step=100, key="inf_n")
            n_ans = r[3].number_input(T("Answer tokens"), min_value=0, max_value=ANSWER_TOKENS_MAX, value=1024, step=256, key="inf_ans") if fc_active else 0
            usd_day_inf = request_usd(tier_sel, ctx_sel, n_ans) * n_req
            r = st.columns(3 if currency != "USD" else 2)
            r[0].metric(T("Per day ({c})", c="KRX"), f"{usd_day_inf / price_inf:,.2f}")
            r[1].metric(T("Per day ({c})", c="USD"), f"${usd_day_inf:,.4f}")
            if currency != "USD":
                r[2].metric(T("Per day ({c})", c=currency), f"{SYM_PLAIN}{usd_day_inf * fx_rate:,.4f}")
            st.markdown(f'<div class="brandrow">{foot_brand}</div>', unsafe_allow_html=True)

    # ---------- Tab: keryx-gateway ----------
    with tab_gw:
        if _open(tab_gw):
            st.markdown(f'<div class="sec">// {esc(T("KERYX GATEWAY"))}</div>', unsafe_allow_html=True)
            gwp = gw_status(ai_url, ai_token) if ai_url else None
            if not gwp:
                st.markdown(srow("warn", "No gateway set up yet. The keryx-gateway lets programs, AI agents and the Ask tab use Keryx "
                                         "like any OpenAI model, paid from its own wallet."), unsafe_allow_html=True)
            else:
                _auth = {"ok": ("ok", "API key accepted"), "wrong": ("bad", "API key wrong – check KERYX_GATEWAY_API_KEY"),
                         "missing": ("warn", "Online. Enter the gateway's API key in the start menu to see models and prices."),
                         None: ("ok", "Online")}[gwp["auth"]] if gwp["online"] else ("bad", "Not reachable")
                st.markdown(panel("STATUS", cards(
                    card("GATEWAY", ("ONLINE" if gwp["online"] else "OFFLINE"), esc(gwp["base"]), "shield",
                         "Checked with GET /healthz every 30 s. This costs nothing."),
                    card("RESPONSE TIME", f'{gwp["ping_ms"]:.0f} <span class="u">ms</span>' if gwp["ping_ms"] is not None else "–", "", "clock",
                         "Time for the gateway to answer the health check (not a Keryx request)"),
                    card("MODELS", str(len(gwp["models"])) if gwp["models"] else "–", "", "brain", "Chat models that have miners serving them right now"),
                    card("CHEAPEST", (f'{num(min(x["cost_krx"] for x in gwp["models"] if x["cost_krx"] is not None))} <span class="u">KRX</span>'
                                      if any(x["cost_krx"] is not None for x in gwp["models"]) else "–"), "", "coins",
                         "Lowest price per request among the models the gateway offers")) +
                    '<div style="height:9px"></div>' + srow(_auth[0], _auth[1]) +
                    (srow("bad", esc(gwp["error"]), raw=True) if gwp["error"] and gwp["online"] else "")), unsafe_allow_html=True)
                if not gwp["online"] and gwp["error"]:
                    st.caption(gwp["error"])
                if gwp["models"]:
                    st.markdown(f'<div class="sec">// {esc(T("MODELS AND PRICES (LIVE FROM YOUR GATEWAY)"))}</div>', unsafe_allow_html=True)
                    st.markdown(html_table(
                        ["Model", "Tier", "Name", "Price / request", "≈ " + currency, "Miners serving it"],
                        [[x["id"], f'T{x["tier"]}' if x["tier"] is not None else "–", x["name"] or "–",
                          f'{x["cost_krx"]:,.2f} KRX' if x["cost_krx"] is not None else "–",
                          f'{SYM_PLAIN}{x["cost_krx"] * fiat_per_krx:,.4f}' if x["cost_krx"] is not None else "–",
                          str(x["miners"]) if x["miners"] is not None else "–"] for x in gwp["models"]],
                        highlight=next((i for i, x in enumerate(gwp["models"]) if my_tier and f'T{x["tier"]}' == my_tier[0]), None)),
                        unsafe_allow_html=True)
                    st.caption(T("Prices are set by the network and include the request; the 0.2 KRX change returns to the gateway's wallet. "
                                 "The highlighted row is the tier your GPU can serve – every request sent there is work for miners like you."))

            # the Sentinel's own requests through the gateway (Ask tab)
            _gr = recorder.gw_requests()
            _gs = gw.spend_summary(_gr)
            st.markdown(f'<div class="sec">// {esc(T("YOUR REQUESTS THROUGH THE GATEWAY"))}</div>', unsafe_allow_html=True)
            st.markdown(cards(
                card("TODAY (UTC)", f'{_gs["today_n"]} <span class="u">' + esc(T("requests")) + "</span>", "", "cal",
                     "The gateway's daily limit resets at 00:00 UTC"),
                card("SPENT TODAY", f'{num(_gs["today_krx"])} <span class="u">KRX</span>',
                     (T("{p} % of your daily limit", p=f'{_gs["today_krx"] / ai_daily * 100:.0f}') if ai_daily else
                      f"≈ {SYM}{num(_gs['today_krx'] * fiat_per_krx)}"), "wallet",
                     "Sum of the costs on the receipts of today's answers"),
                card("ANSWER TIME", fmt_secs(_gs["avg_s"]), (T("fastest {a} · slowest {b}", a=fmt_secs(_gs["min_s"]), b=fmt_secs(_gs["max_s"]))
                                                             if _gs["avg_s"] is not None else ""), "clock",
                     "From pressing Ask until the whole answer arrived, average of the last 7 days"),
                card("7 DAYS", f'{_gs["week_ok"]} <span class="u">/ {_gs["week_n"]}</span>', num(_gs["week_krx"]) + " KRX", "brain",
                     "Answered of all requests sent, and what they cost")), unsafe_allow_html=True)
            if ai_daily:
                _pct = min(_gs["today_krx"] / ai_daily, 1.0) * 100
                _col = NEON if _pct < 75 else "#ffb02e" if _pct < 95 else PINK
                st.markdown('<div style="height:10px"></div><div style="font-size:.85rem;opacity:.85;margin-bottom:4px">'
                            + esc(T("{a} of {b} KRX daily limit used by the Sentinel today", a=num(_gs["today_krx"]), b=num(ai_daily))) + "</div>"
                            f'<div style="height:8px;border-radius:4px;background:rgba(61,255,95,.12);overflow:hidden">'
                            f'<div style="width:{_pct:.1f}%;height:100%;background:{_col};box-shadow:0 0 8px {_col}"></div></div>'
                            '<div style="height:12px"></div>', unsafe_allow_html=True)
            if _gr:
                st.markdown(html_table(
                    ["Time", "Tier", "Answer time", "Cost", "Result"],
                    [[datetime.fromtimestamp(r["ts"]).strftime("%d.%m. %H:%M:%S"), r["tier"] or "–", fmt_secs(r["secs"]),
                      f'{r["cost_sompi"] / 1e8:,.4f} KRX' if r["cost_sompi"] is not None else "–",
                      "✅" if r["ok"] else f'❌ HTTP {r["code"]}' if r["code"] else "❌"] for r in _gr[:10]]), unsafe_allow_html=True)
                st.caption(T("Only time, tier, answer time and cost are stored – never the question or the answer."))

            with st.expander("🛠️ " + T("Set up the keryx-gateway (5 minutes)"), expanded=not ai_url):
                st.markdown(T(
                    "1. Download the package for your system from [github.com/Keryx-Labs/keryx-gateway/releases]"
                    "(https://github.com/Keryx-Labs/keryx-gateway/releases) and check it against `SHA256SUMS`.\n"
                    "2. Create its wallet: `keryx-agent init`. It prints an address – send a few KRX to it. "
                    "Keep the wallet folder private and backed up.\n"
                    "3. Start it with a token of your choice and spending limits, e.g. 5 KRX per request and 50 KRX per day:\n"
                    "   `KERYX_GATEWAY_API_KEY=…  KERYX_GATEWAY_MAX_COST_SOMPI=500000000  KERYX_GATEWAY_DAILY_LIMIT_SOMPI=5000000000  keryx-gateway`\n"
                    "4. In the start menu under 🧠 AI gateway enter `http://127.0.0.1:8788`, the token and the daily limit (50).\n"
                    "5. Any OpenAI app or AI agent can now use `http://127.0.0.1:8788/v1` as its base URL with the token as API key."))
                st.caption(T("The gateway only listens on this PC. The Sentinel never sees its wallet key; it only reads /healthz and /v1/models, "
                             "which cost nothing. Paid requests are only sent when you press Ask."))
            st.info(T("The x402 gateway (Base/Solana) will be shown here later."))
            st.markdown(f'<div class="brandrow">{foot_brand}</div>', unsafe_allow_html=True)

    # ---------- Tab: Ask Keryx AI ----------
    with tab_ask:
        if _open(tab_ask):
            st.markdown(f'<div class="sec">// {esc(T("ASK KERYX AI"))}</div>', unsafe_allow_html=True)
            if not ai_url:
                st.info(T("Every Keryx AI answer is a paid request signed with a wallet key. The Sentinel never handles private keys, so it uses the official keryx-gateway, which keeps its own wallet on your PC: 1) download keryx-gateway from github.com/Keryx-Labs/keryx-gateway/releases, 2) create and fund its wallet (keryx-agent init) and start keryx-gateway, 3) enter http://127.0.0.1:8788 and the gateway's API key in the start menu (🧠 AI gateway). Live providers and prices are in the “AI & INFERENCE” tab."))
            with st.form("ask_form", clear_on_submit=False):
                c = st.columns(2)
                _chat_tiers = [t for t in INFERENCE_USD if ai_fmt != "OpenAI-compatible" or t not in decision_tiers()]   # these only answer typed decisions
                ask_tier = c[0].selectbox(T("Tier"), _chat_tiers, key="ask_tier",
                                          format_func=lambda t: f"{t} · {TIER_INFO[t][2]}")
                ask_ctx = c[1].selectbox(T("Context"), INFERENCE_CONTEXTS, key="ask_ctx")
                question = st.text_area(T("Your question"), key="ask_q", height=110,
                                        placeholder=T("Ask the Keryx AI anything…"))
                _ans = re.search(r'"max_tokens"\s*:\s*(\d+)', ai_body)   # the answer length the request asks for
                ask_usd = request_usd(ask_tier, ask_ctx, int(_ans.group(1)) if _ans else 1024)
                st.caption(T("Estimated price per request:") + f" {ask_usd / price_usd:,.2f} KRX · {SYM_MD if currency == 'USD' else chr(92) + '$'}{ask_usd:.4f}"
                           + (f" · {SYM_MD}{ask_usd * fx_rate:.4f}" if currency != "USD" else "")
                           + ("" if fc_active else " (" + T("draft price list, not an official tariff") + ")"))
                go = st.form_submit_button(T("Ask"), disabled=not ai_url)
            hist_ai = st.session_state.setdefault("ask_hist", [])
            if go and question.strip():
                with st.spinner(T("Waiting for the answer…")):
                    res = ask_ai(ai_url_call, ai_token, ai_body, question.strip(), ask_tier, ask_ctx)
                _rc = res.get("receipt") or {}
                recorder.gw_record(ask_tier, res.get("secs"), _rc.get("cost_sompi") if isinstance(_rc.get("cost_sompi"), (int, float)) else None,
                                   not res.get("error"), res.get("code"))
                hist_ai.insert(0, {"q": question.strip(), "tier": ask_tier, "t": datetime.now(), **res})
                del hist_ai[20:]
            elif go:
                st.warning(T("Please enter a question."))
            for h in hist_ai:
                with st.container(border=True):
                    st.caption(f"{h['t']:%H:%M:%S} · {h['tier']}" + (" · " + T("answer in {s}", s=fmt_secs(h["secs"])) if h.get("secs") is not None else ""))
                    st.markdown("**" + md_safe(h["q"]) + "**")
                    if h.get("error"):
                        st.error(h["error"])
                    else:
                        st.markdown(h["answer"])
                        _r = h.get("receipt")
                        if _r:
                            st.caption(" · ".join(x for x in [
                                T("Cost: {v} KRX", v=f'{_r["cost_sompi"] / 1e8:,.4f}') if isinstance(_r.get("cost_sompi"), (int, float)) else "",
                                f'{_r.get("network", "")}',
                                T("Request transaction: {tx}", tx=_r["request_transaction_id"]) if _r.get("request_transaction_id") else "",
                                T("Block: {b}", b=_r["accepting_block"]) if _r.get("accepting_block") else ""] if x))
                        if h.get("sources"):
                            st.markdown("**" + T("Sources") + "**\n\n" + "\n".join(
                                (f"{i}. [{md_safe(t)[:120]}]({u})" if u else f"{i}. {md_safe(t)[:160]}")
                                for i, (t, u) in enumerate(h["sources"], 1)))
                        else:
                            st.caption(T("The gateway returned no sources."))
            st.markdown(f'<div class="brandrow">{foot_brand}</div>', unsafe_allow_html=True)

    # ---------- Tab 3: Settings & Info ----------
    with tab3:
        if _open(tab3):
            _ic = {"bad": "bad", "warn": "warn", "info": "ok"}
            diag_panel = panel("DIAGNOSIS", (
                "".join(srow(_ic[lvl], f"{t} – {d}") for lvl, t, d in findings)
                if findings else srow("ok", "No problems found – everything looks normal.")))
            st.markdown(diag_panel, unsafe_allow_html=True)
            dq = st.text_input(T("Question for the diagnosis AI (optional)"), key="diag_q", on_change=_egg_command,
                               placeholder=T("e.g. Why is my hashrate lower than yesterday? Was last night stable?"))
            st.caption(T("Optional. Needs a local model: run setup-ai.bat (Windows) or setup-ai.sh (Linux) once, or install Ollama yourself."))
            _llm_up = llm_reachable(llm_url)
            if not _llm_up:
                st.caption("⚪ " + T("No AI endpoint reachable right now – start Ollama (or run setup-ai) to enable the button."))
            if st.button("🩺 " + T("Explain with AI"), disabled=not _llm_up, help=T("Sends the anonymized facts above to the endpoint set in the start menu (default: local Ollama).")):
                with st.spinner(T("Asking {m}… (can take a minute on a CPU)", m=llm_model)):
                    st.session_state["diag_ai"] = {"t": datetime.now(), "model": llm_model,
                                                   **llm_explain(llm_url, llm_model, llm_token,
                                                                 facts_text(facts, findings, [wallet_address.split(":")[-1] if wallet_address else ""]), dq)}
            _d = st.session_state.get("diag_ai")
            if _d:
                with st.container(border=True):
                    st.caption(f"{_d['t']:%H:%M:%S} · {_d['model']} · " + T("AI-generated, may be wrong"))
                    if _d.get("error"):
                        st.error(_d["error"])
                    else:
                        st.markdown(_d["answer"].replace("$", "\\$").replace("![", "["))
            goal_txt = num(goal_coins, 0)
            prog = min(total_coins / goal_coins, 1.0) if goal_coins else 0.0
            prognose = panel("FORECAST &amp; MILESTONE", cards(
                card("KRX / DAY", num(krx_day), "", "coins"),
                card("BLOCKS / DAY", num(blocks_per_day, 1), "", "cube"),
                card("TOTAL BALANCE", f"{SYM}{num(total_fiat)}", f"{num(total_coins)} KRX", "wallet"),
                card(T("TIME TO {n} KRX", n=goal_txt), "–" if days_to_goal is None else T("{n} days", n=num(days_to_goal, 1)),
                     T("{p} % reached", p=num(prog * 100, 1)), "target"))
                + f'<div class="bar"><i style="width:{prog * 100:.1f}%"></i></div>')
            netz = panel("NETWORK DETAILS", cards(
                card("BLOCKS / SEC.", num(net["bps"], 1) if net["bps"] else "–", "", "clock"),
                card("NETWORK HASHRATE (≈)",
                     f"{num(diff_val * 2 * net['bps'] / 1e6, 0)} MH/s" if diff_val and net["bps"] else "–", "", "gauge",
                     "Rough estimate: difficulty × 2 × blocks/sec. (Kaspa formula, unverified for Keryx). Compare with keryx-labs.com/stats."),
                (card("POOL PAID OUT", (f'{num(pool["paid"])} KRX' if pool and pool["paid"] is not None else "–"), "", "coins",
                      "Paid out so far (per pool API)")
                 if pool_mode else
                 card("OWN BLOCKS (SINCE START)", str(net["own_blocks"]) if net["pubkey_ok"] else "n/a",
                      T("{n} s ago", n=f"{net['own_age']:.0f}") if net["own_age"] is not None else "", "pick",
                      "Blocks in the stream whose coinbase payload contains your address."))))

            def state(ok, warn=False):
                return "ok" if ok else ("warn" if warn else "bad")

            quellen = panel("DATA SOURCES", "".join([
                srow(state(bool(miner_log_file)), T("Miner log: {p}", p=miner_log_file) if miner_log_file
                     else T("Miner log not found (set the path via the KERYX_MINER_LOG environment variable)")),
                (srow(state(bool(node_log_file)), T("Node log: {p}", p=node_log_file) if node_log_file
                      else T("Node log not found (set the path via the KERYX_NODE_LOG environment variable)")) if own_node else ""),
                srow(state(price_live, True), T("KRX price live ({src}): {v} USD", src=price_src, v=f"{price_usd:.6f}") + (f" ({price_chg:+.2f} % / 24 h)" if price_chg is not None else "") if price_live
                     else T("KRX price unavailable – last/default value {v} USD", v=f"{price_usd:.6f}")),
                srow(state(fx_live, True), T("{c} per USD live: {v}", c=currency, v=f"{fx_rate:.4f}") if fx_live
                     else T("Exchange rate unavailable – last/default value {v}", v=f"{fx_rate:.4f}")),
                srow(state(bool(gpu), True), T("GPU sensors: {n} card(s) ({v})", n=len(gpus), v=", ".join(sorted({g["vendor"] for g in gpus}))) if gpu
                     else T("No GPU sensors (NVIDIA driver, or AMD under Linux, needed)")),
                srow(state(api_wallet is not None, True), T("Wallet balance via API – {i}", i=tr_info(wallet_info)) if api_wallet is not None
                     else T("Wallet API failed (source now: {s}): {i}", s=T(wallet_src), i=tr_info(wallet_info))),
                (srow(state(nd["fresh"], True), T("Node wRPC connected ({u}) – {i}", u=nd["url"], i=nd['sub_info']) if nd["fresh"]
                      else T("Node wRPC unavailable ({u}): {e}", u=nd["url"], e=tr_info(nd['error']) or T('no response to getBlockDagInfo'))
                           + (" | " + T("last response:") + f" {nd['last_raw']}" if nd["connected"] and nd["last_raw"] else ""))
                 if own_node else srow("ok", T("No own node – network data comes from the keryx-labs.com live stream"))),
                (srow("warn", T("Node balance: {e} (node started with UTXO index?)", e=nd['balance_error']))
                 if nd["connected"] and nd["balance"] is None and nd["balance_error"] else ""),
                *[srow("warn" if r["newer"] else state(bool(r["rel"] and r["local"]), True),
                       f'{r["name"]}: {T("local")} {r["local"] or T("unknown (set {v})", v="KERYX_" + r["name"].upper() + "_VERSION")}'
                       f' · GitHub {(T("check off") if r["rel"].get("off") else r["rel"]["tag"] or T("no release yet")) if r["rel"] else T("unavailable")} ({r["repo"]})'
                       + (" → " + T("update available") if r["newer"] else "")) for r in radar if own_node or r["name"] != "Node"],
                srow("ok", f'Info: {esc(T("original miner"))} <a href="https://github.com/{UPSTREAM_MINER_REPO}" target="_blank" rel="noopener">{UPSTREAM_MINER_REPO}</a>'
                           f' · {esc(T("Fork releases"))} <a href="https://github.com/{MINER_REPO}/releases" target="_blank" rel="noopener">{MINER_REPO}</a>', raw=True),
                srow(state(prov is not None, True), T("AI providers: {m} miners / {s} slots (keryx-labs.com)", m=prov['miners'], s=prov['slots'])
                     if prov else T("AI providers: keryx-labs.com/api/v1/ai/providers did not answer")),
                srow("ok", esc(T('Price data')) + ': <a href="https://coinpaprika.com/coin/krx-keryx" target="_blank" rel="noopener">Powered by CoinPaprika</a>', raw=True),
                srow(state(not recorder.error, True), T("History: {p}", p=DB_FILE) if not recorder.error else T("History database error: {e}", e=recorder.error)),
                *([srow(state(pool is not None, True), T("Pool API: {i}", i=tr_info(pool_info)))] if pool_mode else []),
                srow(state(net["connected"], True), T("Live stream connected") if net["connected"]
                     else T("Live stream not connected") + (': ' + tr_info(net['error']) if net['error'] else ' (' + T("waiting for data") + ')')),
                f'<div class="srow" style="color:#8fb59a">{esc(T("Last update: {t}", t=f"{now:%H:%M:%S}"))} · '
                f'{esc(T("Settings (wallet address, goal, reward) are in the start menu (button at the bottom left)."))}</div>',
            ]))
            def pr(a, b):
                return f"{a}/{b}" if a is not None and b else "–"
            node_panel = panel("NODE (FROM THE NODE LOG)", (
                cards(card("PEERS OUTBOUND", pr(nl["out_peers"], nl["out_max"]), "", "gauge", "Connections your node opens"),
                      card("PEERS INBOUND", pr(nl["in_peers"], nl["in_max"]), "", "gauge",
                           "0 = port 22111 not reachable from outside (no problem for mining, but it helps the network)"),
                      card("BLOCKS / SEC.", num(nl["blocks_s"], 1) if nl["blocks_s"] else "–", "", "cube", "Processed, average of the last 10 s"),
                      card("TX / BLOCK (TPB)", num(nl["tpb"], 2) if nl["tpb"] else "–", "", "clock"))
                + '<div style="height:9px"></div>' +
                cards(card("LAST BLOCK", T("{n} s ago", n=f'{nl["last_block_age"]:.0f}') if nl["last_block_age"] is not None else "–", "", "clock",
                           "Time since the last 'Accepted' line in the log. If it rises above 30 s, the node is stuck."),
                      card("ORPHANS (LOG WINDOW)", str(nl["orphans"]), "", "cube", "Briefly orphaned blocks, normal in small numbers"),
                      card("ADDRESSES / BANNED", f'{nl["addresses"] if nl["addresses"] is not None else "–"} / {nl["banned"] if nl["banned"] is not None else "–"}',
                           "", "chip", "Known peer addresses / banned peers"),
                      card("NETWORK ERRORS", str(nl["net_errors"]), "", "bolt", "Connection drops in the log window, a few are normal"))
            ) if nl["ok"] else srow("warn", "Node log not found – set the path via the KERYX_NODE_LOG environment variable."))

            def wsub(w):
                if not w:
                    return ""
                return (f"≈ {SYM}{num(abs(w['change']) * fiat_per_krx)}" if w["full"]
                        else T("since {t}", t=f"{datetime.fromtimestamp(w['since']):%d.%m. %H:%M}"))
            wb = recorder.balance_series(wallet_address, 7 * 86400)
            wb_chart = ""
            if wb:
                _vals = [v for _, v in wb]
                _lo, _hi = min(_vals), max(_vals)
                _pad = max((_hi - _lo) * 0.1, 1.0)
                _lo, _hi = max(_lo - _pad, 0.0), _hi + _pad
                _lab = [(k / 4, wb[round(k / 4 * (len(wb) - 1))][0].strftime("%d.%m. %H:%M")) for k in range(5)]
                wb_chart = ('<div style="height:10px"></div>' + legend([("Balance (KRX), last 7 days", NEON)])
                            + svg_chart([("KRX", NEON, _vals)], _hi, _lab, ymin=_lo, nd=0))
            wallet_hist = panel("WALLET HISTORY (REAL, MEASURED)", (
                cards(card("CHANGE 24 H", f"{w24['change']:+,.2f} <span class=\"u\">KRX</span>" if w24 else "–", wsub(w24), "wallet",
                           "Balance now minus balance 24 h ago (or since tracking started)"),
                      card("RECEIVED 24 H", f"{num(w24['received'])} <span class=\"u\">KRX</span>" if w24 else "–", "", "coins",
                           "Sum of all balance increases. Includes incoming transfers, not only mining rewards."),
                      card("CHANGE 7 D", f"{w7['change']:+,.2f} <span class=\"u\">KRX</span>" if w7 else "–", wsub(w7), "wallet"),
                      card("ESTIMATE / DAY", f"{num(krx_day)} <span class=\"u\">KRX</span>", "", "cal",
                           "The forecast from your hashrate, for comparison with the measured change"))
                + wb_chart
                + '<div class="srow" style="color:#8fb59a">' + esc(T("Measured from the wallet balance, stored locally every time it changes. Rewards may arrive late (bond/escrow release), so short periods can look off. Spending or sending coins lowers the change.")) + '</div>')
                if w7 or w24 else
                srow("ok", "No balance history yet. It builds up while Streamlit runs and the node or wallet API reports your balance."))
            # projection from the MEASURED balance change (not from the hashrate estimate)
            _days = (time.time() - w7["since"]) / 86400 if w7 else 0
            if w7 and _days >= 1 and w7["change"] > 0:
                _per_day = w7["change"] / _days
                _left = max(goal_coins - total_coins, 0)
                _d_left = _left / _per_day if _per_day > 0 else None
                _eta = "–" if _d_left is None else (T("{n} days", n=num(_d_left, 1)) if _d_left < 365 else T("{n} years", n=num(_d_left / 365, 1)))
                _vs = T("{p} % vs. estimate", p=f"{(_per_day / krx_day - 1) * 100:+.0f}") if krx_day > 0 else ""
                proj_cards = cards(
                    card("MEASURED / DAY", f"{num(_per_day)} <span class=\"u\">KRX</span>", T("over {n} days", n=num(_days, 1)), "coins",
                         "Balance change per day since tracking started (max. 7 days). Spending lowers it."),
                    card("≈ 30 DAYS", f"{num(_per_day * 30, 0)} <span class=\"u\">KRX</span>", f"≈ {SYM}{num(_per_day * 30 * fiat_per_krx, 0)}", "cal",
                         "Projection if the rate stays the same. Not a promise: difficulty, price and your uptime change."),
                    card("TIME TO GOAL", _eta, T("{n} KRX goal", n=num(goal_coins, 0)), "target", "Based on the measured rate"),
                    card("MEASURED vs ESTIMATE", _vs or "–", T("estimate {n} KRX/day", n=num(krx_day)), "gauge",
                         "Compares real earnings with the forecast from your hashrate"))
            else:
                proj_cards = srow("ok", "Projection from measured earnings needs at least 1 day of wallet history with a positive change.")
            _tr_row = ""
            if _tr["mhs_pct"] is not None or _tr["temp_delta"] is not None:
                _tr_row = cards(
                    card("HASHRATE TREND", f"{_tr['mhs_pct']:+.1f} %" if _tr["mhs_pct"] is not None else "–", "per 24 h", "pick",
                         "Straight line through the last 24 h (only while the miner reports a hashrate)"),
                    card("GPU TEMP TREND", f"{_tr['temp_delta']:+.1f} °C" if _tr["temp_delta"] is not None else "–", "per 24 h", "thermo",
                         "Straight line through the last 24 h"))
            else:
                _tr_row = srow("ok", "Trends need at least 6 hours of recorded history.")
            trend_panel = panel("TRENDS & PROJECTION (MEASURED)", proj_cards + '<div style="height:9px"></div>' + _tr_row)
            st.markdown(f'<div class="layout">{prognose}{netz}</div><div style="height:12px"></div>{wallet_hist}'
                                            f'<div style="height:12px"></div>{trend_panel}'
                        f'<div style="height:12px"></div>{node_panel}'
                        f'<div style="height:12px"></div>{quellen}', unsafe_allow_html=True)
            st.markdown(f'<div class="sec">// {esc(T("HELP & SUPPORT"))}</div>', unsafe_allow_html=True)
            _sup = st.columns([1, 2])
            _sup[0].link_button("🐞 " + T("Report a problem on GitHub"), issue_url(findings=findings, extra={
                "Mining mode": mode, "Miner": f"{'official' if official_miner else 'fork'} {miner_ver or '?'}",
                "Miner API": "answers" if mapi else "off / no answer", "GPUs": f"{len(gpus)} ({', '.join(sorted({g['vendor'] for g in gpus})) or 'no sensors'})",
                "Node wRPC": "connected" if nd["fresh"] else "not connected", "Live stream": "connected" if net["connected"] else "not connected",
                "Farm rigs": len(farm_rigs)}))
            _sup[1].markdown(T("The issue opens with version, system info and the diagnosis above filled in (anonymized). "
                               "You see everything before you send it. Developer: **RaRan88** · Discord: **{name}**", name=DEV_DISCORD))
            st.markdown(f'<div class="brandrow">{foot_brand}</div>', unsafe_allow_html=True)



if not load_state().get("privacy_ack"):   # one-time privacy notice on the first start
    with st.container(border=True):
        st.markdown("**🔒 " + T("Privacy in short:") + "** " + T("Keryx Node Sentinel runs on your computer – no account, no telemetry, no private keys. It looks up the KRX price, Keryx network data, your wallet balance (sends your wallet address to keryx-labs.com) and new releases on GitHub. You can switch each of these off in the start menu (button at the bottom left). Details: PRIVACY.md in the program folder."))
        if st.button(T("Got it")):
            save_state(privacy_ack=True)
            st.rerun()

st.fragment(run_every=refresh_sek)(dashboard)()   # interval from the start menu

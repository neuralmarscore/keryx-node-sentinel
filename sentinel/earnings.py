# Keryx Node Sentinel – Copyright (c) 2026 RaRan88 – MIT License (see LICENSE)
"""The EARNINGS & POOLS tab: earnings calculator with tier and holder reward, and the pool list with ping and fee."""
import time

from sentinel.core import *  # noqa: F401,F403
from sentinel.ui import *  # noqa: F401,F403
from sentinel import calc, pools
from sentinel.hardware import detect_tier


def _pool_name(pid):
    return pools.BY_ID[pid]["name"] if pid in pools.BY_ID else T("Other pool (enter yourself)")


def first_contact_match(tier, holder, vram_gib=None, ratio=None):
    """(tier row, holder %) that the same rig and wallet get with the First Contact tables. vram_gib and ratio only if they
    are known for exactly this tier and bracket."""
    new = detect_tier(vram_gib, TIERS_FIRST_CONTACT) if vram_gib else None
    new = new or next((t for t in reversed(TIERS_FIRST_CONTACT) if t[3] <= TIER_INFO[tier][3]), TIERS_FIRST_CONTACT[0])
    if ratio is None:   # only the bracket is known: count with its lower end
        ratio = next(need for need, pct, _ in HOLDER_LADDER if pct >= holder)
    return new, next(pct for need, pct, _ in reversed(LADDER_FIRST_CONTACT) if ratio >= need)


def _after_first_contact(c, tier, holder, total_now, sp, est) -> None:
    """Preview while the old values still count: the same rig and wallet with the First Contact tables."""
    new, h_new = first_contact_match(tier, holder, c.get("vram_gib") if tier == c["tier"] else None,
                                     c.get("holder_ratio") if holder == c["holder_pct"] else None)
    x = est(new[4], h_new)
    st.markdown(f'<div class="sec">// {esc(T("AFTER FIRST CONTACT"))}</div>', unsafe_allow_html=True)
    st.markdown(html_table(["", "Tier", "Tier reward", "Holder bracket", "KRX / day", "Value / month"], [
        [T("Now"), f"{tier} · {TIER_INFO[tier][2]}", f"{TIER_INFO[tier][4]} %", f"{holder} %", num(total_now, 2),
         f"{sp}{num(total_now * c['fiat_per_krx'] * 30)}"],
        [T("From First Contact"), f"{new[0]} · {new[2]}", f"{new[4]} %", f"{h_new} %", num(x["total"], 2),
         f"{sp}{num(x['fiat'] * 30)}"]], highlight=1), unsafe_allow_html=True)
    st.caption(T("Same hashrate and the same KRX held, so this shows only the new tier rewards and holder brackets. The new model can "
                 "change your hashrate, and the network hashrate will change too. In a pool the pool's bracket counts."))


def render(c: dict) -> None:
    """c: live values from the dashboard (my_mhs, net_mhs, bps, tier, holder_pct, mode, pool_fee, pool_id,
    pool_server, fiat_per_krx, sym, watts, kwh_price, inference_day, save_state)."""
    sym = c["sym"]
    sp = c.get("sym_plain", sym)   # tables escape by themselves
    st.markdown(f'<div class="sec">// {esc(T("EARNINGS CALCULATOR"))}</div>', unsafe_allow_html=True)
    st.caption(T("Counts what simple calculators leave out: your AI tier reward, the holder reward bracket, the service bond "
                 "(escrow) that comes back after about 22 h, and the pool fee. Change any value to see what if."))
    if st.button("↻ " + T("Fill in my live values again"), key="calc_reset"):
        for k in ("calc_mhs", "calc_tier", "calc_holder", "calc_mode", "calc_fee", "calc_net", "calc_subsidy", "calc_inf"):
            st.session_state.pop(k, None)
    tiers = [t[0] for t in INFERENCE_TIERS]
    brackets = sorted({b[1] for b in HOLDER_LADDER}, reverse=True)
    r1 = st.columns(4)
    mhs = r1[0].number_input(T("Your hashrate (MH/s)"), min_value=0.0, step=1.0, format="%.3f", key="calc_mhs",
                             value=float(round(c["my_mhs"] or 0.0, 3)),
                             help=T("Filled in with your live hashrate. Change it to see what another card would earn."))
    tier = r1[1].selectbox(T("AI tier"), tiers, key="calc_tier",
                           index=tiers.index(c["tier"]) if c["tier"] in tiers else 2,
                           format_func=lambda t: f"{t} · {TIER_INFO[t][2]} · {TIER_INFO[t][4]} %",
                           help=T("Your tier reward scales the miner cut. Filled in from your VRAM."))
    _hp = max([b for b in brackets if b <= (c["holder_pct"] or 0) + 1e-9] or [brackets[-1]])
    holder = r1[2].selectbox(T("Holder bracket"), brackets, key="calc_holder", index=brackets.index(_hp),
                             format_func=lambda p: f"{p} %",
                             help=T("Share of the miner cut you keep, set by how many KRX you hold compared with what you mine per day "
                                    "({n}× = 100 %). In a pool the bracket of the pool's address counts.", n=HOLDER_LADDER[-1][0]))
    is_pool = r1[3].radio(T("Mining mode"), ["Solo", "Pool"], index=1 if c["mode"] == "Pool" else 0, key="calc_mode",
                          horizontal=True, format_func=T) == "Pool"
    r2 = st.columns(4)
    fee = r2[0].number_input(T("Pool fee (%)"), 0.0, 100.0, float(c["pool_fee"] or 0.0), 0.1, key="calc_fee",
                             disabled=not is_pool)
    net_mhs = r2[1].number_input(T("Network hashrate (MH/s)"), min_value=0.0, step=1000.0, format="%.0f", key="calc_net",
                                 value=float(round(c["net_mhs"] or 0.0)),
                                 help=T("Live from the network. More miners on the network mean less for each one."))
    subsidy = r2[2].number_input(T("Block subsidy (KRX)"), min_value=0.0, step=0.1, format="%.4f", key="calc_subsidy",
                                 value=float(c.get("subsidy") or calc.SUBSIDY_DEFAULT),
                                 help=T("5.4 KRX per block in year 1 (until May 2027), then it slowly gets smaller (keryx-labs.com/emission)."))
    inference = r2[3].number_input(T("AI inference (KRX / day)"), min_value=0.0, step=1.0, key="calc_inf",
                                   value=float(round(c["inference_day"] or 0.0, 2)),
                                   help=T("Extra rewards for answering AI requests. Filled in from keryx-labs.com when known."))
    escrow = st.checkbox(T("Count the service bond (20 %) that comes back after about 22 h"), value=True, key="calc_escrow",
                         help=T("The escrow is paid back if your miner has no strikes. Switch off to see only the instant part."))
    if not mhs:
        st.info(T("No live hashrate yet. Enter one above (for example from your miner's window) to see the numbers."))
    tier_pct = TIER_INFO[tier][4]
    e = calc.estimate(mhs, net_mhs, tier_pct, holder, subsidy, c["bps"] or calc.BPS_DEFAULT,
                      fee if is_pool else 0.0, escrow, inference, c["fiat_per_krx"], c["watts"], c["kwh_price"])
    fpk = c["fiat_per_krx"]
    out = [card("PER DAY", f'{num(e["total"])} <span class="u">KRX</span>', f"≈ {sym}{num(e['fiat'])}", "coins",
                "Expected value. Real days vary a lot because blocks come by luck."),
           card("PER WEEK", f'{num(e["total"] * 7, 1)} <span class="u">KRX</span>', f"≈ {sym}{num(e['fiat'] * 7)}", "cube"),
           card("PER MONTH", f'{num(e["total"] * 30, 0)} <span class="u">KRX</span>', f"≈ {sym}{num(e['fiat'] * 30)}", "wallet"),
           card("YOU KEEP", f'{e["effective"]:.0f} %', T("of the block subsidy"), "target",
                "Share of the whole block subsidy of your blocks that reaches you after tier, bracket, escrow and fee.")]
    if e["power"]:
        out.append(card("NET / DAY", f"{'-' if e['net'] < 0 else ''}{sym}{num(abs(e['net']))}",
                        T("power {v}", v=f"{sym}{num(e['power'])}"), "bolt", "Estimated earnings per day minus GPU power cost."))
    st.markdown(cards(*out), unsafe_allow_html=True)

    def row(label, v):
        return [T(label), num(v, 3), num(v * 30, 1), ("-" if v < 0 else "") + f"{sp}{num(abs(v) * fpk * 30)}"]
    rows = [row("Your blocks (whole subsidy)", e["gross"]),
            row("Miner cut you keep (75 % × tier × bracket)", e["miner"]),
            row("Service bond back (20 %)", e["escrow"]),
            row("Burned (tier and bracket below 100 %)", -e["burned"]),
            row("Research & development (5 %)", -e["dev"])]
    if is_pool:
        rows.append(row("Pool fee", -e["fee"]))
    if e["inference"]:
        rows.append(row("AI inference", e["inference"]))
    rows.append(row("You get", e["total"]))
    st.markdown(html_table(["Where the KRX go", "KRX / day", "KRX / month", "Value / month"], rows, highlight=len(rows) - 1),
                unsafe_allow_html=True)
    notes = [T("≈ {b} blocks per day, {p} % of the network.", b=num(e["blocks"], 1), p=num(e["share"] * 100, 4))]
    t0_pct = TIER_INFO["T0"][4]
    if tier_pct > t0_pct:
        notes.append(T("A new payout address starts with about 14 h probation at the T0 rate: about {k} KRX less once.",
                       k=num(calc.probation_loss(e["blocks"], tier_pct, holder, t0_pct, subsidy) * (1 - (fee if is_pool else 0) / 100), 1)))
    if tier_pct > 100:
        notes.append(T("T5–{t} get their bonus from the tier reserve. If the reserve runs short, the bonus shrinks.", t=tiers[-1]))
    st.caption(" ".join(notes))
    if not first_contact_active():
        _after_first_contact(c, tier, holder, e["total"], sp, lambda t_pct, h_pct: calc.estimate(
            mhs, net_mhs, t_pct, h_pct, subsidy, c["bps"] or calc.BPS_DEFAULT, fee if is_pool else 0.0, escrow, inference, fpk))

    lk = c.get("luck")
    if lk and lk.get("received") is not None and lk["expected"] > 0:
        days = lk["secs"] / 86400
        ratio = lk["received"] / lk["expected"] * 100
        st.markdown(f'<div class="sec">// {esc(T("EXPECTED VS. RECEIVED"))}</div>', unsafe_allow_html=True)
        st.markdown(cards(
            card("EXPECTED", f'{num(lk["expected"], 1)} <span class="u">KRX</span>', T("last {d} days", d=num(days, 1)), "target",
                 "What the calculator expected for your hashrate in this time (saved every 5 minutes)."),
            card("RECEIVED", f'{num(lk["received"], 1)} <span class="u">KRX</span>', T("wallet increases"), "wallet",
                 "Everything that came into your wallet in this time, transfers included."),
            card("LUCK", f"{ratio:.0f} %", T("100 % = as expected"), "gauge",
                 "Received divided by expected. Over a few days luck evens out; far below 100 % for a week can mean a problem.")),
            unsafe_allow_html=True)
        st.markdown("<div style=\"height:8px\"></div>", unsafe_allow_html=True)
        st.caption(T("The service bond comes back about 22 h later, so the first day always looks low. Transfers into the wallet count as received."))

    st.markdown(f'<div class="sec">// {esc(T("EVERY TIER AT YOUR HASHRATE"))}</div>', unsafe_allow_html=True)
    trows = []
    for t in INFERENCE_TIERS:
        x = calc.estimate(mhs, net_mhs, t[4], holder, subsidy, c["bps"] or calc.BPS_DEFAULT, fee if is_pool else 0.0, escrow,
                          inference, fpk)
        trows.append([t[0], t[2], f"{t[3]} GB+", f"{t[4]} %", num(x["total"], 2), f"{sp}{num(x['fiat'] * 30)}"])
    st.markdown(html_table(["Tier", "Model", "VRAM", "Tier reward", "KRX / day", "Value / month"], trows,
                           highlight=tiers.index(tier)), unsafe_allow_html=True)
    st.caption(T("Same hashrate for every tier, so this only shows the effect of the tier reward. Bigger models can change the hashrate."))

    # ---------- pools ----------
    st.markdown(f'<div class="sec">// {esc(T("KRX POOLS"))}</div>', unsafe_allow_html=True)
    st.caption(T("Known Keryx pools with fee and payout. \"Test pools\" measures how fast each server answers from this PC "
                 "(a plain connection, nothing is sent). Fees and addresses can change, the pool website is always right."))
    b1, b2 = st.columns([1, 3])
    if b1.button("📡 " + T("Test pools"), key="pool_ping"):
        with st.spinner(T("Testing …")):
            st.session_state["pool_pings"] = (time.time(), pools.ping_all())
    pings_ts, pings = st.session_state.get("pool_pings", (None, {}))
    if pings_ts:
        b2.caption(T("Tested {n} min ago.", n=f"{(time.time() - pings_ts) / 60:.0f}"))
    prow, best_pid, best_ms = [], None, None
    for p in pools.POOLS:
        lbl, url, ms = pools.best_server(p, pings)
        if ms is not None and p["servers"] and (best_ms is None or ms < best_ms):
            best_pid, best_ms = p["id"], ms
        pb = None
        br = (c.get("pool_brackets") or {}).get(p["id"])
        if p["fee"] is not None:
            pb = calc.estimate(mhs, net_mhs, tier_pct, br if br is not None else holder, subsidy, c["bps"] or calc.BPS_DEFAULT,
                               p["fee"], escrow)["total"]
        prow.append([p["name"], url or T("see website"),
                     (f"{ms:.0f} ms" if ms is not None else (T("no answer") if pings_ts else "–")),
                     f'{p["fee"]:g} %' if p["fee"] is not None else "?", f"{br:g} %" if br is not None else "?",
                     p["scheme"] or "?", f'{p["min_payout"]:g} KRX' if p["min_payout"] else "?", num(pb, 2) if pb is not None else "?"])
    cur = next((i for i, p in enumerate(pools.POOLS) if p["id"] == c["pool_id"]), None) if c["mode"] == "Pool" else None
    st.markdown(html_table(["Pool", "Fastest server", "Ping", "Fee", "Holder bracket", "Payout", "Min. payout", "KRX / day"], prow, highlight=cur),
                unsafe_allow_html=True)
    if best_pid:
        st.caption("⚡ " + T("Fastest from here: {p} ({ms} ms).", p=pools.BY_ID[best_pid]["name"], ms=f"{best_ms:.0f}"))
    st.caption(T("KRX / day uses your hashrate and tier. In a pool the pool's own holder bracket counts: a pool that holds few KRX "
                 "keeps less of each block for everyone. Enter a pool's mining address below to see its live bracket; "
                 "without it the bracket above is used."))
    u = st.columns([2, 3, 1])
    pick = u[0].selectbox(T("Pool"), [p["id"] for p in pools.POOLS], key="pool_pick", format_func=_pool_name,
                          index=next((i for i, p in enumerate(pools.POOLS) if p["id"] == (best_pid or c["pool_id"])), 0))
    pp = pools.BY_ID[pick]
    if pp["servers"]:
        _def = pools.best_server(pp, pings)[0]
        labels = [s[0] for s in pp["servers"]]
        srv_lbl = u[1].selectbox(T("Server"), labels, key=f"pool_srv_{pick}", format_func=T,
                                 index=labels.index(_def) if _def in labels else 0)
        srv = dict(pp["servers"])[srv_lbl]
    else:
        srv = u[1].text_input(T("Server (from the pool website)"), key=f"pool_srv_{pick}", placeholder="stratum+ssl://…:port").strip()
    addrs = dict(c.get("pool_addrs") or {})
    pa = st.text_input(T("Mining address of this pool (optional)"), value=addrs.get(pick, ""), key=f"pool_addr_{pick}",
                       placeholder="keryx:…",
                       help=T("The keryx: address that receives the pool's block rewards (pool website or its blocks in the explorer). "
                              "The Sentinel then looks up the pool's live holder bracket on keryx-labs.com.")).strip()
    if pa != addrs.get(pick, "") and (not pa or pa.startswith("keryx:")):
        if pa:
            addrs[pick] = pa
        else:
            addrs.pop(pick, None)
        c["save_state"](pool_addrs=addrs)
    u[2].markdown('<div style="height:28px"></div>', unsafe_allow_html=True)
    if u[2].button(T("Use this pool"), key="pool_use", disabled=not srv):
        c["save_state"](mode="Pool", pool_id=pick, ms_pool_server=srv, pool_addr=addrs.get(pick, ""),
                        pool_fee=pp["fee"] if pp["fee"] is not None else c["pool_fee"])
        st.session_state["pool_used"] = (pp["name"], srv)
        st.rerun()
    st.caption(T(pp["note"]) + f" · [{pp['web']}]({pp['web']})")
    if st.session_state.get("pool_used"):
        _n, _s = st.session_state["pool_used"]
        st.success(T("{p} is now your pool ({s}). Create the start file for the miner again in the start menu so the miner uses it.",
                     p=_n, s=_s))

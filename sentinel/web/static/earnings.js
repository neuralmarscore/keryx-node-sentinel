// Keryx Node Sentinel – Copyright (c) 2026 raran88 – GPL-3.0-only (see LICENSE)
// The EARNINGS & POOLS tab. The form follows the live values until you change a field; the server does the calculation.
import { drawChart } from "./charts.js";
import { el } from "./dom.js";

const $ = id => document.getElementById(id);

export function createEarnings(kit) {
  const { T, num, krx, money, small } = kit;
  let live = null, own = {}, result = null, asked = "", askedAt = 0, running = null, timer = 0;
  let share = null, shareAt = 0, period = "24h", past = null, days = 1, line = null;
  let insight = null, insightAt = 0;
  let pools = null, pings = null, pingAt = 0, picked = null;

  const defaults = () => {
    const d = live?.details, h = d?.holder;
    if (!d) return null;
    const pct = h?.pct ?? 100, steps = d.ladder.map(l => l[1]);
    return { mhs: +(live.mhs || 0).toFixed(3), net: Math.round(live.net.mhs || 0), tier: d.tier || "T2", holder: steps.filter(p => p <= pct + 1e-9).at(-1) ?? steps[0],
      pool: d.pool, fee: d.pool_fee, subsidy: d.subsidy, inference: +(h?.income?.inference || 0).toFixed(2), escrow: true };
  };
  const question = () => ({ ...defaults(), ...own });

  // --- form ---
  function form() {
    const d = live.details;
    kit.put($("calc"), [d.tiers.map(t => [t.tier, t.reward]), d.ladder], () => {
      const q = question(), n = (name, step, max) => kit.number(name, q[name], 0, max, step);
      return [
        kit.field(T("Your hashrate (MH/s)"), n("mhs", "any"), "Filled in with your live hashrate. Change it to see what another card would earn."),
        kit.field(T("AI tier"), kit.select("tier", d.tiers.map(t => [t.tier, `${t.tier} · ${t.model} · ${t.reward} %`]), q.tier), "Your tier reward scales the miner cut. Filled in with the tier your blocks were found on, otherwise from your VRAM."),
        kit.field(T("Holder bracket"), kit.select("holder", [...d.ladder].reverse().map(([need, pct]) => [pct, `${pct} %  (${need}×)`]), q.holder)),
        kit.field(T("Mining mode"), kit.select("pool", [["", T("Solo")], ["1", T("Pool")]], q.pool ? "1" : "")),
        kit.field(T("Pool fee (%)"), n("fee", "any", 100)),
        kit.field(T("Network hashrate (MH/s)"), n("net", "any"), "Live from the network. More miners on the network mean less for each one."),
        kit.field(T("Block subsidy (KRX)"), n("subsidy", "any"), "The whole subsidy of a block, before tier, bracket and bond are taken off, not the amount that arrives in your wallet. It gets a little smaller every month."),
        kit.field(T("AI inference (KRX / day)"), n("inference", "any"), "Extra rewards for answering AI requests. Filled in from keryx-labs.com when known."),
        kit.field(T("Count the service bond (20 %) that comes back after about 22 h"), el("input", { type: "checkbox", name: "escrow", checked: q.escrow }), "The escrow is paid back if your miner has no strikes. Switch off to see only the instant part."),
        kit.button("Fill in my live values again", () => { own = {}; follow(); ask(true); }, { className: "btn quiet", id: "calc-reset" }),
      ];
    });
    follow();
  }
  function follow() {         // fields that were not changed show the live values
    const q = question();
    for (const i of $("calc").elements) {
      if (!i.name || i === document.activeElement) continue;
      if (i.type === "checkbox") i.checked = q[i.name];
      else i.value = i.name === "pool" ? (q.pool ? "1" : "") : q[i.name];
      i.disabled = i.name === "fee" && !q.pool;
    }
    $("calc-reset").disabled = !Object.keys(own).length;
  }
  function changed(e) {
    const i = e.target;
    if (!i.name) return;
    if (i.type === "number" && (i.value === "" || !i.checkValidity())) return;      // still typing
    own[i.name] = i.type === "checkbox" ? i.checked : i.name === "pool" ? i.value === "1" : i.name === "tier" ? i.value : Number(i.value);
    follow();
    clearTimeout(timer);
    timer = setTimeout(() => ask(true), 150);
  }

  async function ask(now = false) {
    const q = question(), key = JSON.stringify(q);
    if (!live?.details || (!now && (Date.now() - askedAt < 5000 || (key === asked && Date.now() - askedAt < 60000)))) return;
    asked = key; askedAt = Date.now();
    running?.abort();
    const mine = running = new AbortController();
    try { result = await kit.post("/api/calc", q, mine.signal); } catch { return; }      // aborted, or no connection (see the banner)
    if (mine === running) show();
  }

  // --- results ---
  function show() {
    if (!result || !live?.details) return;
    const q = question(), e = result.now, d = live.details;
    kit.put($("calc-out"), [e, d.currency, q.mhs, result.probation], () => {
      const box = el("div", { className: "facts", id: "calc-facts" });
      return [box, ...(q.mhs ? [] : [el("p", { className: "hint warn" }, T("No live hashrate yet. Enter one above (for example from your miner's window) to see the numbers."))]),
        el("p", { className: "hint" }, T("≈ {b} blocks per day, {p} % of the network.", { b: num(e.blocks, 1), p: num(e.share * 100, 4) }),
          ...(result.probation > .05 ? [" ", T("A new payout address starts with about 14 h probation at the T0 rate: about {k} KRX less once.", { k: num(result.probation, 1) })] : []))];
    }) && kit.facts("calc-facts", {
      lead: ["coins", `${krx(e.total)} / ${T("day")}`, `≈ ${small(e.fiat)}`],
      rows: [
        ["PER WEEK", `${krx(e.total * 7, 1)}  (${small(e.fiat * 7)})`, "Expected value. Real days vary a lot because blocks come by luck."],
        ["PER MONTH", `${krx(e.total * 30, 0)}  (${small(e.fiat * 30)})`, "Expected value. Real days vary a lot because blocks come by luck."],
        ["YOU KEEP", `${num(e.effective)} % ${T("of the block subsidy")}`, "Share of the whole block subsidy of your blocks that reaches you after tier, bracket, escrow and fee."],
        ...(e.power ? [["POWER COST / DAY", money(e.power), "Only the GPU power draw is counted, not the rest of the PC."], ["NET / DAY", money(e.net), "Estimated earnings per day minus GPU power cost.", e.net < 0 ? "bad" : ""]] : []),
      ],
    });
    if (insight) { why(insight.why); better(insight.better); }
    block(q); split(e, q); tiers(q); contact(e, q); luck(); poolTable();
  }

  function block(q) {         // one block step by step, before the network upgrade also with the new tables
    const b = result.block, f = result.first_contact, now = live.details.tiers.find(t => t.tier === q.tier);
    const paid = +result.paid.toFixed(1), share = (tier, reward, holder) => `75 % × ${reward} % (${tier}) × ${holder} % (${T("Holder bracket")})`;
    kit.put($("calc-block"), [b, f?.block, q.tier, q.holder, q.fee, paid], () => {
      const row = (name, how, key, sign = 1, me = false) => ({ me, cells: [el("span", {}, T(name), el("small", {}, how)), num(sign * b[key], 8), ...(f ? [num(sign * f.block[key], 8)] : [])] });
      const part = x => `${num(x.subsidy ? x.total / x.subsidy * 100 : 0, 1)} %`;
      return [kit.table(["", f ? "Now" : "KRX per block", ...(f ? ["From First Contact"] : [])], [
        row("Whole block (block subsidy)", `${100} %`, "subsidy"),
        row("Arrives right away", el("span", {}, share(q.tier, num(paid, paid % 1 ? 1 : 0), q.holder), ...(f ? [el("br"), `${T("From First Contact")}: ${share(f.tier, f.reward, f.holder)}`] : [])), "instant"),
        ...(q.escrow ? [row("Service bond, comes back after about 22 h", `${20} %`, "bond")] : []),
        ...(q.pool && q.fee ? [row("Pool fee", `${num(q.fee, q.fee % 1 ? 1 : 0)} %`, "fee", -1)] : []),
        row("You get per block", f ? `${part(b)} → ${part(f.block)}` : part(b), "total", 1, true)], 1),
        ...(Math.max(now.reward, f ? f.reward : 0) > 100 ? [el("p", { className: "hint" }, paid < now.reward ? T("The tier reserve is low: {t} now gets only about {p} % instead of {r} %. This calculation already counts with that.", { t: q.tier, p: num(paid), r: num(now.reward) })
          : T("Tiers above 100 % get their bonus from the tier reserve. This calculation assumes the full bonus; if the reserve runs short, you get less."))] : [])];
    });
  }

  function split(e, q) {
    const price = live.details.price.fiat;
    const parts = [   // name, value, colour of the bar
      ["Miner cut you keep (75 % × tier × bracket)", e.miner, "#3dff5f"], ["Service bond back (20 %)", e.escrow, "#38b6ff"],
      ["To the tier reserve (tier below 100 %)", -e.reserve, "#ffc247"], ["Burned (holder bracket below 100 %)", -e.burned, "#ff5f6d"], ["Research & development (5 %)", -e.dev, "#7c8f83"],
      ...(q.pool ? [["Pool fee", -e.fee, "#ff8ad8"]] : []), ...(e.inference ? [["AI inference", e.inference, "#b26bff"]] : [])];
    const digits = !e.total || Math.abs(e.total * 30 * price) >= 1 ? 2 : 4;
    kit.put($("calc-split"), [parts, e.total, e.gross, price, live.details.currency], () => {
      const all = parts.reduce((s, p) => s + Math.abs(p[1]), 0);
      const cell = v => { v ||= 0; return [num(v, 2), num(v * 30, 0), money(v * 30 * price, digits)]; };
      const mark = (name, color) => el("span", {}, el("i", { className: "dot", style: `background:${color}` }), T(name));
      return [
        ...(all ? [el("div", { className: "stack" }, ...parts.filter(p => p[1]).map(([name, v, color]) => el("i", { title: `${T(name)}: ${krx(Math.abs(v))}`, style: `flex:${Math.abs(v)};background:${color}` })))] : []),
        el("div", { className: "scroll" }, kit.table(["", "KRX / day", "KRX / month", "Value / month"], [
          { cells: [T("Your blocks (whole subsidy)"), ...cell(e.gross)] }, ...parts.map(([name, v, color]) => ({ cells: [mark(name, color), ...cell(v)] })),
          { cells: [T("You get"), ...cell(e.total)], me: true }], 1))];
    });
  }

  // --- why the earnings changed and what would bring more (both only from known values) ---
  async function loadInsight() {
    if (Date.now() - insightAt < 60000) return;
    insightAt = Date.now();
    try { insight = await kit.get("/api/insight"); } catch { return; }      // the old values stay
    show();
  }
  const signed = (v, digits = 1) => `${v > 0 ? "+" : ""}${num(v, digits)}`;
  function why(w) {
    const names = { net: ["Network hashrate", v => `${num(v)} MH/s`], price: ["KRX price", v => `${num(v, 6)} USD`], mhs: ["Your hashrate", v => `${num(v, 2)} MH/s`],
      holder: ["Holder reward", v => `${num(v, v % 1 ? 1 : 0)} %`], paid: ["Your tier reward", (v, i) => `${w.tiers[i] || ""} ${num(v, v % 1 ? 1 : 0)} %`], subsidy: ["Block subsidy", v => krx(v, 3)], fee: ["Pool fee", v => `${num(v, 1)} %`] };
    kit.put($("why-out"), w, () => {
      const r = w.result;
      if (!r) return [el("p", { className: "hint" }, T("The Sentinel writes down every 10 minutes what your earnings depend on. It can compare two days as soon as it has at least 3 hours from each of them. So far: {a} h from the day before, {b} h from the last 24 h.", { a: num(w.hours[0], 1), b: num(w.hours[1], 1) }))];
      const big = r.parts.filter(p => Math.abs(p.points) >= .1), rest = r.parts.filter(p => Math.abs(p.points) < .1), same = Math.abs(r.change) < .5;
      const say = same ? T("About the same as the day before.") : T(r.change < 0 ? "You earn {p} % less than the day before." : "You earn {p} % more than the day before.", { p: num(Math.abs(r.change), 1) });
      return [el("p", { className: same ? "verdict" : `verdict ${r.change < 0 ? "minus" : "plus"}` }, say),
        ...(big.length ? [el("div", { className: "scroll" }, kit.table(["Reason", "Effect", "Day before", "Last 24 h"], big.map(({ key, before, now, points }) => ({
          cells: [T(names[key][0]), el("b", { className: points < 0 ? "minus" : "plus" }, `${signed(points)} %`), names[key][1](before, 0), names[key][1](now, 1)] })), 1))] : []),
        ...(rest.length ? [el("p", { className: "hint" }, T("No noticeable change: {list}.", { list: rest.map(p => T(names[p.key][0])).join(", ") }))] : []),
        el("p", { className: "hint" }, T("Compared are averages of the expected earnings in money. Luck with blocks is not in it. Times when your miner stood still count as less hashrate."))];
    });
  }
  function better(b) {
    kit.put($("better-out"), [b, live.details.currency], () => {
      if (!b) return [el("p", { className: "hint" }, T("Appears as soon as your miner runs and the network data are there."))];
      const more = o => el("span", {}, el("b", { className: "plus" }, `+${krx(o.krx, 0)}`), el("small", {}, `≈ ${small(o.fiat)}`));
      const rows = [
        ...b.holder.map(h => [h.krx, { cells: [T("Hold more KRX: {p} % holder reward", { p: num(h.pct) }), more(h), T("{k} KRX more in the wallet (≈ {m})", { k: num(h.missing), m: money(h.cost) }),
          h.days == null ? "–" : T("Brings in as much as you add after about {d} days. The price can fall in that time.", { d: num(h.days) })] }]),
        ...b.tiers.map(t => [t.krx, { cells: [T("Mine on {t} instead of {own}", { t: t.tier, own: b.tier }), more(t), T("Model {m}, {v} GB VRAM", { m: t.model, v: t.vram }),
          el("span", {}, ...(t.tight ? [el("b", { className: "risk" }, T("Risky: your card has only {c} GiB, so almost no memory stays free.", { c: num(t.card, 1) })), " "] : []),
            T("Counted with the same hashrate. Pays off as long as you lose less than {p} % of it.", { p: num(t.even) }))] }]),
      ].sort((a, c) => c[0] - a[0]).map(r => r[1]);
      const p = b.power;
      if (p) rows.push({ cells: [T("10 % less power ({w} W less)", { w: num(p.less) }), el("span", {}, el("b", { className: "plus" }, `+${money(p.saves)}`), el("small", {}, T("saved power"))), T("A lower power limit for the card"),
        p.even == null ? "–" : T("Pays off as long as you lose less than {p} % of your hashrate. Try it and watch the hashrate.", { p: num(p.even, 1) })] });
      const own = live.details.pool;
      return [el("p", { className: "hint" }, T("Now: {t}, about {k} per day (≈ {m}).", { t: b.tier, k: krx(b.now.krx, 0), m: small(b.now.fiat) })),
        ...(p?.loss ? [el("p", { className: "hint warn" }, T("At the moment the power costs more than you earn: {c} per day.", { c: money(p.cost) }))] : []),
        ...(rows.length ? [el("div", { className: "scroll" }, kit.table(["What you could do", "More per day", "What it needs", "Keep in mind"], rows, 1))] : [el("p", { className: "hint" }, T("You already get the most out of this rig, as far as the Sentinel can calculate it."))]),
        ...(b.tiers.length ? [] : [el("p", { className: "hint" }, T("No other tier that fits your card pays more than {t}.", { t: b.tier }))]),
        ...(own ? [el("p", { className: "hint" }, T("In a pool the holder reward of the pool counts, so holding more KRX yourself changes nothing."))] : b.holder_known ? [] : [el("p", { className: "hint" }, T("Your holder reward is not known, so holding more KRX is missing here."))]),
        ...(live.details.kwh ? [] : [el("p", { className: "hint" }, T("Enter your power price in the settings to see what saving power brings."))]),
        el("p", { className: "hint" }, T("Every line on its own, they do not simply add up. No investment advice."))];
    });
  }

  // --- how full the tiers are (share of all blocks, keryx-labs.com) and what each one pays ---
  async function loadShare() {
    if (Date.now() - shareAt < 120000) return;
    shareAt = Date.now();
    loadPast();
    try { share = await kit.get("/api/tier-share"); } catch { return; }      // the old values stay
    show();
  }
  async function loadPast() {
    const wanted = days;
    try {
      const r = await kit.get(`/api/tier-history/${wanted}`);
      if (wanted !== days) return;
      past = r;
    } catch { return; }
    show();
  }
  function pastRange() {
    const seg = el("div", { className: "seg" }, ...[[1, "24 h"], [7, "7 days"], [30, "30 days"]].map(([d, name]) => {
      const b = el("button", { type: "button", onclick: () => { days = d; pastRange(); loadPast(); } }, T(name));
      b.setAttribute("aria-pressed", d === days);
      return b;
    }));
    seg.setAttribute("role", "group");
    $("tier-days").replaceChildren(seg);
  }
  function pastCharts() {
    const t = past?.t || [], full = t.length > 1, top = Object.entries(share?.share["24h"] || {}).sort((a, b) => b[1] - a[1])[0];
    const tier = line || share?.growing[0]?.tier || top?.[0] || "T0";
    $("tier-charts").hidden = !full;
    $("tier-empty").textContent = full || !past ? "" : T("The Sentinel records this every 10 minutes while it runs. The first curve appears after about 20 minutes.");
    kit.put($("tier-pick"), [tier, full], () => {
      const s = kit.select("line", result.tiers.map(x => [x.tier, x.tier]), tier);
      s.setAttribute("aria-label", T("Tier"));
      s.onchange = () => { line = s.value; show(); };
      return full ? [s] : [];
    });
    if (!full) return;
    $("tier-c1").textContent = `${tier}: ${T("Share of all blocks")} (24 h, %)`;
    const base = { t, from: Math.max(t[0], t.at(-1) - days * 86400), to: t.at(-1), gap: past.step * 2.5, num, lang: kit.language() };
    drawChart($("c-tier"), { ...base, series: [{ name: tier, unit: "%", digits: 1, color: "#3dff5f", values: past.share[tier] || t.map(() => null) }] });
    drawChart($("c-reserve"), { ...base, series: [{ name: T("Reserve"), unit: "KRX", digits: 0, color: "#38b6ff", values: past.reserve }, { name: T("Needed for the full bonus"), unit: "KRX", digits: 0, color: "#ffc247", values: past.need }] });
  }
  function shareRange() {
    const names = { "1h": "1 h", "24h": "24 h", "7d": "7 days" };
    const seg = el("div", { className: "seg" }, ...Object.entries(names).map(([p, name]) => {
      const b = el("button", { type: "button", onclick: () => { period = p; shareRange(); show(); } }, T(name));
      b.setAttribute("aria-pressed", p === period);
      return b;
    }));
    seg.setAttribute("role", "group");
    seg.setAttribute("aria-label", T("Share of all blocks"));
    $("tier-range").replaceChildren(seg);
  }
  function tiers(q) {
    const now = share?.share[period], week = share?.share["7d"], vram = Math.max(0, ...live.gpus.map(g => g.vram_gib || 0));
    const top = Math.max(1, ...Object.values(now || {}), ...Object.values(week || {})), pct = v => `${num(v, v < 10 ? 1 : 0)} %`;
    const own = result.tiers.findIndex(t => t.tier === live.details.card_tier);
    const bar = t => {
      const v = now?.[t], w = week?.[t];
      if (v == null) return "–";
      const line = el("span", { className: "track" }, el("i", { style: `width:${v / top * 100}%` }));
      if (w != null && period !== "7d") line.append(el("u", { style: `left:${w / top * 100}%` }));
      return el("span", { className: "share", title: `${t}: ${pct(v)}${w == null ? "" : ` · ${T("average of 7 days")}: ${pct(w)}`}` }, line, el("b", {}, pct(v)));
    };
    kit.put($("calc-tiers"), [result.tiers, q.tier, live.details.currency, own, !!vram, now, week, share?.miners], () => {
      const t = kit.table(["Tier", "Share of all blocks", "KRX / day", "Value / month", "Miners", "Tier reward", "VRAM", "Model"], result.tiers.map(t => ({ me: t.tier === q.tier,
        cells: [t.tier, bar(t.tier), num(t.total, 0), small(t.fiat * 30), share?.miners?.[t.tier] ?? "–", `${num(t.reward)} %`, `${t.vram} GB+`, t.model] })));
      if (vram && own >= 0) [...t.tBodies[0].rows].forEach((r, i) => r.classList.toggle("far", i > own));
      return [t];
    });
    kit.put($("tier-news"), share?.growing || [], list => list.map(g => el("p", { className: "hint warn" },
      T("{t} is filling up: {d} of all blocks in the last 24 h, {w} on average over 7 days.", { t: g.tier, d: pct(g.day), w: pct(g.week) }))));
    kit.put($("tier-reserve"), [!!share, result.reserve], () => {
      const r = result.reserve;        // from the same answer as the table, so both always fit
      if (!share || !r) return share ? [el("p", { className: "hint" }, T("The state of the tier reserve is not known right now. The table assumes the full bonus."))] : [];
      const at = v => `${Math.min(v / r.max, 1) * 100}%`, full = r.fill >= 1;
      return [el("div", { className: full ? "pot" : `pot low` }, el("h3", { className: "sub" }, T("Tier reserve (pays the bonus above 100 %)")),
        el("span", { className: "share" }, el("span", { className: "track" }, el("i", { style: `width:${at(r.krx)}` }), el("u", { style: `left:${at(r.need)}` })), el("b", {}, T("{k} of at most {m} KRX", { k: num(r.krx), m: num(r.max) }))),
        el("p", { className: full ? "hint" : "hint warn" }, full ? T("It pays the full bonus. That needs at least {n} KRX (white line).", { n: num(r.need) })
          : T("It pays only {f} of the bonus, because the full bonus needs {n} KRX (white line). The table already counts with that.", { f: `${num(Math.floor(r.fill * 100))} %`, n: num(r.need) })))];
    });
    pastCharts();
    $("tier-note").textContent = [
      !share ? "" : !share.on ? T("The block shares are switched off in the settings (Privacy: Keryx network data).") : !now ? T("keryx-labs.com does not answer right now, so the block shares are missing.")
        : period === "1h" ? T("The last hour swings a lot. Look at 24 h or 7 days before you change anything.") : "",
      now && week && period !== "7d" ? T("The white line marks the average of 7 days.") : "",
      share?.miners ? T("Miners: how many serve AI on this tier right now. A pool counts as one.") : "",
      vram && own >= 0 && own < result.tiers.length - 1 ? T("Dimmed tiers need more VRAM than your biggest card has.") : ""].filter(Boolean).join(" ");
  }

  function contact(e, q) {      // before the network upgrade: the same rig with the new tables
    const f = result.first_contact, d = live.details, now = d.tiers.find(t => t.tier === q.tier);
    $("fc").hidden = !f;
    if (!f) return;
    kit.put($("fc-out"), [f, e.total, e.fiat, q.tier, q.holder, d.currency], () => {
      const box = (title, tier, model, reward, holder, total, fiat, cls) => el("div", { className: `versus ${cls}` }, el("h3", {}, T(title)), el("p", { className: "val" }, `${krx(total)} / ${T("day")}`),
        el("p", { className: "mute" }, `≈ ${small(fiat * 30)} / ${T("month")}`), el("p", {}, `${tier} · ${model} · ${reward} %`), el("p", {}, `${T("Holder bracket")}: ${holder} %`));
      const change = e.total ? (f.total / e.total - 1) * 100 : null;
      return [el("div", { className: "pair" }, box("Now", q.tier, now.model, now.reward, q.holder, e.total, e.fiat, ""),
        el("b", { className: change < 0 ? "bad" : "" }, change == null ? "→" : `${change > 0 ? "+" : ""}${num(change)} %`), box("From First Contact", f.tier, f.model, f.reward, f.holder, f.total, f.fiat, "new")),
      el("p", { className: "hint" }, T("Same hashrate and the same KRX held, so this shows only the new tier rewards and holder brackets. The new model can change your hashrate, and the network hashrate will change too. In a pool the pool's bracket counts."))];
    });
  }

  function luck() {
    const l = result.luck;
    $("luck").hidden = !l;
    if (!l) return;
    kit.put($("luck-out"), l, () => [el("div", { className: "cards three-up", id: "luck-cards" })]);
    kit.cards("luck-cards", [
      ["EXPECTED", "gauge", num(l.expected, 1), "KRX", T("last {d} days", { d: num(l.days, 1) }), "What the calculator expected for your hashrate in this time (saved every 5 minutes)."],
      ["RECEIVED", "wallet", num(l.received, 1), "KRX", T("wallet increases"), "Everything that came into your wallet in this time, transfers included."],
      ["LUCK", "coins", num(l.received / l.expected * 100), "%", T("100 % = as expected"), "Received divided by expected. Over a few days luck evens out; far below 100 % for a week can mean a problem."]]);
  }

  // --- pools ---
  async function loadPools() {
    try {
      const r = await fetch("/api/pools");
      if (!r.ok) return;
      pools = await r.json();
    } catch { return; }
    picked ??= pools.current in Object.fromEntries(pools.pools.map(p => [p.id, 1])) ? pools.current : pools.pools[0].id;
    poolTable(); poolOne();
  }
  function poolTable() {
    if (!pools) return;
    const answers = Object.entries(pings || {}).filter(([, p]) => p.ms != null).sort((a, b) => a[1].ms - b[1].ms);
    kit.put($("pools"), [pools, pings, result?.pools, picked], () => [kit.table(["Pool", "Fastest server", "Ping", "Fee", "Holder bracket", "Payout", "Min. payout", "KRX / day"], pools.pools.map(p => {
      const ping = pings?.[p.id], calc = result?.pools[p.id];
      const name = el("button", { type: "button", className: "link", onclick: () => { picked = p.id; poolTable(); poolOne(); } }, p.name);
      name.setAttribute("aria-pressed", p.id === picked);
      return { me: p.id === picked, cells: [el("span", {}, name, ...(p.id === pools.current ? [" ", el("em", {}, T("Your pool"))] : [])),
        (ping?.url || p.servers[0]?.[1] || T("see website")).replace(/^stratum\+(tcp|ssl):\/\//, ""), ping?.ms != null ? `${num(ping.ms)} ms${answers[0]?.[0] === p.id ? " ⚡" : ""}` : pings ? T("no answer") : "–",
        p.fee == null ? "?" : `${num(p.fee, p.fee % 1 ? 1 : 0)} %`, calc?.bracket == null ? "?" : `${num(calc.bracket)} %`, p.scheme || "?", p.min_payout ? `${num(p.min_payout)} KRX` : "?", calc?.krx_day == null ? "?" : num(calc.krx_day, 2)] };
    }))]);
    $("ping-note").textContent = pingAt ? T("Tested {n} min ago.", { n: Math.floor((Date.now() - pingAt) / 60000) }) : T("Measures how fast each server answers from this PC. Only a plain connection, nothing is sent.");
  }
  function poolOne() {
    const p = pools.pools.find(x => x.id === picked), ping = pings?.[picked];
    kit.put($("pool-one"), [p, ping?.label], () => {
      const server = p.servers.length ? kit.select("server", p.servers.map(([label, url]) => [url, `${T(label)} · ${url.replace(/^stratum\+/, "")}`]), ping?.url || p.servers[0][1])
        : el("input", { name: "server", placeholder: "stratum+ssl://…:port", spellcheck: false });
      const address = el("input", { name: "address", value: p.address, placeholder: "keryx:…", spellcheck: false }), say = el("p", { className: "say" });
      say.setAttribute("role", "status");
      const run = async (work, text) => { try { say.className = "say"; say.textContent = text(await work()); } catch (e) { say.className = "say bad"; say.textContent = e.message; } };
      const save = () => (address.value.trim() === p.address ? null : kit.post("/api/pools/address", { id: p.id, address: address.value }));
      return [el("p", { className: "hint" }, T("KRX / day uses your hashrate and tier. In a pool the pool's own holder bracket counts: a pool that holds few KRX keeps less of each block for everyone. Enter a pool's mining address below to see its live bracket; without it the bracket above is used.")),
        el("h3", { className: "sub" }, p.name), el("p", { className: "mute" }, T(p.note), " ", el("a", { href: p.web, target: "_blank", rel: "noopener" }, p.web)),
        el("form", { className: "form wide-form", onsubmit: e => {
          e.preventDefault();
          run(async () => { await save(); return kit.post("/api/pools/use", { id: p.id, server: server.value }); }, a => {
            pools.current = p.id; p.address = address.value.trim(); poolTable();
            return T("{p} is now your pool ({s}). Create the start file for the miner again in the settings so the miner uses it.", { p: a.name, s: a.server });
          });
        } },
        kit.field(T("Server"), server),
        kit.field(T("Mining address of this pool (optional)"), address, "The keryx: address that receives the pool's block rewards (pool website or its blocks in the explorer). The Sentinel then looks up the pool's live holder bracket on keryx-labs.com."),
        el("div", { className: "actions" }, el("button", { className: "btn" }, T("Use this pool")),
          kit.button("Save address only", () => run(async () => { await save(); p.address = address.value.trim(); ask(true); }, () => T("Saved.")), { className: "btn quiet" }))), say];
    });
  }

  return {
    build() {
      shareRange(); pastRange();
      $("calc").oninput = changed;
      $("calc").onsubmit = e => e.preventDefault();
      $("ping").onclick = async () => {
        $("ping").disabled = true;
        $("ping-note").textContent = T("Testing …");
        try { pings = await kit.post("/api/pools/ping"); pingAt = Date.now(); } catch { /* the banner says that the connection is lost */ }
        $("ping").disabled = false;
        poolTable(); poolOne();
      };
      if (pools) { poolTable(); poolOne(); }
    },
    render(data) {
      live = data;
      if (!pools) { pools = undefined; loadPools(); }
      if (!data.details) return;
      form(); ask(); loadShare(); loadInsight(); show();
    },
  };
}

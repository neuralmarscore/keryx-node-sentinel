// Keryx Node Sentinel – Copyright (c) 2026 RaRan88 – MIT License (see LICENSE)
// The EARNINGS & POOLS tab. The form follows the live values until you change a field; the server does the calculation.
import { el } from "./dom.js";

const $ = id => document.getElementById(id);

export function createEarnings(kit) {
  const { T, num, krx, money, small } = kit;
  let live = null, own = {}, result = null, asked = "", askedAt = 0, running = null, timer = 0;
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
        kit.field(T("AI tier"), kit.select("tier", d.tiers.map(t => [t.tier, `${t.tier} · ${t.model} · ${t.reward} %`]), q.tier), "Your tier reward scales the miner cut. Filled in from your VRAM."),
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
    block(q); split(e, q); tiers(q); contact(e, q); luck(); poolTable();
  }

  function block(q) {         // one block step by step, before the network upgrade also with the new tables
    const b = result.block, f = result.first_contact, now = live.details.tiers.find(t => t.tier === q.tier);
    const share = (tier, reward, holder) => `75 % × ${reward} % (${tier}) × ${holder} % (${T("Holder bracket")})`;
    kit.put($("calc-block"), [b, f?.block, q.tier, q.holder, q.fee], () => {
      const row = (name, how, key, sign = 1, me = false) => ({ me, cells: [el("span", {}, T(name), el("small", {}, how)), num(sign * b[key], 8), ...(f ? [num(sign * f.block[key], 8)] : [])] });
      const part = x => `${num(x.subsidy ? x.total / x.subsidy * 100 : 0, 1)} %`;
      return [kit.table(["", f ? "Now" : "KRX per block", ...(f ? ["From First Contact"] : [])], [
        row("Whole block (block subsidy)", `${100} %`, "subsidy"),
        row("Arrives right away", el("span", {}, share(q.tier, now.reward, q.holder), ...(f ? [el("br"), `${T("From First Contact")}: ${share(f.tier, f.reward, f.holder)}`] : [])), "instant"),
        ...(q.escrow ? [row("Service bond, comes back after about 22 h", `${20} %`, "bond")] : []),
        ...(q.pool && q.fee ? [row("Pool fee", `${num(q.fee, q.fee % 1 ? 1 : 0)} %`, "fee", -1)] : []),
        row("You get per block", f ? `${part(b)} → ${part(f.block)}` : part(b), "total", 1, true)], 1),
        ...(Math.max(now.reward, f ? f.reward : 0) > 100 ? [el("p", { className: "hint" }, T("Tiers above 100 % get their bonus from the tier reserve. This calculation assumes the full bonus; if the reserve runs short, you get less."))] : [])];
    });
  }

  function split(e, q) {
    const price = live.details.price.fiat;
    const parts = [   // name, value, colour of the bar
      ["Miner cut you keep (75 % × tier × bracket)", e.miner, "#3dff5f"], ["Service bond back (20 %)", e.escrow, "#38b6ff"],
      ["Burned (tier and bracket below 100 %)", -e.burned, "#ff5f6d"], ["Research & development (5 %)", -e.dev, "#7c8f83"],
      ...(q.pool ? [["Pool fee", -e.fee, "#ffc247"]] : []), ...(e.inference ? [["AI inference", e.inference, "#b26bff"]] : [])];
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

  function tiers(q) {
    kit.put($("calc-tiers"), [result.tiers, q.tier, live.details.currency], () => [kit.table(["Tier", "Model", "VRAM", "Tier reward", "KRX / day", "Value / month"],
      result.tiers.map(t => ({ me: t.tier === q.tier, cells: [t.tier, t.model, `${t.vram} GB+`, `${t.reward} %`, num(t.total, 2), small(t.fiat * 30)] })))]);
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
      form(); ask(); show();
    },
  };
}

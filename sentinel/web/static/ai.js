// Keryx Node Sentinel – Copyright (c) 2026 raran88 – GPL-3.0-only (see LICENSE)
// The AI & INFERENCE tab: your tier, every AI request with its times, who serves AI right now, and what a request costs.
import { drawChart } from "./charts.js";
import { el } from "./dom.js";
import { serviceFacts } from "./mining.js";

const $ = id => document.getElementById(id);

// Price of one request in USD. Before First Contact the answer is part of the price (answer = 0).
export const requestUsd = (prices, tier, context, answer = 0) => {
  const t = prices.tiers.find(x => x.tier === tier);
  return t.usd[prices.contexts.indexOf(context)] + t.answer * answer;
};

export function createAi(kit) {
  const { T, num, language, money, krx, secs } = kit;
  let live = null, ai = null, askedAt = 0;
  const cost = { tier: "T2", context: "1K", count: 1000, answer: 1024 };      // the cost calculator
  const view = { unit: "KRX", live: true };                                   // the price table

  async function load() {
    askedAt = Date.now();
    try {
      const r = await fetch("/api/ai");
      if (r.ok) { ai = await r.json(); draw(); }
    } catch { /* the banner says that the connection is lost */ }
  }

  function draw() {
    if (!ai || !live?.details) return;
    const d = live.details, mine = ai.tiers.find(t => t.tier === d.card_tier);
    kit.cards("ai-sum", [
      ["YOUR TIER", "chip", d.card_tier || "–", "", ai.gpu ? `${ai.gpu.name} · ${num(ai.gpu.vram)} GiB` : T("no sensor data"), "Derived from the website's VRAM table. Which tier your miner really runs is determined by the miner flag."],
      ["TIER REWARD", "coins", mine ? num(mine.reward) : "–", "%", mine?.model || "", "Scales the miner share (75 % of the block reward)."],
      ["LAST 24 H", "brain", ai.recorded ? num(ai.recorded.h24) : "–", T("requests"), ai.recorded ? `${T("LAST HOUR")}: ${num(ai.recorded.h1)} · ${T("LAST 7 DAYS")}: ${num(ai.recorded.d7)}` : ""],
      ["LAST REQUEST", "clock", ago(ai.recorded?.last), "", "", "Time of the newest completed inference in the miner log"]]);
    kit.put($("ai-run"), ai.running == null ? null : Math.round(ai.running), s => (s == null ? [] : [el("p", { className: "news" }, T("An AI request is on the GPU right now: {s} so far. Mining pauses until it is answered.", { s: secs(s) }))]));
    timing(ai.timing);
    hours(); chart(); jobs(); tiers(d); serviceFacts(kit, "ai-service", d); providers(d); prices(d); calculator(d); know(d);
  }
  function ago(t) {
    if (!t) return "–";
    const s = Date.now() / 1000 - t;
    return s < 3600 ? T("{n} min ago", { n: num(s / 60) }) : s < 172800 ? T("{n} h ago", { n: num(s / 3600, 1) }) : T("{n} days ago", { n: num(s / 86400) });
  }

  function timing(t) {
    const step = x => (x ? T("median {a} · fastest {b} · slowest {c}", { a: secs(x.med), b: secs(x.min), c: secs(x.max) }) : "");
    const avg = (name, ic, x, help) => [name, ic, x ? secs(x.avg) : "–", "", step(x), help];
    kit.cards("ai-time", [
      avg("WAITING", "clock", t.wait, "From the moment the miner saw the request until the GPU started on it (solo mining only)"),
      avg("ON THE GPU", "chip", t.gpu, "Average time the model needed to write the answer (start of the inference until it is complete)"),
      avg("TO THE NETWORK", "cube", t.send, "From the finished answer until the network accepted it (upload and AiResponse transaction, solo mining only)"),
      avg("IN TOTAL", "gauge", t.total, "From the moment the request arrived until the answer was delivered"),
      ["ANSWERED", "brain", num(t.ok), `/ ${num(t.requests)}`, t.requests ? T("{p} % delivered", { p: num(t.ok / t.requests * 100) }) : "", "Requests whose answer the network accepted, of all requests the miner started on"],
      ["MINING PAUSED FOR AI", "pick", t.gpu_busy_s ? secs(t.gpu_busy_s) : "–", "", T("{p} % of 24 h", { p: num(t.gpu_busy_pct, 2) }), "While the GPU answers a request it does not mine. Sum of all inference times in the last 24 h."],
      ["EARNED PER REQUEST", "coins", ai.per_request ? num(ai.per_request, 3) : "–", "KRX", ai.per_request ? `≈ ${kit.small(ai.per_request * live.details.price.fiat)}` : "",
        "Estimate: inference rewards of the last 24 h (keryx-labs.com) ÷ answered requests of the last 24 h. Rewards are counted about 12 h after the request, so this evens out over a few days."],
      ["AUDITS", "gauge", t.audits ? num(t.audits_ok) : "–", t.audits ? `/ ${num(t.audits)}` : "", "", "Audit challenges of the network that your miner answered (solo mining). A missed audit can give a strike."]]);
  }

  function hours() {
    const h = ai.recorded?.hours || [], most = Math.max(...h, 1), now = new Date();
    kit.put($("ai-hours"), [h, now.getHours()], () => (h.some(Boolean) ? [el("div", { className: "bars" }, ...h.map((n, i) => {
      const from = new Date(now - (24 - i) * 3600e3), to = new Date(now - (23 - i) * 3600e3), at = t => t.toLocaleTimeString(language(), { hour: "2-digit", minute: "2-digit" });
      const bar = el("div", { title: `${at(from)} – ${at(to)}: ${T("{n} requests", { n })}` }, el("b", {}, n ? num(n) : ""), el("i", { style: `height:${n ? Math.max(4, n / most * 100) : 0}%` }), el("span", {}, i % 4 === 3 ? at(to) : ""));
      return bar;
    }))] : [el("p", { className: "mute" }, T("No AI requests recorded in the last 24 hours yet. Every completed inference in the miner log is stored with its time (never its content) while the Sentinel runs."))]));
  }

  function chart() {
    const done = ai.jobs.filter(j => j.kind === "request" && j.outcome === "ok" && j.gpu != null).reverse();
    $("ai-chart").hidden = done.length < 2;
    if (done.length < 2) return;
    const t = done.map(j => j.t);
    drawChart($("c-ai"), { t, from: t[0], to: t.at(-1), gap: Infinity, num, lang: language(), series: [
      { name: T("On the GPU"), unit: "s", digits: 1, color: "#3dff5f", values: done.map(j => j.gpu) }, { name: T("In total"), unit: "s", digits: 1, color: "#38b6ff", values: done.map(j => j.total ?? j.gpu) }] });
  }

  function jobs() {
    const result = j => (j.outcome === "ok" ? [j.kind === "audit" ? "answered" : "delivered", "ok"] : j.outcome === "failed" ? ["failed", "bad"] : ["no reply in the log", "warn"]);
    kit.put($("ai-jobs"), ai.jobs.slice(0, 15), list => (list.length ? [kit.table(["Time", "Type", "ID", "Waiting", "On the GPU", "To the network", "In total", "max_tokens", "Result"], list.map(j => {
      const [text, state] = result(j);
      return { cells: [new Date(j.t * 1000).toLocaleString(language(), { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit", second: "2-digit" }),
        T(j.kind === "audit" ? "Audit" : "Request") + (j.mode === "pool" ? ` · ${T("pool")}` : ""), j.id || "–", secs(j.wait), secs(j.gpu), secs(j.send), secs(j.total), j.max_tokens || "–",
        el("span", {}, kit.led(state), T(text) + (j.retries ? ` · ${j.retries}× ${T("retried")}` : ""))] };
    }), 3)] : [el("p", { className: "mute" }, T("No timed AI request yet. From now on every request your miner answers is timed here: waiting, GPU time, delivery to the network and the total."))]));
  }

  function tiers(d) {
    const min = t => (d.first_contact ? krx(d.tiers.find(x => x.tier === t.tier)?.price, 3) : T("{p} KRX + 0.3 fee", { p: num(t.price, 2) }));
    const row = (t, mine, price) => ({ me: t.tier === mine, cells: [t.tier, t.flag === "(default)" ? T("(default)") : el("code", {}, t.flag), t.model, `${t.vram} GB+`, `${num(t.reward)} %`, ...(price ? [price] : [])] });
    kit.put($("ai-tiers"), [ai.tiers, d.card_tier, d.first_contact && d.price.usd], () => [kit.table(["Tier", "Flag", "Model", "VRAM", "Tier reward", "Minimum price (current)"], ai.tiers.map(t => row(t, d.card_tier, min(t))), 3)]);
    $("ai-tiers-note").textContent = T(d.first_contact
      ? "Source: keryx-node v1.7.0. Minimum price: 1,000 prompt tokens, network fee included, at the live KRX price. The network uses the rate published on chain, so the KRX amount can differ a little."
      : "Source: keryx-labs.com (as of integration, 2026-12-15).");
    $("ai-after").hidden = !ai.after;
    if (ai.after) kit.put($("ai-after-tiers"), ai.after, a => [kit.table(["Tier", "Flag", "Model", "VRAM", "Tier reward"], a.tiers.map(t => row(t, a.tier)), 3)]);
  }

  function providers(d) {
    const p = ai.providers;
    kit.put($("ai-prov"), [p, d.card_tier], () => (p ? [el("div", { className: "cards three-up", id: "ai-prov-sum" }),
      el("div", { className: "scroll" }, kit.table(["Tier", "Model", "Miners", "Provider slots"], p.tiers.map(t => ({ me: t.tier === d.card_tier, cells: [t.tier, t.model, num(t.miners), num(t.slots)] })))),
      el("p", { className: "hint" }, T("Source: keryx-labs.com/api/v1/ai/providers (public, read-only). Refreshed every 60 s. Only counts are shown – no identities or keys."))]
      : [el("p", { className: "mute" }, T("Provider list not available right now (keryx-labs.com/api/v1/ai/providers did not answer)."))]));
    if (p) kit.cards("ai-prov-sum", [
      ["MINERS SERVING AI", "chip", num(p.miners), "", "", "Unique miner identities in the current provider cohort"],
      ["PROVIDER SLOTS", "cube", num(p.slots), "", "", "One miner can serve several tiers/models"],
      ["YOUR TIER", "gauge", d.card_tier ? num(p.tiers.find(t => t.tier === d.card_tier)?.miners || 0) : "–", d.card_tier || "", "", "Miners currently serving the model of your tier (by VRAM)"]]);
  }

  // --- prices ---
  const fx = d => d.price.fiat / d.price.usd;
  function prices(d) {
    $("ai-price-title").textContent = T(d.first_contact ? "PRICE PER REQUEST (FIXED USD PRICE)" : "PRICE DRAFT PER REQUEST (FIXED USD PRICE)");
    $("ai-price-note").textContent = T(d.first_contact
      ? "Prices from keryx-node v1.7.0, network fee included, for the prompt alone. Every requested answer token costs as much as 6 prompt tokens and comes on top. The USD prices are fixed, the KRX amount follows from the rate."
      : "Draft from the Keryx Discord (2026-12-13), not an official tariff. The mapping of T0–T7 to the website tiers is assumed. Price per request incl. response. The USD prices are fixed, the KRX amount follows from the exchange rate.");
    const p = ai.prices, units = ["KRX", "USD", ...(d.currency === "USD" ? [] : [d.currency])];
    if (!units.includes(view.unit)) view.unit = "KRX";
    const seg = (label, options, now, choose) => {
      const s = el("div", { className: "seg" }, ...options.map(([v, text]) => {
        const b = el("button", { type: "button", onclick: () => { choose(v); draw(); } }, text);
        b.setAttribute("aria-pressed", v === now);
        return b;
      }));
      s.setAttribute("role", "group");
      s.setAttribute("aria-label", label);
      return el("div", { className: "field" }, el("span", {}, label), s);
    };
    kit.put($("ai-price-pick"), [units, view, p.reference], () => [seg(T("Display"), units.map(u => [u, u]), view.unit, v => { view.unit = v; }),
      seg(T("KRX price"), [[true, T("Live")], [false, `${T("Reference")} ($${p.reference})`]], view.live, v => { view.live = v; })]);
    const usd = view.live ? d.price.usd : p.reference;
    const show = v => (view.unit === "KRX" ? num(v / usd, v / usd < 1 ? 3 : 2) : view.unit === "USD" ? `$${num(v, 6)}` : money(v * fx(d), 6));
    kit.put($("ai-prices"), [p.tiers, view, usd, fx(d), d.card_tier], () => [kit.table(["Tier", "Model", ...p.contexts], p.tiers.map(t => ({ me: t.tier === d.card_tier, cells: [t.tier, t.model, ...t.usd.map(show)] })))]);
  }

  function calculator(d) {
    const p = ai.prices, form = $("ai-cost");
    if (!p.tiers.some(t => t.tier === cost.tier)) cost.tier = p.tiers[0].tier;
    kit.put(form, [p.tiers.map(t => [t.tier, t.model]), p.contexts, d.first_contact], () => [
      kit.field(T("Tier"), kit.select("tier", p.tiers.map(t => [t.tier, `${t.tier} · ${t.model}`]), cost.tier)), kit.field(T("Context"), kit.select("context", p.contexts.map(c => [c, c]), cost.context)),
      kit.field(T("Requests / day"), kit.number("count", cost.count, 0, 1e9, 1)), ...(d.first_contact ? [kit.field(T("Answer tokens"), kit.number("answer", cost.answer, 0, p.answer_max, 1))] : [])]);
    const usd = requestUsd(p, cost.tier, cost.context, d.first_contact ? cost.answer : 0) * cost.count;
    kit.facts("ai-cost-out", { lead: ["coins", krx(usd / (view.live ? d.price.usd : p.reference)), T("Per day ({c})", { c: "KRX" })], rows: [["USD", `$${num(usd, 4)}`], ...(d.currency === "USD" ? [] : [[d.currency, money(usd * fx(d), 4)]])] });
  }

  function know(d) {
    kit.put($("ai-know"), [d.first_contact, ai.tiers], () => [
      ["ok", "Proof-of-model: your GPU must hold a full model in VRAM to win blocks. Your tier is set by your VRAM."],
      ["ok", "Block reward: 75 % miner, 20 % service bond (locked about 22 h / 792,000 blocks – this is why rewards arrive late), 5 % R&D."],
      ["warn", "New payout addresses start on probation: about 14 h at the tier 0 rate ({p} %), whatever your tier.", { p: ai.tiers[0].reward }],
      ["warn", "Strikes: failing audits or refusing requests gives strikes. Three strikes suspend payouts for 24 h. Strikes do not appear in any log the Sentinel reads."],
      ["ok", "Tiers 5–{n} pay more than 100 % from the tier reserve. The bonus shrinks if the reserve runs short.", { n: ai.tiers.at(-1).tier.slice(1) }],
      ...(d.first_contact ? [["ok", "Request prices are set in USD and paid in KRX at a rate published on chain. An answer token costs as much as 6 prompt tokens."],
        ["ok", "Each request goes to 3 miners of its tier, drawn at random. If none answers in time, 3 more are drawn."],
        ["ok", "Every tier reads up to 64k tokens and answers with up to 4,096 tokens."]]
        : [["ok", "100 % of transaction fees are burned. Every request costs at least its tier price plus 0.3 KRX network fee."]]),
      ["warn", "With the First Contact models, tier 5 (--ultra) also needs about 24 GB of free system RAM and tier 8 (--very-max) about 120 GB, on top of the VRAM."],
      ["ok", "The official keryx-miner needs NVIDIA driver 595 or newer. Volta (V100) and Pascal (GTX 10xx) cards are not supported."],
      ["ok", "After the first start the miner downloads its model (minutes to hours, from a few GB up to more than 100 GB for the top tier) and shows 0 hash/s while preparing."],
    ].map(([state, text, vars]) => el("p", { className: "status" }, kit.led(state), T(text, vars))));
  }

  return {
    build() {
      $("ai-cost").oninput = e => {
        const i = e.target;
        if (i.type === "number" && (i.value === "" || !i.checkValidity())) return;
        cost[i.name] = i.type === "number" ? +i.value : i.value;
        draw();
      };
      $("ai-cost").onsubmit = e => e.preventDefault();
    },
    render(data) { live = data; if (Date.now() - askedAt > 5000) load(); draw(); },
  };
}

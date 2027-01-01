// Keryx Node Sentinel – Copyright (c) 2026 raran88 – GPL-3.0-only (see LICENSE)
// The tabs GATEWAY (status, prices and spending of your keryx-gateway) and ASK KERYX AI (one paid question at a time).
import { requestUsd } from "./ai.js";
import { el } from "./dom.js";
import { link, markdown } from "./markdown.js";

const $ = id => document.getElementById(id);
const STEPS = "1. Download the package for your system from [github.com/Keryx-Labs/keryx-gateway/releases](https://github.com/Keryx-Labs/keryx-gateway/releases) and check it against `SHA256SUMS`.\n2. Create its wallet: `keryx-agent init`. It prints an address – send a few KRX to it. Keep the wallet folder private and backed up.\n3. Start it with a token of your choice and spending limits, e.g. 5 KRX per request and 50 KRX per day:\n   `KERYX_GATEWAY_API_KEY=…  KERYX_GATEWAY_MAX_COST_SOMPI=500000000  KERYX_GATEWAY_DAILY_LIMIT_SOMPI=5000000000  keryx-gateway`\n4. Enter `http://127.0.0.1:8788`, the token and the daily limit (50) above and press Connect.\n5. Any OpenAI app or AI agent can now use `http://127.0.0.1:8788/v1` as its base URL with the token as API key.";

export function createGateway(kit, openTab) {
  const { T, num, language, money, krx, secs } = kit;
  let live = null, gw = null, askedAt = 0, waiting = false, tab = "";
  const answers = [];           // questions and answers of this window, newest first; they are never stored
  const wish = { tier: "T2", context: "1K" };

  async function load() {
    askedAt = Date.now();
    try {
      const r = await fetch("/api/gateway");
      if (!r.ok) return;
      if (!gw) $("gw-setup").open = !(gw = await r.json()).url;       // the guide is open until a gateway is set up
      else gw = await r.json();
      draw();
    } catch { /* the banner says that the connection is lost */ }
  }
  function render(name, data) {
    live = data; tab = name;
    if (Date.now() - askedAt > 5000) load();
    draw();
  }
  function draw() {
    if (!gw || !live?.details) return;
    if (tab === "gateway") { status(); models(); connection(); spending(); } else { form(); list(); }
  }

  // --- GATEWAY ---
  function status() {
    const s = gw.status, costs = s?.models.map(m => m.cost_krx).filter(c => c != null) || [];
    kit.cards("gw-sum", [
      ["GATEWAY", "plug", s ? (s.online ? "ONLINE" : "OFFLINE") : "–", "", s?.base || "", "Checked with GET /healthz every 30 s. This costs nothing."],
      ["RESPONSE TIME", "clock", s?.ping_ms == null ? "–" : num(s.ping_ms), "ms", "", "Time for the gateway to answer the health check (not a Keryx request)"],
      ["MODELS", "brain", s?.models.length ? num(s.models.length) : "–", "", "", "Chat models that have miners serving them right now"],
      ["CHEAPEST", "coins", costs.length ? num(Math.min(...costs), 2) : "–", "KRX", "", "Lowest price per request among the models the gateway offers"]]);
    const [state, text] = !s ? ["warn", "No gateway set up yet. The keryx-gateway lets programs, AI agents and the Ask tab use Keryx like any OpenAI model, paid from its own wallet."]
      : !s.online ? ["bad", "Not reachable"] : { ok: ["ok", "API key accepted"], wrong: ["bad", "API key wrong – check KERYX_GATEWAY_API_KEY"],
        missing: ["warn", "Online. Enter the gateway's API key below to see models and prices."] }[s.auth] || ["ok", "Online"];
    kit.put($("gw-state"), [state, text, s?.error], () => [el("p", { className: "status" }, kit.led(state), T(text)), ...(s?.error ? [el("p", { className: "hint" }, s.error)] : [])]);
  }

  function connection() {       // built once, so typing is never interrupted
    kit.put($("gw-form"), [gw.url, gw.daily, gw.key], () => {
      const url = el("input", { name: "url", value: gw.url, placeholder: "http://127.0.0.1:8788", maxLength: 300, spellcheck: false });
      const key = el("input", { name: "key", type: "password", maxLength: 500, autocomplete: "off", placeholder: gw.key ? "••••••••" : "" });
      return [kit.field(T("Gateway URL"), url), kit.field(T("API key of the gateway"), key, "Not saved to disk. It stays in the memory of the Sentinel for 12 hours and only works in this browser."),
        kit.field(T("Daily limit of the gateway (KRX, 0 = none)"), kit.number("daily", gw.daily, 0, 1e9, "any"),
          "The value you gave the gateway as KERYX_GATEWAY_DAILY_LIMIT_SOMPI, in KRX (sompi ÷ 100,000,000). Only used to show how much of it the Sentinel's own requests used today."),
        el("div", { className: "actions" }, el("button", { className: "btn" }, T("Connect")), ...(gw.key ? [kit.button("Remove key", () => save(""), { className: "btn quiet" })] : []))];
    });
  }
  async function save(key) {
    const f = $("gw-form"), say = $("gw-say");
    try {
      await kit.post("/api/gateway", { url: f.elements.url.value, daily: +f.elements.daily.value || 0, key });
      say.className = "say"; say.textContent = T("Saved.");
    } catch (e) { say.className = "say bad"; say.textContent = e.message; return; }
    await load();
  }

  function models() {
    const list = gw.status?.models || [], d = live.details;
    $("gw-models").hidden = !list.length;
    if (list.length) kit.put($("gw-model-list"), [list, d.tier, d.price.fiat, d.currency], () => [kit.table(["Model", "Tier", "Name", "Price / request", `≈ ${d.currency}`, "Miners serving it"], list.map(m => ({
      me: d.tier && `T${m.tier}` === d.tier, cells: [m.id, m.tier == null ? "–" : `T${m.tier}`, m.name || "–", krx(m.cost_krx), m.cost_krx == null ? "–" : money(m.cost_krx * d.price.fiat, 4), m.miners == null ? "–" : num(m.miners)] })), 3)]);
  }

  function spending() {
    const s = gw.spent, d = live.details, part = gw.daily ? s.today_krx / gw.daily * 100 : 0;
    kit.cards("gw-spent", [
      ["TODAY (UTC)", "brain", num(s.today_n), T("requests"), "", "The gateway's daily limit resets at 00:00 UTC"],
      ["SPENT TODAY", "wallet", num(s.today_krx, 2), "KRX", gw.daily ? T("{p} % of your daily limit", { p: num(part) }) : `≈ ${money(s.today_krx * d.price.fiat)}`, "Sum of the costs on the receipts of today's answers"],
      ["ANSWER TIME", "clock", secs(s.avg_s), "", s.avg_s == null ? "" : T("fastest {a} · slowest {b}", { a: secs(s.min_s), b: secs(s.max_s) }), "From pressing Ask until the whole answer arrived, average of the last 7 days"],
      ["7 DAYS", "gauge", num(s.week_ok), `/ ${num(s.week_n)}`, krx(s.week_krx), "Answered of all requests sent, and what they cost"]]);
    kit.put($("gw-limit"), [gw.daily, s.today_krx], () => (gw.daily ? [el("p", { className: "hint" }, T("{a} of {b} KRX daily limit used by the Sentinel today", { a: num(s.today_krx, 2), b: num(gw.daily, 2) })),
      el("div", { className: `limit ${part >= 95 ? "bad" : part >= 75 ? "warn" : ""}` }, el("i", { style: `width:${Math.min(100, part)}%` }))] : []));
    kit.put($("gw-requests"), gw.requests, rows => (rows.length ? [el("div", { className: "scroll" }, kit.table(["Time", "Tier", "Answer time", "Cost", "Result"], rows.map(r => ({
      cells: [new Date(r.ts * 1000).toLocaleString(language(), { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit", second: "2-digit" }), r.tier || "–", secs(r.secs),
        r.cost_sompi == null ? "–" : krx(r.cost_sompi / 1e8, 4), el("span", {}, kit.led(r.ok ? "ok" : "bad"), r.ok ? T("answered") : r.code ? `HTTP ${r.code}` : T("failed"))] })))),
    el("p", { className: "hint" }, T("Only time, tier, answer time and cost are stored – never the question or the answer."))] : []));
  }

  // --- ASK KERYX AI ---
  function form() {
    const p = gw.prices, tiers = p.tiers.filter(t => t.chat || gw.custom), ready = !!gw.url;
    if (!tiers.some(t => t.tier === wish.tier)) wish.tier = tiers[0].tier;
    kit.put($("ask-help"), ready, () => (ready ? [] : [el("p", { className: "mute" }, T("Every Keryx AI answer is a paid request signed with a wallet key. The Sentinel never handles private keys, so it uses the official keryx-gateway, which keeps its own wallet on your PC. Connect it in the “GATEWAY” tab first.")),
      el("div", { className: "actions" }, kit.button("Set up the gateway", () => openTab("gateway")))]));
    kit.put($("ask-pick"), [tiers.map(t => [t.tier, t.model]), p.contexts], () => [kit.field(T("Tier"), kit.select("tier", tiers.map(t => [t.tier, `${t.tier} · ${t.model}`]), wish.tier)),
      kit.field(T("Context"), kit.select("context", p.contexts.map(c => [c, c]), wish.context))]);
    const d = live.details, usd = requestUsd(p, wish.tier, wish.context, gw.answer_tokens);
    const fixed = gw.status?.models.find(m => `T${m.tier}` === wish.tier)?.cost_krx;       // the gateway knows the real price
    $("ask-price").textContent = fixed != null ? `${T("Price / request")}: ${krx(fixed)} · ≈ ${money(fixed * d.price.fiat, 4)}` : `${T("Estimated price per request:")} ${krx(usd / d.price.usd, usd < d.price.usd ? 3 : 2)} · $${num(usd, 6)}${d.currency === "USD" ? "" : ` · ${money(usd / d.price.usd * d.price.fiat, 6)}`}${
      d.first_contact ? "" : ` (${T("draft price list, not an official tariff")})`}`;
    $("ask-go").disabled = !ready || waiting;
    $("ask-go").textContent = T(waiting ? "Waiting for the answer…" : "Ask");
    $("ask-question").placeholder = T("Ask the Keryx AI anything…");
  }

  async function ask() {
    const box = $("ask-question"), q = box.value.trim();
    if (waiting || !gw?.url) return;
    $("ask-say").textContent = q ? "" : T("Please enter a question.");
    if (!q) { box.focus(); return; }
    waiting = true;             // a second click must not pay twice
    form();
    const entry = { q, tier: wish.tier, at: Date.now() };
    try { Object.assign(entry, await kit.post("/api/ask", { question: q, tier: wish.tier, context: wish.context })); } catch (e) { entry.error = e.message; }
    waiting = false;
    answers.unshift(entry);
    answers.splice(20);
    await load();
    form(); list();
  }

  function list() {
    kit.put($("ask-list"), answers, () => answers.map(a => {
      const paid = [a.cost == null ? "" : T("Cost: {v} KRX", { v: num(a.cost, 4) }), a.network || "", a.transaction ? T("Request transaction: {tx}", { tx: a.transaction }) : "", a.block ? T("Block: {b}", { b: a.block }) : ""].filter(Boolean).join(" · ");
      return el("section", { className: "panel answer" }, el("div", { className: "in" },
        el("p", { className: "hint" }, `${new Date(a.at).toLocaleTimeString(language())} · ${a.tier}${a.secs == null ? "" : ` · ${T("answer in {s}", { s: secs(a.secs) })}`}`), el("p", { className: "question" }, a.q),
        ...(a.error ? [el("p", { className: "say bad" }, a.error)] : [el("div", { className: "md" }, ...markdown(a.answer || "")), ...(paid ? [el("p", { className: "hint" }, paid)] : []),
          ...(a.sources.length ? [el("h3", { className: "sub" }, T("Sources")), el("ol", { className: "sources" }, ...a.sources.map(([title, url]) => el("li", {}, url ? link(url, title.slice(0, 120)) : title.slice(0, 160))))]
            : [el("p", { className: "hint" }, T("The gateway returned no sources."))])])));
    }));
  }

  return {
    gateway: {
      build() {
        $("gw-form").onsubmit = e => { e.preventDefault(); save(e.target.elements.key.value || null); };
        $("gw-steps").replaceChildren(...markdown(T(STEPS)));
      },
      render: data => render("gateway", data),
    },
    ask: {
      build() {
        $("ask-form").onsubmit = e => { e.preventDefault(); ask(); };
        $("ask-pick").onchange = e => { wish[e.target.name] = e.target.value; form(); };
        $("ask-question").onkeydown = e => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) { e.preventDefault(); ask(); } };
      },
      render: data => render("ask", data),
    },
  };
}

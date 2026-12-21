// Keryx Node Sentinel – Copyright (c) 2026 RaRan88 – MIT License (see LICENSE)
// The panels of the MINING & RIG tab below the live cards. The numbers come ready from sentinel/web/mining.py.
import { drawChart } from "./charts.js";
import { el, icon } from "./dom.js";

const $ = id => document.getElementById(id);
const GREEN = "#3dff5f", BLUE = "#38b6ff", PINK = "#ff4f86", LIVE = 0;
const CHARTS = [   // id, title, series: [name, column, unit, digits, colour], fixed axis
  ["c-mhs", "HASHRATE (MH/S)", [["HASHRATE", "mhs", "MH/s", 2, GREEN]]],
  ["c-watt", "POWER DRAW (W)", [["POWER DRAW", "watt", "W", 0, BLUE]]],
  ["c-perf", "PERFORMANCE CHART", [["GPU Temp", "temp", "°C", 0, GREEN], ["VRAM Usage %", "vram", "%", 0, BLUE], ["System RAM %", "ram", "%", 0, PINK]], [0, 100]],
  ["c-net", "LIVE NETWORK", [["Blocks/min", "bpm", "", 0, GREEN]]],
];
const RANGES = [[LIVE, "Live"], [900, "15 min"], [3600, "1 h"], [21600, "6 h"], [86400, "24 h"]];

export function createMining({ T, num, past, language }) {
  let range = LIVE, recorded = null, loadedAt = 0, live = null, shown = {};

  const krx = v => (v == null ? "–" : `${num(v, 2)} KRX`);
  const money = (v, digits = 2) => (v == null ? "–" : v.toLocaleString(language(), { style: "currency", currency: live.details.currency, minimumFractionDigits: digits, maximumFractionDigits: digits }));
  const small = v => money(v, v == null || Math.abs(v) >= 1 ? 2 : Math.abs(v) >= .01 ? 4 : 6);
  const about = text => (text === "–" ? text : `≈ ${text}`);

  // Rebuilds a part of the page only when its content has changed, so selected text and tooltips stay.
  function put(node, content, build) {
    const key = JSON.stringify([language(), content]);
    if (shown[node.id] === key) return;
    shown[node.id] = key;
    node.replaceChildren(...build(content));
  }

  // rows: { lead: [icon, value, note], rows: [[name, value, help, state]] }
  function facts(id, content) {
    put($(id), content, ({ lead, rows }) => [
      ...(lead ? [el("div", { className: "lead" }, icon(lead[0]), el("div", {}, el("p", { className: "val" }, lead[1]), el("p", { className: "mute" }, lead[2])))] : []),
      el("dl", {}, ...rows.map(([name, value, help, state]) => {
        const v = el("dd", { className: state || "" }, value);
        if (state === "on" || state === "off" || state === "idle") v.prepend(el("i", { className: `led ${{ on: "", off: "bad", idle: "warn" }[state]}` }));
        const row = el("div", { title: help ? T(help) : "" }, el("dt", {}, T(name)), v);
        return row;
      })),
    ]);
  }

  function wallet({ net, details: m }) {
    const w = m?.wallet;
    facts("p-wallet", {
      lead: ["wallet", krx(w?.krx), w?.krx == null ? T("Source: {src}", { src: T("unknown") }) : `≈ ${money(w.krx * m.price.fiat)} · ${T("Source: {src}", { src: T(w.source) })}`],
      rows: [
        m?.pool ? ["POOL PENDING", krx(w.pending), "Not yet paid out (per pool API). Unknown without an API URL in the start menu."] : ["ESCROW", krx(w?.escrow), "Share not yet released (bond)"],
        ["KRX price", m ? small(m.price.fiat) + (!m.price.live ? `  (${T("not live")})` : m.price.change == null ? "" : `  (${m.price.change > 0 ? "+" : ""}${num(m.price.change, 1)} %)`) : "–"],
        ["DAA SCORE", net.daa ? num(net.daa) : "–", net.source],
        ["NETWORK DIFF", net.difficulty ? `${num(net.difficulty / 1e6, 2)} M` : "–"],
        ["Network hashrate", net.mhs ? `${num(net.mhs / 1000, 2)} GH/s` : "–"],
      ],
    });
  }

  function earnings({ details: m }) {
    const e = m?.earn || {};
    facts("p-earn", {
      lead: ["coins", e.krx_day == null ? "–" : `≈ ${num(e.krx_day, 1)} ${T("KRX/day")}`, e.fiat_day == null ? T("Not enough data yet.") : `≈ ${small(e.fiat_day)} ${T("/ day")}`],
      rows: [
        ["KRX/block", e.per_block == null ? "–" : `${num(e.per_block, 4)}  (${small(e.fiat_block)})`, "KRX that reach you per block: tier reward, holder reward and service bond are counted in."],
        m?.pool ? ["Share of the network", e.share == null ? "–" : `${num(e.share * 100, 3)} %`] : ["Blocks per day", about(e.blocks_day == null ? "–" : num(e.blocks_day, 1))],
        ["POWER DRAW", e.watts ? T("{w} W avg (1 h)", { w: num(e.watts) }) : "–"],
        ["POWER COST / DAY", e.cost_day == null ? "–" : money(e.cost_day), "Only the GPU power draw is counted, not the rest of the PC."],
        ["NET / DAY", money(e.net_day), "Estimated earnings per day minus GPU power cost.", e.net_day < 0 ? "bad" : ""],
      ],
    });
  }

  function miner({ net, details: m }) {
    const s = m?.miner, all = s ? s.shares_ok + s.shares_bad : 0;
    facts("p-miner", {
      lead: m?.pool ? ["cube", num(s.shares_ok), T("SHARES (LOG)")] : ["cube", s ? num(s.blocks) : "–", T("BLOCKS (LOG)")],
      rows: [
        m?.pool ? ["REJECT-RATE", all ? `${num(100 * s.shares_bad / all, 1)} %` : "–", "Share of rejected/stale shares"] : ["BLOCKS / MIN", s?.blocks_min == null ? "–" : num(s.blocks_min, 2)],
        ["AI REQUESTS", s ? num(s.ai_requests) : "–", "Completed inferences in the log window"],
        ["Miner Log:", s?.log_ok ? s.log : T("not found"), "", s?.log_ok ? "on" : "off"],
        ["Node connection:", T(!net.own_node ? "Not used" : net.node ? "Connected" : "Disconnected"), "", !net.own_node ? "idle" : net.node ? "on" : "off"],
        ["Feed connection:", T(net.feed ? "Connected" : "Disconnected"), "", net.feed ? "on" : "off"],
      ],
    });
  }

  function holder({ details: m }) {
    $("holder-title").textContent = T(m?.pool ? "POOL HOLDER REWARD (24 H WINDOW)" : "MINER HOLDER REWARD (24 H WINDOW)");
    put($("holder"), m && [m.holder, m.ladder, m.pool, m.holder_address], c => {
      if (!c) return [el("p", { className: "mute" }, "–")];
      const [h, ladder, pool, address] = c;
      if (!h) {
        return [el("p", { className: "mute" }, T(!pool ? "Needs your wallet balance and a hashrate or 24 h of wallet history."
          : address ? "keryx-labs.com reports no mining in the last 24 h for this pool address, or the lookup is switched off."
            : "In pool mode the bracket belongs to the pool's mining address. Enter it in the start menu (Pool) to see how much of each block your pool keeps."))];
      }
      const steps = el("ol", { className: "ladder" }, ...ladder.map(([need, pct], i) => {
        const li = el("li", { className: i === h.index ? "me" : i < h.index ? "done" : "", title: `${i ? `≥ ${need}×` : `< ${ladder[1][0]}×`}: ${pct} %` },
          el("span", {}, `${pct} %`), el("i", { style: `height:${pct * .86}px` }), el("small", {}, `${need}×`));
        if (i === h.index) li.setAttribute("aria-current", "true");
        return li;
      }));
      const rows = [
        ["HOLDING RATIO", `${num(h.ratio, 1)}×`, "Wallet balance divided by your gross production of one day"],
        ["GROSS PRODUCTION 24 H", krx(h.production), "Base miner cut of your blocks in the last 24 h. This is the yardstick for the bracket, not what reached the wallet."],
        ["NEXT BRACKET", h.next_pct == null ? `✓ ${T("Full reward")}` : `${T("+{n} KRX", { n: num(h.missing) })} · ${T("for {p} % at {r}×", { p: num(h.next_pct), r: h.next_ratio })}`,
          "How many KRX you would need to hold additionally (or how many you could move without dropping a bracket)"],
        ...(h.income?.base == null ? [] : [["PAID TO WALLET 24 H", krx(h.income.paid || 0), "Part of the block rewards that reached your wallet directly"],
          ["TO ESCROW 24 H", krx(h.income.escrow || 0), "Part held in escrow (service bond). It is released later, which is why rewards show up with a delay."],
          ["BURNED 24 H", krx(h.income.burned || 0), "Part of the base reward you did not keep (bracket below 100 %, tier multiplier or strike burns)"],
          ["AI INFERENCE 24 H", krx(h.income.inference || 0), "Inference rewards paid to this address"]]),
      ];
      return [
        el("div", { className: "holder" },
          el("div", { className: "lead" }, icon("coins"), el("div", {}, el("p", { className: "val" }, `${num(h.pct, h.pct % 1 ? 1 : 0)} %`), el("p", { className: "mute" }, T("bracket {n} of {m}", { n: h.index, m: ladder.length - 1 })))), steps),
        el("div", { className: "facts" }, el("dl", { className: "cols" }, ...rows.map(([n, v, help]) => el("div", { title: T(help) }, el("dt", {}, T(n)), el("dd", {}, v))))),
        ...(h.probation ? [el("p", { className: "hint warn" }, T("Probation: your production more than doubled within the 24 h window, so keryx-labs counts 7.2 × your last 3 h as daily production. It clears within 24 h."))] : []),
        el("p", { className: "hint" }, `${T("Source: {src}", { src: T(h.source) })}`),
      ];
    });
  }

  function service({ details: m }) {
    const s = m?.service;
    $("service").hidden = !s;
    if (!s) return;
    $("service-title").textContent = T(m.pool ? "POOL INFERENCE SERVICE" : "INFERENCE SERVICE");
    const state = { Serving: "on", Struck: "idle", Suspended: "off" }[s.standing];
    facts("p-service", { rows: [
      ["STANDING", s.standing ? T(s.standing) : "–", m.first_contact
        ? "Serving: no open miss. Struck: missed a request assigned to its tier. Suspended: miner cut and service bond of its blocks are burned until the suspension ends."
        : "Serving: no open miss. Struck: missed a request assigned to its tier. Suspended: the miner cut of its blocks is burned until the suspension ends.", state],
      ["INFERENCES ANSWERED", s.answered == null ? "–" : num(s.answered), "Requests this address answered, first or not. Each valid answer clears strikes."],
      ["PAID ANSWERS", s.paid == null ? "–" : num(s.paid), "Answers that were paid an inference reward (counted about 12 h after the request)"],
      ["MISSES IN A ROW", s.misses == null ? "–" : `${num(s.misses)} · ${T("{n} strikes logged", { n: s.strikes })}`],
      ...(s.suspended_until == null ? [] : [["Suspended", T("Suspended until DAA {d}: the miner cut of your blocks is burned until then.", { d: num(s.suspended_until) }), "", "bad"]]),
      ...(s.burns ? [["BURNED", T("{n} escrow claims sentenced to burn ({k} KRX)", { n: s.burns, k: num(s.burned, 2) }), "", "bad"]] : []),
    ] });
  }

  function tiers({ details: m }) {
    put($("tiers"), m && [m.tiers, m.tier, m.first_contact], c => (!c ? [] : [
      el("thead", {}, el("tr", {}, ...["Tier", "Model", "VRAM", "Reward", "Price"].map(t => el("th", { scope: "col" }, T(t))))),
      el("tbody", {}, ...c[0].map(t => el("tr", { className: t.tier === c[1] ? "me" : "" }, el("th", { scope: "row" }, t.tier), el("td", {}, t.model),
        el("td", {}, `${t.vram} GB`), el("td", {}, `${t.reward} %`), el("td", {}, `${num(t.price, c[2] ? 3 : t.price * 10 % 1 ? 2 : 1)} KRX`)))),
    ]));
  }

  // --- charts: the live values of this page, or the history that the normal Sentinel records ---
  async function load() {
    const wanted = range;
    loadedAt = Date.now();
    try {
      const r = await fetch(`/api/history/${wanted}`);
      if (r.ok && wanted === range) recorded = await r.json();
    } catch { return; }       // the banner already says that the connection is lost
    if (live && wanted === range) charts();
  }
  function select(seconds) {
    range = seconds; recorded = null;
    for (const b of $("ranges").children) b.setAttribute("aria-pressed", b.value === String(range));
    if (range) load();
    if (live) charts();
  }
  function charts() {
    const now = Date.now() / 1000, col = name => (range ? recorded?.[name] || [] : past.map(p => p[name === "t" ? "time" : name]));
    const t = col("t"), to = range ? now : t.at(-1) ?? now, from = range ? now - range : Math.min(to - 60, t[0] ?? to);
    const n = live.details?.node_log;
    $("range-note").textContent = range && recorded && !t.length ? T("Nothing recorded yet. The normal Sentinel records the history while it runs.") : "";
    $("node-line").textContent = n ? `NODE · Peers ${n.out_peers ?? "–"}/${n.out_max ?? "–"} · ${n.blocks_s ? num(n.blocks_s, 1) : "–"} Blk/s · ${n.tpb ? num(n.tpb, 2) : "–"} TPB · Orphans ${n.orphans}` : "";
    for (const [id, , series, axis] of CHARTS) {
      drawChart($(id), { t, from, to, axis, gap: range ? (recorded?.step || 10) * 2.5 : 3, num, lang: language(),
        series: series.map(([name, key, unit, digits, color]) => ({ name: T(name), unit, digits, color, values: col(key) })) });
      for (const [, key, unit, digits] of series) {
        const v = col(key).at(-1);
        $(`${id}-${key}`).textContent = v == null ? "–" : `${num(v, digits)} ${unit}`;
      }
    }
  }

  return {
    build() {         // on start and after a change of language
      shown = {};
      $("ranges").replaceChildren(...RANGES.map(([s, name]) => el("button", { type: "button", value: s, onclick: () => select(s) }, T(name))));
      $("charts").replaceChildren(...CHARTS.map(([id, title, series]) => {
        const chart = document.createElementNS("http://www.w3.org/2000/svg", "svg");
        chart.id = id;
        chart.setAttribute("class", "chart");
        chart.setAttribute("role", "img");
        const legend = el("p", { className: "legend" }, ...series.map(([name, key, , , color]) => el("span", {}, el("i", { style: `background:${color}` }), T(name), " ", el("b", { id: `${id}-${key}` }, "–"))));
        return el("section", { className: "panel" }, el("div", { className: "in" }, el("h2", {}, T(title)), legend, chart, ...(id === "c-net" ? [el("p", { className: "hint", id: "node-line" })] : [])));
      }));
      select(range);
    },
    render(data) {
      live = data;
      for (const part of [wallet, earnings, miner, holder, service, tiers]) part(data);
      if (range && Date.now() - loadedAt > Math.max(15, recorded?.step || 0) * 1000) load();
      charts();
    },
    notes(m) {        // warnings and updates, above every tab
      put($("notes"), m && [m.alerts, m.updates], c => (!c ? [] : [
        ...c[0].map(([text, vars]) => el("p", { className: "lost" }, `${T("WARNING")}: ${T(text, vars)}`)),
        ...c[1].map(u => el("p", { className: "news" }, `${T("UPDATE AVAILABLE")}: ${T("{name}: local v{local} → new {new}", u)} `,
          ...(u.url ? [el("a", { href: u.url, target: "_blank", rel: "noopener" }, T("Open release"))] : []))),
      ]));
    },
  };
}

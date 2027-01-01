// Keryx Node Sentinel – Copyright (c) 2026 raran88 – GPL-3.0-only (see LICENSE)
// Building blocks that all tabs share: numbers, tables, forms, requests and the recorded history.
import { el, icon } from "./dom.js";

const RANGES = [[0, "Live"], [900, "15 min"], [3600, "1 h"], [21600, "6 h"], [86400, "24 h"]];

export function createKit({ T, num, language, currency }) {
  let shown = new WeakMap();
  const money = (v, digits = 2) => (v == null ? "–" : v.toLocaleString(language(), { style: "currency", currency: currency(), minimumFractionDigits: digits, maximumFractionDigits: digits }));

  const kit = {
    T, num, language, money,
    krx: (v, digits = 2) => (v == null ? "–" : `${num(v, digits)} KRX`),
    small: v => money(v, v == null || !v || Math.abs(v) >= 1 ? 2 : Math.abs(v) >= .01 ? 4 : 6),
    secs(v) {          // 0.8 s, 42 s, 3 min 05 s, 2 h 10 min
      if (v == null) return "–";
      const two = n => String(Math.floor(n)).padStart(2, "0");
      return v < 60 ? `${num(v, v < 10 ? 1 : 0)} s` : v < 3600 ? `${Math.floor(v / 60)} min ${two(v % 60)} s` : `${Math.floor(v / 3600)} h ${two(v % 3600 / 60)} min`;
    },
    reset() { shown = new WeakMap(); },        // after a change of language everything is built again

    // Rebuilds a part of the page only when its content has changed, so selected text, tooltips and forms stay.
    put(node, content, build) {
      const key = JSON.stringify([language(), content]) ?? "";
      if (shown.get(node) === key) return false;
      shown.set(node, key);
      node.replaceChildren(...build(content));
      return true;
    },

    // { lead: [icon, value, note], rows: [[name, value, help, state]] }
    facts(id, content) {
      const node = document.getElementById(id);
      kit.put(node, content, ({ lead, rows }) => [
        ...(lead ? [el("div", { className: "lead" }, icon(lead[0]), el("div", {}, el("p", { className: "val" }, lead[1]), el("p", { className: "mute" }, lead[2])))] : []),
        el("dl", {}, ...rows.map(([name, value, help, state]) => {
          const v = el("dd", { className: state || "" }, value);
          if (["on", "off", "idle"].includes(state)) v.prepend(kit.led(state));
          return el("div", { title: help ? T(help) : "" }, el("dt", {}, T(name)), v);
        })),
      ]);
    },
    led: state => el("i", { className: `led ${{ on: "", ok: "", off: "bad", bad: "bad", idle: "warn", warn: "warn" }[state]}` }),

    // rows: [name, icon, value, unit, note, help]
    cards(id, rows) {
      kit.put(document.getElementById(id), rows, list => list.map(([name, ic, value, unit, note, help]) => el("div", { className: "card plain", title: help ? T(help) : "" }, icon(ic),
        el("div", {}, el("h3", {}, T(name)), el("p", { className: "val" }, value, " ", el("small", {}, unit || ""))), el("p", { className: "note" }, note || "\u00a0"))));
    },

    // head: names; rows: { cells, me }. A cell is text or an element, the first one is the row's heading. left: columns with text
    table(head, rows, left = 2) {
      const t = el("table", { className: "tbl" }, el("thead", {}, el("tr", {}, ...head.map(h => el("th", { scope: "col" }, T(h))))),
        el("tbody", {}, ...rows.map(r => el("tr", { className: r.me ? "me" : "" }, ...r.cells.map((c, i) => el(i ? "td" : "th", i ? {} : { scope: "row" }, c))))));
      t.style.setProperty("--left", left);
      for (const tr of t.rows) [...tr.cells].forEach((c, i) => c.classList.toggle("text", i < left));
      return t;
    },

    // one labelled field of a form
    field(label, input, help) {
      return el("label", { className: input.type === "checkbox" ? "check" : "field", title: help ? T(help) : "" }, el("span", {}, label), input);
    },
    number: (name, value, min, max, step, props = {}) => el("input", { type: "number", name, min, max, step, value, inputMode: "decimal", ...props }),
    select: (name, options, value) => {
      const s = el("select", { name }, ...options.map(([v, text]) => el("option", { value: v }, text)));
      s.value = value;
      return s;
    },
    button: (text, onclick, props = {}) => el("button", { type: "button", className: "btn", onclick, ...props }, T(text)),

    async get(url) {
      const r = await fetch(url, { headers: { "x-lang": language() } });
      if (!r.ok) throw new Error(`HTTP ${r.status}`);
      return r.json();
    },
    // Sends JSON. The extra header proves to the server that the request comes from its own page.
    async post(url, body = {}, signal) {
      const r = await fetch(url, { method: "POST", headers: { "content-type": "application/json", "x-sentinel": "1", "x-lang": language() }, body: JSON.stringify(body), signal });
      const answer = await r.json().catch(() => null);
      if (!r.ok) throw Object.assign(new Error(typeof answer?.detail === "string" ? T(answer.detail) : `HTTP ${r.status}`), { status: r.status });
      return answer;
    },
  };
  return kit;
}

/* Buttons "Live / 15 min / … / 24 h" with the history of one kind (rig, gpus, farm) behind them. range is 0 for live values. */
export function recorder(kit, kind, redraw, { live = true } = {}) {
  let node = null, at = 0;
  const h = {
    range: live ? 0 : 900, data: null,
    build(target) {
      node = target;
      const buttons = RANGES.filter(([s]) => live || s).map(([s, name]) => el("button", { type: "button", value: s, onclick: () => h.select(s) }, kit.T(name)));
      const seg = el("div", { className: "seg" }, ...buttons);
      seg.setAttribute("role", "group");
      node.replaceChildren(seg, el("p", { className: "mute" }));
      mark();
    },
    select(seconds) { h.range = seconds; h.data = null; mark(); if (seconds) load(); redraw(); },
    tick() { if (h.range && Date.now() - at > Math.max(15, h.data?.step || 0) * 1000) load(); },
  };
  function mark() {
    for (const b of node.firstChild.children) b.setAttribute("aria-pressed", b.value === String(h.range));
    node.lastChild.textContent = h.range && h.data && !h.data.t.length ? kit.T("Nothing recorded yet. The Sentinel records the history while it runs.") : "";
  }
  async function load() {
    const wanted = h.range;
    at = Date.now();
    try {
      const r = await fetch(`/api/history/${kind}/${wanted}`);
      if (!r.ok || wanted !== h.range) return;
      h.data = await r.json();
    } catch { return; }       // the banner already says that the connection is lost
    mark(); redraw();
  }
  return h;
}

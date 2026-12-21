// Keryx Node Sentinel – Copyright (c) 2026 RaRan88 – MIT License (see LICENSE)
import { createRig, setNumberFormat } from "./rig3d.js";

const $ = id => document.getElementById(id), root = document.documentElement;
const store = {   // the preview keeps its two choices in the browser and leaves the settings file alone
  get(k) { try { return localStorage.getItem("ks-" + k); } catch { return null; } },
  set(k, v) { try { localStorage.setItem("ks-" + k, v); } catch { /* private window */ } },
};

// tab id, English name (translated like everywhere else), icon, step of the rebuild that brings it
const TABS = [["mining", "MINING & RIG", "pick", 2], ["earnings", "EARNINGS & POOLS", "coins", 3], ["gpus", "GPUS", "chip", 3], ["farm", "FARM", "cube", 3],
  ["ai", "AI & INFERENCE", "brain", 4], ["gateway", "GATEWAY", "plug", 4], ["ask", "ASK KERYX AI", "brain", 4], ["settings", "SETTINGS & INFO", "gear", 5]];
const HISTORY = 300;     // live values kept for the charts (seconds since the page was opened)

let config, lang = "en", words = {}, live = null, tab = TABS[0][0], connected = false;
const past = [], rig = createRig($("rig"));

// --- language: the English text is the key, the translations come from i18n.py (a few keys contain "&amp;") ---
const T = (text, vars = {}) => (words[text] || text).replace(/&amp;/g, "&").replace(/\{(\w+)\}/g, (m, k) => (k in vars ? vars[k] : m));
const num = (v, digits = 0) => v.toLocaleString(lang, { minimumFractionDigits: digits, maximumFractionDigits: digits });
setNumberFormat(v => num(v, 2));

async function getJson(url) {
  const r = await fetch(url);
  if (!r.ok) throw new Error(`${url}: ${r.status}`);
  return r.json();
}

async function setLang(code) {
  words = await getJson(`/api/i18n/${code}`);
  lang = root.lang = $("lang").value = code;
  for (const e of document.querySelectorAll("[data-t]")) e.textContent = T(e.dataset.t);
  $("start").setAttribute("aria-label", T("Settings"));
  $("start").title = T("Settings");
  buildTabs(); buildCards(); showTab(); renderLive(); tick();
}

// small helpers: el("p", {className: "mute"}, "text", child) – text is always inserted as text, never as HTML
function el(tag, props = {}, ...children) {
  const e = Object.assign(document.createElement(tag), props);
  e.append(...children);
  return e;
}
function svg(tag, attrs = {}, ...children) {
  const e = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
  e.append(...children);
  return e;
}
const icon = name => svg("svg", { class: "ic", "aria-hidden": "true" }, svg("use", { href: `icons.svg#${name}` }));

// --- tabs in the taskbar ---
function buildTabs() {
  $("tabs").replaceChildren(...TABS.map(([id, name, ic]) => {
    const b = el("button", { type: "button", id: `tab-${id}`, title: T(name), onclick: () => selectTab(id) }, icon(ic), el("span", {}, T(name)));
    b.setAttribute("role", "tab");
    b.setAttribute("aria-label", T(name));
    b.setAttribute("aria-controls", "panel");
    return b;
  }));
}

function showTab() {
  const [, name, ic, step] = TABS.find(t => t[0] === tab);
  for (const b of $("tabs").children) {
    const on = b.id === `tab-${tab}`;
    b.setAttribute("aria-selected", on);
    b.tabIndex = on ? 0 : -1;
  }
  $("panel").setAttribute("aria-labelledby", `tab-${tab}`);
  $("mining").hidden = tab !== "mining";
  $("soon").hidden = tab === "mining";
  $("soon-name").textContent = T(name);
  $("soon-step").textContent = T("Step {n} of 5", { n: step });
  $("soon-ic").setAttribute("href", `icons.svg#${ic}`);
}

function selectTab(id, focus = false) {
  tab = id;
  history.replaceState(null, "", `#${id}`);
  showTab(); renderLive();
  const b = $(`tab-${id}`);
  b.scrollIntoView({ block: "nearest", inline: "center" });
  if (focus) b.focus();
}

$("tabs").addEventListener("keydown", e => {
  const n = TABS.length, i = TABS.findIndex(t => t[0] === tab);
  const to = { ArrowRight: (i + 1) % n, ArrowLeft: (i + n - 1) % n, Home: 0, End: n - 1 }[e.key];
  if (to === undefined) return;
  e.preventDefault();
  selectTab(TABS[to][0], true);
});

// --- numbers that count to their new value instead of jumping ---
const shown = new Map();
function count(node, value, digits) {
  const text = v => (v == null ? "–" : num(v, digits));
  const old = shown.get(node);
  if (old?.target === value && old.lang === lang) return;
  cancelAnimationFrame(old?.frame);
  const from = old?.now, state = { target: value, now: value, lang, frame: 0 };
  shown.set(node, state);
  if (value == null || from == null || root.classList.contains("still")) { node.textContent = text(value); return; }
  const start = performance.now();
  const step = t => {
    const u = Math.min(1, Math.max(0, (t - start) / 600));
    state.now = from + (value - from) * (1 - (1 - u) ** 3);
    node.textContent = text(state.now);
    if (u < 1) state.frame = requestAnimationFrame(step);
  };
  state.frame = requestAnimationFrame(step);
}

// --- value cards ---
const eff = v => (v.mhs > 0 && v.watt > 0 ? v.mhs * 1000 / v.watt : null);
const CARDS = [   // name, icon, unit, digits, value, note, state
  ["HASHRATE", "pick", "MH/s", 2, v => v.mhs, v => T({ api: "from the miner API", log: "from the miner log" }[v.source] || "miner not found"), v => (v.source ? "" : "warn")],
  ["GPU TEMP", "thermo", "°C", 0, v => v.temp, v => hottest(v), v => (v.temp >= 85 ? "bad" : v.temp >= 78 ? "warn" : "")],
  ["POWER DRAW", "bolt", "W", 0, v => v.watt, v => T(v.watt == null ? "no sensor data" : "sum of all cards"), () => ""],
  ["EFFICIENCY", "gauge", "kH/s per W", 1, eff, () => "", () => ""],
  ["VRAM USAGE", "chip", "%", 0, v => v.vram, v => T(v.vram == null ? "no sensor data" : "average of all cards"), () => ""],
  ["SYSTEM RAM", "ram", "%", 0, v => v.ram, () => "", v => (v.ram >= 95 ? "warn" : "")],
];
function hottest(v) {
  const g = v.temp == null ? null : v.gpus.find(x => x.temp === v.temp);
  return g ? `${T("Hottest GPU")}: GPU ${g.index}` : T("no sensor data");
}

let cardNodes = [];
function buildCards() {
  cardNodes = CARDS.map(([name, ic, unit]) => {
    const value = el("span", {}, "–"), note = el("p", { className: "note" }), spark = svg("svg", { class: "spark", preserveAspectRatio: "none", viewBox: "0 0 100 38", "aria-hidden": "true" });
    const box = el("div", { className: "card" }, icon(ic), el("div", {}, el("h3", {}, T(name)), el("p", { className: "val" }, value, " ", el("small", {}, T(unit)))), note, spark);
    return { box, value, note, spark };
  });
  $("cards").replaceChildren(...cardNodes.map(c => c.box));
}

// --- charts: the last minutes, drawn from the values this page has received ---
function range(values, room) {
  const ok = values.filter(v => v != null);
  if (!ok.length) return null;
  const lo = Math.min(...ok), hi = Math.max(...ok), pad = Math.max((hi - lo) * .25, hi * room, .01);
  return [Math.max(0, lo - pad), hi + pad];
}
const span = values => Math.max(60, values.length);     // starts with one minute and grows up to HISTORY
function linePath(values, [lo, hi], x, y, w, h) {       // gaps (null) interrupt the line
  const n = span(values);
  let d = "", pen = false;
  values.forEach((v, i) => {
    if (v == null) { pen = false; return; }
    d += `${pen ? "L" : "M"}${(x + w * (n - values.length + i) / (n - 1)).toFixed(2)} ${(y + h - h * (v - lo) / (hi - lo)).toFixed(2)}`;
    pen = true;
  });
  return d;
}
function areaOf(line, bottom) {                         // the area below every unbroken piece of the line
  return line.split("M").slice(1).map(p => {
    const pts = p.split("L"), x0 = pts[0].split(" ")[0], x1 = pts.at(-1).split(" ")[0];
    return `M${p}L${x1} ${bottom}L${x0} ${bottom}Z`;
  }).join("");
}
function fade(id, color, strength) {
  return svg("defs", {}, svg("linearGradient", { id, x1: 0, y1: 0, x2: 0, y2: 1 },
    svg("stop", { offset: 0, "stop-color": color, "stop-opacity": strength }), svg("stop", { offset: 1, "stop-color": color, "stop-opacity": 0 })));
}

function drawSpark(node, values, id, color) {
  const r = range(values, .05), line = r ? linePath(values, r, 0, 4, 100, 32) : "";
  node.replaceChildren(fade(id, color, .3), svg("path", { d: areaOf(line, 38), fill: `url(#${id})` }), svg("path", { d: line, fill: "none", stroke: color, "stroke-width": 1.5, "stroke-opacity": .8 }));
}

function drawChart(node, values, color, digits, name) {
  const W = node.clientWidth, H = node.clientHeight, r = range(values, .06), L = 52, B = 24, w = W - L - 14, h = H - B - 10;
  if (!W) return;
  node.setAttribute("viewBox", `0 0 ${W} ${H}`);
  const parts = [fade(`f-${node.id}`, color, .34)];
  for (let i = 0; i <= 4; i++) {
    const y = 10 + h * i / 4;
    parts.push(svg("line", { class: "grid", x1: L, x2: W - 14, y1: y, y2: y }));
    if (r) parts.push(svg("text", { x: L - 10, y: y + 5, "text-anchor": "end" }, num(r[1] - (r[1] - r[0]) * i / 4, digits)));
  }
  const now = Date.now();
  for (let m = 0; m <= 5; m++) {
    const x = L + w * m / 5;
    parts.push(svg("line", { class: "grid", x1: x, x2: x, y1: 10, y2: 10 + h }));
    parts.push(svg("text", { x, y: H - 3, "text-anchor": m === 5 ? "end" : "middle" }, new Date(now - (5 - m) * span(values) * 200).toLocaleTimeString(lang, { hour: "2-digit", minute: "2-digit", second: "2-digit" })));
  }
  const last = values.at(-1);
  if (r) {
    const line = linePath(values, r, L, 10, w, h);
    parts.push(svg("path", { d: areaOf(line, 10 + h), fill: `url(#f-${node.id})` }),
      svg("path", { d: line, fill: "none", stroke: color, "stroke-width": 7, "stroke-opacity": .16, "stroke-linejoin": "round" }),
      svg("path", { d: line, fill: "none", stroke: color, "stroke-width": 2.2, "stroke-linejoin": "round" }));
    if (last != null) {
      const y = 10 + h - h * (last - r[0]) / (r[1] - r[0]);
      parts.push(svg("circle", { cx: L + w, cy: y, r: 9, fill: color, "fill-opacity": .22 }), svg("circle", { cx: L + w, cy: y, r: 4, fill: "#fff" }));
    }
  }
  node.setAttribute("aria-label", `${T(name)}: ${last == null ? "–" : num(last, digits)}`);
  node.replaceChildren(...parts);
}

// --- live values ---
function renderLive() {
  const ok = connected && live?.mining && live.gpus.every(g => g.state === "ok");
  $("led").className = `led ${!connected ? "bad" : ok ? "" : "warn"}`;
  $("state").textContent = T(ok ? "System active" : "Limited");
  if (!live) return;
  $("live").textContent = `${T(live.mining ? "Live" : "Not mining")} · ${live.rig}`;
  $("live").classList.toggle("off", !live.mining);
  const n = live.gpus.length;
  $("hero-sub").textContent = !n ? T("No GPU readings yet") : n === 1 ? live.gpus[0].name : `${n} GPUs`;
  count($("hero-mhs"), live.mhs, 2);
  if (tab !== "mining") return;
  CARDS.forEach(([, , , digits, value, note, state], i) => {
    const c = cardNodes[i], s = state(live);
    count(c.value, value(live), digits);
    c.note.textContent = note(live) || "\u00a0";
    c.box.className = `card ${s}`;
    drawSpark(c.spark, past.map(value), `s${i}`, s === "bad" ? "#ff5f6d" : s === "warn" ? "#ffc247" : "#3dff5f");
  });
  drawChart($("c-mhs"), past.map(v => v.mhs), "#3dff5f", 2, "HASHRATE (MH/S)");
  drawChart($("c-watt"), past.map(v => v.watt), "#38b6ff", 0, "POWER DRAW (W)");
  rig.set(live.gpus);
}

function receive(data) {
  if (live?.accepted != null && data.accepted > live.accepted) rig.pulse();     // the coin lights up
  const gap = past.length ? Math.round(data.time - past.at(-1).time) - 1 : 0;
  if (gap > 2) {       // seconds without values stay empty in the charts
    for (let i = 0; i < Math.min(gap, HISTORY); i++) past.push({ time: past.at(-1).time + 1, gpus: [] });
  }
  if (!past.length || data.time - past.at(-1).time > .5) past.push(data);
  past.splice(0, past.length - HISTORY);
  live = data;
  renderLive();
}

// One WebSocket while the page is visible. In the background it is closed, so nothing is read for nobody.
let ws = null, retry = 0, wait = 1000;
function connect() {
  clearTimeout(retry);
  if (document.hidden || ws) return;
  const sock = ws = new WebSocket(`${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/ws`);
  sock.onmessage = e => { wait = 1000; connected = true; $("lost").hidden = true; receive(JSON.parse(e.data)); };
  sock.onclose = () => {
    if (ws !== sock) return;       // closed on purpose because the page went into the background
    ws = null; connected = false;
    $("lost").hidden = false;
    renderLive();
    retry = setTimeout(connect, wait);
    wait = Math.min(wait * 2, 15000);
  };
}
document.addEventListener("visibilitychange", () => {
  if (document.hidden) { const s = ws; ws = null; s?.close(); clearTimeout(retry); } else connect();
});

// --- animation switch, pause after 20 s without mouse or keyboard, light under the mouse pointer ---
const reduced = matchMedia("(prefers-reduced-motion: reduce)");
function setAnim(on) {
  $("anim").checked = on;
  root.classList.toggle("still", !on);
  rig.setStill(!on);
}
$("anim").addEventListener("change", e => { store.set("anim", e.target.checked ? "1" : "0"); setAnim(e.target.checked); });

let idle = 0;
function wake() {
  root.classList.remove("idle");
  clearTimeout(idle);
  idle = setTimeout(() => root.classList.add("idle"), 20000);
}
for (const e of ["pointermove", "pointerdown", "keydown", "wheel", "touchstart"]) addEventListener(e, wake, { passive: true });
addEventListener("pointermove", e => {
  if (e.pointerType !== "mouse" || root.classList.contains("still")) return;
  root.style.setProperty("--mx", `${e.clientX}px`);
  root.style.setProperty("--my", `${e.clientY}px`);
}, { passive: true });
wake();

const tick = () => { $("clock").textContent = new Date().toLocaleTimeString(lang, { hour: "2-digit", minute: "2-digit" }); };
setInterval(tick, 5000);

async function start() {
  try {
    config = await getJson("/api/config");
  } catch {
    $("lost").hidden = false;
    setTimeout(start, 3000);
    return;
  }
  $("ver").textContent = `Keryx Node Sentinel ${config.version}`;
  for (const a of document.querySelectorAll(".classic")) a.href = `http://localhost:${config.classic_port}`;
  $("lang").replaceChildren(...Object.entries(config.langs).map(([k, v]) => el("option", { value: k }, v)));
  $("lang").addEventListener("change", e => { store.set("lang", e.target.value); setLang(e.target.value).catch(() => { $("lost").hidden = false; }); });
  const anim = store.get("anim");
  setAnim(anim == null ? !config.still && !reduced.matches : anim === "1");
  const wanted = location.hash.slice(1);
  if (TABS.some(t => t[0] === wanted)) tab = wanted;
  const saved = store.get("lang");
  await setLang(saved in config.langs ? saved : config.lang).catch(() => setLang("en"));
  $("lost").hidden = true;
  connect();
}
start();

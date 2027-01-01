// Keryx Node Sentinel – Copyright (c) 2026 raran88 – GPL-3.0-only (see LICENSE)
import { createRig, setNumberFormat } from "./rig3d.js";
import { createAi } from "./ai.js";
import { createCoin } from "./coin.js";
import { drawSpark } from "./charts.js";
import { el, icon, svg } from "./dom.js";
import { createEarnings } from "./earnings.js";
import { createFarm } from "./farm.js";
import { createGateway } from "./gateway.js";
import { createGpus } from "./gpus.js";
import { createKit } from "./kit.js";
import { createInfo } from "./info.js";
import { createMining } from "./mining.js";
import { createSettings } from "./settings.js";
import { createGuard } from "./wallet.js";
import { createWatch } from "./watch.js";

const $ = id => document.getElementById(id), root = document.documentElement;
const store = {   // language and animation of this browser; a phone can use another language than the PC
  get(k) { try { return localStorage.getItem("ks-" + k); } catch { return null; } },
  set(k, v) { try { localStorage.setItem("ks-" + k, v); } catch { /* private window */ } },
};

// tab id, English name (translated like everywhere else), icon
const TABS = [["mining", "MINING & RIG", "pick"], ["earnings", "EARNINGS & POOLS", "coins"], ["gpus", "GPUS", "chip"], ["farm", "FARM", "cube"],
  ["ai", "AI & INFERENCE", "brain"], ["gateway", "GATEWAY", "plug"], ["ask", "ASK KERYX AI", "brain"], ["coin", "COIN CHECK", "shield"], ["settings", "SETTINGS & INFO", "gear"]];
const HISTORY = 300;     // live values kept for the charts (seconds since the page was opened)

let config, lang = "en", words = {}, live = null, tab = TABS[0][0], connected = false;
const past = [], rig = createRig($("rig"));      // past: the scalar values of every live update

// --- language: the English text is the key, the translations come from i18n.py (a few keys contain "&amp;") ---
const T = (text, vars = {}) => (words[text] || text).replace(/&amp;/g, "&").replace(/\{(\w+)\}/g, (m, k) => (k in vars ? vars[k] : m));
const num = (v, digits = 0) => v.toLocaleString(lang, { minimumFractionDigits: digits, maximumFractionDigits: digits });
setNumberFormat(v => num(v, 2));
const kit = createKit({ T, num, language: () => lang, currency: () => live?.details?.currency || "USD" });
const mining = createMining(kit, past), gateway = createGateway(kit, id => selectTab(id));
const settings = createSettings(kit, { langs: () => config.langs, language: () => lang, setLang: chooseLang, saved: () => info.refresh() });
const guard = createGuard(kit);
const info = createInfo(kit, { key: settings.key, egg: on => { egg.on = on; egg.draw(); } });
const watch = createWatch(kit, { open() { selectTab("mining"); $("watch").scrollIntoView({ block: "start" }); }, settings() { selectTab("settings"); settings.open("watch"); } });
const PAGES = { mining, earnings: createEarnings(kit), gpus: createGpus(kit, past), farm: createFarm(kit), ai: createAi(kit), ...gateway, coin: createCoin(kit),
  settings: { build() { settings.build(); info.build(); }, render: info.render, show: settings.show } };

async function getJson(url) {
  const r = await fetch(url);
  if (!r.ok) throw new Error(`${url}: ${r.status}`);
  return r.json();
}

async function chooseLang(code) {       // the PC's choice also counts for messages and for new browsers
  store.set("lang", code);
  kit.post("/api/settings", { lang: code }).catch(() => { /* the page itself still changes */ });
  await setLang(code).catch(() => { $("lost").hidden = false; });
}
async function setLang(code) {
  words = await getJson(`/api/i18n/${code}`);
  lang = root.lang = $("lang").value = code;
  for (const e of document.querySelectorAll("[data-t]")) e.textContent = T(e.dataset.t);
  $("start").setAttribute("aria-label", T("Settings"));
  $("start").title = T("Settings");
  kit.reset(); buildTabs(); buildCards();
  for (const p of Object.values(PAGES)) p.build();
  showTab(); renderLive(); egg.draw(); tick();
}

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
  for (const b of $("tabs").children) {
    const on = b.id === `tab-${tab}`;
    b.setAttribute("aria-selected", on);
    b.tabIndex = on ? 0 : -1;
  }
  $("panel").setAttribute("aria-labelledby", `tab-${tab}`);
  for (const id of Object.keys(PAGES)) $(id).hidden = tab !== id;
  PAGES[tab].show?.();
}

function selectTab(id, focus = false) {
  tab = id;
  history.replaceState(null, "", `#${id}`);
  showTab(); renderLive();
  const b = $(`tab-${id}`);
  b.scrollIntoView({ block: "nearest", inline: "center" });
  if (focus) b.focus();
}

addEventListener("hashchange", () => {      // a link or a changed address
  const id = location.hash.slice(1);
  if (id !== tab && TABS.some(t => t[0] === id)) selectTab(id);
});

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
  mining.notes(live);
  guard.render(live.guard);
  watch.render(live.watch);
  if (tab !== "mining") { PAGES[tab].render(live); return; }
  CARDS.forEach(([, , , digits, value, note, state], i) => {
    const c = cardNodes[i], s = state(live);
    count(c.value, value(live), digits);
    c.note.textContent = note(live) || "\u00a0";
    c.box.className = `card ${s}`;
    drawSpark(c.spark, past.map(value), `s${i}`, s === "bad" ? "#ff5f6d" : s === "warn" ? "#ffc247" : "#3dff5f");
  });
  mining.render(live);
  rig.set(live.gpus);
}

function receive(data) {
  if (data.version !== config.version) { location.reload(); return; }        // the Sentinel was updated: load its new page
  if (live?.accepted != null && data.accepted > live.accepted) rig.pulse();     // the coin lights up
  const gap = past.length ? Math.round(data.time - past.at(-1).time) - 1 : 0;
  if (gap > 2) {       // seconds without values stay empty in the charts
    for (let i = 0; i < Math.min(gap, HISTORY); i++) past.push({ time: past.at(-1).time + 1 });
  }
  if (!past.length || data.time - past.at(-1).time > .5) past.push({ time: data.time, mhs: data.mhs, watt: data.watt, temp: data.temp, vram: data.vram, ram: data.ram, bpm: data.net.bpm,
    gpus: Object.fromEntries(data.gpus.map(g => [g.index, { mhs: g.mhs, temp: g.temp }])) });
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

// --- there is nothing to see here ---
const egg = {
  on: new URLSearchParams(location.search).has("egg"), at: 0,
  lines: ["Blocks are found one hash at a time.", "A GPU that holds a whole model in VRAM is a proud GPU.", "Hashrate goes up, electricity bill goes up – the circle of mining.", "The best optimization is a clean dust filter.",
    "Every answer is a public on-chain transaction from a proven model.", "Patience is a proof-of-work too.", "Today's forecast: 100 % chance of blocks (somewhere).", "Keep calm and keep mining."],
  draw() {
    $("egg").replaceChildren(...(egg.on ? [el("section", { className: "panel egg" }, el("div", { className: "in" }, el("h2", {}, "EASTER EGG"), el("p", { className: "big" }, "⛏ K R X ⛏"), el("p", {}, T(egg.lines[egg.at++ % egg.lines.length])),
      el("p", { className: "mute" }, `Keryx Node Sentinel ${config.version} · ${T("made by raran88 (GitHub: {who}) with too much coffee ☕", { who: "neuralmarscore" })}`)))] : []));
  },
};
setInterval(() => { if (egg.on) egg.draw(); }, 10000);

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
  const bootVer = document.querySelector("#boot .bver");       // gone when the boot screen was not shown
  if (bootVer) bootVer.textContent = `KERYX NODE OS · v${config.version}`;
  $("ver").textContent = `Keryx Node Sentinel ${config.version}`;
  $("lang").replaceChildren(...Object.entries(config.langs).map(([k, v]) => el("option", { value: k }, v)));
  $("lang").addEventListener("change", e => chooseLang(e.target.value));
  const anim = store.get("anim");
  setAnim(anim == null ? !config.still && !reduced.matches : anim === "1");
  $("privacy").hidden = config.privacy_ack;
  $("privacy-ok").onclick = () => { $("privacy").hidden = true; kit.post("/api/settings", { privacy_ack: true }).catch(() => { $("privacy").hidden = false; }); };
  $("open-settings").onclick = () => { $("menu").hidePopover(); selectTab("settings"); };
  const wanted = location.hash.slice(1);
  if (TABS.some(t => t[0] === wanted)) tab = wanted;
  const saved = store.get("lang");
  await setLang(saved in config.langs ? saved : config.lang).catch(() => setLang("en"));
  $("lost").hidden = true;
  connect();
}
start();

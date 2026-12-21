// Keryx Node Sentinel – Copyright (c) 2026 RaRan88 – MIT License (see LICENSE)
import { createRig } from "./rig3d.js";

const $ = id => document.getElementById(id);
const store = {   // the preview keeps its two choices in the browser and leaves the settings file alone
  get(k) { try { return localStorage.getItem("ks-" + k); } catch { return null; } },
  set(k, v) { try { localStorage.setItem("ks-" + k, v); } catch { /* private window */ } },
};

// tab id, English name (translated like everywhere else), step of the rebuild that brings it
const TABS = [["mining", "MINING & RIG", 2], ["earnings", "EARNINGS & POOLS", 3], ["gpus", "GPUS", 3], ["farm", "FARM", 3],
  ["ai", "AI & INFERENCE", 4], ["gateway", "GATEWAY", 4], ["ask", "ASK KERYX AI", 4], ["settings", "SETTINGS & INFO", 5]];

let config, lang = "en", words = {}, live = null, tab = TABS[0][0];
const rig = createRig($("rig"));

// --- language: the English text is the key, the translations come from i18n.py ---
const T = (text, vars = {}) => (words[text] || text).replace(/\{(\w+)\}/g, (m, k) => (k in vars ? vars[k] : m));
const num = (v, digits = 0) => v.toLocaleString(lang, { minimumFractionDigits: digits, maximumFractionDigits: digits });

async function getJson(url) {
  const r = await fetch(url);
  if (!r.ok) throw new Error(`${url}: ${r.status}`);
  return r.json();
}

async function setLang(code) {
  words = await getJson(`/api/i18n/${code}`);
  lang = code;
  document.documentElement.lang = code;
  $("lang").value = code;
  for (const el of document.querySelectorAll("[data-t]")) el.textContent = T(el.dataset.t);
  renderTabs(); renderPanel(); renderLive();
}

// small helper: el("p", {className: "mute"}, "text", child) – text is always inserted as text, never as HTML
function el(tag, props = {}, ...children) {
  const e = Object.assign(document.createElement(tag), props);
  e.append(...children);
  return e;
}

// --- tabs ---
function renderTabs() {
  $("tabs").replaceChildren(...TABS.map(([id, name]) => {
    const b = el("button", { type: "button", id: `tab-${id}`, onclick: () => selectTab(id) }, T(name));
    b.setAttribute("role", "tab");
    b.setAttribute("aria-controls", "panel");
    b.setAttribute("aria-selected", id === tab);
    b.tabIndex = id === tab ? 0 : -1;
    return b;
  }));
  $("panel").setAttribute("aria-labelledby", `tab-${tab}`);
}

function selectTab(id, focus = false) {
  tab = id;
  history.replaceState(null, "", `#${id}`);
  for (const b of $("tabs").children) {
    const on = b.id === `tab-${id}`;
    b.setAttribute("aria-selected", on);
    b.tabIndex = on ? 0 : -1;
    if (on) { b.scrollIntoView({ block: "nearest", inline: "nearest" }); if (focus) b.focus(); }
  }
  $("panel").setAttribute("aria-labelledby", `tab-${id}`);
  renderPanel();
}

$("tabs").addEventListener("keydown", e => {
  const n = TABS.length, i = TABS.findIndex(t => t[0] === tab);
  const to = { ArrowRight: (i + 1) % n, ArrowLeft: (i + n - 1) % n, Home: 0, End: n - 1 }[e.key];
  if (to === undefined) return;
  e.preventDefault();
  selectTab(TABS[to][0], true);
});

function renderPanel() {
  const [, name, step] = TABS.find(t => t[0] === tab);
  $("panel").replaceChildren(
    el("h2", {}, T(name)),
    el("p", {}, `${T("This tab is still being rebuilt.")} ${T("Until then you find it in the normal Sentinel.")}`),
    el("p", { className: "mute" }, T("Step {n} of 5", { n: step })),
    el("a", { className: "btn", href: `http://localhost:${config.classic_port}`, target: "_blank", rel: "noopener" }, T("Open the normal Sentinel")));
}

// --- live values ---
function tile(name, value, note, state = "") {
  return el("div", { className: "tile" }, el("h2", {}, name), el("p", { className: "val" }, value), el("span", { className: `pill ${state}` }, note));
}

function renderLive() {
  if (!live) return;
  const { gpus } = live, bad = gpus.filter(g => g.state !== "ok").length;
  const mhs = live.mhs == null ? "–" : `${num(live.mhs, 2)} MH/s`;
  $("live").textContent = `${T(live.mining ? "Live" : "Not mining")} · ${live.rig}`;
  $("live").classList.toggle("off", !live.mining);
  $("hero-mhs").textContent = mhs;
  $("hero-sub").textContent = gpus.length === 1 ? gpus[0].name : `${gpus.length} GPUs`;
  const tempState = live.temp == null ? null : gpus.find(g => g.temp === live.temp);
  $("tiles").replaceChildren(
    tile(T("Hashrate"), mhs, T({ api: "from the miner API", log: "from the miner log" }[live.source] || "miner not found"), live.source ? "ok" : "warn"),
    tile(T("Hottest GPU"), live.temp == null ? "–" : `${num(live.temp)} °C`, tempState ? `GPU ${tempState.index} · ${tempState.name}` : T("no sensor data"), tempState ? (live.temp >= 85 ? "bad" : live.temp >= 78 ? "warn" : "ok") : ""),
    tile(T("GPU power"), live.watt == null ? "–" : `${num(live.watt)} W`, T(live.watt == null ? "no sensor data" : "sum of all cards")),
    tile(T("Graphics cards"), num(gpus.length), !gpus.length ? T("No GPU readings yet") : bad ? T("{n} need attention", { n: bad }) : T("all OK"), !gpus.length ? "" : bad ? "warn" : "ok"));
  rig.set(gpus, { none: T("No GPU readings yet"), shares: T("shares"), mhs: v => num(v, 2) });
  $("rig").setAttribute("aria-label", T("3D view of your graphics cards"));
}

// One WebSocket while the page is visible. In the background it is closed, so nothing is read for nobody.
let ws = null, retry = 0, wait = 1000;
function connect() {
  clearTimeout(retry);
  if (document.hidden || ws) return;
  const sock = ws = new WebSocket(`${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/ws`);
  sock.onmessage = e => { live = JSON.parse(e.data); wait = 1000; $("lost").hidden = true; renderLive(); };
  sock.onclose = () => {
    if (ws !== sock) return;       // closed on purpose because the page went into the background
    ws = null;
    $("lost").hidden = false;
    retry = setTimeout(connect, wait);
    wait = Math.min(wait * 2, 15000);
  };
}
document.addEventListener("visibilitychange", () => {
  if (document.hidden) { const s = ws; ws = null; s?.close(); clearTimeout(retry); } else connect();
});

// --- animation switch ---
const reduced = matchMedia("(prefers-reduced-motion: reduce)");
function setAnim(on) {
  $("anim").checked = on;
  document.documentElement.classList.toggle("still", !on);
  rig.setStill(!on);
}
$("anim").addEventListener("change", e => { store.set("anim", e.target.checked ? "1" : "0"); setAnim(e.target.checked); });

async function start() {
  try {
    config = await getJson("/api/config");
  } catch {
    $("lost").hidden = false;
    setTimeout(start, 3000);
    return;
  }
  $("ver").textContent = `Keryx Node Sentinel ${config.version} ·`;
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

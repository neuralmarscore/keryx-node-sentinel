// Keryx Node Sentinel – Copyright (c) 2026 raran88 – GPL-3.0-only (see LICENSE)
// The GPUS tab: one tile per card and the temperature and hashrate of every card over time.
import { drawChart } from "./charts.js";
import { el } from "./dom.js";
import { recorder } from "./kit.js";

const $ = id => document.getElementById(id);
export const PALETTE = ["#3dff5f", "#38b6ff", "#ff4f86", "#ffb020", "#b26bff", "#00e0c6", "#ff7a45", "#c6ff3d"];
const CHARTS = [["c-gpu-temp", "TEMPERATURE PER GPU (°C)", "temp", "°C", 0], ["c-gpu-mhs", "HASHRATE PER GPU (MH/S)", "mhs", "MH/s", 2]];
const BARS = [["Temp", "temp", "°C"], ["Fan", "fan", "%"], ["VRAM", "vram", "%"], ["Load", "util", "%"]];

export function createGpus(kit, past) {
  const { T, num, language } = kit;
  let live = null, tiles = new Map();
  const history = recorder(kit, "gpus", () => live && charts());

  function summary() {
    const g = live.gpus, bad = g.filter(x => x.state === "bad").length, warm = g.filter(x => x.state === "warn").length;
    const hot = g.reduce((a, b) => ((b.temp ?? 0) > (a?.temp ?? 0) ? b : a), null);
    kit.cards("gpu-sum", [
      ["GPUS", "chip", num(g.length), "", T("{a} OK · {w} warm · {b} problem", { a: g.length - bad - warm, w: warm, b: bad })],
      ["TOTAL HASHRATE", "pick", live.mhs == null ? "–" : num(live.mhs, 2), "MH/s", T({ api: "from the miner API", log: "from the miner log" }[live.source] || "miner not found")],
      ["HOTTEST GPU", "thermo", hot ? num(hot.temp) : "–", "°C", hot ? `GPU ${hot.index} · ${hot.name}` : T("no sensor data")],
      ["TOTAL POWER", "bolt", live.watt == null ? "–" : num(live.watt), "W", live.mhs && live.watt ? `${num(live.mhs * 1000 / live.watt, 2)} ${T("kH/s per W")}` : ""],
    ]);
  }

  function tile(g) {
    const refs = { mhs: el("span"), status: el("span"), led: kit.led("ok"), watt: el("dd"), eff: el("dd"), bars: {} };
    refs.box = el("section", { className: "panel tile" }, el("div", { className: "in" },
      el("header", {}, el("b", {}, `GPU ${g.index}`), el("span", {}, g.name), ...(g.tier ? [el("em", {}, g.tier)] : [])),
      el("p", { className: "speed" }, refs.mhs, el("small", {}, "MH/s")),
      el("p", { className: "state" }, refs.led, refs.status),
      ...BARS.map(([name, key, unit]) => {
        const text = el("b"), fill = el("i");
        refs.bars[key] = { text, fill, unit };
        return el("div", { className: "meter", title: key === "vram" && g.vram_gib ? `${num(g.vram_gib)} GiB` : "" }, el("span", {}, T(name)), el("div", {}, fill), text);
      }),
      el("dl", {}, el("div", {}, el("dt", {}, T("Power")), refs.watt), el("div", {}, el("dt", {}, T("EFFICIENCY")), refs.eff))));
    return refs;
  }

  function cards() {
    const list = live.gpus;
    if (kit.put($("gpu-tiles"), list.map(g => [g.index, g.name, g.tier]), () => {
      tiles = new Map(list.map(g => [g.index, tile(g)]));
      return tiles.size ? [...tiles.values()].map(t => t.box) : [el("section", { className: "panel" }, el("div", { className: "in" }, el("p", { className: "mute" },
        T("No GPU found. Temperature, power and VRAM need an NVIDIA card (driver installed) or an AMD card under Linux. Hashrate per card needs the miner API (start the miner with --api-bind 127.0.0.1:4067)."))))];
    })) $("gpu-tiles").dataset.many = list.length > 4;
    for (const g of list) {
      const t = tiles.get(g.index);
      t.box.dataset.level = g.level;
      t.mhs.textContent = g.mhs == null ? "–" : num(g.mhs, 2);
      t.status.textContent = T(g.status);
      t.led.className = kit.led(g.state).className;
      t.watt.textContent = g.watt == null ? "–" : `${num(g.watt)} W`;
      t.eff.textContent = g.mhs && g.watt ? `${num(g.mhs * 1000 / g.watt, 2)} ${T("kH/s per W")}` : "–";
      for (const [, key] of BARS) {
        const { text, fill, unit } = t.bars[key], v = g[key];
        text.textContent = v == null ? "–" : `${num(v)} ${unit}`;
        fill.style.width = `${Math.min(100, Math.max(0, v ?? 0))}%`;
      }
    }
  }

  function charts() {
    const now = Date.now() / 1000, { range, data } = history;
    const t = range ? data?.t || [] : past.map(p => p.time), to = range ? now : t.at(-1) ?? now;
    const ids = range ? Object.keys(data?.gpus || {}) : live.gpus.map(g => String(g.index));
    for (const [id, , key, unit, digits] of CHARTS) {
      drawChart($(id), { t, to, from: range ? now - range : Math.min(to - 60, t[0] ?? to), gap: range ? (data?.step || 30) * 2.5 : 3, num, lang: language(),
        series: ids.map((i, n) => ({ name: `GPU ${i}`, unit, digits, color: PALETTE[n % PALETTE.length], values: range ? data.gpus[i][key] : past.map(p => p.gpus?.[i]?.[key] ?? null) })) });
      kit.put($(`${id}-legend`), ids, list => list.map((i, n) => el("span", {}, el("i", { style: `background:${PALETTE[n % PALETTE.length]}` }), `GPU ${i}`)));
    }
  }

  return {
    build() {
      history.build($("gpu-ranges"));
      $("gpu-charts").replaceChildren(...CHARTS.map(([id, title]) => {
        const chart = document.createElementNS("http://www.w3.org/2000/svg", "svg");
        chart.id = id;
        chart.setAttribute("class", "chart");
        chart.setAttribute("role", "img");
        return el("section", { className: "panel" }, el("div", { className: "in" }, el("h2", {}, T(title)), el("p", { className: "legend", id: `${id}-legend` }), chart));
      }));
    },
    render(data) { live = data; summary(); cards(); history.tick(); charts(); },
  };
}

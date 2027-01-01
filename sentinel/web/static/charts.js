// Keryx Node Sentinel – Copyright (c) 2026 raran88 – GPL-3.0-only (see LICENSE)
import { svg } from "./dom.js";

const TOP = 10, RIGHT = 14, LEFT = 56, BOTTOM = 24;

function range(values, room) {
  const ok = values.filter(v => v != null);
  if (!ok.length) return null;
  const lo = Math.min(...ok), hi = Math.max(...ok), pad = Math.max((hi - lo) * .25, hi * room, .01);
  return [Math.max(0, lo - pad), hi + pad];
}
function path(points) {              // points: [x, y] or null; null interrupts the line
  let d = "", pen = false;
  for (const p of points) {
    if (p) d += `${pen ? "L" : "M"}${p[0].toFixed(2)} ${p[1].toFixed(2)}`;
    pen = !!p;
  }
  return d;
}
function areaOf(line, bottom) {      // the area below every unbroken piece of the line
  return line.split("M").slice(1).map(p => {
    const pts = p.split("L"), x0 = pts[0].split(" ")[0], x1 = pts.at(-1).split(" ")[0];
    return `M${p}L${x1} ${bottom}L${x0} ${bottom}Z`;
  }).join("");
}
function fade(id, color, strength) {
  return svg("defs", {}, svg("linearGradient", { id, x1: 0, y1: 0, x2: 0, y2: 1 },
    svg("stop", { offset: 0, "stop-color": color, "stop-opacity": strength }), svg("stop", { offset: 1, "stop-color": color, "stop-opacity": 0 })));
}

// small line in a value card: one value per second, at least one minute wide
export function drawSpark(node, values, id, color) {
  const r = range(values, .05), n = Math.max(60, values.length);
  const line = r ? path(values.map((v, i) => (v == null ? null : [100 * (n - values.length + i) / (n - 1), 36 - 32 * (v - r[0]) / (r[1] - r[0])]))) : "";
  node.replaceChildren(fade(id, color, .3), svg("path", { d: areaOf(line, 38), fill: `url(#${id})` }), svg("path", { d: line, fill: "none", stroke: color, "stroke-width": 1.5, "stroke-opacity": .8 }));
}

/* Line chart over real time. c: { t: [seconds], series: [{ name, unit, color, values, digits }], from, to (seconds), gap: a longer
   pause interrupts the line, axis: [lo, hi] or nothing, num, lang }. Hovering shows a line with the values of that moment. */
const charts = new WeakMap();
export function drawChart(node, c) {
  if (!charts.has(node)) {
    node.addEventListener("pointermove", e => { charts.get(node).at = e.clientX - node.getBoundingClientRect().left; hover(node); });
    node.addEventListener("pointerleave", () => { charts.get(node).at = null; hover(node); });
  }
  const W = node.clientWidth, H = node.clientHeight, w = W - LEFT - RIGHT, h = H - TOP - BOTTOM;
  const r = c.axis || range(c.series.flatMap(s => s.values), .06);
  const x = t => LEFT + w * (t - c.from) / (c.to - c.from), y = v => TOP + h - h * (v - r[0]) / (r[1] - r[0]);
  charts.set(node, { ...c, x, y, h, W, at: charts.get(node)?.at });
  if (!W) return;
  node.setAttribute("viewBox", `0 0 ${W} ${H}`);
  const parts = [];
  for (let i = 0; i <= 4; i++) {
    const gy = TOP + h * i / 4;
    parts.push(svg("line", { class: "grid", x1: LEFT, x2: W - RIGHT, y1: gy, y2: gy }));
    if (r) parts.push(svg("text", { x: LEFT - 10, y: gy + 5, "text-anchor": "end" }, c.num(r[1] - (r[1] - r[0]) * i / 4, c.axis ? 0 : c.series[0].digits)));
  }
  const cols = w > 480 ? 5 : 3;
  for (let m = 0; m <= cols; m++) {
    const gx = LEFT + w * m / cols;
    parts.push(svg("line", { class: "grid", x1: gx, x2: gx, y1: TOP, y2: TOP + h }));
    parts.push(svg("text", { x: gx, y: H - 3, "text-anchor": m === cols ? "end" : "middle" }, clock(c, c.from + (c.to - c.from) * m / cols)));
  }
  if (r) c.series.forEach((s, k) => {
    const pts = [];
    c.t.forEach((t, i) => {
      if (i && t - c.t[i - 1] > c.gap) pts.push(null);
      pts.push(s.values[i] == null || t < c.from ? null : [x(t), y(s.values[i])]);
    });
    const line = path(pts), id = `f-${node.id}-${k}`, end = pts.at(-1);
    if (c.series.length === 1) parts.push(fade(id, s.color, .34), svg("path", { d: areaOf(line, TOP + h), fill: `url(#${id})` }));
    parts.push(svg("path", { d: line, fill: "none", stroke: s.color, "stroke-width": 7, "stroke-opacity": .16, "stroke-linejoin": "round" }),
      svg("path", { d: line, fill: "none", stroke: s.color, "stroke-width": 2, "stroke-linejoin": "round" }));
    if (end) parts.push(svg("circle", { cx: end[0], cy: end[1], r: 9, fill: s.color, "fill-opacity": .22 }), svg("circle", { cx: end[0], cy: end[1], r: 4, fill: "#fff" }));
  });
  parts.push(svg("g", { class: "hover" }));
  node.setAttribute("aria-label", c.series.map(s => `${s.name}: ${label(c, s, s.values.length - 1)}`).join(", "));
  node.replaceChildren(...parts);
  hover(node);
}

const clock = (c, t) => new Date(t * 1000).toLocaleString(c.lang, { ...(c.to - c.from > 100000 ? { day: "2-digit", month: "2-digit" } : {}), hour: "2-digit", minute: "2-digit", ...(c.to - c.from <= 900 ? { second: "2-digit" } : {}) });
const label = (c, s, i) => (s.values[i] == null ? "–" : `${c.num(s.values[i], s.digits)} ${s.unit}`);

function hover(node) {
  const c = charts.get(node), g = node.querySelector(".hover");
  if (!g) return;
  if (c.at == null || !c.t.length) { g.replaceChildren(); return; }
  let i = 0;
  for (let k = 1; k < c.t.length; k++) if (Math.abs(c.x(c.t[k]) - c.at) < Math.abs(c.x(c.t[i]) - c.at)) i = k;
  const x = c.x(c.t[i]), rows = c.series.map(s => (c.series.length > 1 ? `${s.name}  ` : "") + label(c, s, i));
  if (x < LEFT || Math.abs(x - c.at) > 60) { g.replaceChildren(); return; }
  const text = [svg("text", { x: 12, y: 20 }, clock(c, c.t[i])),
    ...rows.map((t, k) => svg("text", { class: "v", x: 26, y: 41 + k * 20 }, t)), ...c.series.map((s, k) => svg("circle", { cx: 16, cy: 36 + k * 20, r: 4, fill: s.color }))];
  const box = svg("rect", { class: "tip", rx: 6, height: 30 + rows.length * 20 }), tip = svg("g", {}, box, ...text);
  g.replaceChildren(svg("line", { class: "cross", x1: x, x2: x, y1: TOP, y2: TOP + c.h }),
    ...c.series.filter(s => s.values[i] != null).map(s => svg("circle", { cx: x, cy: c.y(s.values[i]), r: 5, fill: s.color, class: "dot" })), tip);
  const width = Math.max(...text.filter(e => e.tagName === "text").map(e => e.getBBox().x + e.getBBox().width)) + 12;
  box.setAttribute("width", width);
  tip.setAttribute("transform", `translate(${x + 14 + width > c.W ? x - 14 - width : x + 14} ${TOP + 4})`);
}

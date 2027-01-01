// Keryx Node Sentinel – Copyright (c) 2026 raran88 – GPL-3.0-only (see LICENSE)
// small helpers: el("p", {className: "mute"}, "text", child) – text is always inserted as text, never as HTML
export function el(tag, props = {}, ...children) {
  const e = Object.assign(document.createElement(tag), props);
  e.append(...children);
  return e;
}
export function svg(tag, attrs = {}, ...children) {
  const e = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
  e.append(...children);
  return e;
}
export const icon = name => svg("svg", { class: "ic", "aria-hidden": "true" }, svg("use", { href: `icons.svg#${name}` }));

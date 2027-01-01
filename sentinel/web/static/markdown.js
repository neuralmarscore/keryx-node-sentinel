// Keryx Node Sentinel – Copyright (c) 2026 raran88 – GPL-3.0-only (see LICENSE)
// Shows the Markdown that language models write: headings, lists, tables, code, bold, italics and links. Everything is built
// from text nodes, never from HTML, and only http(s) links become links, so an answer cannot bring its own page elements.
import { el } from "./dom.js";

const INLINE = /(`+)([^`]|[^`][^]*?[^`])\1(?!`)|\*\*([^]+?)\*\*|\*([^\s*](?:[^*]*[^\s*])?)\*|\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)|(https?:\/\/[^\s<>)\]]*[^\s<>)\].,;:!?])/;

export function inline(text) {
  const out = [];
  for (let m; (m = INLINE.exec(text)); text = text.slice(m.index + m[0].length)) {
    out.push(text.slice(0, m.index));
    if (m[2] != null) out.push(el("code", {}, m[2]));
    else if (m[3] != null) out.push(el("strong", {}, ...inline(m[3])));
    else if (m[4] != null) out.push(el("em", {}, ...inline(m[4])));
    else out.push(link(m[6] || m[7], m[5] || m[7]));
  }
  return [...out, text].filter(x => x !== "");
}
export const link = (href, text) => el("a", { href, target: "_blank", rel: "noopener noreferrer" }, text);

const LIST = /^(\s*)([-*+]|\d+[.)])\s+(.*)$/, ROW = /^\s*\|(.+)\|\s*$/, RULE = /^\s*\|?[\s:|-]+\|?\s*$/;
const cells = line => ROW.exec(line)[1].split("|").map(c => c.trim());

export function markdown(text) {
  const lines = text.replace(/\r/g, "").split("\n"), out = [];
  let i = 0;
  while (i < lines.length) {
    const line = lines[i], head = /^(#{1,6})\s+(.*)$/.exec(line), fence = /^\s*(```+|~~~+)/.exec(line);
    if (!line.trim()) i++;
    else if (fence) {
      const code = [];
      for (i++; i < lines.length && !lines[i].trim().startsWith(fence[1]); i++) code.push(lines[i]);
      i++;
      out.push(el("pre", {}, el("code", {}, code.join("\n"))));
    } else if (head) { out.push(el("h4", {}, ...inline(head[2]))); i++; }
    else if (/^\s*([-*_])(\s*\1){2,}\s*$/.test(line)) { out.push(el("hr")); i++; }
    else if (LIST.test(line)) {
      const list = el(/\d/.test(LIST.exec(line)[2]) ? "ol" : "ul");
      if (list.tagName === "OL") list.start = parseInt(LIST.exec(line)[2], 10);
      for (; i < lines.length && lines[i].trim(); i++) {
        const item = LIST.exec(lines[i]);
        if (item && item[1].length > 1 && list.lastChild) {        // indented: a list inside the last item
          const inner = list.lastChild.querySelector("ul,ol") || list.lastChild.appendChild(el(/\d/.test(item[2]) ? "ol" : "ul"));
          inner.append(el("li", {}, ...inline(item[3])));
        } else if (item) list.append(el("li", {}, ...inline(item[3])));
        else list.lastChild.append(el("br"), ...inline(lines[i].trim()));
      }
      out.push(list);
    } else if (ROW.test(line) && RULE.test(lines[i + 1] || "")) {
      const body = el("tbody"), head_ = cells(line);
      for (i += 2; i < lines.length && ROW.test(lines[i]); i++) body.append(el("tr", {}, ...cells(lines[i]).map(c => el("td", {}, ...inline(c)))));
      out.push(el("div", { className: "scroll" }, el("table", {}, el("thead", {}, el("tr", {}, ...head_.map(c => el("th", {}, ...inline(c))))), body)));
    } else {
      const part = [];
      do part.push(lines[i++]); while (i < lines.length && lines[i].trim() && !LIST.test(lines[i]) && !/^\s*(```|~~~|#{1,6}\s)/.test(lines[i]));
      out.push(el("p", {}, ...part.flatMap((l, k) => [...(k ? [el("br")] : []), ...inline(l)])));
    }
  }
  return out;
}

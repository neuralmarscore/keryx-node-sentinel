// Keryx Node Sentinel – Copyright (c) 2026 raran88 – GPL-3.0-only (see LICENSE)
// The info half of the SETTINGS & INFO tab: diagnosis, forecast, wallet history, node, data sources and support.
import { drawChart } from "./charts.js";
import { el } from "./dom.js";
import { markdown } from "./markdown.js";

const $ = id => document.getElementById(id);
const DAY = 86400;

export function createInfo(kit, { key, egg }) {
  const { T, num, language, money, krx } = kit;
  let live = null, info = null, askedAt = 0, asking = false, answer = null, packed = null;
  const date = t => new Date(t * 1000).toLocaleString(language(), { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" });
  const signed = (v, digits = 2) => (v == null ? "–" : `${v > 0 ? "+" : ""}${num(v, digits)}`);
  const line = (state, ...text) => el("p", { className: "status" }, kit.led(state), el("span", {}, ...text));

  async function load() {
    askedAt = Date.now();
    try { info = await kit.get("/api/info"); draw(); } catch { /* still starting, or the banner says that the connection is lost */ }
  }

  function draw() {
    if (!info || !live?.details) return;
    diagnosis(); forecast(); network(); wallet(); trends(); node(); sources();
    $("issue").href = info.issue;
    kit.put($("support-text"), info.discord, name => [...markdown(T("The issue opens with version, system info and the diagnosis above filled in (anonymized). You see everything before you send it. Developer: **raran88** · Discord: **{name}**", { name }))]);
  }

  function diagnosis() {
    kit.put($("diag-list"), info.findings, list => (list.length ? list.map(([level, title, detail]) => line({ bad: "bad", warn: "warn", info: "ok" }[level], el("b", {}, title), ` – ${detail}`))
      : [line("ok", T("No problems found – everything looks normal."))]));
    $("diag-go").disabled = asking || !info.llm.up;
    $("diag-go").textContent = asking ? T("Asking {m}… (can take a minute on a CPU)", { m: info.llm.model }) : T("Explain with AI");
    $("diag-q").placeholder = T("e.g. Why is my hashrate lower than yesterday? Was last night stable?");
    $("diag-note").textContent = info.llm.up ? T("Sends the anonymized facts above to the endpoint set under “AI requests & diagnosis” (default: local Ollama).")
      : T("Optional. Needs a local model: run setup-ai.bat (Windows) or setup-ai.sh (Linux) once, or install Ollama yourself.");
    kit.put($("diag-answer"), answer, a => (!a ? [] : [el("p", { className: "hint" }, `${new Date(a.at).toLocaleTimeString(language())} · ${a.model} · ${T("AI-generated, may be wrong")}`),
      a.error ? el("p", { className: "say bad" }, a.error) : el("div", { className: "md" }, ...markdown(a.answer))]));
  }
  async function explain() {
    const box = $("diag-q"), question = box.value.trim(), command = question.toLowerCase();
    if (command === "/egg" || command === "/egg off") { egg(command === "/egg"); box.value = ""; return; }
    if (asking || !info?.llm.up) return;
    asking = true; diagnosis();
    try { answer = { at: Date.now(), ...await kit.post("/api/explain", { question, key: key() }) }; } catch (e) { answer = { at: Date.now(), model: info.llm.model, error: e.message }; }
    asking = false; diagnosis();
  }

  function forecast() {
    const e = live.details.earn, left = Math.max(info.goal - info.total, 0), days = e.krx_day ? left / e.krx_day : null, part = Math.min(100, info.total / info.goal * 100);
    kit.facts("p-forecast", { lead: ["wallet", krx(info.total), `≈ ${money(info.total * live.details.price.fiat)} · ${T("TOTAL BALANCE")}`], rows: [
      ["KRX / DAY", e.krx_day == null ? "–" : num(e.krx_day, 2)], ["BLOCKS / DAY", e.blocks_day == null ? "–" : num(e.blocks_day, 1)],
      ["TIME TO GOAL", days == null ? "–" : `${T("{n} days", { n: num(days, 1) })} · ${krx(info.goal, 0)}`, "The forecast from your hashrate, for comparison with the measured change"]] });
    kit.put($("goal"), [Math.round(part * 10)], () => [el("div", { className: "limit" }, el("i", { style: `width:${part}%` })), el("p", { className: "hint" }, T("{p} % reached", { p: num(part, 1) }))]);
  }

  function network() {
    const n = info.network, d = live.details, net = live.net;
    kit.facts("p-net", { rows: [["BLOCKS / SEC.", n.bps ? num(n.bps, 1) : "–"],
      ["NETWORK HASHRATE (≈)", net.mhs ? `${num(net.mhs)} MH/s` : "–", "Rough estimate: difficulty × 2 × blocks/sec. (Kaspa formula, unverified for Keryx). Compare with keryx-labs.com/stats."],
      d.pool ? ["POOL PAID OUT", krx(n.pool_paid), "Paid out so far (per pool API)"]
        : ["OWN BLOCKS (SINCE START)", n.own_blocks == null ? "–" : num(n.own_blocks) + (n.own_age == null ? "" : ` · ${T("{n} s ago", { n: num(n.own_age) })}`), "Blocks in the stream whose coinbase payload contains your address."]] });
  }

  function wallet() {
    const { day, week, t, krx: values } = info.wallet, some = day || week;
    $("wallet-empty").hidden = !!some;
    $("wallet-some").hidden = !some;
    if (!some) return;
    const fiat = live.details.price.fiat, note = w => (!w ? "" : w.full ? `≈ ${money(Math.abs(w.change) * fiat)}` : T("since {t}", { t: date(w.since) }));
    kit.cards("wallet-sum", [["CHANGE 24 H", "wallet", signed(day?.change), "KRX", note(day), "Balance now minus balance 24 h ago (or since tracking started)"],
      ["RECEIVED 24 H", "coins", day ? num(day.received, 2) : "–", "KRX", "", "Sum of all balance increases. Includes incoming transfers, not only mining rewards."],
      ["CHANGE 7 D", "wallet", signed(week?.change), "KRX", note(week)],
      ["ESTIMATE / DAY", "gauge", live.details.earn.krx_day == null ? "–" : num(live.details.earn.krx_day, 2), "KRX", "", "The forecast from your hashrate, for comparison with the measured change"]]);
    $("wallet-chart").hidden = t.length < 2;
    if (t.length > 1) drawChart($("c-wallet"), { t, from: t[0], to: t.at(-1), gap: Infinity, num, lang: language(), series: [{ name: T("Balance (KRX), last 7 days"), unit: "KRX", digits: 0, color: "#3dff5f", values }] });
  }

  function trends() {
    const { week } = info.wallet, est = live.details.earn.krx_day, days = week ? Date.now() / 1000 / DAY - week.since / DAY : 0, tr = info.trend, cards = [];
    if (week && days >= 1 && week.change > 0) {
      const per = week.change / days, left = Math.max(info.goal - info.total, 0) / per;
      cards.push(["MEASURED / DAY", "coins", num(per, 2), "KRX", T("over {n} days", { n: num(days, 1) }), "Balance change per day since tracking started (max. 7 days). Spending lowers it."],
        ["≈ 30 DAYS", "clock", num(per * 30), "KRX", `≈ ${money(per * 30 * live.details.price.fiat)}`, "Projection if the rate stays the same. Not a promise: difficulty, price and your uptime change."],
        ["TIME TO GOAL", "gauge", left < 365 ? T("{n} days", { n: num(left, 1) }) : T("{n} years", { n: num(left / 365, 1) }), "", T("{n} KRX goal", { n: num(info.goal) }), "Based on the measured rate"],
        ["MEASURED vs ESTIMATE", "gauge", est ? `${signed((per / est - 1) * 100, 0)} %` : "–", "", est ? T("estimate {n} KRX/day", { n: num(est, 2) }) : "", "Compares real earnings with the forecast from your hashrate"]);
    }
    if (tr.mhs != null || tr.temp != null) {
      cards.push(["HASHRATE TREND", "pick", signed(tr.mhs, 1), "%", T("per 24 h"), "Straight line through the last 24 h (only while the miner reports a hashrate)"], ["GPU TEMP TREND", "thermo", signed(tr.temp, 1), "°C", T("per 24 h"), "Straight line through the last 24 h"]);
    }
    kit.cards("trend-cards", cards);
    $("trend-cards").hidden = !cards.length;
    kit.put($("trend-note"), [cards.length, tr.mhs == null && tr.temp == null], ([n, none]) => [...(n >= 4 ? [] : [line("ok", T("Projection from measured earnings needs at least 1 day of wallet history with a positive change."))]),
      ...(none ? [line("ok", T("Trends need at least 6 hours of recorded history."))] : [])]);
  }

  function node() {
    const n = info.node, pair = (a, b) => (a != null && b ? `${num(a)}/${num(b)}` : "–");
    $("node-panel").hidden = !info.own_node;
    $("node-none").hidden = !!n;
    $("p-node").hidden = !n;
    if (n) kit.facts("p-node", { rows: [["PEERS OUTBOUND", pair(n.out_peers, n.out_max), "Connections your node opens"],
      ["PEERS INBOUND", pair(n.in_peers, n.in_max), "0 = port 22111 not reachable from outside (no problem for mining, but it helps the network)"],
      ["BLOCKS / SEC.", n.blocks_s ? num(n.blocks_s, 1) : "–", "Processed, average of the last 10 s"], ["TX / BLOCK (TPB)", n.tpb ? num(n.tpb, 2) : "–"],
      ["LAST BLOCK", n.last_block_age == null ? "–" : T("{n} s ago", { n: num(n.last_block_age) }), "Time since the last 'Accepted' line in the log. If it rises above 30 s, the node is stuck."],
      ["ORPHANS (LOG WINDOW)", num(n.orphans), "Briefly orphaned blocks, normal in small numbers"],
      ["ADDRESSES / BANNED", `${n.addresses == null ? "–" : num(n.addresses)} / ${n.banned == null ? "–" : num(n.banned)}`, "Known peer addresses / banned peers"],
      ["NETWORK ERRORS", num(n.net_errors), "Connection drops in the log window, a few are normal"]] });
  }

  const sources = () => kit.put($("source-list"), info.sources, list => list.map(([state, text, links]) => line(state, text, ...links.flatMap(([name, href]) => [" · ", el("a", { href, target: "_blank", rel: "noopener" }, name)]))));

  // --- support export: the ZIP is made on this PC and handed to the browser as a download ---
  async function pack() {
    $("export-go").disabled = true;
    try { packed = await kit.post("/api/export", { logs: $("export-logs").checked, terms: $("export-terms").value }); $("export-say").textContent = ""; } catch (e) { packed = null; $("export-say").textContent = e.message; }
    $("export-go").disabled = false;
    exported();
  }
  const exported = () => kit.put($("export-out"), packed?.name || null, () => (!packed ? [] : [el("div", { className: "actions" }, kit.button("Download ZIP", () => {
    const url = URL.createObjectURL(new Blob([Uint8Array.from(atob(packed.zip), c => c.charCodeAt(0))], { type: "application/zip" }));
    el("a", { href: url, download: packed.name }).click();
    setTimeout(() => URL.revokeObjectURL(url), 10000);
  })), el("details", {}, el("summary", {}, T("Preview: report.json")), el("pre", { className: "code" }, packed.report))]));

  return {
    build() {
      $("diag-form").onsubmit = e => { e.preventDefault(); explain(); };
      $("export-go").onclick = pack;
      $("export-terms").placeholder = T("e.g. your Discord name or pool account");
      info = null; askedAt = 0;          // the server writes whole sentences in the language of this window
      exported();
    },
    refresh: load,       // a setting was changed
    render(data) {
      live = data;
      if (Date.now() - askedAt > (info ? 10000 : 3000)) load();
      draw();
    },
  };
}

// Keryx Node Sentinel – Copyright (c) 2026 raran88 – GPL-3.0-only (see LICENSE)
// "KRX left your wallet": the question above every tab, and the help if it was a theft.
import { el } from "./dom.js";

const $ = id => document.getElementById(id);
const ENDS = ["named", "mixed"];           // here the way ends: an exchange, a pool or another service

export function createGuard(kit) {
  const { T, num } = kit;
  let last = null, asking = null, said = null, busy = false;       // asking: the entry whose report is being confirmed
  const krx = s => `${num(s / 1e8, 2)} KRX`;
  const when = t => new Date(t * 1000).toLocaleString(kit.language(), { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" });
  const line = (...x) => el("p", {}, ...x), hint = (t, vars) => el("p", { className: "hint" }, T(t, vars)), code = a => el("code", {}, a);
  const again = () => { const g = last; last = null; render(g); };

  async function send(id, what, more = {}) {
    if (busy) return;
    busy = true; said = null;
    let got = last;
    try { got = await kit.post("/api/wallet", { id, do: what, ...more }); asking = null; } catch (e) { said = [id, e.message]; if (what === "report") asking = null; }
    busy = false; last = null; render(got);
  }

  const pays = e => (e.to.length ? el("ul", { className: "guard-way" }, ...e.to.map(p => el("li", {}, el("b", {}, krx(p.sompi)), ` · ${when(p.t)}`, el("br"), code(p.to))))
    : hint("Where they went is not known yet. The Sentinel keeps looking for it. It needs the lookup “Wallet balance via keryx-labs.com” in the privacy settings."));

  function question(e) {
    const known = el("input", { type: "checkbox" });
    return [line(T("Was that you? Then all is well.")), pays(e),
      ...(e.to.length ? [el("label", { className: "check" }, el("span", {}, T("Do not warn me again about these addresses")), known)] : []),
      el("div", { className: "actions" }, kit.button("That was me", () => send(e.id, "mine", { remember: known.checked })),
        kit.button("That was not me", () => { if (e.can) return send(e.id, "theft"); asking = e.id; again(); }, { className: "btn danger" })),
      hint("Please use “That was not me” only in an emergency, when somebody really took your KRX.")];
  }

  function confirm(e) {
    return [line(el("b", {}, T("Please use this only in an emergency."))),
      line(T("The report goes to the Chain Review Guardian of raran88. It checks the transfer on the chain, follows the coins and sends back where they are. This is sent, and nothing else:")),
      el("ul", {}, el("li", {}, T("your address"), " ", code(e.address)), el("li", {}, T("the transfers below with amount, receiver and transaction number")), el("li", {}, T("a random number and a key for the answer"))), pays(e),
      hint("The report is sealed and only the Guardian can read it. It goes over the public notice board ntfy.sh, which sees your IP address. If the chain confirms the transfer, the Keryx team gets the addresses and amounts in a private Discord channel, so that somebody can act quickly. Your name, your PC and your secret words are never sent. The Guardian deletes its data seven days after the last movement."),
      el("div", { className: "actions" }, kit.button("Send the report", () => send(e.id, "report"), { className: "btn danger" }), kit.button("Only make the letter", () => send(e.id, "theft"), { className: "btn quiet" }),
        kit.button("Cancel", () => { asking = null; again(); }, { className: "btn quiet" }))];
  }

  function state(e) {
    const a = e.answer;
    if (!e.sent) return e.can ? [] : [hint("No report was sent. Your letter below works without it.")];
    if (!a) return [hint("Report sent on {t}. The answer usually comes within a few minutes.", { t: when(e.sent) })];
    const text = { found: a.search ? "The chain confirms your report. The Guardian is still searching for the way of the coins." : "The chain confirms your report. The Guardian follows the coins.",
      wrong: "The Guardian could not find this transfer on the chain.", full: "The Guardian has too many reports right now. Try again tomorrow. Your letter works without it.",
      old: "This transfer is too old to be followed.", known: "The coins went to a known service. Send the letter there.", small: "The amount is too small to be followed.", failed: "The Guardian could not check the report. Try again later." }[a.state];
    const way = a.way.filter(w => w.to), end = way.filter(w => ENDS.includes(w.stop));
    return [...(text ? [line(T(text))] : []),
      ...(end.length ? [line(el("b", {}, T("The coins have reached an exchange or a pool. Send the letter there now, every minute counts.")))] : a.there.some(([, s]) => s) ? a.there.filter(([, s]) => s).map(([to, s]) => line(T("{krx} are still there:", { krx: krx(s) }), " ", code(to))) : []),
      ...(way.length ? [el("h3", { className: "sub" }, T("Where the coins went")), el("ul", { className: "guard-way" }, ...way.map(w => el("li", {}, el("b", {}, krx(w.sompi)), ` · ${when(w.t)}${ENDS.includes(w.stop) ? ` · ${w.name || T("probably an exchange or a pool")}` : w.left ? ` · ${T("{krx} still there", { krx: krx(w.left) })}` : ""}`, el("br"), code(w.to))))] : []),
      hint("As of {t}. New movements appear here by themselves.", { t: when(a.time) })];
  }

  function theft(e) {
    const text = el("textarea", { readOnly: true, rows: 12, value: e.letter, ariaLabel: T("Letter to the exchange") });
    const copy = async ev => { const b = ev.currentTarget; try { await navigator.clipboard.writeText(e.letter); b.textContent = T("Copied"); } catch { text.focus(); text.select(); } };
    return [el("ol", {}, el("li", {}, T("Move the KRX that are left to a new wallet at once. Make it on another, clean device with new secret words.")),
        el("li", {}, T("Do not use this wallet and its secret words any more. Remove programs you installed lately, they may have read the words.")),
        el("li", {}, T("Send the letter below to the support of the exchange where the coins arrive. NonKYC is the largest one for KRX.")), el("li", {}, T("Report it to the police. Exchanges often ask for the case number.")),
        el("li", {}, T("Nobody can bring the coins back for money. Whoever offers that is a cheat."))),
      ...state(e), pays(e),
      ...(e.letter ? [el("h3", { className: "sub" }, T("Letter to the exchange")), text] : []),
      el("div", { className: "actions" }, ...(e.letter ? [kit.button("Copy the letter", copy)] : []),
        ...(e.can ? [] : [kit.button(e.sent ? "Ask again" : "Send the report", () => { if (e.sent) return send(e.id, "report"); asking = e.id; again(); }, { className: "btn quiet", disabled: e.wait })]),
        kit.button("Finish", () => send(e.id, "close"), { className: "btn quiet" }))];
  }

  function render(guard) {
    last = guard;
    kit.put($("guard"), [guard?.events, asking, said], () => (guard?.events || []).map(e => el("section", { className: "panel guard" }, el("div", { className: "in" },
      el("h2", {}, T(e.state === "theft" ? "REPORTED THEFT: {krx}" : "{krx} LEFT YOUR WALLET", { krx: krx(e.sompi) })),
      line(`${when(e.time)} · `, code(e.address)), ...(asking === e.id ? confirm(e) : e.state === "theft" ? theft(e) : question(e)),
      ...(said?.[0] === e.id ? [el("p", { className: "say bad" }, said[1])] : [])))));
  }
  return { render };
}

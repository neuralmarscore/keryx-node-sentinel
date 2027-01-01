// Keryx Node Sentinel – Copyright (c) 2026 raran88 – GPL-3.0-only (see LICENSE)
// The COIN CHECK tab: facts about a new coin from its public source code. It never says "safe" or "scam".
import { el } from "./dom.js";

const $ = id => document.getElementById(id);
const FACTS = {
  fork: "GitHub lists the code as a copy of another project: {name}.", own: "GitHub shows no other project as the origin. The code may still be copied.",
  copy: "The copyright notice in the code names {name}. So at least part of the code comes from there, and accounts and changes can be from there too.",
  young: "Young project: it has only been at GitHub for {days}.", old: "The project has been at GitHub for {days}.",
  alone: "Almost all changes ({share} %) come from a single account.", team: "At least {n} accounts worked on the code, the busiest made {share} % of the changes.",
  silent: "The last change was {days} ago.", busy: "The code is being worked on, the last change was {days} ago.", today: "The code is being worked on, the last change was made today.", closed: "The developer has marked the project as ended.",
  licence: "There is a licence: {name}.", nolicence: "GitHub recognises no licence. Strictly speaking, others may not use the code then.",
  norelease: "There is no finished program at GitHub yet.", ahead: "Since version {tag} the code has been changed, number of changes: {n}. So the finished program is older than the code.", same: "Version {tag} matches the newest code.",
  proof: "The project publishes checksums or signatures for its downloads: {name}.", noproof: "The project publishes no checksums or signatures for the downloads. An exchanged program is harder to notice then.",
  ready: "There are finished programs in the source code whose content nobody can read.",
};
const PLACES = { early: "Coins made in advance (premine) or in the first block", share: "Share for developers or funds", rights: "Special rights: making, freezing or switching off coins", supply: "Supply and reward" };

export function createCoin(kit) {
  const { T, num } = kit;
  let data = null, asking = false, loading = false, at = 0;
  const link = (text, href) => el("a", { href, target: "_blank", rel: "noopener noreferrer" }, text);
  const hint = (t, vars) => el("p", { className: "hint" }, T(t, vars));
  const when = t => new Date(t * 1000).toLocaleString(kit.language(), { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" });
  const days = n => (n === 1 ? T("1 day") : T("{n} days", { n: num(n) }));
  const size = b => (b < 1e6 ? `${num(Math.max(b / 1e3, 1))} KB` : `${num(b / 1e6, 1)} MB`);

  async function load() {
    if (loading) return;
    loading = true; at = Date.now();
    try { data = await kit.get("/api/coin"); draw(); } catch { /* the banner says that the connection is lost */ }
    loading = false;
  }
  function say(text, bad = false) { $("coin-say").textContent = text; $("coin-say").classList.toggle("bad", bad); }
  async function post(url, body, meanwhile = "") {
    if (asking) return false;
    asking = true; $("coin-go").disabled = true; say(meanwhile);
    let ok = true;
    try { data = await kit.post(url, body); say(""); } catch (e) { say(e.message, true); ok = false; }
    asking = false; $("coin-go").disabled = false;
    draw();
    return ok;
  }

  function fact({ level, fact: k, values }) {
    const v = { ...values, ...("days" in values ? { days: days(values.days) } : {}) };
    const dot = kit.led(level > 1 ? "warn" : "ok");        // grey, not green: a fact is no praise
    if (level < 2) dot.classList.add("plain");
    return el("p", { className: "status" }, dot, el("span", {}, T(FACTS[k === "busy" && !values.days ? "today" : k], v)));
  }

  const place = p => el("li", {}, el("b", {}, T(PLACES[p.about])), ": ", p.count ? T("places: {n}, files: {files}", { n: num(p.count), files: num(p.files) }) : T("nothing found in the files that were read"),
    ...p.links.flatMap(([name, line, href], i) => [i ? " · " : el("br"), link(`${name}, ${T("line")} ${line}`, href)]));

  const file = f => el("li", {}, el("b", {}, f.name), ` · ${size(f.size)}`, ...(f.sum ? [" · ", link(T("Look it up at VirusTotal"), `https://www.virustotal.com/gui/file/${f.sum}`), el("br"), el("code", {}, f.sum)]
    : [el("br"), el("span", { className: "mute" }, T("GitHub has no checksum for this file."))]));

  function result(c) {
    const a = c.answer;
    return [el("h3", { className: "sub" }, T("Origin and care")), ...a.facts.map(fact),
      el("h3", { className: "sub" }, T("Downloads at GitHub")),
      ...(a.files.length ? [el("ul", { className: "coin-list" }, ...a.files.map(file)), ...(a.more ? [hint("More files: {n}", { n: num(a.more) })] : []),
        hint("The link opens VirusTotal in your browser. If it does not know a file, nobody has checked it there yet. If it knows it without a finding, that is no guarantee. Some virus scanners also report honest miners."),
        hint("The checksum only counts for the file from GitHub. If you got the program somewhere else, for example from a website or by Discord, it can be a different one.")] : [hint("There are no downloads at GitHub. A program from another place was not checked.")]),
      el("h3", { className: "sub" }, T("Places in the code that a person has to read")), el("ul", { className: "coin-list" }, ...a.places.map(place)),
      hint("{n} of {all} files with program code were read, those with the most fitting names first. A place is nothing bad, and where nothing was found there may still be something.", { n: num(a.read[0]), all: num(a.read[1]) }),
      el("p", {}, el("b", {}, T("These are facts and no verdict. The check cannot see malware inside a finished program. Never install the wallet of a new coin on the PC that holds your KRX.")))];
  }

  const STATES = { wait: "Question sent on {t}. The answer usually comes within a few minutes.", missing: "GitHub knows no public project at this address. Maybe it has moved, was deleted, or there is a typing error.",
    failed: "The Guardian could not check this project. Try again later.", late: "No answer came. The Guardian only checks a few coins a day. Try again tomorrow." };

  function draw() {
    if (!data) return;
    kit.put($("coin-list"), data, () => data.checks.map(c => el("section", { className: "panel coin" }, el("div", { className: "in" }, el("h2", {}, c.repo),
      el("p", { className: "mute" }, link(`github.com/${c.repo}`, `https://github.com/${c.repo}`), ...(c.answer ? [` · ${T("As of {t}", { t: when(c.answer.time) })}`] : [])),
      ...(c.state === "ok" ? result(c) : [el("p", {}, T(STATES[c.state], { t: when(c.sent) })), ...(c.state === "wait" && c.slow ? [hint("It takes longer this time. The Guardian only checks a few coins a day, and reports of thefts go first. You can close this page, the Sentinel keeps looking for twelve hours.")] : [])]),
      ...(c.state === "wait" ? [] : [el("div", { className: "actions" }, kit.button("Remove", () => post("/api/coin/hide", { id: c.id }), { className: "btn quiet" }))])))));
  }

  return {
    build() {
      $("coin-form").onsubmit = async e => { e.preventDefault(); if (await post("/api/coin", { repo: $("coin-repo").value }, T("Spam protection: your PC is solving a small puzzle. This takes a few seconds."))) $("coin-form").reset(); };
      draw();
    },
    show: load,
    render() { if (data?.checks.some(c => c.state === "wait") && Date.now() - at > 5000) load(); },
  };
}

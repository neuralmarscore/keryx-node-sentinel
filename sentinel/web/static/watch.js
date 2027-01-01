// Keryx Node Sentinel – Copyright (c) 2026 raran88 – GPL-3.0-only (see LICENSE)
// Guardian Watch: the state in the header, the bar during a warning and the panel in the MINING & RIG tab.
// The data comes from sentinel/watch.py. Without a notice board there, nothing of this appears.
import { el, icon } from "./dom.js";

const $ = id => document.getElementById(id);
const STATES = {       // colour, short name, what to do
  ok: ["", "All quiet", "Nothing unusual. Nothing to do."],
  notice: ["warn", "Notice", "Something is unusual. Nothing to do."],
  wait: ["wait", "Wait", "Wait with larger payments until it says “All quiet” again. Your miner keeps running."],
  pause: ["bad", "Pause", "Possible attack on the network. Do not accept payments and send no larger amounts until it says “All quiet” again. Your miner keeps running."],
  none: ["off", "No signal", "The Guardian cannot be reached right now. That does not mean that something happened."],
};
const NETWORK = [["reorg", "Blocks taken back", "Is someone trying to spend coins twice?"], ["coins", "False coins", "Are more KRX created than the plan allows?"], ["split", "Split network", "Do all nodes see the same chain?"],
  ["blocks", "New blocks", "Do they arrive regularly?"], ["hashrate", "Computing power", "Does it suddenly jump up or down?"], ["pool", "Largest pool", "Does one pool get too powerful?"],
  ["exchange", "NonKYC", "Are KRX deposits open?"], ["pages", "Website and downloads", "Has someone replaced something?"], ["alike", "Imitated addresses", "Does a false Keryx page appear?"]];
const ICON = { wait: "bell", pause: "bell" };
const LEVELS = [["", "quiet"], ["warn", "Notice"], ["wait", "Warning"], ["bad", "Alarm"]];
const OWN = { reorg: ["Blocks taken back at your node", "How deep, in the last 15 minutes"], lag: ["Your node in step", "How far is it behind the network?"], peers: ["Connections of your node", "Is it cut off from the network?"],
  pool: ["Size of your pool", "Its share of all blocks of the last hour"] };
const HELP = [
  ["What is Guardian Watch?", "A guardian program by raran88 that watches the Keryx network around the clock. Your Sentinel shows what it reports. It is free, a community project and still a beta."],
  ["Is this an antivirus?", "No, it is more like a smoke detector for the Keryx network. It watches the chain and warns early. It does not scan your PC, and it cannot stop an exchange from being hacked. Keep your antivirus, and do not leave larger amounts on an exchange."],
  ["Do I have to stop my miner?", "No. Guardian Watch stops nothing and changes nothing. Your miner keeps running."],
  ["What does the Guardian see of me?", "Nothing about your wallet, your rig or your node, unless you switch on “Help with my node”. Your Sentinel only fetches the signal from the public notice board ntfy.sh, like a price. As with any website, ntfy.sh sees your internet address. The Guardian does not see it."],
  ["Do I need my own node?", "No. The signal also works when you mine in a pool."],
  ["Can I rely on it?", "Not on it alone. False alarms are possible, and the Guardian can miss something. The decision stays with you."],
];
const HOW = ["Run your own node if your PC can handle it. The more nodes there are, the harder the network is to attack.", "If you mine in a pool, prefer a smaller one. No pool should find too many blocks.",
  "Keep node, miner and Sentinel up to date, and download them only from the official pages.", "Report scam messages and fake pages in the Keryx Discord. Never share your wallet words, not even with “support”.",
  "Found a security hole? Do not post it in public. Report it privately, as described in the SECURITY.md of Keryx."];
const beta = () => el("em", { className: "beta" }, "BETA");

export function createWatch(kit, { open, settings }) {
  const { T, num, put } = kit;
  const change = values => kit.post("/api/settings", values).catch(() => {});
  const led = colour => el("i", { className: `led ${colour}` });
  const tile = ([name, about], [colour, value]) => el("div", { className: `wt ${colour}` }, led(colour), el("div", {}, el("b", {}, T(name)), el("p", {}, T(about))), el("span", {}, value));
  function age(s) {
    if (s.age == null) return "";
    return s.age < 90 ? T("checked just now") : T("checked {n} min ago", { n: Math.round(s.age / 60) });
  }
  function own(name, value, good) {
    const text = name === "lag" ? (good ? T("in order") : T("{n} blocks behind", { n: num(value) })) : name === "pool" ? `${num(value)} %` : num(value);
    return tile(OWN[name], [good ? "" : "warn", text]);
  }

  function panel(s) {
    const [colour, name, todo] = STATES[s.state], seen = s.state !== "none";
    return [
      el("h2", {}, "GUARDIAN WATCH ", beta()),
      ...(s.ack ? [] : [el("div", { className: "news" }, T("New: Guardian Watch shows whether the Keryx network is quiet right now. It only fetches a signal and sends nothing about you or your PC."), " ",
        kit.button("Got it", () => change({ watch_ack: true })), kit.button("Switch off", () => change({ watch_ack: true, online_watch: false }), { className: "btn quiet" }))]),
      el("div", { className: `lead wlead ${colour}` }, icon(ICON[s.state] || "shield"), el("div", {}, el("p", { className: "val" }, T(name)), el("p", { className: "mute" }, [T(todo), age(s)].filter(Boolean).join(" · ")))),
      el("h3", { className: "sub" }, T("The whole network"), el("small", {}, ` · ${T("checked by the Guardian")}`)),
      el("div", { className: "wgrid" }, ...NETWORK.map(([id, title, about]) => {
        const level = seen ? s.watch[id] : null;
        return tile([title, about], level == null ? ["off", T("not checked")] : [LEVELS[level][0], T(LEVELS[level][1])]);
      })),
      ...(!s.own.length ? [] : [el("h3", { className: "sub" }, T("Your side"), el("small", {}, ` · ${T("checked by your Sentinel itself, on your PC")}`)), el("div", { className: "wgrid" }, ...s.own.map(x => own(...x)))]),
      ...(!s.share ? [] : [el("p", { className: "hint" }, T(s.sent ? "Your node is helping. Thank you!" : s.sent === false ? "What your node sees could not be sent. The Sentinel tries again by itself." : "Your node is not helping right now, because it is not reachable or not synchronised."))]),
      el("div", { className: "actions" }, kit.button("Settings", settings, { className: "btn quiet" })),
      el("p", { className: "hint" }, T("Beta: false alarms are possible, and it can miss something. It warns, the decision stays with you.")),
    ];
  }
  const help = s => [
    ...HELP.map(([q, a]) => el("details", {}, el("summary", {}, T(q)), el("p", {}, T(a)))),
    el("details", {}, el("summary", {}, T("What do the colors mean?")), el("ul", {}, ...Object.values(STATES).map(([colour, name, todo]) => el("li", {}, led(colour), el("b", {}, `${T(name)}: `), T(todo))))),
    el("details", {}, el("summary", {}, T("How can I help protect the network?")), el("ul", { className: "dots" }, ...HOW.map(t => el("li", {}, T(t))),
      ...(s.can_share ? [el("li", {}, T("Switch on “Help with my node” in the settings under Guardian Watch."))] : []))),
  ];

  return {
    render(s) {
      const on = Boolean(s?.on);
      $("watch-pill").hidden = $("watch").hidden = !on;
      document.querySelector(".head").classList.toggle("watched", on);
      put($("watch-bar"), on && [s.state, s.ack], () => (on && ["wait", "pause"].includes(s.state)
        ? [el("div", { className: `wbar ${STATES[s.state][0]}` }, icon(ICON[s.state] || "shield"), el("div", {}, el("b", {}, `GUARDIAN WATCH: ${T(STATES[s.state][1])}`), el("p", {}, T(STATES[s.state][2]))))] : []));
      if (!on) return;
      const [colour, name] = STATES[s.state];
      $("watch-pill").className = `wpill ${colour}`;
      $("watch-pill").onclick = open;
      put($("watch-pill"), s.state, () => [icon(ICON[s.state] || "shield"), el("span", {}, el("b", {}, "GUARDIAN WATCH ", beta()), el("small", {}, led(colour), T(name)))]);
      const { age: _, ...rest } = s;
      put($("watch-now"), [rest, age(s)], () => panel(s));
      put($("watch-help"), s.can_share, () => help(s));
    },
  };
}

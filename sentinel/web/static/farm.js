// Keryx Node Sentinel – Copyright (c) 2026 RaRan88 – MIT License (see LICENSE)
// The FARM tab: all rigs, and control of paired Keryx Mining OS rigs after the control password was entered.
import { drawChart } from "./charts.js";
import { el } from "./dom.js";
import { recorder } from "./kit.js";

const $ = id => document.getElementById(id);
const VALUES = [["pl", "Power W", 5, 1000], ["core", "Core MHz", 15, 5000], ["mem", "Memory MHz", 50, 15000], ["fan", "Fan %", 5, 100]];

export function createFarm(kit) {
  const { T, num, language, krx, small } = kit;
  let farm = null, askedAt = 0, picked = null, busy = false, log = null;
  const open = {};                 // which fold-out parts are open
  const history = recorder(kit, "farm", charts, { live: false });
  const hhmm = (t, day = false) => new Date(t * 1000).toLocaleString(language(), { ...(day ? { day: "2-digit", month: "2-digit" } : {}), hour: "2-digit", minute: "2-digit" });

  async function load() {
    askedAt = Date.now();
    try {
      const r = await fetch("/api/farm");
      if (r.ok) { farm = await r.json(); draw(); }
    } catch { /* the banner says that the connection is lost */ }
  }
  function say(text, bad = false) {
    $("farm-say").textContent = text;
    $("farm-say").className = `say${bad ? " bad" : ""}`;
  }
  // Sends a command, shows how it went and reads the farm again. The buttons are off until the answer is there.
  async function send(path, body, ok) {
    if (busy) return null;
    busy = true;
    $("farm-control").inert = true;
    say(T("Sending …"));
    let answer = null;
    try {
      answer = await kit.post(`/api/farm/${path}`, body);
      say(typeof ok === "function" ? ok(answer) : T(ok));
    } catch (e) {
      say(e.status === 400 ? T("Failed: {err}", { err: e.message }) : e.message, true);
    }
    busy = false;
    $("farm-control").inert = false;
    await load();
    setTimeout(load, 2500);       // by then the rig has answered with its new state
    return answer;
  }

  function draw() {
    const f = farm, on = f.rigs.filter(r => r.state !== "bad").length;
    kit.cards("farm-sum", [
      ["RIGS ONLINE", "gauge", f.rigs.length ? `${on} / ${f.rigs.length}` : "–", "", ""],
      ["FARM HASHRATE", "pick", f.mhs ? num(f.mhs, 2) : "–", "MH/s", f.share ? T("{p} % network share", { p: num(f.share * 100, 3) }) : ""],
      ["GPUS (FARM)", "chip", f.gpus ? num(f.gpus) : "–", "", f.rejected ? T("{n} rejected", { n: num(f.rejected) }) : ""],
      ["ESTIMATE / DAY (FARM)", "coins", f.krx_day ? num(f.krx_day, 1) : "–", "KRX", f.fiat_day ? `≈ ${small(f.fiat_day)}` : "",
        "Network share of the whole farm × blocks per second × what one block brings you (tier, holder bracket, bond, fee). A rough estimate."]]);
    kit.put($("farm-rigs"), f.rigs.map(r => ({ ...r, age: r.age == null ? null : Math.round(r.age) })), rows => (rows.length ? [kit.table(
      ["Rig", "Status", "Hashrate", "GPUs", "Accepted", "Rejected", "Miner", "Last answer"], rows.map(r => ({ cells: [r.local ? T(r.name) : `${r.secure ? "🔒 " : ""}${r.name}`,
        el("span", {}, kit.led(r.state), " ", T(r.status)), r.mhs == null ? "–" : `${num(r.mhs, 2)} MH/s`, r.gpus || "–", r.accepted == null ? "–" : num(r.accepted), r.rejected == null ? "–" : num(r.rejected),
        r.version || "–", r.age == null ? "–" : T("{n} s ago", { n: r.age })] })))] : [el("p", { className: "mute" }, T("Asking the rigs …"))]));
    $("farm-hint").textContent = f.rigs.some(r => !r.local) ? "" : T("Add your other rigs in the start menu under 🏭 Farm. On each rig start the miner with --api-bind 0.0.0.0:4067; the Sentinel then asks it every 15 s over your home network. Only inside your home network – never forward port 4067.");
    control(f.control);
    history.tick();
    charts();
  }

  function charts() {
    const now = Date.now() / 1000, d = history.data;
    drawChart($("c-farm"), { t: d?.t || [], from: now - history.range, to: now, gap: (d?.step || 90) * 2.5, num, lang: language(),
      series: [{ name: T("FARM HASHRATE"), unit: "MH/s", digits: 2, color: "#3dff5f", values: d?.mhs || [] }] });
  }

  // --- control ---
  const password = name => el("input", { type: "password", name, required: true, minLength: 8, maxLength: 500, autocomplete: name === "old" ? "current-password" : "new-password" });
  function fold(id, title, ...content) {
    const d = el("details", { open: !!open[id], ontoggle: () => { open[id] = d.open; if (id === "log" && d.open && log === null) loadLog(); } }, el("summary", {}, title), ...content);
    return d;
  }

  function control(c) {
    if (!c.unlocked) {
      for (const id of ["farm-pick", "farm-live"]) kit.put($(id), null, () => []);
      kit.put($("farm-control"), ["closed", c.password], () => (c.password ? [
        el("p", { className: "mute" }, T("Farm control is locked. Enter the control password to steer your Mining OS rigs.")),
        el("form", { className: "form line", onsubmit: e => { e.preventDefault(); send("unlock", { password: e.target.old.value }, "Farm control is unlocked."); e.target.reset(); } },
          kit.field(T("Control password"), password("old")), el("button", { className: "btn" }, T("Unlock")))] : [
        el("p", { className: "mute" }, T("First set a control password. Anyone in your home network can open the dashboard, but only someone with this password can steer your rigs.")),
        el("form", { className: "form line", onsubmit: e => {
          e.preventDefault();
          if (e.target.one.value !== e.target.two.value) { say(T("The two passwords are not the same."), true); return; }
          send("password", { password: e.target.one.value }, "Farm control is unlocked.");
        } }, kit.field(T("New control password"), password("one")), kit.field(T("Repeat the password"), password("two")), el("button", { className: "btn" }, T("Set password")))]));
      return;
    }
    if (!c.rigs.some(r => r.name === picked)) { picked = c.rigs[0]?.name ?? null; log = null; }
    const rig = c.rigs.find(r => r.name === picked), s = rig?.ok ? rig.status : null, oc = s?.oc || {}, gpus = s?.gpus || [];
    kit.put($("farm-pick"), [c.rigs.map(r => r.name), picked], () => (c.rigs.length < 2 ? [] : [el("div", { className: "seg rigs" }, ...c.rigs.map(r => {
      const b = el("button", { type: "button", onclick: () => { if (!busy) { picked = r.name; log = null; open.log = false; control(farm.control); } } }, r.name);
      b.setAttribute("aria-pressed", r.name === picked);
      return b;
    }))]));
    liveRows(rig, s);
    // Only a change of these values builds the forms again, so nothing you are typing gets lost.
    kit.put($("farm-control"), [c.rigs.map(r => r.name), picked, !!s, gpus.map(g => [g.index, g.name, g.pl_max]), oc.confirmed, oc.trial?.until, s?.watchdog?.config, s?.watchdog?.events, c.profiles, c.paired, log], () => [
      ...(s ? [buttons(oc), ...(gpus.length ? [overclock(gpus, oc)] : []), ...watchdog(s.watchdog), profiles(c), fold("log", T("Command log of this rig"), logTable())] : []),
      pairing(c),
      el("div", { className: "actions" }, kit.button("Lock farm control", () => send("lock", {}, "Farm control is locked."), { className: "btn quiet" })),
    ]);
  }

  function liveRows(rig, s) {      // the values that change all the time, without any form
    const lines = [];
    const line = (state, text) => lines.push([state, text]);
    if (rig && !s) line("bad", T("Not answering: {err}", { err: rig.error || "–" }));
    if (s) {
      const m = s.miner || {}, trial = s.oc?.trial, undone = s.last_revert;
      line(m.active ? "ok" : "bad", T("Miner {name}: {state}", { name: [m.kind, m.version].filter(Boolean).join(" ") || "–", state: T(m.active ? "running" : "stopped") }));
      line("ok", T("Encrypted and signed connection · OS {v}", { v: s.os_version || "?" }));
      if (s.gpu_error) line("bad", T("GPU driver: {err}", { err: s.gpu_error }));
      if (undone && !trial && Date.now() / 1000 - undone.t < 1800) line("warn", T("The last overclock trial was undone at {t}: {why}", { t: hhmm(undone.t), why: undone.detail || "" }));
      if (trial) line("warn", T("New overclock on trial: it is undone in {s} s unless you keep it.", { s: Math.max(0, Math.round(trial.until - Date.now() / 1000)) }));
    }
    kit.put($("farm-live"), [lines, s?.gpus], () => [...(rig ? [el("h3", { className: "sub" }, `🔒 ${rig.name}`)] : []), ...lines.map(([state, text]) => el("p", { className: "status" }, kit.led(state), text)),
      ...(s?.gpus?.length ? [el("div", { className: "scroll" }, kit.table(["GPU", "Card", "Temp", "Power / limit", "Core / memory", "Fan"], s.gpus.map(g => ({ cells: [`GPU ${g.index}`, (g.name || "").replace("NVIDIA GeForce ", ""),
        g.temp == null ? "–" : `${num(g.temp)} °C`, g.power == null || !g.power_limit ? "–" : `${num(g.power)} / ${num(g.power_limit)} W`, g.core == null || g.mem == null ? "–" : `${num(g.core)} / ${num(g.mem)} MHz`,
        g.fan == null ? "–" : `${num(g.fan)} %`] }))))] : [])]);
  }

  function buttons(oc) {
    const cmd = (op, ok) => () => send("command", { rig: picked, op }, ok);
    const reboot = kit.button("Reboot rig", cmd("reboot", "The rig restarts. It answers again in 1–3 minutes."), { className: "btn danger", disabled: true });
    return el("div", { className: "actions" },
      ...(oc.trial ? [kit.button("Keep the new overclock", cmd("oc_confirm", "Overclock kept. It also comes back after a restart.")), kit.button("Undo now", cmd("oc_reset", "All cards are back on their default settings."), { className: "btn quiet" })] : []),
      kit.button("Restart miner", cmd("miner_restart", "Miner restarts."), { className: "btn quiet" }), kit.button("Stop miner", cmd("miner_stop", "Miner stopped."), { className: "btn quiet" }),
      kit.button("Start miner", cmd("miner_start", "Miner starts."), { className: "btn quiet" }),
      kit.field(T("Really reboot"), el("input", { type: "checkbox", onchange: e => { reboot.disabled = !e.target.checked; } })), reboot);
  }

  function overclock(gpus, oc) {
    const now = oc.trial?.settings || oc.confirmed || {};
    const limit = (g, k) => ({ pl: [g.pl_min, g.pl_max], core: [null, g.core_max], mem: [null, g.mem_max], fan: [g.fan_min, g.fan_max] }[k]);
    const input = (g, [k, name, step, max]) => {
      const [lo, hi] = limit(g, k), i = kit.number(`${g.index}.${k}`, now[g.index]?.[k] ?? 0, 0, Math.floor(hi || max), 1, { disabled: k === "fan" && g.fan_min == null });
      i.setAttribute("aria-label", `GPU ${g.index} ${T(name)}`);
      i.title = `${lo ? `${num(lo)} – ` : "≤ "}${num(hi || max)}`;
      i.addEventListener("keydown", e => { if (e.key === "ArrowUp" || e.key === "ArrowDown") { e.preventDefault(); i.value = Math.min(+i.max, Math.max(0, +i.value + (e.key === "ArrowUp" ? step : -step))); } });
      return i;
    };
    const time = kit.select("seconds", [60, 120, 300, 600].map(s => [s, `${s / 60} min`]), 120);
    return el("form", { className: "oc", onsubmit: e => {
      e.preventDefault();
      const cards = {};
      for (const i of e.target.elements) if (/^\d+\./.test(i.name) && !i.disabled) { const [g, k] = i.name.split("."); (cards[g] ??= {})[k] = Math.round(+i.value) || 0; }
      send("overclock", { rig: picked, gpus: cards, seconds: +time.value }, "Running on trial. Watch temperature and hashrate, then press “Keep”.");
    } }, el("h3", { className: "sub" }, T("Overclock per card")), el("p", { className: "mute" }, T("0 = driver default. Clocks are locked to the value you enter.")),
    el("div", { className: "scroll" }, kit.table(["GPU", ...VALUES.map(v => v[1])], gpus.map(g => ({ cells: [`GPU ${g.index} · ${(g.name || "").replace("NVIDIA GeForce ", "")}`, ...VALUES.map(v => input(g, v))] })), 1)),
    el("div", { className: "actions" }, kit.field(T("Trial time"), time), el("button", { className: "btn" }, T("Try it")),
      kit.button("All default", () => send("command", { rig: picked, op: "oc_reset" }, "All cards are back on their default settings."), { className: "btn quiet" })));
  }

  function watchdog(w) {
    const c = w?.config;
    if (!c) return [];
    const events = w.events || [];
    return [fold("wd", T("Watchdog: {state}", { state: T(c.enabled ? "on" : "off") }),
      el("p", { className: "mute" }, T("Restarts a miner that hashed and then hangs at 0 H/s, and reboots the rig when the driver loses a GPU. Each step is sent to your alert channels (phone, e-mail, Discord).")),
      el("form", { className: "form", onsubmit: e => {
        e.preventDefault();
        const f = e.target;
        send("watchdog", { rig: picked, enabled: f.enabled.checked, stall_minutes: +f.stall.value, max_restarts_per_hour: +f.max.value, reboot_on_gpu_lost: f.lost.checked }, "Watchdog settings saved on the rig.");
      } }, kit.field(T("Restart after (minutes without hashrate)"), kit.number("stall", c.stall_minutes ?? 10, 3, 120, 1, { required: true })), kit.field(T("At most restarts per hour"), kit.number("max", c.max_restarts_per_hour ?? 3, 1, 10, 1, { required: true })),
      kit.field(T("Watchdog on"), el("input", { type: "checkbox", name: "enabled", checked: !!c.enabled })), kit.field(T("Reboot the rig when the driver loses a GPU (at most once an hour)"), el("input", { type: "checkbox", name: "lost", checked: c.reboot_on_gpu_lost !== false })),
      el("button", { className: "btn" }, T("Save watchdog"))),
      events.length ? el("div", { className: "scroll" }, kit.table(["Time", "Step"], [...events].reverse().map(e => ({ cells: [hhmm(e.t, true), e.detail || ""] })))) : el("p", { className: "hint" }, T("No watchdog steps so far.")))];
  }

  function profiles(c) {
    const names = Object.keys(c.profiles), rows = names.map(n => {
      const targets = c.rigs.map(r => [r.name, el("input", { type: "checkbox", checked: r.name === picked })]);
      return { cells: [n, ...VALUES.map(([k]) => (c.profiles[n][k] == null ? "–" : num(c.profiles[n][k]))), el("span", { className: "actions" }, ...targets.map(([r, box]) => kit.field(r, box)),
        kit.button("Try on rigs", () => {
          const rigs = targets.filter(t => t[1].checked).map(t => t[0]);
          if (rigs.length) send("profile/try", { name: n, rigs }, a => [a.done.length ? T("Profile {p} on trial on: {rigs}. Keep it on each rig.", { p: n, rigs: a.done.join(", ") }) : "", ...a.failed].filter(Boolean).join(" · "));
        }), kit.button("Delete", () => send("profile/delete", { name: n }, "Done."), { className: "btn quiet" }))] };
    });
    return fold("prof", T("Overclock profiles (several rigs at once)"), el("p", { className: "mute" }, T("A profile gives every card of the chosen rigs the same values, on trial like above. 0 = driver default.")),
      ...(rows.length ? [el("div", { className: "scroll" }, kit.table(["Profile", ...VALUES.map(v => v[1]), "Rigs"], rows, 1))] : []),
      el("form", { className: "form", onsubmit: e => {
        e.preventDefault();
        const f = e.target;
        send("profile/save", { name: f.title_.value, values: Object.fromEntries(VALUES.map(([k]) => [k, Math.round(+f[k].value) || 0])) }, "Saved.");
      } }, kit.field(T("Profile name"), el("input", { name: "title_", required: true, maxLength: 40 })), ...VALUES.map(([k, name, , max]) => kit.field(T(name), kit.number(k, 0, 0, max, 1))), el("button", { className: "btn" }, T("Save profile"))));
  }

  function pairing(c) {
    return fold("pair", T("Pair a rig"), el("p", { className: "mute" }, T("Pair a rig: on its screen (under Control) you see its address and a pairing code. The code is new every 10 minutes.")),
      el("form", { className: "form", onsubmit: e => {
        e.preventDefault();
        const f = e.target;
        send("pair", { address: f.address.value, code: f.code.value, name: f.title_.value }, a => T("{name} is paired.", { name: a.name }));
      } }, kit.field(T("Rig address"), el("input", { name: "address", required: true, maxLength: 200, placeholder: "192.168.1.21", spellcheck: false })),
      kit.field(T("Pairing code"), el("input", { name: "code", required: true, maxLength: 40, placeholder: "K7M2Q-XP9RT", spellcheck: false, autocomplete: "off" })), kit.field(T("Name (optional)"), el("input", { name: "title_", maxLength: 40, placeholder: "Rig-2" })), el("button", { className: "btn" }, T("Pair"))),
      ...c.paired.map(p => {
        const sure = kit.button("Forget", () => { if (sure.dataset.sure) send("forget", { rig: p.name }, "Done."); else { sure.dataset.sure = "1"; sure.textContent = T("Really forget?"); } }, { className: "btn quiet" });
        return el("p", { className: "status" }, `🔒 ${p.name} · ${p.addr} `, sure);
      }));
  }

  async function loadLog() {
    const rig = picked;
    try { log = await kit.post("/api/farm/log", { rig }); } catch (e) { log = []; say(T("Failed: {err}", { err: e.message }), true); }
    if (rig === picked) control(farm.control);
  }
  function logTable() {
    if (!log) return el("p", { className: "mute" }, "…");
    return el("div", { className: "scroll" }, kit.table(["Time", "From", "Command", "Result"], [...log].reverse().map(e => ({ cells: [hhmm(e.t, true), String(e.who || ""), String(e.op || ""), `${e.ok ? "✅" : "❌"} ${e.detail || ""}`] })), 4));
  }

  return {
    build() { history.build($("farm-ranges")); if (farm) draw(); },
    render() {
      if (!farm && !askedAt) history.select(history.range);
      if (Date.now() - askedAt > 5000 && !busy) load();
      else if (farm) { if (farm.control.unlocked) control(farm.control); charts(); }
    },
  };
}

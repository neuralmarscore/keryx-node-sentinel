// Keryx Node Sentinel – Copyright (c) 2026 raran88 – GPL-3.0-only (see LICENSE)
// The settings in the SETTINGS & INFO tab. Every field saves itself as soon as it is left; only the changed field is sent.
import { el, icon } from "./dom.js";

const $ = id => document.getElementById(id);
const SECTIONS = [["general", "General", "gear"], ["wallet", "Wallet & mining", "wallet"], ["miner", "Miner & node", "pick"], ["start", "Start file for the miner", "bolt"],
  ["farm", "Farm: other rigs (optional)", "cube"], ["alerts", "Alerts: phone, e-mail, Discord (optional)", "bell"], ["ai", "AI requests & diagnosis", "brain"],
  ["privacy", "Privacy: online lookups", "shield"], ["phone", "Open on your phone", "phone"], ["watch", "Guardian Watch", "shield"]];
const REBUILD = ["mode", "wallet_watch", "pool_id", "miner_build", "no_node", "push", "mail", "ai_fmt", "drop_on"];       // these change which fields there are
const SAME = ["ultra", "very-ultra", "max", "very-max"];               // tier flags that mean other cards since First Contact
const WATCH = "Fetches the signal of the Guardian about the Keryx network from the public notice board ntfy.sh once a minute. Nothing about you or your PC is sent.";
const picture = svg => el("img", { className: "qr", alt: "QR", src: `data:image/svg+xml,${encodeURIComponent(svg)}` });

export function createSettings(kit, { langs, language, setLang, saved }) {
  const { T, num } = kit;
  let data = null, section = "general", loading = false, mail = false,      // mail: switched on here, but no server entered yet
     said = null;
  const cloud = { key: "" };           // API key of a cloud model: only in this window, never saved

  async function load() {
    if (loading) return;
    loading = true;
    try { const first = !data; data = await kit.get("/api/settings"); if (first) nav(); draw(); } catch { /* the banner says that the connection is lost */ }
    loading = false;
  }
  function say(text, bad = false) {
    clearTimeout(said);
    $("set-say").className = bad ? "say bad" : "say";
    $("set-say").textContent = text;
    if (text && !bad) said = setTimeout(() => say(""), 2500);
  }
  async function run(work, done) {
    try { const answer = await work(); if (answer?.values) { data = answer; draw(); saved(); } say(done ? done(answer) : T("Saved.")); return true; } catch (e) { say(e.message, true); return false; }
  }
  const save = change => run(() => kit.post("/api/settings", change));

  // --- fields: the name is the one in the settings file ---
  const v = name => (name === "mail" ? data.values.mail || mail : data.values[name]);
  function changed(input) {
    if (!input.name) return;
    if (input.name === "mail" && (mail = input.checked)) { draw(); return; }
    if (!input.checkValidity()) { say(input.validationMessage, true); return; }
    save({ [input.name]: input.type === "checkbox" ? input.checked : input.type === "number" ? +input.value : input.value });
  }
  const text = (name, label, help, props = {}) => kit.field(T(label), el("input", { name, value: v(name), maxLength: 500, spellcheck: false, autocomplete: "off", ...props }), help);
  const number = (name, label, help, min, max, step = "any") => kit.field(T(label), kit.number(name, v(name), min, max, step, { required: true }), help);
  const check = (name, label, help, props = {}) => kit.field(T(label), el("input", { type: "checkbox", name, checked: v(name), ...props }), help);
  const pick = (name, label, options, help) => kit.field(T(label), kit.select(name, options, v(name)), help);
  const area = (name, label, help, rows, props = {}) => wide(kit.field(T(label), el("textarea", { name, rows, value: v(name), spellcheck: false, ...props }), help));
  function secret(name, label, help, props = {}) {
    const field = kit.field(T(label), el("input", { name, type: "password", maxLength: 600, autocomplete: "new-password", ...props, placeholder: data.secret[name] ? "••••••••" : props.placeholder || "" }), help);
    if (!data.secret[name]) return field;
    return el("div", { className: "with-button" }, field, kit.button("Remove", () => save({ [name]: "" }), { className: "btn quiet" }));
  }
  const wide = node => { node.classList.add("whole"); return node; };
  const hint = (t, vars) => wide(el("p", { className: "hint" }, T(t, vars)));
  const title = t => wide(el("h3", { className: "sub" }, T(t)));
  const actions = (...b) => wide(el("div", { className: "actions" }, ...b));

  const FORMS = {
    general: () => [
      kit.field("Language / Sprache / Язык / 语言", Object.assign(kit.select("", Object.entries(langs()), language()), { onchange: e => setLang(e.target.value) })),
      pick("currency", "Currency", data.options.currencies.map(c => [c, c]), "Currency for balances and earnings. The KRX price is quoted in USD and converted."),
      number("kwh_price", "Electricity price (per kWh, in your currency)", "Used for the power-cost and net-profit estimate. 0 = hide costs.", 0, 1e6),
      number("goal", "Goal (KRX)", "", 1, 1e12, 1)],

    wallet() {
      const pool = data.options.pools.find(p => p.id === v("pool_id"));
      const out = [wide(text("address", "Wallet address", "Starts with keryx: – the balance is fetched from the blockchain API for it. A pool login like keryx:ADDRESS.rig01 also works – the worker name is ignored.", { placeholder: "keryx:…", maxLength: 200 })),
        pick("mode", "Mining mode", [["Solo", T("Solo")], ["Pool", T("Pool")]], "Pool: rewards come via shares from the pool, not from your own blocks."),
        number("manual_wallet", "Wallet manual (KRX, fallback)", "Only used if the wallet API does not respond.", 0, 1e12)];
      out.push(title("Wallet guard"), wide(check("wallet_watch", "Warn me when KRX leave my wallet")));
      if (v("wallet_watch")) out.push(number("wallet_min", "Smallest amount (KRX)", "Smaller amounts are added up until they reach this number.", 1, 1e12),
        area("wallet_more", "Your other addresses (optional)", "One per line. They are watched too, and transfers between your own addresses give no warning.", 2, { placeholder: "keryx:…", maxLength: 1000 }),
        hint("The warning appears here and on your alert channels (phone, e-mail, Discord), as long as the Sentinel runs. It only needs your public address. Never enter secret words anywhere."));
      if (v("mode") !== "Pool") return out;
      out.push(title("Your pool"), pick("pool_id", "Your pool", [...data.options.pools.map(p => [p.id, p.name]), [data.options.other, T("Other pool (enter yourself)")]],
        "Pick your pool. Fee and server are filled in. The EARNINGS & POOLS tab compares all pools and measures their ping."));
      if (pool?.servers.length) out.push(pick("ms_pool_server", "Server", pool.servers.map(([name, url]) => [url, T(name)])));
      else out.push(text("ms_pool_server", "Pool server", "Copy it from the pool website.", { placeholder: "stratum+tcp://host:port", maxLength: 200 }));
      if (pool) out.push(wide(el("p", { className: "hint" }, `${T(pool.note)} · `, el("a", { href: pool.web, target: "_blank", rel: "noopener" }, pool.web))));
      out.push(number("pool_fee", "Pool fee (%)", "Filled in from the pool list. Check the pool website, fees can change.", 0, 100),
        text("pool_api", "Pool API URL (optional)", "JSON URL of your pool for your wallet, {address} is replaced. Recognized e.g.: pending/unpaid, paid, hashrate."),
        wide(text("pool_addr", "Mining address of the pool (optional)", "The keryx: address that receives the pool's block rewards (see the pool website or its blocks in the explorer). Shows the pool's holder reward bracket and inference service, which decide how much of each block the pool keeps.", { placeholder: "keryx:…", maxLength: 200 })));
      return out;
    },

    miner: () => [
      pick("miner_build", "Miner build", [["official", T("Official (keryx-miner)")], ["fork", T("Suprnova fork (keryx-miner-supr)")]],
        "The two builds have different version numbers (fork 0.18.x, official 0.6.x). Pick yours so the update check and the diagnosis compare against the right releases."),
      text("miner_version", "Miner version (local)", "Version of your miner (e.g. 0.18.4 for the fork, 0.6.3 for the official build). The update banner only appears if GitHub has a higher version.", { maxLength: 40 }),
      wide(text("miner_api", "Miner API URL", "Suprnova fork: …/mmpos, official miner: …/v1/miner/stats (found by itself on the same port). Leave empty to disable.", { maxLength: 300 })),
      hint("Start the miner with --api-bind 127.0.0.1:4067 (Suprnova fork) or --stats-bind 127.0.0.1 --stats-port 4067 (official miner) to get live hashrate per GPU. If the API does not answer, the values come from the log as before."),
      title("Node"),
      wide(check("no_node", "I don't run my own node", "For example when you mine in a pool. The Sentinel then stops looking for a node and shows no node warning; network data comes from keryx-labs.com.")),
      ...(v("no_node") ? [] : [wide(text("node_ws", "Node address (JSON wRPC)", "", { maxLength: 300 })),
        hint("ws://127.0.0.1:24110 when the node runs on this PC. For a node on another PC in your home network enter its address, e.g. ws://192.168.1.20:24110 – that node must be started with --rpclisten-json=0.0.0.0:24110. Never open this port to the internet.")])],

    start() {
      const pool = v("mode") === "Pool", f = data.start_file;
      return [hint("Writes {name} into your miner's folder. It starts the miner with the right options, including the stats API for live hashrate, and starts it again if it stops. The miner itself is not changed.", { name: f.name }),
        wide(text("ms_folder", "Miner folder", "", { placeholder: data.options.windows ? "F:\\keryx-miner" : "/home/me/keryx-miner" })),
        pick("ms_tier", "AI tier", data.options.tiers, "auto lets the miner pick the biggest model that fits your card."),
        pool ? text("ms_worker", "Worker name", "", { maxLength: 40 }) : text("ms_node", "Node for solo mining", "The miner talks to your node over gRPC (port 22110).", { maxLength: 200 }),
        ...(SAME.includes(v("ms_tier")) ? [hint("With the First Contact miner these flags mean other cards: ultra 48 GB, very-ultra 80 GB, max 96 GB, very-max 141 GB (very-max does not exist in older miners). Check your choice after the miner update, or use auto.")] : []),
        ...(pool ? [hint("Pool server: {s} (change it under “Your pool”).", { s: v("ms_pool_server") || "–" })] : []),
        text("ms_models", "Models folder (optional)", "Where the miner keeps its AI models. Empty: the miner's own default."),
        text("ms_extra", "Extra options (optional)", "Anything else your miner needs.", { maxLength: 1000 }),
        ...(v("miner_build") === "official" ? [wide(secret("ms_cert", "Escrow certificate (optional)", "The long hex code your wallet gave you for --escrow-cert. Stays on this PC."))] : []),
        ...(f.text ? [wide(el("pre", { className: "code" }, f.text)), actions(kit.button(T("Create {name} in the miner folder", { name: f.name }), () => run(() => kit.post("/api/startfile"),
          a => T("Saved: {path}. Start the miner with a double-click on it.", { path: a.path }))))]
          : [wide(el("div", {}, ...f.problems.map(p => el("p", { className: "status" }, kit.led("warn"), T(p)))))])];
    },

    farm: () => [hint("One rig per line: name = miner API address. On each rig start the miner with --api-bind 0.0.0.0:4067 so this PC can reach it. Only do this inside your home network and never forward port 4067 in your router."),
      area("farm_rigs", "Rigs", "", 5, { placeholder: "Rig-2 = 192.168.1.21:4067\nRig-3 = 192.168.1.22:4067" }),
      check("farm_local", "Include this PC"), ...(v("farm_rigs").trim() ? [el("p", { className: "hint" }, T("{n} rigs recognized.", { n: num(data.rigs) }))] : []),
      hint("Keryx Mining OS rigs are paired and controlled in the FARM tab.")],

    alerts: () => [hint("You get a message when the miner/node stops, a GPU gets too hot, the hashrate drops, a rig stops answering or a rig's watchdog restarts its miner. Use one way or several."),
      title("Push to your phone (ntfy)"), wide(check("push", "Send push messages")),
      ...(data.push ? [wide(el("div", { className: "qr-row" }, ...(data.push.qr ? [picture(data.push.qr)] : []), el("div", {},
        el("p", { className: "hint" }, T("Install the free ntfy app (Google Play, F-Droid or App Store), tap +, enter the topic below and subscribe. The topic works like a password: anyone who knows it can read your alerts.")),
        el("p", {}, el("code", {}, data.push.topic)), el("p", { className: "hint" }, T("Android: scan this code with the phone's camera, it opens the ntfy app and subscribes:").replace(/[:：]$/, ".")),
        el("div", { className: "actions" }, kit.button("New topic", () => run(() => kit.post("/api/alerts/topic")), { className: "btn quiet", title: T("Makes a new secret topic, e.g. if someone else learned the old one.") }))))),
        text("ntfy_server", "ntfy server", "ntfy.sh is free. You can also run your own ntfy server.", { maxLength: 300 }), secret("ntfy_token", "Access token (only for your own protected server)")] : []),
      title("E-mail"), wide(check("mail", "Send e-mails")),
      ...(v("mail") ? [hint("Uses your mail provider's server (SMTP). Gmail: smtp.gmail.com, port 587, and an app password (Google account → Security → App passwords). The password stays on this PC in notify_secrets.json."),
        text("mail_host", "SMTP server", "", { placeholder: "smtp.gmail.com", maxLength: 300 }), number("mail_port", "Port", "", 1, 65535, 1),
        text("mail_user", "Login (usually your e-mail address)", "", { maxLength: 300 }), secret("mail_password", "Password / app password"), text("mail_to", "Send to", "", { placeholder: "you@example.com" })] : []),
      title("Discord / Slack"), wide(secret("webhook_url", "Webhook URL", "Leave empty to disable. Works with any Discord or Slack webhook URL. Treat the URL like a password.", { placeholder: "https://discord.com/api/webhooks/…" })),
      title("Hashrate"), check("drop_on", "Hashrate-drop alert", "Compares the last 10 min with the 24 h before. Needs at least 3 h of recorded history."),
      ...(v("drop_on") ? [number("drop_pct", "Alert if hashrate is lower by (%)", "", 10, 80, 5)] : []),
      title("Your tier"), check("tier_alert", "News about your tier", "One message when your tier fills up, or when the tier reserve no longer pays your bonus in full and when it does again. Looks every 10 minutes."),
      actions(kit.button("Send test message", () => run(() => kit.post("/api/alerts/test"), a => { if (a.error) throw new Error(T("Failed: {err}", { err: a.error })); return T("Sent."); }))),
      hint("Sent by a background thread, only while the Sentinel is running.")],

    ai: () => [title("Requests through the gateway"),
      pick("ai_fmt", "Request format", [["openai", T("OpenAI-compatible")], ["custom", T("Custom JSON")]], "OpenAI-compatible fits a local keryx-gateway (…/v1/chat/completions). Use Custom for anything else."),
      ...(v("ai_fmt") === "openai" ? [text("ai_model", "Model name", "auto = the tier you pick in the Ask tab (keryx-t2 … keryx-t7, as keryx-gateway names them). Or enter a fixed model name.", { maxLength: 200 })]
        : [area("ai_body", "Request body (JSON template)", "Placeholders {question}, {tier}, {context} and {model} are replaced in all string values.", 6)]),
      hint("Address, key and daily limit of the gateway are in the GATEWAY tab."),
      title("Diagnosis AI (optional)"),
      hint("The rule-based diagnosis always runs. This optionally lets a language model explain it in plain words. Default is a local Ollama – the data (anonymized) never leaves your PC. Note: a model on the mining GPU competes with the miner; use the CPU or another PC if the hashrate drops."),
      text("llm_url", "Endpoint (OpenAI-compatible)", "", { maxLength: 300 }), text("llm_model", "Model", "Any model you have pulled, e.g. qwen3:8b, llama3.1:8b. 7–14 B parameters give useful answers.", { maxLength: 200 }),
      kit.field(T("API key (only for cloud services)"), el("input", { type: "password", value: cloud.key, maxLength: 500, autocomplete: "new-password", oninput: e => { cloud.key = e.target.value; } }),
        "Not saved to disk. If you use a cloud endpoint, the anonymized facts are sent to that provider.")],

    privacy: () => [hint("Everything else runs locally. Switch off what you do not want; details in PRIVACY.md."),
      ...[["online_price", "KRX price and exchange rate", "CoinPaprika, nonkyc.io, frankfurter.dev – no personal data is sent."],
        ["online_keryx", "Keryx network data", "keryx-labs.com live block stream, AI provider list and block share per tier – no personal data is sent."],
        ["online_wallet", "Wallet balance via keryx-labs.com", "Sends your wallet address to keryx-labs.com. Off: the balance comes from your own node."],
        ["online_updates", "Update check", "Asks api.github.com for new Node, Miner and Sentinel releases – no personal data is sent."],
        ...(data.options.watch.on ? [["online_watch", "Guardian Watch", WATCH]] : [])].map(([name, label, about]) =>
        wide(el("div", {}, check(name, label, "", { disabled: data.options.offline, ...(data.options.offline ? { checked: false } : {}) }), el("p", { className: "hint" }, T(about)))))],

    watch: () => {
      const { share, report } = data.options.watch;
      return [hint(WATCH),
        check("online_watch", "Show Guardian Watch", "", { disabled: data.options.offline }),
        check("watch_alert", "Send its warnings to my alert channels", "Only “Wait” and “Pause”, over the channels under Alerts."),
        ...(!share ? [] : [title("Help with my node"),
          hint("Your Sentinel then reports what your node sees every 10 minutes, and at once when many blocks are taken back. If many nodes in different places see the same, an attack is noticed sooner. Off until you switch it on."),
          check("watch_share", "Help with my node", "Needs your own synchronised node."),
          hint("Exactly this is sent, and a signature with a random key that was made only for this. No wallet address, no name. Everybody can read it on the public notice board ntfy.sh, only ntfy.sh sees your internet address:"),
          wide(el("pre", { className: "sends" }, report ? JSON.stringify(JSON.parse(report), null, 2) : T("Nothing, because no synchronised node was found on this PC.")))])];
    },

    phone() {
      const p = data.phone;
      if (!p) return [hint("No home network found on this PC.")];
      return [wide(el("div", { className: "qr-row" }, ...(p.qr ? [picture(p.qr)] : []), el("div", {},
        el("p", { className: "hint" }, T("Watch the dashboard from your phone, tablet or laptop in the same Wi-Fi – then you can close the window on the mining PC and it has almost no load. Scan the code or type the address:")),
        el("p", {}, el("code", {}, p.url)),
        el("p", { className: "hint" }, T("The connection is encrypted (HTTPS). Your home network has no official certificate, so the browser warns once (“not private”). Check that its certificate fingerprint starts like the one below, then continue (Chrome: Advanced → Proceed).")),
        ...(p.fingerprint ? [el("p", { className: "hint" }, T("Certificate fingerprint (SHA-256): {fp} …", { fp: p.fingerprint.slice(0, 23) }))] : []),
        el("p", { className: "hint" }, T("Does not open? Allow the Sentinel in the Windows firewall for private networks. Everyone in your home network can open this page – only use it at home, never forward the port in your router.")))))];
    },
  };

  function draw() {
    if (!data) return;
    const form = $("set-form"), here = document.activeElement, name = form.contains(here) && here.name;
    const typed = name && here.type !== "checkbox" ? here.value : null, cursor = typed !== null && here.selectionStart;
    const parts = [section, REBUILD.map(v), data.secret, section === "start" ? [data.start_file, v("ms_tier")] : section === "wallet" ? v("ms_pool_server") : section === "farm" ? data.rigs : section === "alerts" ? data.push : section === "phone" ? data.phone : section === "watch" ? data.options.watch : 0];
    if (kit.put(form, parts, () => FORMS[section]())) {
      const again = name && form.elements.namedItem(name);        // go on typing where you were
      if (again) {
        if (typed !== null && again.type !== "password") again.value = typed;
        again.focus({ preventScroll: true });
        if (Number.isInteger(cursor) && again.type === "text") again.setSelectionRange(cursor, cursor);
      }
    } else for (const input of form.elements) {
      if (!(input.name in data.values) || input === document.activeElement) continue;
      if (input.type === "checkbox") input.checked = v(input.name) && !input.disabled; else input.value = v(input.name);
    }
    for (const b of $("set-nav").children) b.setAttribute("aria-pressed", b.value === section);
  }

  function nav() {
    $("set-nav").replaceChildren(...SECTIONS.filter(([id]) => id !== "watch" || data?.options.watch.on).map(([id, name, ic]) => el("button", { type: "button", value: id, onclick: () => show(id) }, icon(ic), el("span", {}, T(name).replace(/\s*[(（][^()（）]*[)）]$/, "")))));
  }
  const show = id => { section = id; say(""); draw(); };

  return {
    key: () => cloud.key,
    open: show,
    build() {
      nav();
      $("set-form").onchange = e => changed(e.target);
      $("set-form").onsubmit = e => e.preventDefault();
      draw();
    },
    show: load,           // the tab was opened
  };
}

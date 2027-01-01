// Keryx Node Sentinel – Copyright (c) 2026 raran88 – GPL-3.0-only (see LICENSE)
// Start-up like a PC: boot (KERYX NODE OS) -> lock screen -> sign-in -> desktop. Once per window, just for show: nothing is asked or checked.
// A plain script right behind its markup, so the desktop never flashes up before the boot screen.
(function () {
  const o = document.getElementById("boot"), root = document.documentElement, q = s => o.querySelector(s);
  let seen = false, off = false;
  try { seen = sessionStorage.getItem("ks-booted") === "1"; off = localStorage.getItem("ks-anim") === "0"; sessionStorage.setItem("ks-booted", "1"); } catch { /* private window */ }
  if (seen || off) { o.remove(); return; }
  o.hidden = false;
  const speed = matchMedia("(prefers-reduced-motion: reduce)").matches ? 0.35 : 1, user = "user", timers = [];
  const at = (ms, f) => timers.push(setTimeout(f, ms * speed));
  const phase = p => { o.className = `wall p-${p}`; };
  let done = false;
  function close() {
    if (done) return;
    done = true;
    timers.forEach(clearTimeout);
    removeEventListener("keydown", close);
    o.classList.add("out");
    setTimeout(() => o.remove(), 800);
  }
  at(2600, () => {       // by now the page knows its language and the state of the rig
    const now = new Date(), lang = root.lang;
    q(".clk").textContent = now.toLocaleTimeString(lang, { hour: "2-digit", minute: "2-digit" });
    q(".dt").textContent = now.toLocaleDateString(lang, { weekday: "long", day: "numeric", month: "long" });
    const led = document.getElementById("led").className;
    q(".st .led").className = led;
    q(".st").hidden = led.includes("bad");       // no live values yet: say nothing instead of something wrong
    q(".st span:last-child").textContent = document.getElementById("state").textContent;
    phase("lock");
  });
  at(4000, () => { phase("login"); q(".u").classList.add("on"); });
  [...user].forEach((ch, i) => at(4500 + i * 130, () => { q(".u .v").textContent += ch; }));
  const pass = 4750 + user.length * 130;
  at(pass, () => { q(".u").classList.remove("on"); q(".p").classList.add("on"); });
  for (let i = 0; i < 8; i++) at(pass + 150 + i * 70, () => { q(".p .v").textContent += "•"; });
  const enter = pass + 1010;
  at(enter, () => { q(".p").classList.remove("on"); q(".go").classList.add("press"); });
  at(enter + 250, () => phase("wel"));
  at(enter + 1700, close);
  o.addEventListener("click", close);
  addEventListener("keydown", close);
})();

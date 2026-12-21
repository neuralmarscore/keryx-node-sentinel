// Keryx Node Sentinel – Copyright (c) 2026 RaRan88 – MIT License (see LICENSE)
// 3D view of the rig: every GPU as a small 3D card, shares fly to the KRX coin. Plain canvas, no libraries.

const ACC = "255,192,67", MUTE = "#c4ae8f", INK = "#f8f1e6", COIN = "255,210,110";
const LEVEL = { cool: "79,224,139", warm: "255,192,67", hot: "255,90,60" };
const TEXT = "Rajdhani,'Segoe UI',system-ui,sans-serif", HEAD = "Orbitron,'Segoe UI',system-ui,sans-serif";
const MAX_CARDS = 16, PER_COLUMN = 4, IDLE_MS = 20000;

export function createRig(canvas) {
  const cx = canvas.getContext("2d");
  let W = 0, H = 0, still = false, gpus = [], label = { none: "", shares: "", mhs: String };
  let idleSince = performance.now(), last = 0;

  function resize() {
    const r = Math.min(devicePixelRatio || 1, 2);
    W = canvas.clientWidth; H = canvas.clientHeight;
    canvas.width = W * r; canvas.height = H * r;
    cx.setTransform(r, 0, 0, r, 0, 0);
    draw(last);
  }

  function poly(points, fill) {
    cx.beginPath();
    points.forEach(([x, y], i) => (i ? cx.lineTo(x, y) : cx.moveTo(x, y)));
    cx.closePath(); cx.fillStyle = fill; cx.fill(); cx.stroke();
  }

  function fan(x, y, s, color, turn) {
    cx.save(); cx.translate(x, y); cx.scale(1, .5);
    cx.beginPath(); cx.arc(0, 0, 22 * s, 0, Math.PI * 2);
    cx.fillStyle = "#0b0805"; cx.fill(); cx.strokeStyle = `rgba(${color},.5)`; cx.stroke();
    cx.rotate(turn); cx.fillStyle = `rgba(${color},.55)`;
    for (let b = 0; b < 7; b++) {
      cx.rotate(Math.PI * 2 / 7); cx.beginPath();
      cx.ellipse(11 * s, 0, 9 * s, 3.5 * s, .5, 0, Math.PI * 2); cx.fill();
    }
    cx.restore();
  }

  // draws one card and returns the point where its shares start
  function card(x, y, s, g, i, t, withText) {
    const w = 150 * s, h = 26 * s, d = 70 * s, color = LEVEL[g.level] || ACC;
    if (!still) y += Math.sin(t * 1.3 + i) * 4 * s;
    const rise = w * .18, dx = d * .7, dy = d * .35;
    cx.lineWidth = 1.4; cx.strokeStyle = `rgba(${color},.9)`;
    const top = cx.createLinearGradient(x, y, x + w, y);
    top.addColorStop(0, "#2a2116"); top.addColorStop(1, "#1a140c");
    poly([[x, y], [x + w, y - rise], [x + w + dx, y - rise + dy], [x + dx, y + dy]], top);
    poly([[x + dx, y + dy], [x + w + dx, y - rise + dy], [x + w + dx, y - rise + dy + h], [x + dx, y + dy + h]], "#120d07");
    cx.save();
    cx.shadowColor = `rgb(${color})`; cx.shadowBlur = still ? 0 : 16; cx.strokeStyle = `rgb(${color})`; cx.lineWidth = 3;
    cx.beginPath(); cx.moveTo(x + dx + 6, y + dy + h * .55); cx.lineTo(x + w + dx - 6, y - rise + dy + h * .55); cx.stroke();
    cx.restore();
    const speed = g.fan == null ? 4 : g.fan > 0 ? 2 + g.fan / 20 : 0;     // a card whose fans stand still shows still fans
    for (let f = 0; f < 2; f++) {
      const at = .3 + f * .42;
      fan(x + d * .35 + w * at, y + d * .17 - rise * at, s, color, t * speed * (f ? 1 : -1));
    }
    if (withText) {
      const lx = x + w + dx + 12, ly = y - rise + dy + 2;
      cx.fillStyle = INK; cx.font = `700 ${Math.max(12, 14 * s)}px ${TEXT}`; cx.fillText(title(g), lx, ly);
      cx.fillStyle = `rgb(${color})`; cx.font = `800 ${Math.max(12, 16 * s)}px ${HEAD}`;
      cx.fillText(g.mhs == null ? "– MH/s" : `${label.mhs(g.mhs)} MH/s`, lx, ly + 19 * s);
      cx.fillStyle = MUTE; cx.font = `600 ${Math.max(12, 13 * s)}px ${TEXT}`;
      cx.fillText([g.temp && `${Math.round(g.temp)} °C`, g.watt && `${Math.round(g.watt)} W`, g.tier].filter(Boolean).join(" · "), lx, ly + 36 * s);
    }
    return [x + w * .5 + d * .35, y + d * .1 - w * .09];
  }
  const title = g => `GPU ${g.index} · ${g.name}`.slice(0, 34);

  function coin(x, y, r, t) {
    const turn = still ? .35 : t * .9, w = Math.max(Math.abs(Math.cos(turn)), .02), side = Math.sin(turn);
    const glow = cx.createRadialGradient(x, y, 0, x, y, r * 2.4);
    glow.addColorStop(0, "rgba(255,192,67,.35)"); glow.addColorStop(1, "rgba(0,0,0,0)");
    cx.fillStyle = glow; cx.fillRect(x - r * 3, y - r * 3, r * 6, r * 6);
    const disc = (px, fill) => { cx.beginPath(); cx.ellipse(px, y, Math.max(w * r, 1), r, 0, 0, 7); cx.fillStyle = fill; cx.fill(); };
    for (let i = 10; i >= 0; i--) disc(x + (i / 10 - .5) * r * .3 * side, `hsl(40,90%,${28 + i * 2}%)`);
    const face = cx.createRadialGradient(x - r * .3 * w, y - r * .4, r * .1, x, y, r);
    face.addColorStop(0, "#fff6c2"); face.addColorStop(.5, "#ffc043"); face.addColorStop(1, "#b46f00");
    disc(x + r * .15 * side, face);
    cx.save(); cx.translate(x + r * .15 * side, y); cx.scale(w, 1);
    cx.fillStyle = "rgba(110,60,0,.85)"; cx.font = `800 ${r * .5}px ${HEAD}`; cx.textAlign = "center"; cx.textBaseline = "middle";
    cx.fillText("KRX", 0, 2); cx.restore();
  }

  let seed = 7;
  const rnd = () => (seed = seed * 16807 % 2147483647) / 2147483647;
  const dust = Array.from({ length: 70 }, () => [rnd(), rnd(), rnd() * .6 + .2]);

  function background(t) {
    const bg = cx.createRadialGradient(W * .62, H * .55, 0, W * .62, H * .55, W * .5);
    bg.addColorStop(0, `rgba(${ACC},.13)`); bg.addColorStop(1, `rgba(${ACC},0)`);
    cx.fillStyle = bg; cx.fillRect(0, 0, W, H);
    for (const [px, py, v] of dust) {
      cx.fillStyle = `rgba(${ACC},${.35 * v})`;
      cx.fillRect(px * W, (((py - t * .02 * v) % 1 + 1) % 1) * H, 1.6, 1.6);
    }
    cx.strokeStyle = `rgba(${ACC},.08)`; cx.lineWidth = 1;                // floor grid in perspective
    for (let i = -10; i <= 10; i++) { cx.beginPath(); cx.moveTo(W * .55 + i * 40, H); cx.lineTo(W * .55 + i * 8, H * .55); cx.stroke(); }
    for (let j = 0; j < 6; j++) { const y = H * .55 + H * .45 * Math.pow(j / 5, 1.6); cx.beginPath(); cx.moveTo(0, y); cx.lineTo(W, y); cx.stroke(); }
  }

  function draw(ms) {
    if (!W || !H) return;
    const t = still ? 0 : ms / 1000, narrow = W < 640;
    cx.clearRect(0, 0, W, H);
    background(t);
    const r = narrow ? 26 : Math.min(56, H * .16), coinX = narrow ? W - r - 14 : W * .9, coinY = narrow ? r + 22 : H * .45;

    const shown = gpus.slice(0, MAX_CARDS), rows = Math.min(shown.length, PER_COLUMN), cols = Math.ceil(shown.length / PER_COLUMN);
    const top = narrow ? H * .5 : H * .17;
    let s = Math.min(.95, (H - top - 10) / (rows * 74 + 40));
    cx.font = `700 ${Math.max(12, 14 * s)}px ${TEXT}`;
    const textW = Math.max(110, ...shown.map(g => cx.measureText(title(g)).width));
    const left = narrow ? W * .04 : W * .36, right = narrow ? W * .98 : coinX - r * 1.7;
    const fits = size => cols * ((150 + 49 + 14) * size + textW + 14) <= right - left;
    while (!narrow && s > .6 && !fits(s)) s -= .02;                       // rather smaller cards than cards without values
    const withText = fits(s), cardW = (150 + 49 + 14) * s;
    const colW = withText ? cardW + textW + 14 : Math.min(cardW + 14, (right - left) / Math.max(cols, 1));
    const x0 = narrow ? left : left + Math.max(0, (right - left - cols * colW) / 2);
    const starts = shown.map((g, i) => card(x0 + Math.floor(i / PER_COLUMN) * colW, top + i % PER_COLUMN * 74 * s, s, g, i, t, withText));

    cx.textAlign = "center"; cx.fillStyle = MUTE;
    if (!shown.length) { cx.font = `600 17px ${TEXT}`; cx.fillText(label.none, W * .55, H * .62); }
    if (gpus.length > shown.length) { cx.font = `600 14px ${TEXT}`; cx.fillText(`+${gpus.length - shown.length} GPUs`, x0 + 40, H - 8); }

    if (!still) starts.forEach(([sx, sy], i) => {                         // only cards that really hash send shares
      if (!(shown[i].mhs > 0)) return;
      for (let k = 0; k < 3; k++) {
        const u = (t * .45 + k / 3 + i * .13) % 1;
        cx.fillStyle = `rgba(${COIN},${1 - u})`; cx.beginPath();
        cx.arc(sx + (coinX - sx) * u, sy + (coinY - sy) * u - Math.sin(u * Math.PI) * 40, 2.4, 0, 7); cx.fill();
      }
    });
    coin(coinX, coinY, r, t);
    if (!narrow) {
      cx.font = `600 14px ${TEXT}`; cx.fillStyle = MUTE; cx.fillText(label.shares, coinX + 7, coinY + r + 28);
      const w = cx.measureText(label.shares).width;
      cx.fillStyle = `rgb(${COIN})`; cx.beginPath(); cx.arc(coinX - w / 2 - 6, coinY + r + 24, 3.5, 0, 7); cx.fill();
    }
    cx.textAlign = "left";
  }

  // full speed while the page is in use, one picture per second after 20 s without mouse or keyboard
  function loop(ms) {
    if (still) return;
    requestAnimationFrame(loop);
    if (ms - idleSince > IDLE_MS && ms - last < 1000) return;
    last = ms; draw(ms);
  }
  for (const e of ["pointermove", "pointerdown", "keydown", "scroll"]) addEventListener(e, () => { idleSince = performance.now(); }, { passive: true });
  new ResizeObserver(resize).observe(canvas);
  document.fonts?.ready.then(() => draw(last));
  requestAnimationFrame(loop);

  return {
    set(newGpus, newLabel) { gpus = newGpus; label = newLabel; if (still) draw(0); },
    setStill(on) {
      if (on === still) return;
      still = on;
      if (still) draw(0); else requestAnimationFrame(loop);
    },
  };
}

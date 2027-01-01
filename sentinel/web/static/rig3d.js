// Keryx Node Sentinel – Copyright (c) 2026 raran88 – GPL-3.0-only (see LICENSE)
// The rig in real 3D: one graphics card model per GPU, its values as text above it, and the KRX coin.
// A mining PC needs its GPU for mining, so the view is frugal: at most 30 pictures per second, none at all while the
// page is hidden, scrolled away or unused for 20 s, and none with the animation switched off.
import * as THREE from "./vendor/three.min.js";

const LEVEL = { cool: 0x3dff5f, warm: 0xffc247, hot: 0xff4f5e };
const MAX_CARDS = 16, IDLE_MS = 20000, FRAME_MS = 1000 / 30;
const FOV = 26, DIST = 15;
const LEN = 2.9, HGT = 1.24, DEP = .4;      // size of one card
const FANS = [-.9, 0, .9], FAN_R = .4;

/* ---------- models ---------- */
function cardBody() {
  const x = LEN / 2, y = HGT / 2, c = .16, s = new THREE.Shape();
  s.moveTo(-x + c, -y); s.lineTo(x - c * 2, -y); s.lineTo(x, -y + c * 2); s.lineTo(x, y - c); s.lineTo(x - c, y);
  s.lineTo(-x + c * 2, y); s.lineTo(-x, y - c * 2); s.lineTo(-x, -y + c); s.closePath();
  for (const f of FANS) { const h = new THREE.Path(); h.absarc(f, 0, FAN_R + .03, 0, Math.PI * 2, true); s.holes.push(h); }
  const g = new THREE.ExtrudeGeometry(s, { depth: DEP - .1, bevelEnabled: true, bevelSize: .035, bevelThickness: .045, bevelSegments: 3, curveSegments: 36 });
  g.translate(0, 0, -DEP / 2 + .05);
  return g;
}

// all cooling fins as one mesh, so a card costs a handful of draw calls instead of fifty
function heatsink() {
  const N = 40, box = new THREE.BoxGeometry(.016, HGT - .24, .16), src = box.attributes, n = src.position.count, g = new THREE.BufferGeometry();
  const pos = new Float32Array(N * n * 3), nor = new Float32Array(N * n * 3), idx = [];
  for (let i = 0; i < N; i++) {
    pos.set(src.position.array, i * n * 3); nor.set(src.normal.array, i * n * 3);
    for (let v = 0; v < n; v++) pos[(i * n + v) * 3] += -LEN / 2 + .25 + i * (LEN - .5) / (N - 1);
    for (const k of box.index.array) idx.push(i * n + k);
  }
  g.setAttribute("position", new THREE.BufferAttribute(pos, 3)); g.setAttribute("normal", new THREE.BufferAttribute(nor, 3)); g.setIndex(idx);
  return g;
}

// eleven curved, twisted blades in one mesh
function fanBlades() {
  const pos = [], idx = [], N = 11, RS = 5, r0 = .1, r1 = FAN_R - .02;
  for (let b = 0; b < N; b++) {
    const base = pos.length / 3;
    for (let i = 0; i <= RS; i++) {
      const u = i / RS, r = r0 + (r1 - r0) * u, a = b / N * Math.PI * 2 + u * .55;
      for (const side of [0, 1]) {
        const w = a + side * (.5 - .1 * u);
        pos.push(Math.cos(w) * r, Math.sin(w) * r, side ? .07 : -.05);
      }
    }
    for (let i = 0; i < RS; i++) { const k = base + i * 2; idx.push(k, k + 2, k + 1, k + 1, k + 2, k + 3); }
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute("position", new THREE.BufferAttribute(new Float32Array(pos), 3));
  g.setIndex(idx); g.computeVertexNormals();
  return g;
}

function texture(w, h, paint) {
  const c = Object.assign(document.createElement("canvas"), { width: w, height: h });
  paint(c.getContext("2d"), w, h);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8;
  return t;
}

const glowTexture = () => texture(128, 128, (c, w) => {
  const g = c.createRadialGradient(w / 2, w / 2, 0, w / 2, w / 2, w / 2);
  g.addColorStop(0, "rgba(255,255,255,1)"); g.addColorStop(.25, "rgba(255,255,255,.38)"); g.addColorStop(1, "rgba(255,255,255,0)");
  c.fillStyle = g; c.fillRect(0, 0, w, w);
});

const floorTexture = () => texture(1024, 1024, (c, w) => {
  c.strokeStyle = "rgba(61,255,95,.5)"; c.lineWidth = 1.6;
  for (let i = 0; i <= 32; i++) { const p = i * w / 32; c.beginPath(); c.moveTo(p, 0); c.lineTo(p, w); c.moveTo(0, p); c.lineTo(w, p); c.stroke(); }
  c.globalCompositeOperation = "destination-in";
  const g = c.createRadialGradient(w / 2, w / 2, 0, w / 2, w / 2, w / 2);
  g.addColorStop(0, "rgba(0,0,0,.75)"); g.addColorStop(.5, "rgba(0,0,0,.25)"); g.addColorStop(1, "rgba(0,0,0,0)");
  c.fillStyle = g; c.fillRect(0, 0, w, w);
});

const veilTexture = () => texture(4, 256, (c, w, h) => {      // dark towards the viewer, fading out at the horizon
  const g = c.createLinearGradient(0, 0, 0, h);
  g.addColorStop(0, "rgba(2,6,4,0)"); g.addColorStop(.5, "rgba(2,6,4,.6)"); g.addColorStop(1, "rgba(2,6,4,.95)");
  c.fillStyle = g; c.fillRect(0, 0, w, h);
});

// height map of a coin face: raised rim, hexagon and letters
const coinTexture = () => texture(512, 512, (c, w) => {
  const m = w / 2;
  c.fillStyle = "#555"; c.fillRect(0, 0, w, w);
  c.strokeStyle = "#fff"; c.lineWidth = 26; c.beginPath(); c.arc(m, m, m - 20, 0, 7); c.stroke();
  c.lineWidth = 9; c.beginPath();
  for (let i = 0; i <= 6; i++) { const a = Math.PI / 6 + i * Math.PI / 3; c.lineTo(m + Math.cos(a) * 186, m + Math.sin(a) * 186); }
  c.stroke();
  c.fillStyle = "#fff"; c.font = "800 128px Orbitron,sans-serif"; c.textAlign = "center"; c.textBaseline = "middle"; c.fillText("KRX", m, m + 6);
});

// a small photo studio: the light panels are what you see as reflections on metal
function studio(renderer) {
  const room = new THREE.Scene();
  room.background = new THREE.Color(0x020504);
  const lamp = (color, power, w, h, x, y, z) => {
    const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({ color: new THREE.Color(color).multiplyScalar(power), side: THREE.DoubleSide }));
    m.position.set(x, y, z); m.lookAt(0, 0, 0); room.add(m);
  };
  lamp(0xffffff, 9, 7, 2, 0, 7, 3); lamp(0xdfffe8, 5, 1.2, 6, -7, 1.5, 4); lamp(0x3dff5f, 5, 2, 6, 8, 0, 1);
  lamp(0x3dff5f, 2.5, 10, 1, 0, -5, 4); lamp(0xffffff, 3, 3, 3, 4, 3, 8); lamp(0xcfeed8, .9, 12, 5, -3, 2.5, 9);
  const pm = new THREE.PMREMGenerator(renderer), env = pm.fromScene(room, .03).texture;
  pm.dispose();
  return env;
}

/* ---------- view ---------- */
export function createRig(stage) {
  const labels = Object.assign(document.createElement("div"), { className: "gpu-labels" });
  stage.append(labels);
  let renderer;
  try {
    renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: "low-power" });
  } catch {                                   // no WebGL (e.g. remote desktop): the values stay, as a simple list
    stage.classList.add("flat");
    return { set: gpus => labels.replaceChildren(...gpus.map(g => makeLabel(g))), setStill() {}, pulse() {} };
  }
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.05;
  renderer.domElement.setAttribute("aria-hidden", "true");
  stage.prepend(renderer.domElement);

  const scene = new THREE.Scene(), camera = new THREE.PerspectiveCamera(FOV, 1, .1, 80);
  scene.environment = studio(renderer); scene.environmentIntensity = 1.35;
  const key = new THREE.DirectionalLight(0xffffff, 2.6); key.position.set(-4, 6, 8); scene.add(key);
  const rim = new THREE.DirectionalLight(0x5dff7c, 3); rim.position.set(7, 3, -3); scene.add(rim);

  const metal = (color, roughness, metalness = .9) => new THREE.MeshStandardMaterial({ color, roughness, metalness });
  const mat = { shroud: metal(0x3a4a41, .36, .8), dark: metal(0x0b100d, .55), blade: metal(0x5a6b61, .4, .6), steel: metal(0xa9b8b0, .28), gold: metal(0xe0a93a, .3) };
  mat.blade.side = THREE.DoubleSide;
  const geo = {
    body: cardBody(), blades: fanBlades(), hub: new THREE.CylinderGeometry(.115, .13, .12, 32).rotateX(Math.PI / 2),
    ring: new THREE.TorusGeometry(FAN_R + .035, .014, 10, 64), sink: new THREE.BoxGeometry(LEN - .3, HGT - .16, .1),
    fins: heatsink(), bracket: new THREE.BoxGeometry(.035, HGT + .22, DEP + .1),
    pins: new THREE.BoxGeometry(.95, .09, .03), strip: new THREE.BoxGeometry(LEN - .75, .03, .03), plug: new THREE.BoxGeometry(.3, .09, .16),
    slash: new THREE.BoxGeometry(.03, .3, .02),
  };
  const glow = glowTexture();
  const sprite = (color, opacity) => new THREE.Sprite(new THREE.SpriteMaterial({ map: glow, color, opacity, transparent: true, blending: THREE.AdditiveBlending, depthWrite: false }));

  const floor = new THREE.Mesh(new THREE.PlaneGeometry(44, 44), new THREE.MeshBasicMaterial({ map: floorTexture(), transparent: true, depthWrite: false }));
  floor.rotation.x = -Math.PI / 2; floor.renderOrder = 2;
  const veil = new THREE.Mesh(new THREE.PlaneGeometry(80, 26), new THREE.MeshBasicMaterial({ map: veilTexture(), transparent: true, depthWrite: false }));
  veil.rotation.x = -Math.PI / 2; veil.renderOrder = 1;      // darkens the mirror image below the floor
  scene.add(floor, veil);

  // everything that stands on the floor exists twice: once upside down below it, that is the reflection
  const real = new THREE.Group(), mirror = new THREE.Group();
  mirror.scale.y = -1;
  scene.add(real, mirror);

  function buildCard() {
    const g = new THREE.Group(), light = new THREE.MeshBasicMaterial({ color: LEVEL.cool, toneMapped: false });
    const add = (geometry, material, x = 0, y = 0, z = 0) => { const m = new THREE.Mesh(geometry, material); m.position.set(x, y, z); g.add(m); return m; };
    add(geo.body, mat.shroud);
    add(geo.sink, mat.dark, 0, 0, -.12);
    add(geo.fins, mat.steel, 0, 0, -.05);
    const fans = FANS.map((x, i) => {
      add(geo.ring, light, x, 0, DEP / 2 + .01);
      add(geo.hub, mat.shroud, x, 0, DEP / 2 - .06);
      const f = add(geo.blades, mat.blade, x, 0, DEP / 2 - .09);
      f.userData.dir = i % 2 ? -1 : 1;
      return f;
    });
    add(geo.bracket, mat.steel, -LEN / 2 - .03, -.06, 0);
    add(geo.pins, mat.gold, -.45, -HGT / 2 - .06, -.1);
    add(geo.strip, light, .1, HGT / 2 + .035, .06);
    add(geo.plug, mat.dark, .95, HGT / 2 + .05, -.1);
    for (const x of [-.45, .45]) { const s = add(geo.slash, light, x, -HGT / 2 + .24, DEP / 2 + .005); s.rotation.z = -.45; }
    const halo = sprite(LEVEL.cool, .2); halo.scale.set(5.2, 3.2, 1); halo.position.z = -.7; g.add(halo);
    return { g, fans, light, halo };
  }

  const gold = metal(0xffb52e, .24, 1), relief = coinTexture();
  const faceGold = metal(0xffc04a, .36, .85);
  faceGold.bumpMap = relief; faceGold.bumpScale = 5;
  const coinGeo = new THREE.CylinderGeometry(1, 1, .2, 96, 1, true).rotateX(Math.PI / 2), coinFace = new THREE.CircleGeometry(1, 96), edge = new THREE.TorusGeometry(1, .055, 12, 96);
  function buildCoin() {
    const g = new THREE.Group();
    g.add(new THREE.Mesh(coinGeo, gold));
    for (const side of [1, -1]) {
      const rim = new THREE.Mesh(edge, gold), face = new THREE.Mesh(coinFace, faceGold);
      rim.position.z = side * .09; face.position.z = side * .1; face.rotation.y = side > 0 ? 0 : Math.PI;
      g.add(rim, face);
    }
    return g;
  }
  const coin = buildCoin(), coinMirror = buildCoin(), coinGlow = sprite(0xffb52e, .32), sun = new THREE.PointLight(0xffb52e, 14, 9);
  real.add(coin); mirror.add(coinMirror); scene.add(coinGlow, sun);

  // sparks that fly from every card that hashes to the coin
  const SPARKS = 96, sparkPos = new Float32Array(SPARKS * 3), sparkCol = new Float32Array(SPARKS * 3), sparkGeo = new THREE.BufferGeometry();
  sparkGeo.setAttribute("position", new THREE.BufferAttribute(sparkPos, 3));
  sparkGeo.setAttribute("color", new THREE.BufferAttribute(sparkCol, 3));
  const sparks = new THREE.Points(sparkGeo, new THREE.PointsMaterial({ map: glow, size: .3, vertexColors: true, transparent: true, blending: THREE.AdditiveBlending, depthWrite: false }));
  sparks.frustumCulled = false; scene.add(sparks);

  let cards = [], gpus = [], more = null, W = 0, H = 0, still = false, flash = 0, coinSize = 1;
  let onScreen = true, running = false, last = 0, time = 0, used = performance.now();
  const mouse = { x: 0, y: 0, sx: 0, sy: 0 };

  function layout() {
    if (!W || !H) return;
    const narrow = W < 720, viewH = 2 * DIST * Math.tan(FOV * Math.PI / 360), viewW = viewH * W / H, px = viewH / H;
    const n = cards.length, x0 = narrow ? -viewW * .47 : -viewW * .21, x1 = narrow ? viewW * .47 : viewW * .315;
    const top = viewH / 2 - (narrow ? 150 : 34) * px, text = 62 * px;      // text: height of a label
    let bottom = -viewH * .31, best = { s: 0, rows: 1 };
    for (let rows = 1; rows <= Math.max(1, n); rows++) {
      const cols = Math.ceil(n / rows), s = Math.min((x1 - x0) / cols / (LEN + .42), ((top - bottom) / rows - text) / (HGT + .3), 2);
      if (s > best.s) best = { s, rows };
    }
    if (best.rows === 1 && !narrow) bottom = -viewH * .25;                    // one row: room for its reflection
    const ground = bottom - .16;
    floor.position.y = ground; veil.position.y = ground - .01; mirror.position.y = 2 * ground;
    const cols = Math.max(1, Math.ceil(n / best.rows)), cell = Math.min((x1 - x0) / cols, (LEN + .9) * best.s), rowH = Math.min((top - bottom) / best.rows, (HGT + .3) * best.s + text * 1.15);
    const blockH = rowH * best.rows, base = bottom + Math.max(0, (top - bottom - blockH) * .1);
    cards.forEach((c, i) => {
      const row = Math.floor(i / cols), inRow = Math.min(cols, n - row * cols);
      c.x = (x0 + x1) / 2 + (i % cols - (inRow - 1) / 2) * cell;
      c.y = base + (best.rows - 1 - row) * rowH + HGT * best.s / 2 + .1;
      c.s = best.s;
      c.label.style.width = `${Math.floor(cell / px) - 6}px`;
      c.label.classList.toggle("tiny", cell / px < 135);
    });
    coinSize = narrow ? .5 : Math.min(1.25, viewW * .062);
    coin.position.set(narrow ? viewW * .5 - .85 : viewW * .5 - coinSize - 1, narrow ? viewH / 2 - 1.05 : .1, 0);
    coin.userData.y = coin.position.y;
    coinMirror.visible = !narrow;
    place();
  }

  const point = new THREE.Vector3();
  function place() {                          // puts the labels above their cards
    camera.updateMatrixWorld();
    for (const c of cards) {
      point.set(c.x, c.y + HGT * c.s / 2 + .1 * c.s, 0).project(camera);
      c.label.style.transform = `translate(${((point.x + 1) * W / 2).toFixed(1)}px,${((1 - point.y) * H / 2 - 6).toFixed(1)}px) translate(-50%,-100%)`;
    }
  }

  function draw(dt) {
    if (!W || !H) return;
    time += dt;
    mouse.sx += (mouse.x - mouse.sx) * Math.min(1, dt * 3); mouse.sy += (mouse.y - mouse.sy) * Math.min(1, dt * 3);
    camera.position.set(mouse.sx * .9, .55 + mouse.sy * .35, DIST); camera.lookAt(0, 0, 0);
    cards.forEach((c, i) => {
      const y = c.y + Math.sin(time * 1.1 + i * .9) * .035 * c.s, turn = -.34 + Math.sin(time * .45 + i * .5) * .07 + mouse.sx * .12;
      for (const m of [c.a, c.b]) {
        m.g.position.set(c.x, y, 0); m.g.scale.setScalar(c.s); m.g.rotation.set(.05, turn, 0);
        for (const f of m.fans) f.rotation.z -= dt * c.speed * f.userData.dir;
      }
    });
    flash = Math.max(0, flash - dt * .9);
    const spin = still ? -.4 : Math.sin(time * .8) * .75, cy = coin.userData.y + Math.sin(time * .9) * .06;
    for (const m of [coin, coinMirror]) { m.position.set(coin.position.x, cy, 0); m.rotation.set(0, spin, 0); m.scale.setScalar(coinSize * (1 + flash * .12)); }
    coinGlow.position.set(coin.position.x, cy, -.8); coinGlow.scale.setScalar(coinSize * (5 + flash * 4)); coinGlow.material.opacity = .3 + flash * .5;
    sun.position.set(coin.position.x - 1.2, cy + .4, 2.2); sun.intensity = 12 + flash * 50;
    drawSparks(cy);
    renderer.render(scene, camera);
    place();
  }

  function drawSparks(cy) {
    const from = cards.filter(c => c.mhs > 0);
    for (let i = 0; i < SPARKS; i++) {
      const c = from.length && !still ? from[i % from.length] : null;
      const u = c ? (time * (.16 + i % 7 * .012) + i * .6180339) % 1 : 0, light = c ? Math.sin(u * Math.PI) * 1.6 : 0, spread = Math.sin(i * 12.9898) * .5;
      const sx = c ? c.x + LEN * c.s * .35 : 0, sy = c ? c.y : 0, e = u * u * (3 - 2 * u);
      sparkPos[i * 3] = sx + (coin.position.x - sx) * e;
      sparkPos[i * 3 + 1] = sy + (cy - sy) * e + Math.sin(u * Math.PI) * spread * 1.3;
      sparkPos[i * 3 + 2] = -.5 + Math.sin(u * Math.PI) * spread * .8;
      sparkCol[i * 3] = light * (.24 + .76 * e); sparkCol[i * 3 + 1] = light * (1 - .28 * e); sparkCol[i * 3 + 2] = light * (.37 - .2 * e);
    }
    sparkGeo.attributes.position.needsUpdate = sparkGeo.attributes.color.needsUpdate = true;
  }

  /* ---------- when to draw ---------- */
  const mayRun = () => !still && onScreen && !document.hidden && performance.now() - used < IDLE_MS;
  function loop(ms) {
    if (!mayRun()) { running = false; return; }
    requestAnimationFrame(loop);
    if (ms - last < FRAME_MS - 2) return;
    const dt = Math.min((ms - last) / 1000, .1);
    last = ms; draw(dt);
  }
  function wake() {
    used = performance.now();
    if (!running && mayRun()) { running = true; last = performance.now(); requestAnimationFrame(loop); }
  }
  const refresh = () => { if (!running) draw(0); };

  for (const e of ["pointermove", "pointerdown", "keydown", "wheel", "touchstart"]) addEventListener(e, wake, { passive: true });
  addEventListener("pointermove", e => { if (e.pointerType === "mouse") { mouse.x = e.clientX / innerWidth * 2 - 1; mouse.y = 1 - e.clientY / innerHeight * 2; } }, { passive: true });
  document.addEventListener("visibilitychange", () => { if (!document.hidden) wake(); });
  new IntersectionObserver(([e]) => { onScreen = e.isIntersecting; if (onScreen) wake(); }).observe(stage);
  new ResizeObserver(() => {
    W = stage.clientWidth; H = stage.clientHeight;
    if (!W || !H) return;                     // the tab with the view is not open
    renderer.setPixelRatio(Math.min(devicePixelRatio || 1, 2));
    renderer.setSize(W, H, false);
    camera.aspect = W / H; camera.updateProjectionMatrix();
    camera.position.set(0, .55, DIST); camera.lookAt(0, 0, 0);
    layout(); draw(0);
  }).observe(stage);
  renderer.domElement.addEventListener("webglcontextrestored", refresh);
  document.fonts?.load("800 128px Orbitron").then(() => {      // the letters on the coin need the font
    const t = coinTexture(); faceGold.bumpMap = t; faceGold.needsUpdate = true; relief.dispose(); refresh();
  });

  function resizeCards(n) {
    while (cards.length > n) { const c = cards.pop(); real.remove(c.a.g); mirror.remove(c.b.g); c.label.remove(); for (const m of [c.a, c.b]) { m.light.dispose(); m.halo.material.dispose(); } }
    while (cards.length < n) {
      const c = { a: buildCard(), b: buildCard(), label: makeLabel(gpus[cards.length]), speed: 0, x: 0, y: 0, s: 1 };
      c.b.halo.visible = false;
      real.add(c.a.g); mirror.add(c.b.g); labels.append(c.label); cards.push(c);
    }
    more?.remove(); more = null;
    if (gpus.length > MAX_CARDS) { more = Object.assign(document.createElement("p"), { className: "more", textContent: `+${gpus.length - MAX_CARDS} GPUs` }); labels.append(more); }
    layout();
  }

  return {
    set(list) {
      gpus = list;
      const n = Math.min(list.length, MAX_CARDS);
      if (n !== cards.length || (more ? 1 : 0) !== (list.length > MAX_CARDS ? 1 : 0)) resizeCards(n);
      cards.forEach((c, i) => {
        const g = gpus[i], color = LEVEL[g.level] || LEVEL.cool;
        c.mhs = g.mhs;
        c.speed = g.fan == null ? 7 : g.fan > 0 ? 4 + g.fan / 9 : 0;    // fans that stand still in reality stand still here
        for (const m of [c.a, c.b]) { m.light.color.setHex(color); m.halo.material.color.setHex(color); }
        fillLabel(c.label, g);
      });
      refresh();
    },
    setStill(on) { still = on; if (on) refresh(); else wake(); },
    pulse() { flash = 1; },                   // the miner reported an accepted share or block
  };
}

/* ---------- labels ---------- */
let mhsText = String;
export function setNumberFormat(f) { mhsText = f; }

function makeLabel(g) {
  const e = document.createElement("div");
  e.className = "gpu";
  for (const c of ["name", "mhs", "info"]) e.append(Object.assign(document.createElement("span"), { className: c }));
  if (g) fillLabel(e, g);
  return e;
}
function fillLabel(e, g) {
  e.dataset.level = g.level;
  const text = [`GPU ${g.index} · ${g.name}`, g.mhs == null ? "– MH/s" : `${mhsText(g.mhs)} MH/s`,
    [g.temp && `${Math.round(g.temp)} °C`, g.watt && `${Math.round(g.watt)} W`, g.tier].filter(Boolean).join(" · ")];
  text.forEach((t, i) => { if (e.children[i].textContent !== t) e.children[i].textContent = t; });
}

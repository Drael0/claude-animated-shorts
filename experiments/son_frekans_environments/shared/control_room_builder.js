/*
 * SON FREKANS — Reusable 3D Radio Station Control Room Builder
 * Uses existing /cartoon/look.js runtime + LOCKED cast rig (read-only).
 * Zero external AI image generators.
 */
import { makeLook } from "/cartoon/look.js";
import { drawCastCharacter } from "/cast/shared/son_frekans_cast_rig.js";

const params = new URL(import.meta.url).searchParams;
const camId = params.get("cam") || "establishing_night";

const roomCfg = await (await fetch("/env/locations/radio_station/control_room.json")).json();
const paletteCfg = await (await fetch("/env/locations/radio_station/shared_station_palette.json")).json();
const camCfg = roomCfg.cameras[camId] || roomCfg.cameras.establishing_night;
const lightCfg = roomCfg.lighting_presets[camCfg.lighting || "night_watch"];
const P = paletteCfg.palette;
const MD = paletteCfg.material_defaults;

const L = makeLook({
  W: 1080,
  H: 1920,
  fov: camCfg.fov,
  bg: lightCfg.bg,
  fog: lightCfg.fog,
  fogDensity: lightCfg.fogDensity,
  exposure: lightCfg.exposure,
  focus: camCfg.focus_distance,
  blur: camCfg.blur,
  bloom: [0.22, 0.45, 0.88],
  lineWidth: 1.85,
  seed: 101,
});

const { THREE, scene, camera, rnd, tex, line, brush, shade, paint, add, box } = L;
const makeMat = (hex, extra = {}) => paint({ color: hex, roughness: MD.roughness, metalness: MD.metalness, ...extra });

function paintSurface(g, w, h, baseHex, wash = MD.painterly_wash, hatch = MD.hatch_opacity) {
  g.fillStyle = baseHex; g.fillRect(0, 0, w, h);
  if (wash > 0) {
    brush(g, w, h, shade(baseHex, -0.20), 48, 38, wash);
    brush(g, w, h, shade(baseHex, 0.14), 32, 26, wash * 0.42);
  }
  if (hatch > 0) {
    g.save(); g.strokeStyle = `rgba(10,12,18,${hatch})`; g.lineWidth = 1.3;
    for (let i = -h; i < w + h; i += 16) { g.beginPath(); g.moveTo(i, 0); g.lineTo(i - h * 0.28, h); g.stroke(); }
    g.restore();
  }
}

// ── Shared Station Painted Textures ──
const wallTex = tex(512, 512, (g, w, h) => {
  paintSurface(g, w, h, P.wall_upper);
  for (let x = 0; x < w; x += 128) {
    g.fillStyle = P.wall_acoustic_panel; g.globalAlpha = 0.52;
    g.fillRect(x + 8, 8, 112, h - 16);
    g.globalAlpha = 1.0; g.strokeStyle = "rgba(10,12,18,0.40)"; g.lineWidth = 3;
    g.strokeRect(x + 8, 8, 112, h - 16);
  }
  // Subtle wood lower wainscot hint
  g.fillStyle = P.wall_wainscot; g.fillRect(0, h * 0.72, w, h * 0.28);
  g.fillStyle = P.baseboard; g.fillRect(0, h * 0.94, w, h * 0.06);
});

const floorTex = tex(512, 512, (g, w, h) => {
  paintSurface(g, w, h, P.floor_wood, 0.20, 0.08);
  for (let y = 0; y < h; y += 36) line(g, 0, y, w, y, 2, "rgba(12,10,8,0.42)");
}, [2, 2]);

const consoleTopTex = tex(768, 320, (g, w, h) => {
  paintSurface(g, w, h, P.console_top, 0.22, 0.06);
  for (let y = 0; y < h; y += 36) line(g, 0, y, w, y, 2, "rgba(18,12,10,0.36)");
  const wg = g.createRadialGradient(w * 0.24, h * 0.48, 12, w * 0.28, h * 0.50, w * 0.34);
  wg.addColorStop(0.0, "rgba(248,198,110,0.44)"); wg.addColorStop(1.0, "rgba(248,198,110,0)");
  g.fillStyle = wg; g.fillRect(0, 0, w, h);
  const cg = g.createRadialGradient(w * 0.68, h * 0.58, 10, w * 0.68, h * 0.58, w * 0.24);
  cg.addColorStop(0.0, "rgba(134,226,205,0.36)"); cg.addColorStop(1.0, "rgba(134,226,205,0)");
  g.fillStyle = cg; g.fillRect(0, 0, w, h);
});

const consoleFrontTex = tex(768, 256, (g, w, h) => {
  paintSurface(g, w, h, P.console_body, 0.18, 0.09);
  for (let x = 0; x < w; x += 192) { g.strokeStyle = "rgba(12,10,10,0.45)"; g.lineWidth = 4; g.strokeRect(x + 10, 18, 172, h - 36); }
});

const winTex = tex(768, 640, (g, w, h) => {
  const sg = g.createLinearGradient(0, 0, 0, h);
  sg.addColorStop(0, P.sky_top); sg.addColorStop(0.55, P.sky_mid); sg.addColorStop(1, P.sky_bot);
  g.fillStyle = sg; g.fillRect(0, 0, w, h);
  g.fillStyle = P.city_far;
  for (const [bx, by, bw, bh] of [[0,260,96,390],[92,190,112,460],[200,295,88,360],[284,155,134,495],[414,245,98,405],[508,180,122,470],[626,255,148,395]]) g.fillRect(bx, by, bw, bh);
  g.fillStyle = P.city_near;
  for (const [bx, by, bw, bh] of [[-12,350,126,300],[114,300,132,350],[246,385,112,265],[358,280,140,370],[498,340,124,310],[622,295,156,355]]) {
    g.fillRect(bx, by, bw, bh);
    for (let i = 0; i < 9; i++) {
      const wx = bx + 16 + Math.floor(rnd() * Math.max(1, (bw - 32) / 16)) * 16;
      const wy = by + 24 + Math.floor(rnd() * 8) * 28;
      g.fillStyle = rnd() > 0.35 ? P.city_win_warm : P.city_win_cool;
      g.globalAlpha = 0.24 + rnd() * 0.42;
      g.fillRect(wx, wy, 6, 11);
    }
    g.globalAlpha = 1.0; g.fillStyle = P.city_near;
  }
  g.strokeStyle = "rgba(190,220,238,0.34)";
  for (let i = 0; i < 110; i++) {
    const rx = rnd() * w, ry = rnd() * h, len = 36 + rnd() * 78;
    g.lineWidth = rnd() > 0.7 ? 2.2 : 1.3; g.globalAlpha = 0.32 + rnd() * 0.50;
    g.beginPath(); g.moveTo(rx, ry); g.lineTo(rx - 12, ry + len); g.stroke();
  }
  g.globalAlpha = 1.0;
});

const radioFrontTex = tex(540, 300, (g, w, h) => {
  paintSurface(g, w, h, "#3F4640", 0.20, 0.08);
  g.strokeStyle = P.brass_aged; g.lineWidth = 14; g.strokeRect(7, 7, w - 14, h - 14);
  g.fillStyle = "#1F2320"; g.fillRect(28, 36, 224, 228);
  for (let y = 58; y < 252; y += 20) { g.strokeStyle = "#2E342F"; g.lineWidth = 6; g.beginPath(); g.moveTo(42, y); g.lineTo(238, y); g.stroke(); }
  g.fillStyle = "#112221"; g.fillRect(280, 42, 228, 108);
  const dg = g.createRadialGradient(394, 96, 10, 394, 96, 138);
  dg.addColorStop(0, P.dial_mint); dg.addColorStop(1, "rgba(0,0,0,0)");
  g.save(); g.globalAlpha = 0.78; g.fillStyle = dg; g.fillRect(280, 42, 228, 108); g.restore();
  g.strokeStyle = P.dial_mint; g.lineWidth = 3;
  for (let tx = 302; tx <= 486; tx += 18) { const th = (tx - 302) % 36 === 0 ? 24 : 12; g.beginPath(); g.moveTo(tx, 102 - th); g.lineTo(tx, 102); g.stroke(); }
  g.strokeStyle = "#FFFFFF"; g.lineWidth = 4; g.beginPath(); g.moveTo(410, 52); g.lineTo(410, 140); g.stroke();
  for (const kx of [356, 456]) {
    g.fillStyle = P.bakelite; g.beginPath(); g.arc(kx, 214, 34, 0, Math.PI * 2); g.fill();
    g.strokeStyle = P.brass_aged; g.lineWidth = 4; g.stroke();
    g.strokeStyle = P.dial_mint; g.lineWidth = 4; g.beginPath(); g.moveTo(kx, 214); g.lineTo(kx + 18, 194); g.stroke();
  }
});

const mixerTex = tex(384, 220, (g, w, h) => {
  g.fillStyle = "#2A2F35"; g.fillRect(0, 0, w, h);
  g.strokeStyle = "#16191E"; g.lineWidth = 8; g.strokeRect(4, 4, w - 8, h - 8);
  // Subtle analog VU meter bar
  g.fillStyle = "#1A2220"; g.fillRect(24, 18, 150, 42);
  g.fillStyle = "#F0BA68"; g.fillRect(30, 26, 98, 26);
  g.fillStyle = "#D94B43"; g.fillRect(130, 26, 22, 26);
  // 8 fader channels
  for (let i = 0; i < 8; i++) {
    const x = 32 + i * 44;
    g.strokeStyle = "#14171B"; g.lineWidth = 6; g.beginPath(); g.moveTo(x, 82); g.lineTo(x, 196); g.stroke();
    const fy = 104 + (i * 29) % 72;
    g.fillStyle = i % 2 === 0 ? "#8E969E" : "#C8A66A"; g.fillRect(x - 10, fy, 20, 14);
  }
});

// ── Lighting from Preset ──
scene.add(new THREE.HemisphereLight(lightCfg.hemi.sky, lightCfg.hemi.ground, lightCfg.hemi.intensity));
for (const key of ["lamp_key", "radio_glow", "window_rim", "front_bounce", "rear_sconce"]) {
  const lt = lightCfg[key];
  const pt = new THREE.PointLight(lt.color, lt.intensity, lt.distance);
  pt.position.set(...lt.position);
  scene.add(pt);
}

// ── Enclosed 360-Degree Radio Station Control Room (`6.4 × 4.2 × 6.2 m`) ──
box(6.4, 0.14, 6.4, paint({ map: floorTex }), [0, -0.07, 0], 0.01);
box(6.4, 0.14, 6.4, makeMat(P.ceiling), [0, 4.25, 0], 0.01);
box(0.18, 4.4, 6.4, paint({ map: wallTex }), [-3.15, 2.15, 0], 0.02); // West wall
box(0.18, 4.4, 6.4, paint({ map: wallTex }), [3.15, 2.15, 0], 0.02);  // East wall
box(6.4, 4.4, 0.18, paint({ map: wallTex }), [0, 2.15, 3.05], 0.02);  // South/Rear wall (visible in reverse shot!)

// North/Front wall framed cleanly around rainy night window
box(1.72, 4.4, 0.18, paint({ map: wallTex }), [-2.32, 2.15, -3.02], 0.02);
box(1.72, 4.4, 0.18, paint({ map: wallTex }), [2.32, 2.15, -3.02], 0.02);
box(3.04, 1.00, 0.18, paint({ map: wallTex }), [0, 0.48, -3.02], 0.02);
box(3.04, 0.90, 0.18, paint({ map: wallTex }), [0, 3.82, -3.02], 0.02);

// Rainy city backdrop
const winPlane = new THREE.Mesh(new THREE.PlaneGeometry(3.12, 2.52), new THREE.MeshBasicMaterial({ map: winTex, toneMapped: false }));
winPlane.position.set(0, 2.18, -3.18); winPlane.layers.set(L.AIR); scene.add(winPlane);

// Window mullions
const fm = makeMat(P.metal_dark);
box(3.12, 0.10, 0.24, fm, [0, 0.96, -2.98], 0.01);
box(3.12, 0.10, 0.24, fm, [0, 3.40, -2.98], 0.01);
box(0.10, 2.52, 0.24, fm, [-1.50, 2.18, -2.98], 0.01);
box(0.10, 2.52, 0.24, fm, [1.50, 2.18, -2.98], 0.01);
box(0.06, 2.48, 0.10, fm, [-0.50, 2.18, -3.00], 0.005);
box(0.06, 2.48, 0.10, fm, [0.50, 2.18, -3.00], 0.005);
box(3.00, 0.055, 0.10, fm, [0, 2.20, -3.00], 0.005);

// ON-AIR indicator box above window (glows red softly when broadcast_live!)
box(0.76, 0.22, 0.14, makeMat(P.metal_dark), [0, 3.62, -2.90], 0.01);
const onAirCol = lightCfg.on_air_active ? P.on_air_red : "#3E2626";
add(new THREE.PlaneGeometry(0.64, 0.14), new THREE.MeshBasicMaterial({ color: onAirCol, toneMapped: false }), [0, 3.62, -2.82], [0, 0, 0], false);

// Overhead steel conduit & round analog clock
box(6.1, 0.06, 0.06, makeMat(P.metal_dark), [0, 3.62, -2.65], 0.005);
box(0.05, 1.0, 0.05, makeMat(P.metal_dark), [-1.25, 3.85, -2.50], 0.005);
const clk = new THREE.Mesh(new THREE.CylinderGeometry(0.20, 0.20, 0.05, 24), makeMat(P.brass_aged));
clk.rotation.x = Math.PI / 2; clk.position.set(2.12, 2.68, -2.90); scene.add(clk);
const clkFace = new THREE.Mesh(new THREE.CircleGeometry(0.17, 24), makeMat("#B8B2A6"));
clkFace.position.set(2.12, 2.68, -2.87); scene.add(clkFace);

// ── South/Rear Wall: Studio Door + Glass Peep Window + Sconce (visible in reverse angle!) ──
box(1.16, 2.38, 0.12, makeMat(P.metal_dark), [0.0, 1.19, 2.94], 0.01);
box(1.02, 2.28, 0.08, makeMat(P.wall_wainscot), [0.0, 1.14, 2.90], 0.01);
add(new THREE.PlaneGeometry(0.42, 0.62), new THREE.MeshBasicMaterial({ color: "#1C2934", toneMapped: false }), [0.0, 1.62, 2.85], [0, Math.PI, 0], false);
add(new THREE.SphereGeometry(0.036, 10, 10), makeMat(P.brass_aged, { roughness: 0.35 }), [-0.38, 1.04, 2.84], [0, 0, 0], false);
// Rear warm sconce next to door
add(new THREE.BoxGeometry(0.12, 0.22, 0.10), new THREE.MeshBasicMaterial({ color: lightCfg.on_air_active ? "#E06A5A" : "#F3D392", toneMapped: false }), [0.85, 2.18, 2.92], [0, 0, 0], false);

// ── West Wall: Magnetic Tape Archive Shelf (visible in wide & reverse shots!) ──
box(0.42, 2.60, 2.60, makeMat("#2A221D"), [-2.85, 1.30, 1.05], 0.02);
for (let row = 0; row < 5; row++) {
  const sy = 0.42 + row * 0.48;
  box(0.44, 0.04, 2.52, makeMat("#3D3128"), [-2.84, sy, 1.05], 0.005);
  for (let b = 0; b < 7; b++) {
    const col = ["#5B4A3C", "#3A494B", "#6A4644", "#4A4842", "#2F3B44"][(row + b) % 5];
    box(0.26, 0.32, 0.22, makeMat(col), [-2.80, sy + 0.18, 0.02 + b * 0.34], 0.006);
  }
}

// ── Centerpiece Mixing Console Desk (`y_top = 0.78`) ──
box(3.85, 0.09, 1.18, paint({ map: consoleTopTex }), [0.0, 0.74, -0.30], 0.015);
box(3.87, 0.032, 0.06, makeMat(P.console_bevel), [0.0, 0.768, 0.28], 0.006);
box(3.70, 0.72, 0.08, paint({ map: consoleFrontTex }), [0.0, 0.36, 0.14], 0.01);
for (const dx of [-1.08, 0.0, 1.08]) {
  box(0.82, 0.22, 0.035, makeMat("#362D2A"), [dx, 0.50, 0.185], 0.008);
  box(0.18, 0.028, 0.04, makeMat(P.brass_aged, { roughness: 0.35 }), [dx, 0.50, 0.215], 0.006);
}
// Patch-bay strip + LEDs
box(0.92, 0.14, 0.06, makeMat(P.metal_dark), [1.08, 0.24, 0.185], 0.008);
for (const [lx, col] of [[0.76, P.dial_mint], [0.88, P.amber_warm], [1.02, "#4A525C"], [1.16, P.dial_mint], [1.30, P.amber_warm]]) {
  add(new THREE.SphereGeometry(0.012, 8, 8), new THREE.MeshBasicMaterial({ color: col, toneMapped: false }), [lx, 0.24, 0.222], [0, 0, 0], false);
}

// ── Reusable Broadcast Equipment Props ──
// Vintage Tabletop Radio
box(0.72, 0.40, 0.36, makeMat("#3F4640"), [0.62, 0.98, -0.32], 0.02);
const rf = new THREE.Mesh(new THREE.PlaneGeometry(0.70, 0.38), new THREE.MeshBasicMaterial({ map: radioFrontTex, toneMapped: false }));
rf.position.set(0.62, 0.98, -0.132); scene.add(rf);
const ant = new THREE.Mesh(new THREE.CylinderGeometry(0.008, 0.012, 0.72, 8), makeMat(P.metal_muted));
ant.position.set(0.92, 1.48, -0.34); ant.rotation.z = -0.22; scene.add(ant);

// Analog Mixing Board
box(0.68, 0.09, 0.42, makeMat(P.metal_dark), [-0.18, 0.82, -0.18], 0.01, [0.14, 0, 0]);
const mf = new THREE.Mesh(new THREE.PlaneGeometry(0.64, 0.38), new THREE.MeshBasicMaterial({ map: mixerTex, toneMapped: false }));
mf.position.set(-0.18, 0.87, -0.17); mf.rotation.x = -Math.PI / 2 + 0.14; scene.add(mf);

// Reel-to-Reel Tape Deck (angled right side of console)
box(0.56, 0.62, 0.28, makeMat(P.metal_muted), [1.46, 1.09, -0.44], 0.015, [0, -0.32, 0]);
for (const rx of [-0.15, 0.15]) {
  const reel = new THREE.Mesh(new THREE.CylinderGeometry(0.11, 0.11, 0.03, 18), makeMat(P.tape_reel_silver));
  reel.rotation.x = Math.PI / 2; reel.rotation.z = -0.32;
  reel.position.set(1.46 + rx * Math.cos(0.32), 1.24, -0.28 + rx * Math.sin(0.32));
  scene.add(reel);
}

// Gooseneck Desk Lamp (with warm glowing inner shade lining — positioned left to frame Mira cleanly!)
box(0.24, 0.04, 0.24, makeMat("#2B3332"), [-1.42, 0.80, -0.44], 0.01);
const arm1 = new THREE.Mesh(new THREE.CylinderGeometry(0.020, 0.024, 0.68, 10), makeMat("#2B3332"));
arm1.position.set(-1.44, 1.12, -0.44); arm1.rotation.z = -0.14; scene.add(arm1);
const arm2 = new THREE.Mesh(new THREE.CylinderGeometry(0.018, 0.020, 0.36, 10), makeMat("#2B3332"));
arm2.position.set(-1.28, 1.46, -0.40); arm2.rotation.z = -0.95; scene.add(arm2);
const sOut = new THREE.Mesh(new THREE.ConeGeometry(0.185, 0.22, 18, 1, true), makeMat("#2B3332", { side: THREE.FrontSide }));
sOut.position.set(-1.12, 1.40, -0.32); sOut.rotation.z = 0.56; scene.add(sOut);
const sIn = new THREE.Mesh(new THREE.ConeGeometry(0.178, 0.215, 18, 1, true), new THREE.MeshBasicMaterial({ color: "#E8B86A", side: THREE.BackSide, toneMapped: false }));
sIn.position.set(-1.12, 1.40, -0.32); sIn.rotation.z = 0.56; scene.add(sIn);
const bulb = new THREE.Mesh(new THREE.SphereGeometry(0.056, 12, 10), new THREE.MeshBasicMaterial({ color: "#FFF0C2", toneMapped: false }));
bulb.position.set(-1.09, 1.33, -0.30); bulb.layers.set(L.AIR); scene.add(bulb);

// Subtle foreground desk props (notebook & mug)
box(0.32, 0.024, 0.24, makeMat("#CEC2AA"), [-0.74, 0.798, 0.02], 0.004, [0, 0.18, 0]);
add(new THREE.CylinderGeometry(0.056, 0.050, 0.125, 16), makeMat("#7A6756"), [-1.18, 0.845, 0.06], [0, 0, 0], false);

// ── Locked Cast Integration (read-only from approved characters!) ──
async function addLockedCharacter(cid) {
  const anchor = roomCfg.character_anchors[cid];
  const [identity, appearance, proportions] = await Promise.all([
    fetch(`/cast/characters/${cid}/identity.json`).then(r => r.json()),
    fetch(`/cast/characters/${cid}/appearance.json`).then(r => r.json()),
    fetch(`/cast/characters/${cid}/proportions.json`).then(r => r.json()),
  ]);
  const chData = { identity, appearance, proportions };
  const c = document.createElement("canvas");
  c.width = proportions.canvas_w; c.height = proportions.canvas_h;
  drawCastCharacter(c.getContext("2d"), chData, {
    angle: anchor.angle, pose: anchor.pose, emotion: anchor.emotion,
  });
  // Exact true-height scale so Mira (1.68m), Aras (1.78m), Demir (1.82m) match real world meters!
  const visiblePx = 670;
  const meshH = proportions.height_meters * (c.height / visiblePx);
  const footPad = meshH * ((c.height - proportions.anchor_y) / c.height);
  const mesh = L.person(c, [anchor.pos[0], anchor.pos[1] - footPad, anchor.pos[2]], meshH * (2000 / c.height), 0.50);
  mesh.material.color.set("#dcdcdc");
  mesh.material.emissive.set("#ffffff");
  mesh.material.emissiveIntensity = 0.50;
  return mesh;
}

const actors = [];
for (const cid of camCfg.show_cast || []) {
  actors.push(await addLockedCharacter(cid));
}

L.play({
  seconds: 1.0,
  fps: 30,
  fade: 0,
  shots: [
    {
      from: 0,
      to: 1.0,
      fade: 0,
      zoom: { start: 1.0, creep: 0 },
      focusOn: () => camCfg.look_at,
      camera() {
        camera.position.set(...camCfg.position);
        camera.lookAt(...camCfg.look_at);
        for (const a of actors) L.face(a);
      },
    },
  ],
  captions: [],
});

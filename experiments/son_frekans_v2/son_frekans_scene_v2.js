/*
 * SON FREKANS — Iteration 2 Reloadable Three.js 2.5D Scene
 * Synthesizes:
 *   - Scavengers Reign: layered readable 2D storytelling & rich desk/environment props
 *   - Angel's Egg: painterly washes, charcoal hatching, misty vertical window composition
 *   - Interface: disciplined chiaroscuro contrast & dual warm/cool motivated key lighting
 *
 * Uses existing /cartoon/look.js runtime with zero core edits & zero external AI image tools.
 */
import { makeLook } from "/cartoon/look.js";
import { drawArasV2, drawArasForegroundHand } from "/exp2/aras_rig_v2.js";

const params = new URL(import.meta.url).searchParams;
const configUrl = params.get("config") || "/exp2/config_iter2_hybrid.json";
const cfg = await (await fetch(configUrl)).json();
const sheet = await (await fetch("/exp2/aras_character_sheet_v2.json")).json();

window.SF2_CONFIG = cfg;
window.SF2_SHEET = sheet;

const P = cfg.palette;
const AD = cfg.art_direction;
const CAM = cfg.camera;
const LE = cfg.look_engine;

const L = makeLook({
  W: cfg.render.width,
  H: cfg.render.height,
  fov: CAM.fov,
  bg: LE.bg,
  fog: LE.fog,
  fogDensity: LE.fogDensity,
  exposure: LE.exposure,
  focus: CAM.focus_distance,
  blur: CAM.blur,
  bloom: LE.bloom,
  lineWidth: LE.lineWidth,
  seed: LE.seed,
});

const { THREE, scene, camera, rnd, tex, line, brush, shade, paint, add, box } = L;
const makeMat = (hex, extra = {}) => paint({ color: hex, roughness: 0.90, metalness: 0, ...extra });

// Painterly surface helper (blending Angel's Egg wash/hatch + Scavengers Reign craft)
function paintSurface(g, w, h, baseHex, wash = 0.24, hatch = 0.10) {
  g.fillStyle = baseHex;
  g.fillRect(0, 0, w, h);
  if (wash > 0) {
    brush(g, w, h, shade(baseHex, -0.20), 48, 38, wash);
    brush(g, w, h, shade(baseHex, 0.16), 34, 28, wash * 0.45);
  }
  if (hatch > 0) {
    g.save();
    g.strokeStyle = `rgba(10,12,18,${hatch})`;
    g.lineWidth = 1.3;
    for (let i = -h; i < w + h; i += 16) {
      g.beginPath(); g.moveTo(i, 0); g.lineTo(i - h * 0.30, h); g.stroke();
    }
    g.restore();
  }
}

// ── Textures ──
const wallTex = tex(512, 512, (g, w, h) => {
  paintSurface(g, w, h, P.wall, AD.painterly_wash, AD.hatch_opacity * 0.8);
  for (let x = 0; x < w; x += 128) {
    g.fillStyle = P.wall_panel;
    g.globalAlpha = 0.45;
    g.fillRect(x + 8, 8, 112, h - 16);
    g.globalAlpha = 1.0;
    g.strokeStyle = "rgba(10,12,18,0.38)";
    g.lineWidth = 3;
    g.strokeRect(x + 8, 8, 112, h - 16);
  }
  // Subtle dampness drip marks
  for (let i = 0; i < 6; i++) {
    g.fillStyle = "rgba(6,8,12,0.12)";
    g.fillRect(rnd() * w, 0, 22 + rnd() * 38, 120 + rnd() * 180);
  }
});

const deskWoodTex = tex(768, 320, (g, w, h) => {
  paintSurface(g, w, h, P.desk_top, AD.painterly_wash * 0.85, AD.hatch_opacity * 0.45);
  for (let y = 0; y < h; y += 36) {
    line(g, 0, y, w, y, 2, "rgba(18,12,10,0.38)");
  }
  // Baked warm desk lamp light pool (left) + subtle cool radio dial reflection (right)!
  const wg = g.createRadialGradient(w * 0.28, h * 0.48, 12, w * 0.30, h * 0.50, w * 0.34);
  wg.addColorStop(0.0, "rgba(248,198,110,0.44)");
  wg.addColorStop(0.55, "rgba(248,198,110,0.14)");
  wg.addColorStop(1.0, "rgba(248,198,110,0)");
  g.fillStyle = wg; g.fillRect(0, 0, w, h);

  const cg = g.createRadialGradient(w * 0.68, h * 0.62, 10, w * 0.68, h * 0.62, w * 0.24);
  cg.addColorStop(0.0, "rgba(134,226,205,0.38)");
  cg.addColorStop(1.0, "rgba(134,226,205,0)");
  g.fillStyle = cg; g.fillRect(0, 0, w, h);
});

const deskFrontTex = tex(768, 256, (g, w, h) => {
  paintSurface(g, w, h, P.desk_front, AD.painterly_wash * 0.7, AD.hatch_opacity * 0.6);
  // Subtle wood vertical paneling on lower console desk
  for (let x = 0; x < w; x += 192) {
    g.strokeStyle = "rgba(12,10,10,0.45)";
    g.lineWidth = 4;
    g.strokeRect(x + 10, 18, 172, h - 36);
  }
  // Top bevel rim catchlight from overhead lamp
  const bg = g.createLinearGradient(0, 0, w, 0);
  bg.addColorStop(0.0, "rgba(244,190,106,0.22)");
  bg.addColorStop(0.45, "rgba(244,190,106,0.10)");
  bg.addColorStop(0.75, "rgba(134,226,205,0.12)");
  bg.addColorStop(1.0, "rgba(0,0,0,0)");
  g.fillStyle = bg; g.fillRect(0, 0, w, 26);
});

// 3-layer rainy dark night city window texture
const winTex = tex(768, 640, (g, w, h) => {
  const sg = g.createLinearGradient(0, 0, 0, h);
  sg.addColorStop(0.0, P.window_sky_top);
  sg.addColorStop(0.55, P.window_sky_mid);
  sg.addColorStop(1.0, P.window_sky_bot);
  g.fillStyle = sg; g.fillRect(0, 0, w, h);

  // Subtle misty moonlit cloud veil (Angel's Egg vertical mood!)
  const mg = g.createRadialGradient(w * 0.60, h * 0.24, 16, w * 0.60, h * 0.28, w * 0.62);
  mg.addColorStop(0, "rgba(168,198,220,0.24)");
  mg.addColorStop(0.6, "rgba(120,152,180,0.08)");
  mg.addColorStop(1, "rgba(0,0,0,0)");
  g.fillStyle = mg; g.fillRect(0, 0, w, h);

  // Far hazy skyline
  g.fillStyle = P.city_far;
  for (const [bx, by, bw, bh] of [[0,260,96,390],[92,190,112,460],[200,295,88,360],[284,155,134,495],[414,245,98,405],[508,180,122,470],[626,255,148,395]]) {
    g.fillRect(bx, by, bw, bh);
  }
  // Mid skyline
  g.fillStyle = P.city_mid;
  for (const [bx, by, bw, bh] of [[20,310,104,340],[150,255,118,395],[312,235,126,415],[468,285,114,365],[606,245,130,405]]) {
    g.fillRect(bx, by, bw, bh);
  }
  // Near dark silhouettes with subtle warm + cool window dots
  g.fillStyle = P.city_near;
  for (const [bx, by, bw, bh] of [[-12,350,126,300],[114,300,132,350],[246,385,112,265],[358,280,140,370],[498,340,124,310],[622,295,156,355]]) {
    g.fillRect(bx, by, bw, bh);
    for (let i = 0; i < 9; i++) {
      const wx = bx + 16 + Math.floor(rnd() * Math.max(1, (bw - 32) / 16)) * 16;
      const wy = by + 24 + Math.floor(rnd() * 8) * 28;
      g.fillStyle = rnd() > 0.35 ? P.city_lit_window : P.city_cool_window;
      g.globalAlpha = 0.24 + rnd() * 0.42;
      g.fillRect(wx, wy, 6, 11);
    }
    g.globalAlpha = 1.0;
    g.fillStyle = P.city_near;
  }

  // Diagonal rain streaks + soft wet glass sheen
  g.strokeStyle = P.rain_color;
  for (let i = 0; i < 120; i++) {
    const rx = rnd() * w, ry = rnd() * h;
    const len = 36 + rnd() * 78;
    g.lineWidth = rnd() > 0.7 ? 2.2 : 1.3;
    g.globalAlpha = 0.35 + rnd() * 0.55;
    g.beginPath(); g.moveTo(rx, ry); g.lineTo(rx - 12, ry + len); g.stroke();
  }
  g.globalAlpha = 1.0;

  // Faint diagonal window reflection band
  g.fillStyle = "rgba(185,215,235,0.06)";
  g.beginPath(); g.moveTo(w * 0.14, 0); g.lineTo(w * 0.28, 0); g.lineTo(w * 0.08, h); g.lineTo(0, h); g.closePath(); g.fill();
});

// Vintage radio front canvas texture (rich wood/brass trim + dial + amber power LED!)
const radioFrontTex = tex(540, 300, (g, w, h) => {
  paintSurface(g, w, h, P.radio_body, AD.painterly_wash * 0.75, AD.hatch_opacity * 0.45);
  // Brass inner bezel border
  g.strokeStyle = P.radio_trim; g.lineWidth = 14; g.strokeRect(7, 7, w - 14, h - 14);
  g.strokeStyle = P.ink; g.lineWidth = 6; g.strokeRect(3, 3, w - 6, h - 6);

  // Left speaker cloth grille
  g.fillStyle = P.radio_grille; g.fillRect(28, 36, 224, 228);
  g.strokeStyle = P.ink; g.lineWidth = 6; g.strokeRect(28, 36, 224, 228);
  for (let y = 58; y < 252; y += 20) {
    g.strokeStyle = shade(P.radio_body, -0.25); g.lineWidth = 6;
    g.beginPath(); g.moveTo(42, y); g.lineTo(238, y); g.stroke();
  }
  // Subtle warm sheen from left lamp across speaker edge
  const sg = g.createLinearGradient(28, 36, 150, 260);
  sg.addColorStop(0, "rgba(244,190,106,0.18)"); sg.addColorStop(1, "rgba(0,0,0,0)");
  g.fillStyle = sg; g.fillRect(28, 36, 224, 228);

  // Right glowing frequency dial window
  g.fillStyle = P.radio_dial_bg; g.fillRect(280, 42, 228, 108);
  const dg = g.createRadialGradient(394, 96, 10, 394, 96, 138);
  dg.addColorStop(0, P.radio_dial_glow); dg.addColorStop(1, "rgba(0,0,0,0)");
  g.save(); g.globalAlpha = 0.78; g.fillStyle = dg; g.fillRect(280, 42, 228, 108); g.restore();
  // Tick marks (zero text!)
  g.strokeStyle = P.radio_dial_glow; g.lineWidth = 3;
  for (let tx = 302; tx <= 486; tx += 18) {
    const th = (tx - 302) % 36 === 0 ? 24 : 12;
    g.beginPath(); g.moveTo(tx, 102 - th); g.lineTo(tx, 102); g.stroke();
  }
  // Crisp tuning needle
  g.strokeStyle = "#FFFFFF"; g.lineWidth = 4;
  g.beginPath(); g.moveTo(410, 52); g.lineTo(410, 140); g.stroke();
  g.strokeStyle = P.ink; g.lineWidth = 6; g.strokeRect(280, 42, 228, 108);

  // Warm amber vacuum-tube power LED!
  const lg = g.createRadialGradient(304, 178, 2, 304, 178, 20);
  lg.addColorStop(0, P.radio_amber_led); lg.addColorStop(1, "rgba(240,168,84,0)");
  g.fillStyle = lg; g.beginPath(); g.arc(304, 178, 20, 0, Math.PI * 2); g.fill();
  g.fillStyle = "#FFDCA0"; g.beginPath(); g.arc(304, 178, 5, 0, Math.PI * 2); g.fill();

  // Two sculpted rotary tuning knobs
  for (const kx of [356, 456]) {
    g.fillStyle = "#181B20"; g.beginPath(); g.arc(kx, 214, 34, 0, Math.PI * 2); g.fill();
    g.strokeStyle = P.radio_trim; g.lineWidth = 4; g.stroke();
    g.strokeStyle = P.ink; g.lineWidth = 5; g.beginPath(); g.arc(kx, 214, 37, 0, Math.PI * 2); g.stroke();
    g.strokeStyle = P.radio_dial_glow; g.lineWidth = 4;
    g.beginPath(); g.moveTo(kx, 214); g.lineTo(kx + 18, 194); g.stroke();
  }
});

// ── Lighting (Balanced warm/cool chiaroscuro + gentle lower-third bounce!) ──
const LT = cfg.lights;
scene.add(new THREE.HemisphereLight(LT.hemi.sky, LT.hemi.ground, LT.hemi.intensity));

const addPt = (l) => {
  const pt = new THREE.PointLight(l.color, l.intensity, l.distance);
  pt.position.set(...l.position);
  scene.add(pt);
  return pt;
};
addPt(LT.lamp_key);
addPt(LT.radio_glow);
addPt(LT.window_rim);
addPt(LT.desk_front_bounce);

// ── Enclosed Control Room Architecture ──
box(6.2, 0.14, 7.2, makeMat(P.floor), [0, -0.07, 0.8], 0.01);
box(6.2, 0.14, 7.2, makeMat(P.ceiling), [0, 4.45, 0.8], 0.01);
box(0.18, 4.6, 7.2, makeMat(P.wall_side), [-3.05, 2.25, 0.8], 0.02);
box(0.18, 4.6, 7.2, makeMat(P.wall_side), [3.05, 2.25, 0.8], 0.02);

// Back wall framed around tall industrial window (`x=-1.45..1.45, y=0.92..3.45`)
box(1.68, 4.6, 0.18, paint({ map: wallTex }), [-2.28, 2.25, -2.42], 0.02);
box(1.68, 4.6, 0.18, paint({ map: wallTex }), [2.28, 2.25, -2.42], 0.02);
box(2.96, 0.96, 0.18, paint({ map: wallTex }), [0, 0.46, -2.42], 0.02);
box(2.96, 1.05, 0.18, paint({ map: wallTex }), [0, 3.97, -2.42], 0.02);

// Rainy city view behind window
const winPlane = new THREE.Mesh(
  new THREE.PlaneGeometry(3.04, 2.62),
  new THREE.MeshBasicMaterial({ map: winTex, toneMapped: false })
);
winPlane.position.set(0, 2.18, -2.56);
winPlane.layers.set(L.AIR);
scene.add(winPlane);

// Window frame + mullions
const frameMat = makeMat(shade(P.wall_side, -0.35));
box(3.04, 0.10, 0.24, frameMat, [0, 0.92, -2.38], 0.01);
box(3.04, 0.10, 0.24, frameMat, [0, 3.45, -2.38], 0.01);
box(0.10, 2.58, 0.24, frameMat, [-1.45, 2.18, -2.38], 0.01);
box(0.10, 2.58, 0.24, frameMat, [1.45, 2.18, -2.38], 0.01);
box(0.06, 2.54, 0.10, frameMat, [-0.48, 2.18, -2.40], 0.005);
box(0.06, 2.54, 0.10, frameMat, [0.48, 2.18, -2.40], 0.005);
box(2.90, 0.055, 0.10, frameMat, [0, 2.18, -2.40], 0.005);

// Overhead steel conduit & hanging muted fixture (upper-third architectural framing!)
box(6.0, 0.065, 0.065, makeMat("#1E232A"), [0, 3.68, -2.24], 0.005);
box(0.05, 1.2, 0.05, makeMat("#1D2128"), [-1.18, 3.92, -1.96], 0.005);
box(0.05, 0.9, 0.05, makeMat("#1D2128"), [1.22, 4.02, -2.10], 0.005);

// Subtle round analog wall clock upper-right (no numbers/text!)
const clk = new THREE.Mesh(
  new THREE.CylinderGeometry(0.20, 0.20, 0.05, 24),
  makeMat(P.radio_trim)
);
clk.rotation.x = Math.PI / 2;
clk.position.set(1.92, 2.75, -2.30);
scene.add(clk);
const clkFace = new THREE.Mesh(
  new THREE.CircleGeometry(0.17, 24),
  makeMat("#B8B2A6")
);
clkFace.position.set(1.92, 2.75, -2.27);
scene.add(clkFace);

// ── Console Desk (`y_top = 0.78`) + RICH LOWER THIRD (no empty black void!) ──
box(3.55, 0.09, 1.18, paint({ map: deskWoodTex }), [0.0, 0.74, -0.30], 0.015);
box(3.57, 0.032, 0.06, makeMat(P.desk_bevel), [0.0, 0.768, 0.28], 0.006); // crisp front bevel highlight!
// Desk lower front cabinet panel with painted wood grain & brass drawer pulls
box(3.40, 0.72, 0.08, paint({ map: deskFrontTex }), [0.0, 0.36, 0.14], 0.01);
// Left & right drawer faces + brass pulls
for (const dx of [-0.95, 0.0, 0.95]) {
  box(0.76, 0.22, 0.035, makeMat(P.desk_drawer), [dx, 0.50, 0.185], 0.008);
  box(0.18, 0.028, 0.04, makeMat(P.brass, { roughness: 0.35, metalness: 0.45 }), [dx, 0.50, 0.215], 0.006);
}
// Lower studio broadcast patch-bay strip with tiny subtle amber/mint LEDs (grounds bottom 9:16!)
box(0.92, 0.14, 0.06, makeMat("#1B1F24"), [0.95, 0.24, 0.185], 0.008);
for (const [lx, col] of [[0.62, P.radio_dial_glow], [0.74, P.radio_amber_led], [0.86, "#4A525C"], [1.02, P.radio_dial_glow], [1.14, "#4A525C"], [1.26, P.radio_amber_led]]) {
  add(new THREE.SphereGeometry(0.012, 8, 8), new THREE.MeshBasicMaterial({ color: col, toneMapped: false }), [lx, 0.24, 0.222], [0, 0, 0], false);
}
// Foreground coiled cable draping gently over desk lip (connects midground to lower third!)
const cableMat = makeMat("#181A1F");
const cablePts = [
  new THREE.Vector3(-0.18, 0.78, 0.02),
  new THREE.Vector3(-0.24, 0.78, 0.26),
  new THREE.Vector3(-0.26, 0.54, 0.22),
  new THREE.Vector3(-0.14, 0.26, 0.20),
  new THREE.Vector3(0.02, 0.05, 0.24),
];
const cableGeo = new THREE.TubeGeometry(new THREE.CatmullRomCurve3(cablePts), 24, 0.015, 8, false);
const cableMesh = new THREE.Mesh(cableGeo, cableMat);
scene.add(cableMesh);

// ── Vintage Tabletop Radio (Right-center, crisp & Z-clip free!) ──
box(0.72, 0.40, 0.36, makeMat(P.radio_body), [0.54, 0.98, -0.30], 0.02);
const radioFace = new THREE.Mesh(
  new THREE.PlaneGeometry(0.70, 0.38),
  new THREE.MeshBasicMaterial({ map: radioFrontTex, toneMapped: false })
);
radioFace.position.set(0.54, 0.98, -0.112);
scene.add(radioFace);
// Tilted whip antenna
const ant = new THREE.Mesh(
  new THREE.CylinderGeometry(0.008, 0.012, 0.74, 8),
  makeMat("#2C3238", { metalness: 0.35 })
);
ant.position.set(0.84, 1.48, -0.34);
ant.rotation.z = -0.22;
scene.add(ant);

// ── Storytelling Desk Props (Scavengers Reign tactile lived-in feel!) ──
// Open weathered notebook with ruled faint page lines
const nbTex = tex(256, 192, (g, w, h) => {
  g.fillStyle = "#CEC2AA"; g.fillRect(0, 0, w, h);
  g.strokeStyle = "rgba(65,60,55,0.28)"; g.lineWidth = 2;
  for (let y = 24; y < h; y += 16) { g.beginPath(); g.moveTo(14, y); g.lineTo(w - 14, y); g.stroke(); }
  g.strokeStyle = "#3E342C"; g.lineWidth = 4; g.beginPath(); g.moveTo(w / 2, 0); g.lineTo(w / 2, h); g.stroke();
});
add(new THREE.BoxGeometry(0.36, 0.024, 0.26), new THREE.MeshBasicMaterial({ map: nbTex }), [-0.42, 0.798, -0.02], [0, 0.16, 0], false);
// Ceramic mug
add(new THREE.CylinderGeometry(0.056, 0.050, 0.125, 16), makeMat("#7A6756"), [-0.74, 0.845, 0.06], [0, 0, 0], false);
// Cassette tape near radio
box(0.18, 0.030, 0.11, makeMat("#2A2E34"), [0.06, 0.80, 0.06], 0.004, [0, -0.32, 0]);
// Vintage small desk mic stand on far right edge
add(new THREE.CylinderGeometry(0.09, 0.11, 0.03, 14), makeMat("#24292E"), [1.14, 0.80, -0.18], [0, 0, 0], false);
add(new THREE.CylinderGeometry(0.014, 0.016, 0.36, 10), makeMat("#2E343A"), [1.14, 0.98, -0.18], [0, 0, 0], false);
add(new THREE.CylinderGeometry(0.048, 0.040, 0.11, 14), makeMat("#3E454C"), [1.14, 1.18, -0.16], [0.45, 0, 0], false);

// ── Old Gooseneck Desk Lamp (WITH warm glowing inner shade lining — fixes flat black triangle!) ──
box(0.24, 0.04, 0.24, makeMat(P.lamp_metal), [-0.92, 0.80, -0.44], 0.01);
const arm1 = new THREE.Mesh(new THREE.CylinderGeometry(0.020, 0.024, 0.68, 10), makeMat(P.lamp_metal));
arm1.position.set(-0.94, 1.12, -0.44); arm1.rotation.z = -0.14; scene.add(arm1);
const arm2 = new THREE.Mesh(new THREE.CylinderGeometry(0.018, 0.020, 0.36, 10), makeMat(P.lamp_metal));
arm2.position.set(-0.78, 1.46, -0.40); arm2.rotation.z = -0.95; scene.add(arm2);

// Outer matte dark-metal shade
const shadeOuter = new THREE.Mesh(
  new THREE.ConeGeometry(0.185, 0.22, 18, 1, true),
  makeMat(P.lamp_metal, { side: THREE.FrontSide })
);
shadeOuter.position.set(-0.62, 1.40, -0.32); shadeOuter.rotation.z = 0.56; scene.add(shadeOuter);
// Warm illuminated INNER lining (so shade underside glows softly warm instead of dead black!)
const shadeInner = new THREE.Mesh(
  new THREE.ConeGeometry(0.178, 0.215, 18, 1, true),
  new THREE.MeshBasicMaterial({ color: P.lamp_inner_warm, side: THREE.BackSide, toneMapped: false })
);
shadeInner.position.set(-0.62, 1.40, -0.32); shadeInner.rotation.z = 0.56; scene.add(shadeInner);
// Glowing warm bulb
const bulb = new THREE.Mesh(
  new THREE.SphereGeometry(0.056, 12, 10),
  new THREE.MeshBasicMaterial({ color: P.lamp_bulb, toneMapped: false })
);
bulb.position.set(-0.59, 1.33, -0.30); bulb.layers.set(L.AIR); scene.add(bulb);

// Soft feathered warm light pool behind Aras (wraps atmosphere, zero sharp polygon edges!)
const coneTex = tex(256, 256, (g, w, h) => {
  const rg = g.createRadialGradient(w * 0.42, h * 0.20, 10, w * 0.50, h * 0.52, w * 0.52);
  rg.addColorStop(0.0, P.lamp_cone);
  rg.addColorStop(0.50, P.lamp_cone.replace(/[\d.]+\)$/, "0.09)"));
  rg.addColorStop(1.0, "rgba(0,0,0,0)");
  g.fillStyle = rg; g.fillRect(0, 0, w, h);
});
const coneMesh = new THREE.Mesh(
  new THREE.PlaneGeometry(1.70, 1.38),
  new THREE.MeshBasicMaterial({ map: coneTex, transparent: true, depthWrite: false, side: THREE.DoubleSide, toneMapped: false })
);
coneMesh.position.set(-0.48, 1.04, -0.92);
coneMesh.layers.set(L.AIR);
scene.add(coneMesh);

// ── Aras v2 Character Plane (same canonical identity, sculpted anatomy!) ──
const arasCanvas = document.createElement("canvas");
arasCanvas.width = sheet.proportions.canvas_w;
arasCanvas.height = sheet.proportions.canvas_h;
drawArasV2(arasCanvas.getContext("2d"), sheet, cfg);

const arasH = sheet.proportions.height_meters * (arasCanvas.height / 760);
const footPad = arasH * ((arasCanvas.height - sheet.proportions.anchor_y) / arasCanvas.height);
const arasMesh = L.person(
  arasCanvas,
  [cfg.character_transform.position[0], cfg.character_transform.position[1] - footPad, cfg.character_transform.position[2]],
  arasH * (2000 / arasCanvas.height),
  0.50
);
arasMesh.material.color.set("#dcdcdc");
arasMesh.material.emissive.set("#ffffff");
arasMesh.material.emissiveIntensity = 0.50;

// ── Separate Foreground Right Hand Plane (ZERO Z-clipping behind the 3D radio!) ──
const fgHandCanvas = document.createElement("canvas");
fgHandCanvas.width = 190; fgHandCanvas.height = 160;
drawArasForegroundHand(fgHandCanvas.getContext("2d"), cfg);
const fgHandTex = new THREE.CanvasTexture(fgHandCanvas);
fgHandTex.colorSpace = THREE.SRGBColorSpace;
const fgHandMesh = new THREE.Mesh(
  new THREE.PlaneGeometry(0.24, 0.20),
  new THREE.MeshBasicMaterial({ map: fgHandTex, alphaTest: 0.5, toneMapped: false })
);
// Continues Aras's right sleeve cleanly into the hand reaching toward the radio dial!
fgHandMesh.position.set(0.214, 1.186, -0.09);
fgHandMesh.rotation.z = -0.10;
fgHandMesh.layers.set(L.AIR);
scene.add(fgHandMesh);

// ── Camera & Single Cinematic Frame ──
L.play({
  seconds: 1.0,
  fps: cfg.render.fps,
  fade: 0,
  shots: [
    {
      from: 0,
      to: 1.0,
      fade: 0,
      zoom: { start: 1.0, creep: 0 },
      focusOn: () => CAM.look_at,
      camera() {
        camera.position.set(...CAM.position);
        camera.lookAt(...CAM.look_at);
        L.face(arasMesh);
      },
    },
  ],
  captions: [],
});

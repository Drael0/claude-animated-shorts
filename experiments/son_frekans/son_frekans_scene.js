/*
 * SON FREKANS — Shared Reloadable Three.js 2.5D Scene
 * Driven entirely by JSON config (?config=/exp/config_A_interface.json)
 * Built on the existing engine runtime (/cartoon/look.js) with zero core edits.
 *
 * Zero text overlays, zero captions, zero logos, zero watermarks.
 */
import { makeLook } from "/cartoon/look.js";
import { drawAras } from "/exp/aras_rig.js";

const params = new URL(import.meta.url).searchParams;
const configUrl = params.get("config") || "/exp/config_A_interface.json";
const cfg = await (await fetch(configUrl)).json();
const sheet = await (await fetch("/exp/aras_character_sheet.json")).json();

window.SF_CONFIG = cfg;
window.SF_SHEET = sheet;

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
const makeMat = (hex, extra = {}) => paint({ color: hex, roughness: 0.92, metalness: 0, ...extra });

// Optional painterly hatch/wash helper for B (Scavengers Reign) and C (Angel's Egg)
function applyArtFinish(g, w, h, baseHex, washAlpha, hatchAlpha) {
  g.fillStyle = baseHex;
  g.fillRect(0, 0, w, h);
  if (washAlpha > 0) {
    brush(g, w, h, shade(baseHex, -0.18), 44, 38, washAlpha);
    brush(g, w, h, shade(baseHex, 0.14), 32, 26, washAlpha * 0.45);
  }
  if (hatchAlpha > 0) {
    g.save();
    g.strokeStyle = `rgba(10,12,18,${hatchAlpha})`;
    g.lineWidth = 1.4;
    for (let i = -h; i < w + h; i += 14) {
      g.beginPath();
      g.moveTo(i, 0);
      g.lineTo(i - h * 0.35, h);
      g.stroke();
    }
    g.restore();
  }
}

// ── Textures ──
const wallTex = tex(512, 512, (g, w, h) => {
  applyArtFinish(g, w, h, P.wall, AD.painterly_wash, AD.hatch_opacity * 0.7);
  if (AD.show_wall_panels) {
    // Acoustic vertical panel grid & subtle stains
    for (let x = 0; x < w; x += 128) {
      g.strokeStyle = "rgba(10,12,16,0.34)";
      g.lineWidth = 3;
      g.strokeRect(x + 4, 4, 120, h - 8);
    }
    for (let i = 0; i < 6; i++) {
      g.fillStyle = "rgba(0,0,0,0.08)";
      g.fillRect(rnd() * w, 0, 28 + rnd() * 44, 90 + rnd() * 140);
    }
  }
});

const deskWoodTex = tex(512, 256, (g, w, h) => {
  applyArtFinish(g, w, h, P.desk_top, AD.painterly_wash * 0.85, AD.hatch_opacity * 0.55);
  if (AD.detail_level !== "minimal") {
    for (let y = 0; y < h; y += 32) {
      line(g, 0, y, w, y, 2, "rgba(14,10,8,0.35)");
    }
    // Subtle wear marks
    g.fillStyle = "rgba(255,235,200,0.06)";
    g.fillRect(60, 40, 220, 90);
  }
});

// Rainy dark city window canvas texture
const winTex = tex(768, 576, (g, w, h) => {
  // Sky gradient
  const sg = g.createLinearGradient(0, 0, 0, h);
  sg.addColorStop(0, P.window_sky_top);
  sg.addColorStop(1, P.window_sky_bot);
  g.fillStyle = sg;
  g.fillRect(0, 0, w, h);

  // Faint misty moonlit cloud haze for Angel's Egg / Scavengers Reign
  if (AD.detail_level !== "minimal") {
    const mg = g.createRadialGradient(w * 0.62, h * 0.28, 12, w * 0.62, h * 0.28, w * 0.55);
    mg.addColorStop(0, cfg.style_id === "angels_egg" ? "rgba(170,192,216,0.20)" : "rgba(110,165,200,0.16)");
    mg.addColorStop(1, "rgba(0,0,0,0)");
    g.fillStyle = mg;
    g.fillRect(0, 0, w, h);
  }

  // Far city skyline
  const farBuildings = [
    [0, 260, 88, 320], [82, 200, 102, 380], [176, 285, 78, 300],
    [248, 165, 118, 420], [360, 240, 96, 340], [450, 185, 112, 400],
    [556, 265, 92, 320], [642, 210, 130, 380],
  ];
  g.fillStyle = P.city_far;
  for (const [bx, by, bw, bh] of farBuildings) {
    g.fillRect(bx, by, bw, bh);
  }

  // Near city skyline silhouettes
  const nearBuildings = [
    [-10, 330, 116, 260], [100, 275, 128, 320], [220, 360, 110, 230],
    [325, 250, 132, 340], [452, 315, 124, 275], [570, 270, 108, 320], [672, 325, 115, 265],
  ];
  g.fillStyle = P.city_near;
  for (const [bx, by, bw, bh] of nearBuildings) {
    g.fillRect(bx, by, bw, bh);
    // Scattered dim lit apartment windows
    const count = cfg.style_id === "interface" ? 3 : cfg.style_id === "scavengers_reign" ? 12 : 5;
    g.fillStyle = P.city_lit_window;
    for (let i = 0; i < count; i++) {
      const wx = bx + 14 + Math.floor(rnd() * Math.max(1, (bw - 28) / 14)) * 14;
      const wy = by + 22 + Math.floor(rnd() * 8) * 26;
      g.globalAlpha = cfg.style_id === "scavengers_reign" ? (0.28 + rnd() * 0.45) : (0.18 + rnd() * 0.25);
      g.fillRect(wx, wy, 6, 10);
    }
    g.globalAlpha = 1.0;
    g.fillStyle = P.city_near;
  }

  // Painterly rain streaks across glass
  g.strokeStyle = P.rain_color;
  g.lineWidth = cfg.style_id === "angels_egg" ? 1.8 : 2.1;
  const rainCount = cfg.style_id === "interface" ? 42 : cfg.style_id === "scavengers_reign" ? 115 : 85;
  for (let i = 0; i < rainCount; i++) {
    const rx = rnd() * w;
    const ry = rnd() * h;
    const len = 34 + rnd() * 68;
    const tilt = cfg.style_id === "angels_egg" ? -6 : -14;
    g.beginPath();
    g.moveTo(rx, ry);
    g.lineTo(rx + tilt, ry + len);
    g.stroke();
  }

  // Subtle condensation sheen near lower glass corners
  if (AD.detail_level !== "minimal") {
    const cg = g.createLinearGradient(0, h * 0.65, 0, h);
    cg.addColorStop(0, "rgba(180,210,235,0)");
    cg.addColorStop(1, "rgba(180,210,235,0.10)");
    g.fillStyle = cg;
    g.fillRect(0, h * 0.65, w, h * 0.35);
  }
});

// Vintage radio front canvas texture
const radioFrontTex = tex(512, 288, (g, w, h) => {
  applyArtFinish(g, w, h, P.radio_body, AD.painterly_wash * 0.6, AD.hatch_opacity * 0.4);
  g.strokeStyle = P.ink;
  g.lineWidth = 10;
  g.strokeRect(5, 5, w - 10, h - 10);

  // Left speaker grille slats
  g.fillStyle = P.radio_grille;
  g.fillRect(28, 36, 212, 216);
  g.strokeStyle = P.ink;
  g.lineWidth = 6;
  g.strokeRect(28, 36, 212, 216);
  for (let y = 58; y < 242; y += 22) {
    g.strokeStyle = shade(P.radio_body, -0.22);
    g.lineWidth = 6;
    g.beginPath();
    g.moveTo(42, y);
    g.lineTo(226, y);
    g.stroke();
  }

  // Right glowing frequency dial window (KEY secondary light source!)
  g.fillStyle = P.radio_dial_bg;
  g.fillRect(268, 42, 216, 100);
  const dg = g.createRadialGradient(376, 92, 10, 376, 92, 130);
  dg.addColorStop(0, P.radio_dial_glow);
  dg.addColorStop(1, "rgba(0,0,0,0)");
  g.save();
  g.globalAlpha = 0.72;
  g.fillStyle = dg;
  g.fillRect(268, 42, 216, 100);
  g.restore();
  // Tick marks & glowing needle (no text!)
  g.strokeStyle = P.radio_dial_glow;
  g.lineWidth = 3;
  for (let tx = 290; tx <= 462; tx += 17) {
    const th = (tx - 290) % 34 === 0 ? 22 : 12;
    g.beginPath();
    g.moveTo(tx, 96 - th);
    g.lineTo(tx, 96);
    g.stroke();
  }
  g.strokeStyle = "#FFFFFF";
  g.lineWidth = 4;
  g.beginPath();
  g.moveTo(392, 54);
  g.lineTo(392, 132);
  g.stroke();
  g.strokeStyle = P.ink;
  g.lineWidth = 6;
  g.strokeRect(268, 42, 216, 100);

  // Two rotary tuning knobs
  for (const kx of [324, 428]) {
    g.fillStyle = "#181B20";
    g.beginPath();
    g.arc(kx, 204, 34, 0, Math.PI * 2);
    g.fill();
    g.strokeStyle = P.ink;
    g.lineWidth = 6;
    g.stroke();
    g.strokeStyle = shade(P.radio_dial_glow, -0.2);
    g.lineWidth = 4;
    g.beginPath();
    g.moveTo(kx, 204);
    g.lineTo(kx + 18, 184);
    g.stroke();
  }
});

// ── Lighting ──
const LT = cfg.lights;
scene.add(new THREE.HemisphereLight(LT.hemi.sky, LT.hemi.ground, LT.hemi.intensity));

const lampKey = new THREE.PointLight(LT.lamp_key.color, LT.lamp_key.intensity, LT.lamp_key.distance);
lampKey.position.set(...LT.lamp_key.position);
scene.add(lampKey);

const radioGlowLight = new THREE.PointLight(LT.radio_glow.color, LT.radio_glow.intensity, LT.radio_glow.distance);
radioGlowLight.position.set(...LT.radio_glow.position);
scene.add(radioGlowLight);

const winRimLight = new THREE.PointLight(LT.window_rim.color, LT.window_rim.intensity, LT.window_rim.distance);
winRimLight.position.set(...LT.window_rim.position);
scene.add(winRimLight);

// ── Enclosed Control Room Architecture ──
box(6.0, 0.14, 7.0, makeMat(P.floor), [0, -0.07, 0.8], 0.01);
box(6.0, 0.14, 7.0, makeMat(P.ceiling), [0, 4.45, 0.8], 0.01);
box(0.18, 4.6, 7.0, makeMat(P.wall_side), [-2.95, 2.25, 0.8], 0.02);
box(0.18, 4.6, 7.0, makeMat(P.wall_side), [2.95, 2.25, 0.8], 0.02);

// Back wall framed cleanly around the tall industrial window (`x=-1.45..1.45, y=0.92..3.35`)
box(1.58, 4.6, 0.18, paint({ map: wallTex }), [-2.24, 2.25, -2.42], 0.02);
box(1.58, 4.6, 0.18, paint({ map: wallTex }), [2.24, 2.25, -2.42], 0.02);
box(2.96, 0.96, 0.18, paint({ map: wallTex }), [0, 0.46, -2.42], 0.02);
box(2.96, 1.15, 0.18, paint({ map: wallTex }), [0, 3.92, -2.42], 0.02);

// Rainy dark city view plane behind window
const winPlane = new THREE.Mesh(
  new THREE.PlaneGeometry(3.02, 2.52),
  new THREE.MeshBasicMaterial({ map: winTex, toneMapped: false })
);
winPlane.position.set(0, 2.13, -2.56);
winPlane.layers.set(L.AIR);
scene.add(winPlane);

// Window frame & industrial mullions (strong vertical composition for Angel's Egg!)
const frameMat = makeMat(shade(P.wall_side, -0.35));
box(3.02, 0.10, 0.24, frameMat, [0, 0.92, -2.38], 0.01); // sill
box(3.02, 0.10, 0.24, frameMat, [0, 3.35, -2.38], 0.01); // lintel
box(0.10, 2.48, 0.24, frameMat, [-1.45, 2.13, -2.38], 0.01);
box(0.10, 2.48, 0.24, frameMat, [1.45, 2.13, -2.38], 0.01);
// Mullions
box(0.06, 2.44, 0.10, frameMat, [-0.48, 2.13, -2.40], 0.005);
box(0.06, 2.44, 0.10, frameMat, [0.48, 2.13, -2.40], 0.005);
box(2.90, 0.055, 0.10, frameMat, [0, 2.18, -2.40], 0.005);

// Overhead hanging conduit pipe (adds vertical architectural tension in B & C)
if (AD.show_cables) {
  box(0.05, 1.4, 0.05, makeMat("#1D2128"), [-1.18, 3.8, -1.95], 0.005);
  box(5.8, 0.06, 0.06, makeMat("#20242B"), [0, 3.55, -2.26], 0.005);
}

// ── Foreground/Midground Console Desk (`y_top = 0.78`) ──
box(3.45, 0.09, 1.16, paint({ map: deskWoodTex }), [0.0, 0.74, -0.32], 0.015);
box(3.30, 0.72, 0.08, makeMat(P.desk_front), [0.0, 0.36, -0.68], 0.01);
box(0.12, 0.72, 1.04, makeMat(P.desk_front), [-1.58, 0.36, -0.32], 0.01);
box(0.12, 0.72, 1.04, makeMat(P.desk_front), [1.58, 0.36, -0.32], 0.01);

// ── Vintage Tabletop Radio (Right-center of desk, key storytelling focal point!) ──
box(0.68, 0.38, 0.34, makeMat(P.radio_body), [0.54, 0.97, -0.30], 0.02);
const radioFace = new THREE.Mesh(
  new THREE.PlaneGeometry(0.66, 0.36),
  new THREE.MeshBasicMaterial({ map: radioFrontTex, toneMapped: false })
);
radioFace.position.set(0.54, 0.97, -0.122); // cleanly in front of box front face (-0.13) -> ZERO Z-clipping!
radioFace.rotation.y = 0;
scene.add(radioFace);
// Tilted whip antenna
const ant = new THREE.Mesh(
  new THREE.CylinderGeometry(0.008, 0.012, 0.72, 8),
  makeMat("#262C34", { metalness: 0.35 })
);
ant.position.set(0.82, 1.46, -0.36);
ant.rotation.z = -0.22;
scene.add(ant);

// ── Old Gooseneck Desk Lamp (Left of desk, warm key light source!) ──
box(0.24, 0.04, 0.24, makeMat(P.lamp_metal), [-0.90, 0.80, -0.44], 0.01);
const arm1 = new THREE.Mesh(new THREE.CylinderGeometry(0.020, 0.024, 0.68, 10), makeMat(P.lamp_metal));
arm1.position.set(-0.92, 1.12, -0.44);
arm1.rotation.z = -0.14;
scene.add(arm1);
const arm2 = new THREE.Mesh(new THREE.CylinderGeometry(0.018, 0.020, 0.36, 10), makeMat(P.lamp_metal));
arm2.position.set(-0.76, 1.46, -0.40);
arm2.rotation.z = -0.95;
scene.add(arm2);
// Lamp shade cone tilted toward Aras & radio
const shadeMesh = new THREE.Mesh(
  new THREE.ConeGeometry(0.18, 0.22, 16, 1, true),
  makeMat(P.lamp_metal, { side: THREE.DoubleSide })
);
shadeMesh.position.set(-0.62, 1.40, -0.34);
shadeMesh.rotation.z = 0.56;
scene.add(shadeMesh);
// Warm glowing bulb inside shade
const bulb = new THREE.Mesh(
  new THREE.SphereGeometry(0.055, 12, 10),
  new THREE.MeshBasicMaterial({ color: P.lamp_bulb, toneMapped: false })
);
bulb.position.set(-0.59, 1.33, -0.32);
bulb.layers.set(L.AIR);
scene.add(bulb);

// Feathered radial-soft warm lamp pool (zero hard trapezoid edges cutting across Aras!)
const coneTex = tex(256, 256, (g, w, h) => {
  const rg = g.createRadialGradient(w * 0.42, h * 0.18, 8, w * 0.50, h * 0.52, w * 0.52);
  rg.addColorStop(0.0, P.lamp_cone);
  rg.addColorStop(0.45, P.lamp_cone.replace(/[\d.]+\)$/, "0.10)"));
  rg.addColorStop(1.0, "rgba(0,0,0,0)");
  g.fillStyle = rg;
  g.fillRect(0, 0, w, h);
});
const coneMesh = new THREE.Mesh(
  new THREE.PlaneGeometry(1.55, 1.25),
  new THREE.MeshBasicMaterial({ map: coneTex, transparent: true, depthWrite: false, side: THREE.DoubleSide, toneMapped: false })
);
coneMesh.position.set(-0.46, 1.00, -0.88); // softly behind Aras's plane so warm glow wraps him instead of slicing his face!
coneMesh.layers.set(L.AIR);
scene.add(coneMesh);

// ── Storytelling Desk Clutter (rich in B only; minimalist in A & C!) ──
if (AD.show_clutter_props) {
  // Open notebook
  box(0.32, 0.025, 0.24, makeMat("#D4C9B0"), [-0.36, 0.80, -0.10], 0.005, [0, 0.18, 0]);
  // Coffee mug
  add(new THREE.CylinderGeometry(0.055, 0.050, 0.12, 14), makeMat("#7A6858"), [-0.72, 0.84, -0.02], [0, 0, 0], false);
  // Cassette tape near radio
  box(0.16, 0.028, 0.10, makeMat("#2A2E34"), [0.10, 0.80, 0.02], 0.004, [0, -0.35, 0]);
  // Coiled mic cable edge on far left
  box(0.28, 0.035, 0.18, makeMat("#1D2024"), [-1.18, 0.80, -0.18], 0.015);
  // Secondary old reel-to-reel tape box on right edge
  box(0.38, 0.26, 0.28, makeMat("#3A403C"), [1.26, 0.91, -0.46], 0.015);
}

// Optional subtle blurred foreground framing rail on B (adds animated-series depth!)
if (AD.show_foreground_frame) {
  box(0.18, 4.2, 0.18, makeMat("#0F151A"), [-1.35, 1.4, 1.35], 0.01);
}

// ── Aras Character Plane (EXACT same identity & pose across A, B, C!) ──
const arasCanvas = document.createElement("canvas");
arasCanvas.width = sheet.proportions.canvas_w;
arasCanvas.height = sheet.proportions.canvas_h;
const arasCtx = arasCanvas.getContext("2d");
drawAras(arasCtx, sheet, cfg);

const arasH = sheet.proportions.height_meters * (arasCanvas.height / 760);
const footPad = arasH * ((arasCanvas.height - sheet.proportions.anchor_y) / arasCanvas.height);
const arasMesh = L.person(
  arasCanvas,
  [cfg.character_transform.position[0], cfg.character_transform.position[1] - footPad, cfg.character_transform.position[2]],
  arasH * (2000 / arasCanvas.height),
  0.48
);
arasMesh.material.color.set("#dcdcdc");
arasMesh.material.emissive.set("#ffffff");
arasMesh.material.emissiveIntensity = cfg.style_id === "interface" ? 0.56 : 0.48;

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

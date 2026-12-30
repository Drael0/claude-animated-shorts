import { spawn } from "node:child_process";
import { createServer } from "node:http";
import { readFile, writeFile, mkdtemp, rm, mkdir, copyFile } from "node:fs/promises";
import { readFileSync } from "node:fs";
import os from "node:os";
import path from "node:path";

const EXP_DIR = "/home/antigravity/Drael0/claude-animated-shorts/experiments/son_frekans_cast";
const OUT_DIR = `${EXP_DIR}/outputs`;
const ARTIFACT_DIR = "/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/d5fd637b-3fc3-4c3a-af3f-6adb15dfe6a6";
await mkdir(OUT_DIR, { recursive: true });

const types = { ".html": "text/html", ".js": "text/javascript", ".json": "application/json", ".png": "image/png" };
const server = createServer(async (req, res) => {
  try {
    const p = decodeURIComponent(new URL(req.url, "http://x").pathname);
    if (p === "/sheet.html") {
      res.writeHead(200, { "content-type": "text/html" });
      res.end(`<!doctype html><html><body style="margin:0;background:#12151C;"><canvas id="c"></canvas><script type="module" src="/runner.js"></script></body></html>`);
      return;
    }
    const body = await readFile(path.join(EXP_DIR, p));
    res.writeHead(200, { "content-type": types[path.extname(p)] || "application/octet-stream" });
    res.end(body);
  } catch { res.writeHead(404); res.end(); }
});

const runnerJs = `
import { drawCastCharacter } from "/shared/son_frekans_cast_rig.js";

async function loadChar(id) {
  const [identity, appearance, proportions] = await Promise.all([
    fetch("/characters/" + id + "/identity.json").then(r => r.json()),
    fetch("/characters/" + id + "/appearance.json").then(r => r.json()),
    fetch("/characters/" + id + "/proportions.json").then(r => r.json()),
  ]);
  return { identity, appearance, proportions };
}

function drawBackdrop(ctx, w, h, title, sub = "") {
  const g = ctx.createLinearGradient(0, 0, 0, h);
  g.addColorStop(0, "#151A24"); g.addColorStop(1, "#0E1118");
  ctx.fillStyle = g; ctx.fillRect(0, 0, w, h);
  // Subtle warm-cool ambient studio wash
  const wg = ctx.createRadialGradient(w * 0.14, h * 0.42, 20, w * 0.14, h * 0.42, w * 0.55);
  wg.addColorStop(0, "rgba(244,190,106,0.08)"); wg.addColorStop(1, "rgba(0,0,0,0)");
  ctx.fillStyle = wg; ctx.fillRect(0, 0, w, h);
  const cg = ctx.createRadialGradient(w * 0.88, h * 0.48, 20, w * 0.88, h * 0.48, w * 0.5);
  cg.addColorStop(0, "rgba(134,226,205,0.08)"); cg.addColorStop(1, "rgba(0,0,0,0)");
  ctx.fillStyle = cg; ctx.fillRect(0, 0, w, h);

  ctx.fillStyle = "#E6ECF2"; ctx.font = '800 28px "DejaVu Sans", sans-serif';
  ctx.textAlign = "left"; ctx.textBaseline = "middle";
  ctx.fillText(title, 32, 42);
  if (sub) {
    ctx.fillStyle = "#8DA3B6"; ctx.font = '500 18px "DejaVu Sans", sans-serif';
    ctx.fillText(sub, 32, 72);
  }
}

function label(ctx, txt, x, y, col = "#BFD0DF") {
  ctx.fillStyle = col; ctx.font = '700 18px "DejaVu Sans", sans-serif';
  ctx.textAlign = "center"; ctx.textBaseline = "middle";
  ctx.fillText(txt, x, y);
}

window.renderTurnaround = async (id) => {
  const ch = await loadChar(id);
  const c = document.getElementById("c"); c.width = 1600; c.height = 760;
  const ctx = c.getContext("2d");
  drawBackdrop(ctx, c.width, c.height, ch.identity.display_name.toUpperCase() + " (" + ch.identity.age + ") — TURNAROUND", ch.identity.occupation + " | " + ch.proportions.height_meters.toFixed(2) + " m");
  const angles = [["front", "ONDEN"], ["three_quarter", "UC CEYREK"], ["side", "YANDAN"], ["back", "ARKADAN"]];
  angles.forEach(([ang, lbl], i) => {
    const cx = 200 + i * 400;
    ctx.fillStyle = "rgba(0,0,0,0.28)"; ctx.beginPath(); ctx.ellipse(cx, 668, 74, 14, 0, 0, Math.PI * 2); ctx.fill();
    drawCastCharacter(ctx, ch, { x: cx, y: 668, scale: 0.72, angle: ang, pose: "standing", emotion: "neutral" });
    label(ctx, lbl, cx, 718);
  });
  return c.toDataURL("image/png");
};

window.renderExpressions = async (id) => {
  const ch = await loadChar(id);
  const c = document.getElementById("c"); c.width = 1440; c.height = 1080;
  const ctx = c.getContext("2d");
  drawBackdrop(ctx, c.width, c.height, ch.identity.display_name.toUpperCase() + " — YUZ IFADELERI (9)", "Kontrollu, gercekci, abartisiz oyunculuk ifadeleri");
  const exprs = [
    ["neutral", "NOTR"], ["happy", "MUTLU"], ["sad", "UZGUN"],
    ["surprised", "SASKIN"], ["scared", "KORKMUS"], ["suspicious", "SUPHECI"],
    ["angry", "OFKELI"], ["uneasy", "TEDIRGIN"], ["thoughtful", "DUSUNCELI"],
  ];
  exprs.forEach(([ex, lbl], i) => {
    const col = i % 3, row = Math.floor(i / 3);
    const rx = 40 + col * 460, ry = 106 + row * 316, rw = 440, rh = 296;
    ctx.fillStyle = "rgba(255,255,255,0.03)"; ctx.strokeStyle = "rgba(180,200,220,0.14)"; ctx.lineWidth = 2;
    ctx.beginPath(); ctx.roundRect(rx, ry, rw, rh, 12); ctx.fill(); ctx.stroke();
    ctx.save(); ctx.beginPath(); ctx.roundRect(rx + 2, ry + 2, rw - 4, rh - 44, 10); ctx.clip();
    drawCastCharacter(ctx, ch, { x: rx + rw / 2, y: ry + 780, scale: 1.05, angle: "front", pose: "standing", emotion: ex });
    ctx.restore();
    label(ctx, lbl, rx + rw / 2, ry + rh - 22);
  });
  return c.toDataURL("image/png");
};

window.renderPoses = async (id) => {
  const ch = await loadChar(id);
  const c = document.getElementById("c"); c.width = 1920; c.height = 720;
  const ctx = c.getContext("2d");
  drawBackdrop(ctx, c.width, c.height, ch.identity.display_name.toUpperCase() + " — BEDEN DILI (7 POZ)", "Esit kol simetrisi | Dogal agirlik merkezi");
  const poses = [
    ["standing", "AYAKTA"], ["seated", "OTURMA"], ["walking", "YURUME"],
    ["talking", "KONUSMA"], ["listening", "DINLEME"], ["reaching", "UZANMA"], ["startled", "ANI TEPKI"],
  ];
  poses.forEach(([pose, lbl], i) => {
    const cx = 148 + i * 268;
    ctx.fillStyle = "rgba(0,0,0,0.28)"; ctx.beginPath(); ctx.ellipse(cx, 628, 56, 11, 0, 0, Math.PI * 2); ctx.fill();
    drawCastCharacter(ctx, ch, {
      x: cx, y: 628, scale: 0.62,
      angle: pose === "walking" ? "side" : pose === "reaching" ? "three_quarter" : "front",
      pose,
      emotion: pose === "startled" ? "surprised" : pose === "listening" ? "uneasy" : "neutral",
      mouthOpen: pose === "talking" ? 0.62 : 0,
      walkPhase: 0.18
    });
    label(ctx, lbl, cx, 678);
  });
  return c.toDataURL("image/png");
};

window.renderAnimReadiness = async (id) => {
  const ch = await loadChar(id);
  const c = document.getElementById("c"); c.width = 1600; c.height = 500;
  const ctx = c.getContext("2d");
  drawBackdrop(ctx, c.width, c.height, ch.identity.display_name.toUpperCase() + " — ANIMASYON HAZIRLIGI", "Goz kirpma, bakis yonu, konusma agiz acikligi, bas egimi");
  const states = [
    { lbl: "GOZ KIRPMA", blink: 1.0 },
    { lbl: "BAKIS SOL", gazeX: -0.9 },
    { lbl: "BAKIS SAG", gazeX: 0.9 },
    { lbl: "KONUSMA (VISEME)", mouthOpen: 0.85 },
    { lbl: "BAS EGIMI +10", headTiltDeg: 10 },
  ];
  states.forEach((st, i) => {
    const rx = 32 + i * 310, ry = 100, rw = 290, rh = 360;
    ctx.fillStyle = "rgba(255,255,255,0.03)"; ctx.strokeStyle = "rgba(180,200,220,0.14)"; ctx.lineWidth = 2;
    ctx.beginPath(); ctx.roundRect(rx, ry, rw, rh, 12); ctx.fill(); ctx.stroke();
    ctx.save(); ctx.beginPath(); ctx.roundRect(rx + 2, ry + 2, rw - 4, rh - 44, 10); ctx.clip();
    drawCastCharacter(ctx, ch, { x: rx + rw / 2, y: ry + 840, scale: 1.12, angle: "front", pose: "standing", emotion: "neutral", ...st });
    ctx.restore();
    label(ctx, st.lbl, rx + rw / 2, ry + rh - 22);
  });
  return c.toDataURL("image/png");
};

window.renderLineup = async () => {
  const [aras, mira, demir] = await Promise.all([loadChar("aras"), loadChar("mira"), loadChar("demir")]);
  const c = document.getElementById("c"); c.width = 1600; c.height = 960;
  const ctx = c.getContext("2d");
  drawBackdrop(ctx, c.width, c.height, "SON FREKANS — ANA KARAKTER KADROSU", "Gercek goreceli boy olcegi | Ortak isik & sanat yonetimi");

  // Subtle floor horizon & height reference ticks
  ctx.fillStyle = "#191D26"; ctx.fillRect(0, 810, c.width, 150);
  ctx.strokeStyle = "rgba(244,190,106,0.22)"; ctx.lineWidth = 2;
  ctx.beginPath(); ctx.moveTo(60, 810); ctx.lineTo(1540, 810); ctx.stroke();
  for (const [m, y] of [["1.80 m", 232], ["1.50 m", 328], ["1.20 m", 425], ["0.90 m", 521]]) {
    ctx.strokeStyle = "rgba(180,200,220,0.08)"; ctx.lineWidth = 1;
    ctx.beginPath(); ctx.moveTo(60, y); ctx.lineTo(1540, y); ctx.stroke();
    ctx.fillStyle = "rgba(160,180,200,0.45)"; ctx.font = '600 14px "DejaVu Sans", sans-serif';
    ctx.textAlign = "left"; ctx.fillText(m, 68, y - 10);
  }

  const trio = [
    [mira,  390, "three_quarter", "thoughtful", "MIRA (22) • 1.68 m", 0.80],
    [aras,  800, "front",         "uneasy",     "ARAS (23) • 1.78 m", 0.84],
    [demir, 1210,"three_quarter", "suspicious", "DEMIR (54) • 1.82 m", 0.86],
  ];
  for (const [ch, x, ang, emo, lbl, sc] of trio) {
    ctx.fillStyle = "rgba(0,0,0,0.34)"; ctx.beginPath(); ctx.ellipse(x, 812, 92, 16, 0, 0, Math.PI * 2); ctx.fill();
    drawCastCharacter(ctx, ch, { x, y: 812, scale: sc, angle: ang, pose: "standing", emotion: emo });
    label(ctx, lbl, x, 876, "#E0ECF4");
  }
  return c.toDataURL("image/png");
};

window.READY = true;
`;
await writeFile(`${EXP_DIR}/runner.js`, runnerJs);

await new Promise((r) => server.listen(0, "127.0.0.1", r));
const port = server.address().port;

const profile = await mkdtemp(path.join(os.tmpdir(), "sf-cast-"));
const chrome = spawn("/usr/bin/google-chrome", [
  "--headless=new", `--user-data-dir=${profile}`, "--remote-debugging-port=0",
  "--no-sandbox", "--disable-dev-shm-usage", "--hide-scrollbars", "--mute-audio",
  "--window-size=1680,1080", "about:blank",
], { stdio: "ignore" });

let target;
for (let i = 0; i < 80 && !target; i++) {
  await new Promise((r) => setTimeout(r, 150));
  try {
    const dp = readFileSync(path.join(profile, "DevToolsActivePort"), "utf8").split("\n")[0].trim();
    target = (await (await fetch(`http://127.0.0.1:${dp}/json/list`)).json()).find((t) => t.type === "page");
  } catch {}
}
const ws = new WebSocket(target.webSocketDebuggerUrl);
await new Promise((r) => ws.addEventListener("open", r));
let id = 1; const waiting = new Map();
ws.addEventListener("message", (e) => { const m = JSON.parse(e.data); if (m.id && waiting.has(m.id)) { waiting.get(m.id)(m); waiting.delete(m.id); } });
const send = (method, params = {}) => new Promise((r) => { const i = id++; waiting.set(i, r); ws.send(JSON.stringify({ id: i, method, params })); });
const ev = async (expr) => { const r = await send("Runtime.evaluate", { expression: expr, awaitPromise: true, returnByValue: true }); if (r.result.exceptionDetails) throw new Error(r.result.exceptionDetails.exception?.description || r.result.exceptionDetails.text); return r.result.result.value; };

await send("Runtime.enable"); await send("Page.enable");
await send("Page.navigate", { url: `http://127.0.0.1:${port}/sheet.html` });
while (!(await ev("window.READY === true").catch(() => false))) await new Promise((r) => setTimeout(r, 150));

const saveImg = async (expr, relPath, artName = null) => {
  const dataUrl = await ev(expr);
  const full = path.join(EXP_DIR, relPath);
  await writeFile(full, Buffer.from(dataUrl.split(",")[1], "base64"));
  if (artName) await copyFile(full, path.join(ARTIFACT_DIR, artName));
  console.log("SAVED", relPath);
};

for (const cid of ["aras", "mira", "demir"]) {
  await saveImg(`window.renderTurnaround("${cid}")`, `characters/${cid}/references/${cid}_turnaround.png`, `cast_${cid}_turnaround.png`);
  await saveImg(`window.renderExpressions("${cid}")`, `characters/${cid}/expressions/${cid}_expressions.png`, `cast_${cid}_expressions.png`);
  await saveImg(`window.renderPoses("${cid}")`, `characters/${cid}/poses/${cid}_poses.png`, `cast_${cid}_poses.png`);
  await saveImg(`window.renderAnimReadiness("${cid}")`, `characters/${cid}/rig/${cid}_animation_readiness.png`, `cast_${cid}_anim.png`);
}
await saveImg(`window.renderLineup()`, `outputs/son_frekans_cast_lineup.png`, `son_frekans_cast_lineup.png`);

ws.close(); chrome.kill("SIGTERM"); server.close();
await new Promise((r) => setTimeout(r, 200));
await rm(profile, { recursive: true, force: true }).catch(() => {});
console.log("ALL CAST SHEETS DONE");

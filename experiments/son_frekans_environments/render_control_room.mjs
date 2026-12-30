import { spawn } from "node:child_process";
import { createServer } from "node:http";
import { readFile, writeFile, mkdtemp, rm, mkdir, copyFile } from "node:fs/promises";
import { readFileSync } from "node:fs";
import os from "node:os";
import path from "node:path";

const THREE_DIR = "/home/antigravity/bridge-test/node_modules/three";
const CARTOON_DIR = "/home/antigravity/Drael0/claude-animated-shorts/engine/look25d/runtime3d";
const CAST_DIR = "/home/antigravity/Drael0/claude-animated-shorts/experiments/son_frekans_cast";
const ENV_DIR = "/home/antigravity/Drael0/claude-animated-shorts/experiments/son_frekans_environments";
const OUT_DIR = `${ENV_DIR}/outputs/control_room`;
const ARTIFACT_DIR = "/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/d5fd637b-3fc3-4c3a-af3f-6adb15dfe6a6";

await mkdir(OUT_DIR, { recursive: true });
const CAMS = ["establishing_night", "desk_medium_aras", "reverse_angle_booth", "broadcast_live_mood"];
const W = 1080, H = 1920;

const types = { ".html": "text/html", ".js": "text/javascript", ".json": "application/json", ".png": "image/png" };
const roots = { "/cartoon/": CARTOON_DIR, "/three/": THREE_DIR, "/cast/": CAST_DIR, "/env/": ENV_DIR };

const server = createServer(async (req, res) => {
  try {
    const asked = decodeURIComponent(new URL(req.url, "http://x").pathname);
    const prefix = Object.keys(roots).find((p) => asked.startsWith(p));
    if (!prefix) throw 0;
    const body = await readFile(path.join(roots[prefix], asked.slice(prefix.length)));
    res.writeHead(200, { "content-type": types[path.extname(asked)] || "application/octet-stream" });
    res.end(body);
  } catch { res.writeHead(404); res.end(); }
});
await new Promise((r) => server.listen(0, "127.0.0.1", r));
const port = server.address().port;

const metrics = [];
for (const camId of CAMS) {
  const profile = await mkdtemp(path.join(os.tmpdir(), "sf-env-"));
  const chrome = spawn("/usr/bin/google-chrome", [
    "--headless=new", `--user-data-dir=${profile}`, "--remote-debugging-port=0",
    "--no-sandbox", "--disable-dev-shm-usage",
    "--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader",
    "--ignore-gpu-blocklist", "--hide-scrollbars", "--mute-audio",
    `--window-size=${W},${H}`, "about:blank",
  ], { stdio: "ignore" });

  let target;
  for (let i = 0; i < 90 && !target; i++) {
    await new Promise((r) => setTimeout(r, 150));
    try {
      const dp = readFileSync(path.join(profile, "DevToolsActivePort"), "utf8").split("\n")[0].trim();
      target = (await (await fetch(`http://127.0.0.1:${dp}/json/list`)).json()).find((t) => t.type === "page");
    } catch {}
  }
  const ws = new WebSocket(target.webSocketDebuggerUrl);
  await new Promise((r) => ws.addEventListener("open", r));
  let id = 1; const waiting = new Map();
  let pageErr = null;
  ws.addEventListener("message", (e) => {
    const m = JSON.parse(e.data);
    if (m.id && waiting.has(m.id)) { waiting.get(m.id)(m); waiting.delete(m.id); }
    else if (m.method === "Runtime.exceptionThrown") { pageErr = m.params.exceptionDetails.exception?.description || m.params.exceptionDetails.text; console.error("SCENE ERR:", pageErr); }
  });
  const send = (method, params = {}) => new Promise((r) => { const i = id++; waiting.set(i, r); ws.send(JSON.stringify({ id: i, method, params })); });
  const ev = async (expr) => { const r = await send("Runtime.evaluate", { expression: expr, awaitPromise: true, returnByValue: true }); if (r.result.exceptionDetails) throw new Error(r.result.exceptionDetails.exception?.description || r.result.exceptionDetails.text); return r.result.result.value; };

  await send("Runtime.enable"); await send("Page.enable");
  await send("Emulation.setDeviceMetricsOverride", { width: W, height: H, deviceScaleFactor: 1, mobile: false });
  const sceneUrl = `/env/shared/control_room_builder.js?cam=${encodeURIComponent(camId)}`;
  await send("Page.navigate", { url: `http://127.0.0.1:${port}/cartoon/page.html?scene=${encodeURIComponent(sceneUrl)}` });

  const tBoot = Date.now();
  while (!(await ev("window.READY === true").catch(() => false))) {
    await new Promise((r) => setTimeout(r, 200));
    if (pageErr || Date.now() - tBoot > 60000) throw new Error(`Boot failed for ${camId}: ${pageErr}`);
  }

  const t0 = Date.now();
  const dataUrl = await ev(`
    window.renderFrame(0).then(() => {
      const c = window.FRAME; const ctx = c.getContext('2d');
      const w = c.width, h = c.height;
      // Subtle static painterly grain & vignette (zero text/watermark!)
      const gc = document.createElement('canvas'); gc.width = 240; gc.height = 240;
      const g = gc.getContext('2d'); const img = g.createImageData(240, 240);
      let s = 1337; const r2 = () => { s = (s * 16807) % 2147483647; return (s - 1) / 2147483646; };
      for (let i = 0; i < img.data.length; i += 4) { const v = Math.floor(r2() * 255); img.data[i] = img.data[i+1] = img.data[i+2] = v; img.data[i+3] = 255; }
      g.putImageData(img, 0, 0);
      ctx.save(); ctx.globalAlpha = 0.030; ctx.globalCompositeOperation = 'overlay';
      for (let gx = 0; gx < w; gx += 240) for (let gy = 0; gy < h; gy += 240) ctx.drawImage(gc, gx, gy);
      ctx.restore();
      const vg = ctx.createRadialGradient(w * 0.50, h * 0.48, w * 0.25, w * 0.50, h * 0.50, h * 0.72);
      vg.addColorStop(0, 'rgba(0,0,0,0)'); vg.addColorStop(1, 'rgba(4,6,10,0.34)');
      ctx.fillStyle = vg; ctx.fillRect(0, 0, w, h);
      return c.toDataURL('image/png');
    })
  `);
  const dt = ((Date.now() - t0) / 1000).toFixed(2);
  const outPath = path.join(OUT_DIR, `${camId}.png`);
  const buf = Buffer.from(dataUrl.split(",")[1], "base64");
  await writeFile(outPath, buf);
  await copyFile(outPath, path.join(ARTIFACT_DIR, `cr_${camId}.png`));
  metrics.push({ cam: camId, seconds: Number(dt), kb: Number((buf.length / 1024).toFixed(1)) });
  console.log(`RENDERED ${camId}: ${W}x${H} PNG (${(buf.length / 1024).toFixed(1)} KB) in ${dt}s`);

  ws.close(); chrome.kill("SIGTERM");
  await new Promise((r) => setTimeout(r, 200));
  await rm(profile, { recursive: true, force: true }).catch(() => {});
}
server.close();
await writeFile(path.join(OUT_DIR, "render_metrics.json"), JSON.stringify(metrics, null, 2));
console.log("ALL 4 CONTROL ROOM VIEWS DONE");

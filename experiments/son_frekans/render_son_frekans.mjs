import { spawn } from "node:child_process";
import { createServer } from "node:http";
import { readFile, writeFile, mkdtemp, rm, mkdir, copyFile } from "node:fs/promises";
import { readFileSync } from "node:fs";
import os from "node:os";
import path from "node:path";

const THREE_DIR = "/home/antigravity/bridge-test/node_modules/three";
const CARTOON_DIR = "/home/antigravity/Drael0/claude-animated-shorts/engine/look25d/runtime3d";
const EXP_DIR = "/home/antigravity/Drael0/claude-animated-shorts/experiments/son_frekans";
const OUT_DIR = `${EXP_DIR}/outputs`;
const ARTIFACT_DIR = "/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/d5fd637b-3fc3-4c3a-af3f-6adb15dfe6a6";

await mkdir(OUT_DIR, { recursive: true });

const CONFIGS = [
  "config_A_interface.json",
  "config_B_scavengers.json",
  "config_C_angels_egg.json",
];

const types = {
  ".html": "text/html",
  ".js": "text/javascript",
  ".mjs": "text/javascript",
  ".json": "application/json",
  ".png": "image/png",
};
const roots = {
  "/cartoon/": CARTOON_DIR,
  "/three/": THREE_DIR,
  "/exp/": EXP_DIR,
};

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

const results = [];

for (const cfgFile of CONFIGS) {
  const cfg = JSON.parse(readFileSync(path.join(EXP_DIR, cfgFile), "utf-8"));
  const W = cfg.render.width, H = cfg.render.height;
  const profile = await mkdtemp(path.join(os.tmpdir(), "sf-render-"));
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
      const dport = readFileSync(path.join(profile, "DevToolsActivePort"), "utf8").split("\n")[0].trim();
      target = (await (await fetch(`http://127.0.0.1:${dport}/json/list`)).json()).find((t) => t.type === "page");
    } catch {}
  }
  if (!target) throw new Error(`Chrome failed to start for ${cfgFile}`);

  const ws = new WebSocket(target.webSocketDebuggerUrl);
  await new Promise((r) => ws.addEventListener("open", r));
  let id = 1; const waiting = new Map();
  let pageErr = null;
  ws.addEventListener("message", (e) => {
    const m = JSON.parse(e.data);
    if (m.id && waiting.has(m.id)) { waiting.get(m.id)(m); waiting.delete(m.id); }
    else if (m.method === "Runtime.exceptionThrown") {
      pageErr = m.params.exceptionDetails.exception?.description || m.params.exceptionDetails.text;
      console.error("SCENE ERROR:", pageErr);
    }
  });
  const send = (method, params = {}) => new Promise((r) => { const i = id++; waiting.set(i, r); ws.send(JSON.stringify({ id: i, method, params })); });
  const ev = async (expr) => { const r = await send("Runtime.evaluate", { expression: expr, awaitPromise: true, returnByValue: true }); if (r.result.exceptionDetails) throw new Error(r.result.exceptionDetails.exception?.description || r.result.exceptionDetails.text); return r.result.result.value; };

  await send("Runtime.enable");
  await send("Page.enable");
  await send("Emulation.setDeviceMetricsOverride", { width: W, height: H, deviceScaleFactor: 1, mobile: false });
  const sceneUrl = `/exp/son_frekans_scene.js?config=${encodeURIComponent(`/exp/${cfgFile}`)}`;
  await send("Page.navigate", { url: `http://127.0.0.1:${port}/cartoon/page.html?scene=${encodeURIComponent(sceneUrl)}` });

  const tBoot = Date.now();
  while (!(await ev("window.READY === true").catch(() => false))) {
    await new Promise((r) => setTimeout(r, 200));
    if (pageErr || Date.now() - tBoot > 60000) throw new Error(`Boot failed for ${cfgFile}: ${pageErr}`);
  }

  const t0 = Date.now();
  const dataUrl = await ev(`
    window.renderFrame(0).then(() => {
      const c = window.FRAME;
      const ctx = c.getContext('2d');
      const w = c.width, h = c.height;
      const AD = window.SF_CONFIG.art_direction;
      const P = window.SF_CONFIG.palette;

      // Subtle atmospheric dust motes floating inside the warm lamp pool
      let seed = 9001;
      const rnd = () => { seed = (seed * 16807) % 2147483647; return (seed - 1) / 2147483646; };
      if (AD.dust_mote_count > 0) {
        ctx.save();
        for (let i = 0; i < AD.dust_mote_count; i++) {
          const mx = w * (0.12 + rnd() * 0.44);
          const my = h * (0.36 + rnd() * 0.36);
          const mr = 1.6 + rnd() * 2.8;
          ctx.fillStyle = P.lamp_bulb;
          ctx.globalAlpha = 0.14 + rnd() * 0.22;
          ctx.beginPath();
          ctx.arc(mx, my, mr, 0, Math.PI * 2);
          ctx.fill();
        }
        ctx.restore();
      }

      // Subtle static painterly film grain (zero boiling!)
      if (AD.grain_opacity > 0) {
        const gc = document.createElement('canvas'); gc.width = 240; gc.height = 240;
        const g = gc.getContext('2d'); const img = g.createImageData(240, 240);
        let s2 = 1337; const r2 = () => { s2 = (s2 * 16807) % 2147483647; return (s2 - 1) / 2147483646; };
        for (let i = 0; i < img.data.length; i += 4) { const v = Math.floor(r2() * 255); img.data[i] = img.data[i+1] = img.data[i+2] = v; img.data[i+3] = 255; }
        g.putImageData(img, 0, 0);
        ctx.save(); ctx.globalAlpha = AD.grain_opacity; ctx.globalCompositeOperation = 'overlay';
        for (let gx = 0; gx < w; gx += 240) for (let gy = 0; gy < h; gy += 240) ctx.drawImage(gc, gx, gy);
        ctx.restore();
      }

      // Soft cinematic vignette framing the quiet control room (zero text/logo/watermark!)
      if (AD.vignette_strength > 0) {
        const vg = ctx.createRadialGradient(w * 0.48, h * 0.50, w * 0.22, w * 0.50, h * 0.50, h * 0.72);
        vg.addColorStop(0, 'rgba(0,0,0,0)');
        vg.addColorStop(1, 'rgba(4,6,10,' + AD.vignette_strength + ')');
        ctx.fillStyle = vg;
        ctx.fillRect(0, 0, w, h);
      }

      return c.toDataURL('image/png');
    })
  `);

  const dt = ((Date.now() - t0) / 1000).toFixed(2);
  const outPath = path.join(OUT_DIR, cfg.render.output_png);
  const buf = Buffer.from(dataUrl.split(",")[1], "base64");
  await writeFile(outPath, buf);
  await copyFile(outPath, path.join(ARTIFACT_DIR, cfg.render.output_png));
  console.log(`RENDERED ${cfg.experiment_id}: ${W}x${H} PNG (${(buf.length / 1024).toFixed(1)} KB) in ${dt}s`);
  results.push({ id: cfg.experiment_id, file: cfg.render.output_png, seconds: Number(dt), kb: Number((buf.length / 1024).toFixed(1)) });

  ws.close();
  chrome.kill("SIGTERM");
  await new Promise((r) => setTimeout(r, 200));
  await rm(profile, { recursive: true, force: true }).catch(() => {});
}

server.close();
await writeFile(path.join(OUT_DIR, "render_metrics.json"), JSON.stringify(results, null, 2));
console.log("ALL THREE RENDERED:", JSON.stringify(results));

import { spawn } from "node:child_process";
import fs from "node:fs";
import { setTimeout as sleep } from "node:timers/promises";

const HTML_URL = "file:///home/antigravity/bir-kat-yukari-ep4/episode4_v43_consistent.html";
const TIMELINE_PATH = "/home/antigravity/bir-kat-yukari-ep4/audio/timeline_ep4.json";
const timeline = JSON.parse(fs.readFileSync(TIMELINE_PATH, "utf-8"));
const FPS = timeline.fps;
const START = Number(process.argv[2] ?? 0);
const END = Number(process.argv[3] ?? timeline.total_frames);
const OUT_MP4 = process.argv[4];
const PORT = Number(process.argv[5] ?? 9411);

if (!OUT_MP4) throw new Error("Usage: node render_ep4_1080p_chunk.mjs <start> <end> <out_mp4> <port>");

const chrome = spawn("/usr/bin/google-chrome", [
  "--headless=new", "--disable-gpu", "--no-sandbox", "--disable-dev-shm-usage",
  "--allow-file-access-from-files",
  `--remote-debugging-port=${PORT}`, "--window-size=1080,1920", HTML_URL,
], { stdio: "ignore" });

async function getWsUrl() {
  for (let i = 0; i < 40; i++) {
    try {
      const res = await fetch(`http://127.0.0.1:${PORT}/json`);
      const tabs = await res.json();
      const page = tabs.find((t) => t.type === "page" && t.url.includes("episode4_v43_consistent.html"));
      if (page?.webSocketDebuggerUrl) return page.webSocketDebuggerUrl;
    } catch {}
    await sleep(150);
  }
  throw new Error("Chrome CDP endpoint did not start in time");
}

const ws = new WebSocket(await getWsUrl());
await new Promise((res, rej) => { ws.onopen = res; ws.onerror = rej; });
let msgId = 0; const pending = new Map();
ws.onmessage = (ev) => {
  const d = JSON.parse(ev.data);
  if (d.id && pending.has(d.id)) {
    const p = pending.get(d.id);
    pending.delete(d.id);
    d.error ? p.rej(d.error) : p.res(d.result);
  }
};
const evalJs = (expr) => new Promise((res, rej) => {
  const i = ++msgId;
  pending.set(i, { res, rej });
  ws.send(JSON.stringify({ id: i, method: "Runtime.evaluate", params: { expression: expr, awaitPromise: true, returnByValue: true } }));
});

for (let i = 0; i < 30; i++) {
  const r = await evalJs("typeof window.setTimeline === 'function'");
  if (r.result?.value) break;
  await sleep(100);
}

const setupRes = await evalJs(`(() => {
  const cv = document.getElementById('c');
  cv.width = 1080;
  cv.height = 1920;
  cv.style.width = '1080px';
  cv.style.height = '1920px';
  window.setTimeline(${JSON.stringify(timeline)});
  return { w: cv.width, h: cv.height };
})()`);
console.log("SETUP:", JSON.stringify(setupRes.result?.value), `frames ${START}..${END - 1}`);
if (!setupRes.result?.value || setupRes.result.value.w !== 1080) throw new Error("Setup failed");

const t0 = Date.now();
const ff = spawn("ffmpeg", [
  "-y", "-f", "image2pipe", "-vcodec", "mjpeg", "-r", String(FPS), "-i", "-",
  "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "23", "-preset", "medium", "-tune", "animation",
  OUT_MP4,
], { stdio: ["pipe", "ignore", "pipe"] });
let ffErr = "";
ff.stderr.on("data", (d) => { ffErr += d.toString(); });

const total = END - START;
for (let f = START; f < END; f++) {
  const r = await evalJs(`
    (() => {
      const cv = document.getElementById('c');
      const cx = cv.getContext('2d');
      cx.setTransform(2, 0, 0, 2, 0, 0);
      window.renderFrame(${f});
      return cv.toDataURL('image/jpeg', 0.94);
    })()
  `);
  if (!ff.stdin.write(Buffer.from(r.result.value.slice(23), "base64"))) {
    await new Promise((res) => ff.stdin.once("drain", res));
  }
  const done = f - START + 1;
  if (done === 1 || done % 450 === 0 || f === END - 1) {
    console.log(`frame ${done}/${total} (abs ${f}) ${((Date.now() - t0) / 1000).toFixed(1)}s`);
  }
}
ff.stdin.end();
await new Promise((res, rej) => ff.on("close", (code) => code === 0 ? res() : rej(new Error(`ffmpeg exited ${code}: ${ffErr.slice(-400)}`))));
console.log(`DONE ${OUT_MP4} in ${((Date.now() - t0) / 1000).toFixed(1)}s (${(fs.statSync(OUT_MP4).size / 1024 / 1024).toFixed(2)} MB)`);
ws.close();
chrome.kill("SIGTERM");

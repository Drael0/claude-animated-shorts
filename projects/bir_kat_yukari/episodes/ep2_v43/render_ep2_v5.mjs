import { spawn } from "node:child_process";
import fs from "node:fs";
import { setTimeout as sleep } from "node:timers/promises";

const HTML_URL = "file:///home/antigravity/bir-kat-yukari-ep2-v5/episode2_v5.html";
const TIMELINE_PATH = "/home/antigravity/bir-kat-yukari-ep2-v5/audio/timeline_ep2_v5.json";
const AUDIO_MIX = "/home/antigravity/bir-kat-yukari-ep2-v5/audio/ep2_v5_audio_mix.wav";
const ARTIFACT_DIR = "/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/d5fd637b-3fc3-4c3a-af3f-6adb15dfe6a6";
const OUT_MP4 = `${ARTIFACT_DIR}/bir_kat_yukari_ep2_v5_FINAL_85s.mp4`;
const SPOT_DIR = `${ARTIFACT_DIR}/scratch/ep2v5/spots`;
const PORT = 9395;
const mode = process.argv[2] || "full";

const timeline = JSON.parse(fs.readFileSync(TIMELINE_PATH, "utf-8"));
const FPS = timeline.fps;
const FRAMES = timeline.total_frames;

const chrome = spawn("/usr/bin/google-chrome", [
  "--headless=new", "--disable-gpu", "--no-sandbox", "--disable-dev-shm-usage",
  `--remote-debugging-port=${PORT}`, "--window-size=540,960", HTML_URL,
], { stdio: "ignore" });

async function getWsUrl() {
  for (let i = 0; i < 40; i++) {
    try {
      const res = await fetch(`http://127.0.0.1:${PORT}/json`);
      const tabs = await res.json();
      const page = tabs.find((t) => t.type === "page" && t.url.includes("episode2_v5.html"));
      if (page?.webSocketDebuggerUrl) return page.webSocketDebuggerUrl;
    } catch {}
    await sleep(150);
  }
  throw new Error("Chrome CDP endpoint did not start in time");
}

const wsUrl = await getWsUrl();
const ws = new WebSocket(wsUrl);
await new Promise((res, rej) => { ws.onopen = res; ws.onerror = rej; });
let msgId = 0;
const pending = new Map();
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
  ws.send(JSON.stringify({ id: i, method: "Runtime.evaluate", params: { expression: expr, returnByValue: true } }));
});

for (let i = 0; i < 30; i++) {
  const r = await evalJs("typeof window.setTimeline === 'function'");
  if (r.result?.value) break;
  await sleep(100);
}
await evalJs(`window.setTimeline(${JSON.stringify(timeline)}); true;`);

if (mode === "spot") {
  fs.mkdirSync(SPOT_DIR, { recursive: true });
  const spots = [
    [40,   "01_hook_glass.jpg"],
    [165,  "02_bedroom_wake.jpg"],
    [635,  "03_glass_figure.jpg"],
    [1168, "04_caretaker_talk.jpg"],
    [1540, "05_basement_storage.jpg"],
    [1760, "06_vintage_sepia.jpg"],
    [2110, "07_handwritten_note.jpg"],
    [2510, "08_final_tomorrow_phone.jpg"],
  ];
  for (const [f, name] of spots) {
    const r = await evalJs(`window.renderFrame(${f}); document.getElementById('c').toDataURL('image/jpeg', 0.92);`);
    fs.writeFileSync(`${SPOT_DIR}/${name}`, Buffer.from(r.result.value.slice(23), "base64"));
    console.log("saved", name);
  }
  ws.close();
  chrome.kill("SIGTERM");
  process.exit(0);
}

const t0 = Date.now();
const ff = spawn("ffmpeg", [
  "-y", "-f", "image2pipe", "-vcodec", "mjpeg", "-r", String(FPS), "-i", "-",
  "-i", AUDIO_MIX, "-map", "0:v:0", "-map", "1:a:0",
  "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "19", "-preset", "fast",
  "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-shortest", OUT_MP4,
], { stdio: ["pipe", "ignore", "pipe"] });
let ffErr = "";
ff.stderr.on("data", (d) => { ffErr += d.toString(); });
for (let f = 0; f < FRAMES; f++) {
  const r = await evalJs(`window.renderFrame(${f}); document.getElementById('c').toDataURL('image/jpeg', 0.90);`);
  if (!ff.stdin.write(Buffer.from(r.result.value.slice(23), "base64"))) {
    await new Promise((res) => ff.stdin.once("drain", res));
  }
  if (f % 450 === 0 || f === FRAMES - 1) {
    console.log(`frame ${f + 1}/${FRAMES} (${((Date.now() - t0) / 1000).toFixed(1)}s)`);
  }
}
ff.stdin.end();
await new Promise((res, rej) => ff.on("close", (code) => code === 0 ? res() : rej(new Error(`ffmpeg exited ${code}: ${ffErr.slice(-400)}`))));
console.log(`DONE ${OUT_MP4} in ${((Date.now() - t0) / 1000).toFixed(1)}s (${(fs.statSync(OUT_MP4).size / 1024 / 1024).toFixed(2)} MB)`);
ws.close();
chrome.kill("SIGTERM");

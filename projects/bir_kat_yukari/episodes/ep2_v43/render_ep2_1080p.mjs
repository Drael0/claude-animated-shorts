import { spawn } from "node:child_process";
import fs from "node:fs";
import { setTimeout as sleep } from "node:timers/promises";

const HTML_URL = "file:///home/antigravity/bir-kat-yukari-ep2-v5/episode2_v43_consistent.html";
const TIMELINE_PATH = "/home/antigravity/bir-kat-yukari-ep2-v5/audio/timeline_ep2_v5.json";
const AUDIO_MIX = "/home/antigravity/bir-kat-yukari-ep2-v5/audio/ep2_v5_audio_mix.wav";
const ARTIFACT_DIR = "/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/d5fd637b-3fc3-4c3a-af3f-6adb15dfe6a6";
const OUT_MP4 = `${ARTIFACT_DIR}/bir_kat_yukari_ep2_v43_FINAL_1080p_crf23.mp4`;
const PORT = 9405;

const timeline = JSON.parse(fs.readFileSync(TIMELINE_PATH, "utf-8"));
const FPS = timeline.fps;
const FRAMES = timeline.total_frames;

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
      const page = tabs.find((t) => t.type === "page" && t.url.includes("episode2_v43_consistent.html"));
      if (page?.webSocketDebuggerUrl) return page.webSocketDebuggerUrl;
    } catch {}
    await sleep(150);
  }
  throw new Error("Chrome CDP endpoint did not start in time");
}

const wsUrl = await getWsUrl();
const ws = new WebSocket(wsUrl);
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

// Preload locked Episode 1 2x master photo before frame 0!
await evalJs(`new Promise((res) => {
  window._ep1PhotoImg = new Image();
  window._ep1PhotoImg.onload = () => res(true);
  window._ep1PhotoImg.onerror = () => res(false);
  window._ep1PhotoImg.src = './locked_ep1_photo.png';
})`);
const loaded = await evalJs("window._ep1PhotoImg.complete && window._ep1PhotoImg.naturalWidth > 0");
console.log("LOCKED EP1 PHOTO LOADED:", loaded.result?.value);
if (!loaded.result?.value) {
  throw new Error("Failed to load locked_ep1_photo.png");
}

// Configure native 2x vector canvas (1080x1920)
const setupRes = await evalJs(`(() => {
  const cv = document.getElementById('c');
  cv.width = 1080;
  cv.height = 1920;
  cv.style.width = '1080px';
  cv.style.height = '1920px';
  window.setTimeline(${JSON.stringify(timeline)});
  return { w: cv.width, h: cv.height, frames: ${FRAMES} };
})()`);
console.log("SETUP:", JSON.stringify(setupRes.result?.value));
if (!setupRes.result?.value || setupRes.result.value.w !== 1080 || setupRes.result.value.h !== 1920) {
  throw new Error("Failed to configure 1080x1920 canvas: " + JSON.stringify(setupRes));
}

const t0 = Date.now();
const ff = spawn("ffmpeg", [
  "-y", "-f", "image2pipe", "-vcodec", "mjpeg", "-r", String(FPS), "-i", "-",
  "-i", AUDIO_MIX, "-map", "0:v:0", "-map", "1:a:0",
  "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "23", "-preset", "medium", "-tune", "animation",
  "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-shortest", OUT_MP4,
], { stdio: ["pipe", "ignore", "pipe"] });
let ffErr = "";
ff.stderr.on("data", (d) => { ffErr += d.toString(); });

for (let f = 0; f < FRAMES; f++) {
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
  if (f % 450 === 0 || f === FRAMES - 1) {
    console.log(`frame ${f + 1}/${FRAMES} (${((Date.now() - t0) / 1000).toFixed(1)}s)`);
  }
}
ff.stdin.end();
await new Promise((res, rej) => ff.on("close", (code) => code === 0 ? res() : rej(new Error(`ffmpeg exited ${code}: ${ffErr.slice(-400)}`))));
console.log(`DONE ${OUT_MP4} in ${((Date.now() - t0) / 1000).toFixed(1)}s (${(fs.statSync(OUT_MP4).size / 1024 / 1024).toFixed(2)} MB)`);
ws.close();
chrome.kill("SIGTERM");

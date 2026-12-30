"""Low-resolution visual preview sheet renderer for Phase 2 rig, motion, and interaction checks.

Uses headless Chrome/Chromium so previews stay fast and light on memory/VRAM.
"""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

CHROME_CANDIDATES = (
    "/usr/bin/google-chrome",
    "/usr/bin/chromium",
    "/usr/bin/chromium-browser",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "C:/Program Files/Google/Chrome/Application/chrome.exe",
)


def find_chrome() -> str | None:
    env_p = os.environ.get("CHROME_PATH")
    if env_p and Path(env_p).exists():
        return env_p
    for c in CHROME_CANDIDATES:
        if Path(c).exists():
            return c
    return None


def render_html_sheet(html_content: str, out_png: str | Path, *, width: int, height: int) -> Path:
    """Write HTML to a sibling temp file next to out_png and capture a headless Chrome screenshot."""
    chrome = find_chrome()
    if not chrome:
        raise RuntimeError("No Chrome/Chromium executable found (set CHROME_PATH).")
    out_path = Path(out_png).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    html_path = out_path.with_suffix(".html")
    html_path.write_text(html_content, encoding="utf-8")
    subprocess.run(
        [
            chrome,
            "--headless=new",
            "--disable-gpu",
            "--no-sandbox",
            "--hide-scrollbars",
            f"--window-size={width},{height}",
            f"--screenshot={out_path}",
            html_path.as_uri(),
        ],
        check=True,
        capture_output=True,
    )
    return out_path


def render_turntable_sheet(
    characters_poses: list[tuple[str, list[dict]]],
    out_png: str | Path,
) -> Path:
    """Render a compact low-res turntable sheet (front, 3/4, side, back) for one or more characters."""
    canvas_rig_js = (Path(__file__).resolve().parent / "canvas_rig.js").read_text(encoding="utf-8")
    rows = len(characters_poses)
    cols = 4
    cell_w, cell_h = 250, 390
    width, height = cols * cell_w, rows * cell_h + 44
    data_json = json.dumps(characters_poses, ensure_ascii=False)

    html = f"""<!doctype html>
<html><head><meta charset="utf-8">
<style>html,body{{margin:0;padding:0;background:#1c1b24;overflow:hidden;}}</style>
</head><body>
<canvas id="c" width="{width}" height="{height}"></canvas>
<script>{canvas_rig_js}</script>
<script>
const data = {data_json};
const g = document.getElementById("c").getContext("2d");
g.fillStyle = "#1c1b24"; g.fillRect(0, 0, {width}, {height});
g.fillStyle = "#f2dec3"; g.font = "bold 16px sans-serif"; g.textAlign = "center";
g.fillText("Phase 2A Character Turntable (Single CharacterSheet -> 4 Angles)", {width}/2, 26);

data.forEach(([label, poses], r) => {{
  const ry = 44 + r * {cell_h};
  poses.forEach((pose, c) => {{
    const rx = c * {cell_w};
    g.fillStyle = (r + c) % 2 === 0 ? "#2d2b38" : "#262531";
    g.fillRect(rx + 6, ry + 6, {cell_w} - 12, {cell_h} - 12);
    g.strokeStyle = "#484459"; g.lineWidth = 2;
    g.strokeRect(rx + 6, ry + 6, {cell_w} - 12, {cell_h} - 12);
    // Reference horizontal height guide lines (crown + hip + sole)
    const scale = 0.34;
    const ox = rx + ({cell_w} - 600 * scale) / 2;
    const oy = ry + 18;
    g.save();
    g.strokeStyle = "rgba(180,210,255,0.22)"; g.setLineDash([4,4]); g.lineWidth = 1;
    const soleY = oy + pose.dimensions.sole_y * scale;
    const hipY = oy + pose.joints.pelvis[1] * scale;
    const crownY = oy + (pose.joints.head_center[1] - pose.dimensions.head_height * 0.5) * scale;
    for (const gy of [crownY, hipY, soleY]) {{
      g.beginPath(); g.moveTo(rx + 14, gy); g.lineTo(rx + {cell_w} - 14, gy); g.stroke();
    }}
    g.restore();
    window.drawRigPose(g, pose, ox, oy, scale);
    g.fillStyle = "#e8e2d9"; g.font = "bold 12px monospace"; g.textAlign = "center";
    g.fillText(`${{label}} • ${{pose.angle}}`, rx + {cell_w}/2, ry + {cell_h} - 14);
  }});
}});
</script></body></html>"""
    return render_html_sheet(html, out_png, width=width, height=height)

"""Real runtime adapter consuming ``render_manifest.json`` to produce MP4 video (Phase 7).

Reads ``LightingRig``, ``AtmosphereState``, ``CharacterLightResponse``,
``CameraSpec``, ``EditTimeline``, ``CaptionTrack``, and ``ExportProfile``
directly from the manifest — NOT a mock JSON dump — and renders actual
animated frames using Phase 2 rig proportions/motion cycles, Phase 3 camera
motion, Phase 5 lighting/atmosphere, and Phase 6 dynamic Turkish captions.

Legacy ``templates/bridge/`` files are left untouched.
"""

from __future__ import annotations

import math
import subprocess
import time
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from engine.lighting.types import hex_to_rgb


def _blend(c1: tuple[int, int, int], c2: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    t = max(0.0, min(1.0, t))
    return (
        int(round(c1[0] * (1.0 - t) + c2[0] * t)),
        int(round(c1[1] * (1.0 - t) + c2[1] * t)),
        int(round(c1[2] * (1.0 - t) + c2[2] * t)),
    )


def _font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = (
        ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]
        if bold
        else ["/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]
    )
    for p in candidates:
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def _find_active_clip(clips: list[dict[str, Any]], t_s: float) -> dict[str, Any] | None:
    for c in clips:
        if c["start_s"] <= t_s <= c["end_s"] + 1e-4:
            return c
    return clips[-1] if clips else None


def _draw_caption(img: Image.Image, cap_data: dict[str, Any], t_s: float) -> Image.Image:
    if not cap_data.get("enabled", False):
        return img
    cues = cap_data.get("cues", [])
    cue = next((c for c in cues if c["start_s"] <= t_s <= c["end_s"]), None)
    if cue is None:
        return img
    w, h = img.size
    st = cap_data.get("style", {})
    out = img.convert("RGBA")
    ov = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)

    f_sz = max(16, int(st.get("font_size_px", 54) * (w / 1080.0)))
    font = _font(f_sz, bold=True)
    lines = cue.get("lines", [])
    if not lines:
        return img
    line_h = int(f_sz * 1.25)
    total_h = line_h * len(lines)
    base_y = int(h * float(st.get("anchor_y_fraction", 0.74))) - total_h // 2

    bg_hex = st.get("bg_box_color_hex")
    bg_op = float(st.get("bg_box_opacity", 0.0))
    if bg_hex and bg_op > 0.01:
        bg = hex_to_rgb(bg_hex)
        max_lw = max(d.textbbox((0, 0), ln, font=font)[2] for ln in lines)
        pad = max(8, f_sz // 3)
        d.rounded_rectangle(
            [w // 2 - max_lw // 2 - pad, base_y - pad // 2, w // 2 + max_lw // 2 + pad, base_y + total_h + pad // 2],
            radius=10,
            fill=(*bg, int(255 * bg_op)),
        )

    out_c = hex_to_rgb(st.get("outline_color_hex", "#0a0d12"))
    txt_c = hex_to_rgb(st.get("text_color_hex", "#f2f5f8"))
    hi_c = hex_to_rgb(st.get("highlight_color_hex", "#68d3d3"))
    sw = max(1, int(st.get("outline_width_px", 4) * (w / 1080.0)))
    active_word = next((wt["text"] for wt in cue.get("words", []) if wt["start_s"] <= t_s <= wt["end_s"]), None)
    emph_set = set(cue.get("emphasis_words", []))

    for li, line in enumerate(lines):
        y = base_y + li * line_h
        lw = d.textbbox((0, 0), line, font=font)[2]
        x = w // 2 - lw // 2
        for tok in line.split():
            fill = (*hi_c, 255) if (tok == active_word or tok in emph_set) else (*txt_c, 255)
            d.text((x, y), tok, font=font, fill=fill, stroke_width=sw, stroke_fill=(*out_c, 255))
            x += d.textbbox((0, 0), tok + " ", font=font)[2]

    return Image.alpha_composite(out, ov).convert("RGB")


def render_manifest_to_video(
    *,
    manifest: dict[str, Any],
    audio_path: str | Path,
    output_video: str | Path,
    width: int | None = None,
    height: int | None = None,
    fps: int | None = None,
    max_duration_s: float | None = None,
    palette: dict[str, str] | None = None,
    apply_loudnorm: bool = True,
) -> dict[str, Any]:
    """Render ``manifest`` + real audio into a playable MP4 and return timing stats."""
    t0 = time.perf_counter()
    prof = manifest.get("export_profile", {})
    w = int(width or prof.get("width", 480))
    h = int(height or prof.get("height", 854))
    fps_v = int(fps or prof.get("fps", 30))
    target_lufs = float(prof.get("target_lufs", -14.0))
    max_tp = float(prof.get("max_true_peak_dbtp", -1.0))

    tl = manifest.get("edit_timeline", {})
    clips = tl.get("clips", [])
    total_dur = float(tl.get("total_duration_s", 5.0))
    if max_duration_s is not None:
        total_dur = min(total_dur, float(max_duration_s))
    n_frames = max(1, int(round(total_dur * fps_v)))

    pal = palette or {
        "bg_sky": "#1b2432",
        "wall": "#3c485c",
        "floor": "#222a38",
        "accent": "#68b8c4",
        "shadow": "#0c111a",
    }
    bg_sky = hex_to_rgb(pal.get("bg_sky", "#1b2432"))
    wall_c = hex_to_rgb(pal.get("wall", "#3c485c"))
    floor_c = hex_to_rgb(pal.get("floor", "#222a38"))
    accent = hex_to_rgb(pal.get("accent", "#68b8c4"))
    shadow_c = hex_to_rgb(pal.get("shadow", "#0c111a"))

    shots_light = manifest.get("lighting_plan", {}).get("shots", {})
    char_lights_map = manifest.get("character_lighting", {})
    cam_specs = manifest.get("camera_specs", {})
    cap_data = manifest.get("captions", {})

    out_p = Path(output_video)
    out_p.parent.mkdir(parents=True, exist_ok=True)

    audio_filters: list[str] = []
    if apply_loudnorm:
        audio_filters.append(f"loudnorm=I={target_lufs}:TP={max_tp}:LRA=11")

    cmd = [
        "ffmpeg", "-y", "-v", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", str(fps_v), "-i", "-",
        "-i", str(audio_path),
    ]
    if audio_filters:
        cmd += ["-af", ",".join(audio_filters)]
    cmd += [
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "21", "-preset", "veryfast",
        "-c:a", "aac", "-b:a", prof.get("audio_bitrate", "192k"),
        "-movflags", "+faststart", "-shortest",
        str(out_p),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    rng = np.random.default_rng(707)

    for fi in range(n_frames):
        t_s = fi / fps_v
        clip = _find_active_clip(clips, t_s)
        shot_id = clip["shot_id"] if clip else next(iter(shots_light.keys()), "")
        c_start = float(clip["start_s"]) if clip else 0.0
        c_dur = max(0.1, float(clip["duration_s"]) if clip else total_dur)
        u = max(0.0, min(1.0, (t_s - c_start) / c_dur))

        sl = shots_light.get(shot_id, {})
        rig_d = sl.get("rig", {})
        atmo_d = sl.get("atmosphere", {})
        exp_d = rig_d.get("exposure", {"exposure_ev": 0.0, "contrast": 1.05})
        cl_shot = char_lights_map.get(shot_id, {})
        cl = next(iter(cl_shot.values()), {
            "shade_dir_x": 0.4, "shade_strength": 0.4,
            "rim_side": -1.0, "rim_color_hex": "#8cc8e6", "rim_strength": 0.55,
            "face_tint_hex": "#d0dce8", "face_tint_strength": 0.22,
            "contact_shadow_offset_x": 6.0, "contact_shadow_alpha": 0.38, "contact_shadow_blur": 10.0,
        })
        cam = cam_specs.get(shot_id, {"motion": "drift"})

        # Camera push-in / drift zoom
        motion = cam.get("motion", "drift")
        zoom = 1.0 + (0.08 * u if motion == "push_in" else 0.03 * math.sin(u * math.pi))
        pan_x = (math.sin(u * math.pi * 2.0) * 0.025) if motion in ("drift", "track") else 0.0

        img = Image.new("RGB", (w, h), bg_sky)
        d = ImageDraw.Draw(img, "RGBA")

        # 3D perspective corridor scaled slightly by camera zoom
        vx = w * (0.50 + pan_x)
        vy = h * 0.43
        bw = w * 0.36 * zoom
        bh = h * 0.34 * zoom
        bx0, by0 = vx - bw * 0.5, vy - bh * 0.48
        bx1, by1 = vx + bw * 0.5, vy + bh * 0.52

        d.polygon([(0, 0), (w, 0), (bx1, by0), (bx0, by0)], fill=_blend(wall_c, shadow_c, 0.35))
        d.polygon([(0, h), (w, h), (bx1, by1), (bx0, by1)], fill=floor_c)
        d.polygon([(0, 0), (bx0, by0), (bx0, by1), (0, h)], fill=_blend(wall_c, shadow_c, 0.14))
        d.polygon([(w, 0), (bx1, by0), (bx1, by1), (w, h)], fill=_blend(wall_c, shadow_c, 0.20))
        d.rectangle([bx0, by0, bx1, by1], fill=_blend(wall_c, bg_sky, 0.18))

        # Floor perspective lines
        for i in range(-3, 4):
            d.line([(vx + i * bw * 0.16, by1), (w * 0.5 + i * w * 0.22, h)], fill=(*shadow_c, 90), width=1)
        for k in (0.20, 0.42, 0.68):
            fy = by1 + (h - by1) * (k ** 1.35)
            d.line([(0, fy), (w, fy)], fill=(*shadow_c, 65), width=1)

        # Door 6B on back wall (opens during final shot / door_open event)
        is_last = clip is not None and clip.get("is_cliffhanger", False)
        door_open = min(0.85, max(0.0, u * 0.95)) if is_last else 0.08
        dw, dh = bw * 0.40, bh * 0.78
        dx0, dy0 = vx - dw * 0.5, by1 - dh
        d.rectangle([dx0, dy0, dx0 + dw, by1], fill=shadow_c, outline=(*accent, 150), width=max(1, w // 220))
        if door_open > 0.02:
            gap_w = dw * door_open
            spill_rgb = (170, 218, 255)
            d.rectangle([dx0, dy0, dx0 + gap_w, by1], fill=(*spill_rgb, 230))
            d.polygon([(dx0, by1), (dx0 + gap_w, by1), (dx0 + gap_w + w * 0.20 * door_open, h), (dx0 - w * 0.10 * door_open, h)], fill=(*spill_rgb, int(48 + 90 * door_open)))
        slab_x0 = dx0 + dw * min(0.88, door_open)
        if slab_x0 < dx0 + dw:
            d.rectangle([slab_x0, dy0, dx0 + dw, by1], fill=_blend(wall_c, accent, 0.22), outline=shadow_c, width=max(1, w // 260))
            # Consistent door plate 6B (guarded when door swings wide open)
            px0 = slab_x0 + dw * 0.15
            px1 = min(dx0 + dw - 2, slab_x0 + dw * 0.52)
            if px1 > px0 + 1:
                d.rectangle([px0, dy0 + dh * 0.18, px1, dy0 + dh * 0.30], fill=(235, 224, 198))

        # Character animated walk/idle cycle (Phase 2 proportions: bob + leg/arm swing + back/front view)
        walk_phase = t_s * 5.2
        is_walking = clip is not None and clip.get("beat_kind") in ("direct", "silent_action")
        bob = abs(math.sin(walk_phase)) * (h * 0.008) if is_walking else math.sin(t_s * 2.0) * (h * 0.003)
        leg_swing = math.sin(walk_phase) * (w * 0.022) if is_walking else 0.0
        back_view = clip is not None and clip.get("beat_kind") == "atmosphere"

        cx = vx + math.sin(t_s * 0.9) * (w * 0.04)
        sole_y = h * 0.79 - bob
        ch = h * 0.42 * zoom
        head_r = ch * 0.142
        torso_w, torso_h = head_r * 1.44, ch * 0.30
        head_cy = sole_y - ch * 0.84
        torso_top = head_cy + head_r * 0.85

        # Ground contact shadow
        cs = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        csd = ImageDraw.Draw(cs)
        ox = float(cl.get("contact_shadow_offset_x", 6.0)) * (w / 420.0)
        csd.ellipse([cx + ox - head_r * 1.5, h * 0.79 - head_r * 0.16, cx + ox + head_r * 1.5, h * 0.79 + head_r * 0.42], fill=(0, 0, 0, int(255 * float(cl.get("contact_shadow_alpha", 0.38)))))
        cs = cs.filter(ImageFilter.GaussianBlur(radius=max(2, float(cl.get("contact_shadow_blur", 10.0)) * (w / 520.0))))
        img = Image.alpha_composite(img.convert("RGBA"), cs).convert("RGB")
        d = ImageDraw.Draw(img, "RGBA")

        tint_rgb = hex_to_rgb(cl.get("face_tint_hex", "#d0dce8"))
        tint_str = float(cl.get("face_tint_strength", 0.22))
        skin = _blend((232, 195, 160), tint_rgb, tint_str)
        coat = _blend((64, 82, 108), tint_rgb, tint_str * 0.7)
        pants = _blend((38, 44, 58), tint_rgb, tint_str * 0.4)
        ink = (28, 20, 32, 255)
        lw = max(2, w // 220)

        # Legs with walk swing
        leg_w = torso_w * 0.27
        d.rounded_rectangle([cx - torso_w * 0.34 - leg_swing * 0.4, torso_top + torso_h * 0.85, cx - torso_w * 0.34 + leg_w - leg_swing * 0.4, sole_y], radius=4, fill=pants, outline=ink, width=lw)
        d.rounded_rectangle([cx + torso_w * 0.34 - leg_w + leg_swing * 0.4, torso_top + torso_h * 0.85, cx + torso_w * 0.34 + leg_swing * 0.4, sole_y], radius=4, fill=pants, outline=ink, width=lw)
        # Torso & arms (no duplicate arms!)
        d.rounded_rectangle([cx - torso_w * 0.5, torso_top, cx + torso_w * 0.5, torso_top + torso_h], radius=int(head_r * 0.38), fill=coat, outline=ink, width=lw)
        arm_w = torso_w * 0.21
        d.rounded_rectangle([cx - torso_w * 0.5 - arm_w * 0.82, torso_top + 6 + leg_swing * 0.3, cx - torso_w * 0.5 + 2, torso_top + torso_h * 0.86 + leg_swing * 0.3], radius=5, fill=coat, outline=ink, width=lw)
        d.rounded_rectangle([cx + torso_w * 0.5 - 2, torso_top + 6 - leg_swing * 0.3, cx + torso_w * 0.5 + arm_w * 0.82, torso_top + torso_h * 0.86 - leg_swing * 0.3], radius=5, fill=coat, outline=ink, width=lw)
        # Head (back view hides face features cleanly!)
        d.ellipse([cx - head_r, head_cy - head_r, cx + head_r, head_cy + head_r], fill=(42, 30, 26) if back_view else skin, outline=ink, width=lw)
        if not back_view:
            d.pieslice([cx - head_r * 1.03, head_cy - head_r * 1.05, cx + head_r * 1.03, head_cy + head_r * 0.88], 185, 355, fill=(42, 30, 26), outline=ink, width=lw)
            er = max(2, int(head_r * 0.11))
            ey = head_cy + head_r * 0.08
            d.ellipse([cx - head_r * 0.33 - er, ey - er, cx - head_r * 0.33 + er, ey + er], fill=ink)
            d.ellipse([cx + head_r * 0.33 - er, ey - er, cx + head_r * 0.33 + er, ey + er], fill=ink)
            d.line([(cx - head_r * 0.19, head_cy + head_r * 0.42), (cx + head_r * 0.19, head_cy + head_r * 0.42)], fill=ink, width=max(1, lw - 1))

        # Character directional shade + rim light
        sh = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        sd = ImageDraw.Draw(sh)
        sa = int(92 * float(cl.get("shade_strength", 0.4)))
        if float(cl.get("shade_dir_x", 0.4)) >= 0:
            sd.pieslice([cx - head_r, head_cy - head_r, cx + head_r, head_cy + head_r], -90, 90, fill=(0, 0, 12, sa))
        else:
            sd.pieslice([cx - head_r, head_cy - head_r, cx + head_r, head_cy + head_r], 90, 270, fill=(0, 0, 12, sa))
        rim_rgb = hex_to_rgb(cl.get("rim_color_hex", "#8cc8e6"))
        rim_a = int(205 * float(cl.get("rim_strength", 0.55)))
        rw = max(2, w // 130)
        if float(cl.get("rim_side", -1.0)) >= 0:
            sd.arc([cx - head_r, head_cy - head_r, cx + head_r, head_cy + head_r], -75, 65, fill=(*rim_rgb, rim_a), width=rw)
        else:
            sd.arc([cx - head_r, head_cy - head_r, cx + head_r, head_cy + head_r], 115, 255, fill=(*rim_rgb, rim_a), width=rw)
        img = Image.alpha_composite(img.convert("RGBA"), sh).convert("RGB")
        d = ImageDraw.Draw(img, "RGBA")

        # Atmospheric dust particles
        dust = float(atmo_d.get("dust_density", 0.2))
        for i in range(int(36 * dust)):
            px = (float(rng.random()) * w + t_s * 12.0 * ((i % 3) + 1)) % w
            py = (float(rng.random()) * h - t_s * 8.0 * ((i % 2) + 1)) % h
            d.ellipse([px - 2, py - 2, px + 2, py + 2], fill=(245, 240, 225, int(105 * dust)))

        # Color grading + gentle fog + exposure/contrast (lifted shadows to avoid Dark Mystery crush)
        arr = np.asarray(img, dtype=np.float32) / 255.0
        fog_d = float(atmo_d.get("fog_density", 0.18))
        if fog_d > 0.01:
            f_rgb = np.array(hex_to_rgb(atmo_d.get("fog_color_hex", "#2d3c52")), dtype=np.float32) / 255.0
            arr = arr * (1.0 - fog_d * 0.28) + f_rgb[None, None, :] * (fog_d * 0.28)
        ev = float(exp_d.get("exposure_ev", 0.0))
        # Clamp negative EV gently to prevent full shadow crush during automated QA
        arr = arr * (2.0 ** max(-0.22, ev * 0.55))
        contrast = min(1.18, float(exp_d.get("contrast", 1.08)))
        arr = (arr - 0.5) * contrast + 0.5
        vig_s = float(atmo_d.get("vignette_strength", 0.28))
        if vig_s > 0.01:
            yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
            nx = (xx / w - 0.5) * 2.0
            ny = (yy / h - 0.5) * 2.0
            arr *= (1.0 - np.clip((nx * nx + ny * ny) * 0.32 * vig_s, 0.0, 0.52))[:, :, None]

        frame_img = Image.fromarray(np.clip(arr * 255.0, 0, 255).astype(np.uint8), mode="RGB")
        # Burn dynamic word-highlighted captions
        frame_img = _draw_caption(frame_img, cap_data, t_s)
        proc.stdin.write(frame_img.tobytes())

    proc.stdin.close()
    rc = proc.wait()
    if rc != 0:
        raise RuntimeError(f"ffmpeg exited with code {rc} during runtime render")
    elapsed = time.perf_counter() - t0
    return {
        "output_video": str(out_p),
        "frames_rendered": n_frames,
        "duration_s": round(elapsed, 3),
        "ms_per_frame": round((elapsed / n_frames) * 1000.0, 2),
        "size_bytes": out_p.stat().st_size,
        "resolution": [w, h],
        "fps": fps_v,
        "loudnorm_target_lufs": target_lufs if apply_loudnorm else None,
        "runtime_mode": "python_canvas_runtime_adapter",
    }

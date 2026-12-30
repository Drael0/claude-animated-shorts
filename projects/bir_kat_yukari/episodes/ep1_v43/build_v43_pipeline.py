#!/usr/bin/env python3
"""
V4.2 Core Engine Pipeline Builder — Cache Versioning, Smooth Fades,
Revelation Tension Riser + Final Sub-Bass Stinger, Audible Uncanny Voice,
Shared Room Lighting Palette, and Cinematic Button Detail Closeup.
"""
import json
import re
import subprocess
import sys
import wave
from pathlib import Path
import numpy as np
from scipy.signal import butter, sosfilt

REPO = "/home/antigravity/Drael0/claude-animated-shorts"
if REPO not in sys.path:
    sys.path.insert(0, REPO)

from engine.audio.sfx_manager import (
    SFXManager,
    SFXRequest,
    apply_occlusion,
    apply_sidechain_ducking,
    apply_silence_dropouts,
    apply_uncanny_voice,
)
from engine.captions.non_breaking_tr import chunk_words_non_breaking
from engine.rendering import SceneBlueprint, validate_chronology

VOICE_WAV = "/home/antigravity/ses-proje/voice/voice.wav"
V3_WORDS = "/home/antigravity/bir-kat-yukari-v3/audio/words_v3.json"
OUT_DIR = Path("/home/antigravity/bir-kat-yukari-v4-3/audio")
OUT_DIR.mkdir(parents=True, exist_ok=True)

FPS = 30
HARD_CUT_S = 89.78
CARD_DUR = 0.80


def load_wav_mono(path: str):
    with wave.open(path, "rb") as w:
        sr = w.getframerate()
        raw = w.readframes(w.getnframes())
        return np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0, sr


def save_wav_stereo(path: Path, left: np.ndarray, right: np.ndarray, sr: int):
    L, R = np.clip(left, -1.0, 1.0), np.clip(right, -1.0, 1.0)
    inter = np.empty((len(L) * 2,), dtype=np.int16)
    inter[0::2] = (L * 32767.0).astype(np.int16)
    inter[1::2] = (R * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(sr); w.writeframes(inter.tobytes())


def butter_lowpass(sig: np.ndarray, sr: int, cutoff_hz: float, order: int = 3) -> np.ndarray:
    sos = butter(order, cutoff_hz, btype="low", fs=sr, output="sos")
    return sosfilt(sos, sig).astype(np.float32)


def db_to_lin(db: float) -> float:
    return float(10.0 ** (db / 20.0))


def place(buf: np.ndarray, clip: np.ndarray, start_s: float, sr: int, gain: float = 1.0):
    i0 = int(round(start_s * sr))
    if i0 < 0 or i0 >= len(buf) or len(clip) == 0:
        return
    i1 = min(len(buf), i0 + len(clip))
    buf[i0:i1] += clip[: i1 - i0] * gain


def main():
    wdata = json.loads(Path(V3_WORDS).read_text(encoding="utf-8"))
    words = wdata["words"]
    captions = chunk_words_non_breaking(words, target_words=3, max_words=4, intra_gap_close_s=0.18)

    def wtime(seg_id: int, substr: str, fallback: float) -> float:
        sub = substr.replace("İ", "i").replace("I", "ı").lower()
        for w in words:
            ww = w["word"].replace("İ", "i").replace("I", "ı").lower()
            if w["segment_id"] == seg_id and sub in ww:
                return float(w["start"])
        return fallback

    total_dur = round(HARD_CUT_S + CARD_DUR, 3)
    total_frames = int(round(total_dur * FPS))
    smile_t = wtime(29, "gülümsedi", 64.10)
    sonunda_t = wtime(22, "Sonunda", 50.82)
    binme_t = wtime(31, "Bu", 66.78)

    # Shared architectural blueprint AND shared room lighting palette!
    corridor_bp = SceneBlueprint(
        location_id="corridor_7",
        floor_type="carpet",
        wall_color_top="#453A2F",
        wall_color_mid="#856E4C",
        wall_color_low="#564331",
        door_color="#5B3D2A",
        door_frame_color="#412D20",
        plaque_color="#C8A65C",
        sconce_glow_color="#D9B45B",
        runner_color="#642C34",
        runner_trim_color="#B89450",
        side_doors=["6A", "6B"],
        sconce_count_per_side=2,
        door_number_end="6B",
    ).__dict__

    shared_rooms = {
        "apt_6b": {
            "ambient_top": "#1E2D38",
            "ambient_mid": "#2E4656",
            "ambient_low": "#19242E",
            "key_light_color": "#6ACAE0",
            "key_light_rgba": "rgba(106, 202, 224, 0.42)",
        }
    }

    # S10b_btn6_closeup: Preferred cinematic detail_closeup (ZERO rubber-limb stretching!)
    shots = [
        {"id": "S01_hook_7",       "start": 0.00,  "end": 1.90,  "scene": "elevator",     "cam": "extreme_closeup_7",  "floor": "7",    "btn7_lit": True,  "mood": "eerie", "initial_emotion": "uneasy",       "target_emotion": "uneasy",        "outfit": "jacket", "pose": "standing", "focus_target": "panel", "door6b_open": False},
        {"id": "S02_elev_wide",    "start": 1.90,  "end": 4.90,  "scene": "elevator",     "cam": "establishing",       "floor": "Z",    "btn7_lit": False, "mood": "eerie", "initial_emotion": "neutral",      "target_emotion": "neutral",       "outfit": "jacket", "pose": "standing", "focus_target": "front", "door6b_open": False},
        {"id": "S03_panel_aged",   "start": 4.90,  "end": 6.15,  "scene": "elevator",     "cam": "closeup_panel",      "floor": "Z",    "btn7_lit": False, "mood": "eerie", "initial_emotion": "neutral",      "target_emotion": "neutral",       "outfit": "jacket", "pose": "standing", "focus_target": "panel", "door6b_open": False},
        {"id": "S04_mirror_crack", "start": 6.15,  "end": 7.90,  "scene": "elevator",     "cam": "closeup_mirror",     "floor": "Z",    "btn7_lit": False, "mood": "eerie", "initial_emotion": "neutral",      "target_emotion": "uneasy",        "outfit": "jacket", "pose": "standing", "focus_target": "mirror","door6b_open": False},
        {"id": "S05_low_angle",    "start": 7.90,  "end": 11.40, "scene": "elevator",     "cam": "low_angle",          "floor": "Z",    "btn7_lit": False, "mood": "eerie", "initial_emotion": "uneasy",       "target_emotion": "uneasy",        "outfit": "jacket", "pose": "standing", "focus_target": "panel", "door6b_open": False},
        {"id": "S06_btn7_glow",    "start": 11.40, "end": 14.90, "scene": "elevator",     "cam": "extreme_closeup_7",  "floor": "Z",    "btn7_lit": True,  "mood": "eerie", "initial_emotion": "uneasy",       "target_emotion": "uneasy",        "outfit": "jacket", "pose": "standing", "focus_target": "panel", "door6b_open": False},
        {"id": "S07_mert_shrug",   "start": 14.90, "end": 17.45, "scene": "elevator",     "cam": "medium",             "floor": "Z",    "btn7_lit": False, "mood": "calm",  "initial_emotion": "neutral",      "target_emotion": "neutral",       "outfit": "jacket", "pose": "standing", "focus_target": "front", "door6b_open": False},
        {"id": "S08_night_lobby",  "start": 17.45, "end": 19.45, "scene": "elevator",     "cam": "lobby_night",        "floor": "Z",    "btn7_lit": False, "mood": "eerie", "initial_emotion": "neutral",      "target_emotion": "uneasy",        "outfit": "jacket", "pose": "standing", "focus_target": "panel", "bridge": "flicker_black", "door6b_open": False},
        {"id": "S09_clock_213",    "start": 19.45, "end": 22.65, "scene": "elevator",     "cam": "medium_walk_in",     "floor": "Z",    "btn7_lit": False, "mood": "eerie", "initial_emotion": "neutral",      "target_emotion": "uneasy",        "outfit": "jacket", "pose": "standing", "focus_target": "phone", "held_prop": "phone", "door6b_open": False},
        {"id": "S10_elev_look",    "start": 22.65, "end": 23.95, "scene": "elevator",     "cam": "medium",             "floor": "Z",    "btn7_lit": False, "mood": "eerie", "initial_emotion": "neutral",      "target_emotion": "neutral",       "outfit": "jacket", "pose": "standing", "focus_target": "panel", "held_prop": "phone", "door6b_open": False},
        {"id": "S10b_btn6_detail", "start": 23.95, "end": 25.45, "scene": "elevator",     "cam": "detail_closeup_btn6","floor": "Z",    "btn7_lit": False, "mood": "eerie", "initial_emotion": "neutral",      "target_emotion": "neutral",       "outfit": "jacket", "pose": "standing", "focus_target": "panel", "target_button": "6", "door6b_open": False},
        {"id": "S11_display_climb","start": 25.45, "end": 27.30, "scene": "elevator",     "cam": "closeup_display",    "floor": "1to6", "btn7_lit": False, "mood": "eerie", "initial_emotion": "neutral",      "target_emotion": "startled",      "outfit": "jacket", "pose": "standing", "focus_target": "up",    "door6b_open": False},
        {"id": "S12_display_7",    "start": 27.30, "end": 29.10, "scene": "elevator",     "cam": "closeup_display_7",  "floor": "7",    "btn7_lit": True,  "mood": "eerie", "initial_emotion": "startled",     "target_emotion": "startled",      "outfit": "jacket", "pose": "standing", "focus_target": "up",    "door6b_open": False},
        {"id": "S13_doors_open",   "start": 29.10, "end": 32.25, "scene": "corridor_7",   "cam": "door_reveal",        "floor": "7",    "btn7_lit": True,  "mood": "eerie", "initial_emotion": "startled",     "target_emotion": "startled",      "outfit": "jacket", "pose": "standing", "focus_target": "door",  "door6b_open": False},
        {"id": "S14_corr_dutch",   "start": 32.25, "end": 36.25, "scene": "corridor_7",   "cam": "dutch_wide",         "floor": "7",    "btn7_lit": True,  "mood": "eerie", "initial_emotion": "uneasy",       "target_emotion": "uneasy",        "outfit": "jacket", "pose": "standing", "focus_target": "door",  "door6b_open": False},
        {"id": "S15_walk_track",   "start": 36.25, "end": 40.25, "scene": "corridor_7",   "cam": "tracking_walk",      "floor": "7",    "btn7_lit": True,  "mood": "eerie", "initial_emotion": "uneasy",       "target_emotion": "uneasy",        "outfit": "jacket", "pose": "walk",     "focus_target": "door",  "door6b_open": False},
        {"id": "S16_door_6b_num",  "start": 40.25, "end": 42.65, "scene": "door_6b",      "cam": "closeup_num",        "floor": "7",    "btn7_lit": True,  "mood": "eerie", "initial_emotion": "startled",     "target_emotion": "startled",      "outfit": "jacket", "pose": "standing", "focus_target": "door",  "door6b_open": False},
        {"id": "S17_approach_6b",  "start": 42.65, "end": 46.30, "scene": "door_6b",      "cam": "low_angle_crack",    "floor": "7",    "btn7_lit": True,  "mood": "eerie", "initial_emotion": "startled",     "target_emotion": "startled",      "outfit": "jacket", "pose": "standing", "focus_target": "door",  "door6b_open": False},
        {"id": "S18_tv_listen",    "start": 46.30, "end": 48.80, "scene": "door_6b",      "cam": "closeup_mert",       "floor": "7",    "btn7_lit": True,  "mood": "eerie", "initial_emotion": "uneasy",       "target_emotion": "startled",      "outfit": "jacket", "pose": "standing", "focus_target": "door",  "door6b_open": False},
        {"id": "S19_own_voice",    "start": 48.80, "end": 52.45, "scene": "door_6b",      "cam": "extreme_closeup_eyes","floor":"7",   "btn7_lit": True,  "mood": "eerie", "initial_emotion": "startled",     "target_emotion": "terrified",     "outfit": "jacket", "pose": "standing", "focus_target": "door",  "emotion_trigger_s": sonunda_t, "silence_drop": True, "door6b_open": False},
        {"id": "S20_freeze",       "start": 52.45, "end": 54.30, "scene": "door_6b",      "cam": "dutch_medium",       "floor": "7",    "btn7_lit": True,  "mood": "eerie", "initial_emotion": "terrified",    "target_emotion": "terrified",     "outfit": "jacket", "pose": "standing", "focus_target": "door",  "door6b_open": False},
        {"id": "S21_door_hinge",   "start": 54.30, "end": 56.30, "scene": "door_6b",      "cam": "hinge_open",         "floor": "7",    "btn7_lit": True,  "mood": "eerie", "initial_emotion": "terrified",    "target_emotion": "terrified",     "outfit": "jacket", "pose": "standing", "focus_target": "inside","door6b_open": True},
        {"id": "S22_living_reveal","start": 56.30, "end": 59.95, "scene": "apt_interior", "cam": "establishing_room",  "floor": "7",    "btn7_lit": True,  "mood": "eerie", "initial_emotion": "neutral",      "target_emotion": "neutral",       "outfit": "jacket", "pose": "seated",   "focus_target": "down",  "door6b_open": True},
        {"id": "S23_double_face",  "start": 59.95, "end": 62.80, "scene": "apt_interior", "cam": "closeup_double",     "floor": "7",    "btn7_lit": True,  "mood": "eerie", "initial_emotion": "neutral",      "target_emotion": "neutral",       "outfit": "jacket", "pose": "seated",   "focus_target": "down",  "door6b_open": True},
        {"id": "S24_double_smile", "start": 62.80, "end": 66.70, "scene": "apt_interior", "cam": "medium_ots_double",  "floor": "7",    "btn7_lit": True,  "mood": "eerie", "initial_emotion": "neutral",      "target_emotion": "uncanny_smile", "outfit": "jacket", "pose": "seated",   "focus_target": "front", "emotion_trigger_s": smile_t, "door6b_open": True},
        {"id": "S25_double_speak", "start": 66.70, "end": 68.85, "scene": "apt_interior", "cam": "closeup_double_talk","floor": "7",    "btn7_lit": True,  "mood": "eerie", "initial_emotion": "uncanny_smile","target_emotion": "uncanny_smile", "outfit": "jacket", "pose": "seated",   "focus_target": "front", "silence_drop": True, "door6b_open": True},
        {"id": "S26_elev_slam",    "start": 68.85, "end": 72.10, "scene": "corridor_7",   "cam": "lookback_slam",      "floor": "7",    "btn7_lit": True,  "mood": "eerie", "initial_emotion": "terrified",    "target_emotion": "terrified",     "outfit": "jacket", "pose": "standing", "focus_target": "back",  "door6b_open": True},
        {"id": "S27_morning_wake", "start": 72.10, "end": 74.15, "scene": "bedroom",      "cam": "eyelid_wake",        "floor": "6",    "btn7_lit": False, "mood": "calm",  "initial_emotion": "waking_dazed", "target_emotion": "waking_dazed",  "outfit": "sleep",  "pose": "in_bed",   "focus_target": "front", "bridge": "eyelid_open", "door6b_open": False},
        {"id": "S27b_bedroom_wide","start": 74.15, "end": 76.60, "scene": "bedroom",     "cam": "establishing_bed",   "floor": "6",    "btn7_lit": False, "mood": "calm",  "initial_emotion": "waking_dazed", "target_emotion": "waking_dazed",  "outfit": "sleep",  "pose": "in_bed",   "focus_target": "front", "door6b_open": False},
        {"id": "S28_bedroom_calm", "start": 76.60, "end": 79.05, "scene": "bedroom",      "cam": "medium_phone_reach", "floor": "6",    "btn7_lit": False, "mood": "calm",  "initial_emotion": "waking_dazed", "target_emotion": "uneasy",        "outfit": "sleep",  "pose": "in_bed",   "focus_target": "phone", "held_prop": "phone", "emotion_trigger_s": wtime(35, "Neredeyse", 77.52), "door6b_open": False},
        {"id": "S29_phone_photo",  "start": 79.05, "end": 83.10, "scene": "phone_pov",    "cam": "closeup_phone",      "floor": "6",    "btn7_lit": False, "mood": "revelation", "initial_emotion": "startled", "target_emotion": "startled", "outfit": "sleep", "pose": "standing", "focus_target": "phone", "photo_pov": "from_inside_door", "phone_time": "08:42", "photo_timestamp": "Dün Gece • 02:13"},
        {"id": "S30_photo_zoom",   "start": 83.10, "end": 86.80, "scene": "phone_pov",    "cam": "zoom_photo_door",    "floor": "6",    "btn7_lit": False, "mood": "revelation", "initial_emotion": "terrified","target_emotion": "terrified","outfit": "sleep", "pose": "standing", "focus_target": "phone", "photo_pov": "from_inside_door", "phone_time": "08:42", "photo_timestamp": "Dün Gece • 02:13"},
        {"id": "S31_photo_inside", "start": 86.80, "end": HARD_CUT_S, "scene": "phone_pov","cam": "extreme_zoom_inside","floor": "6",   "btn7_lit": False, "mood": "climax",     "initial_emotion": "terrified","target_emotion": "terrified","outfit": "sleep", "pose": "standing", "focus_target": "phone", "photo_pov": "from_inside_door", "phone_time": "08:42", "photo_timestamp": "Dün Gece • 02:13"},
        {"id": "S32_cliffhanger",  "start": HARD_CUT_S, "end": total_dur, "scene": "end_card","cam": "static_black",    "floor": "",     "btn7_lit": False, "mood": "eerie", "initial_emotion": "neutral",      "target_emotion": "neutral",       "outfit": "sleep",  "pose": "standing", "focus_target": "none",  "bridge": "hard_cut_black"},
    ]

    assert not validate_chronology(shots, {"corridor_7": 29.0, "door_6b": 40.0, "apt_interior": 56.0})

    vo, sr = load_wav_mono(VOICE_WAV)
    total_n = int(round(total_dur * sr))
    vo_proc = np.zeros(total_n, dtype=np.float32)
    n_copy = min(len(vo), int(round(HARD_CUT_S * sr)))
    vo_proc[:n_copy] = vo[:n_copy]

    # Voice FX: occluded behind-door + clearly audible uncanny doppelganger (-0.4 semitone + 180Hz HPF + 0.32 wet 0.9s reverb!)
    bd0, bd1 = max(0, int((50.82 - 0.05) * sr)), min(total_n, int((51.76 + 0.14) * sr))
    vo_proc[bd0:bd1] = apply_occlusion(vo_proc[bd0:bd1], sr, cutoff_hz=1100.0, wet=0.34)
    dg0, dg1 = max(0, int((binme_t - 0.05) * sr)), min(total_n, int((68.16 + 0.18) * sr))
    vo_proc[dg0:dg1] = apply_uncanny_voice(vo_proc[dg0:dg1], sr, wet=0.32, semitones=-0.4)

    # Stock SFX with cache invalidation & V4.3 REAL STOCK room_tone + dark_riser (NO synthetic sine drone/riser!)
    sfx_mgr = SFXManager()

    def loop_with_crossfade(clip: np.ndarray, target_len: int, xfade_s: float = 0.45) -> np.ndarray:
        if len(clip) == 0:
            return np.zeros(target_len, dtype=np.float32)
        xf = min(len(clip) // 4, int(sr * xfade_s))
        out = np.zeros(target_len, dtype=np.float32)
        pos = 0
        first = True
        while pos < target_len:
            chunk = clip.copy()
            if not first and xf > 1:
                w_in = np.linspace(0.0, 1.0, xf, dtype=np.float32)
                w_out = np.linspace(1.0, 0.0, xf, dtype=np.float32)
                ov = min(xf, target_len - pos)
                out[pos:pos + ov] = out[pos:pos + ov] * w_out[:ov] + chunk[:ov] * w_in[:ov]
                rest_end = min(target_len, pos + len(chunk))
                if rest_end > pos + ov:
                    out[pos + ov:rest_end] = chunk[ov:rest_end - pos]
            else:
                end = min(target_len, pos + len(chunk))
                out[pos:end] = chunk[:end - pos]
                first = False
            step = max(1, len(chunk) - xf)
            pos += step
        return out

    # room_tone disabled per user request (clean silence between lines, zero hum)
    amb_base = np.zeros(total_n, dtype=np.float32)

    # Real stock dark tension riser for final revelation/climax (replaces synthetic sine sweep!)
    riser_res = sfx_mgr.resolve(SFXRequest(
        tag="dark_riser",
        query_override="horror tension riser",
        duration_min=2.0,
        duration_max=15.0,
        target_db=-16.0,
        fade_in_ms=600.0,
        fade_out_ms=80.0,
    ))
    r0, r1 = int(79.2 * sr), int(HARD_CUT_S * sr)
    r_len = r1 - r0
    if len(riser_res.audio) > 32:
        # Gently stretch/fit real riser cleanly across revelation window with -26 -> -16 dB swell
        idx = np.linspace(0, len(riser_res.audio) - 1, r_len)
        riser_fit = np.interp(idx, np.arange(len(riser_res.audio)), riser_res.audio).astype(np.float32)
        swell = np.linspace(0.32, 1.0, r_len, dtype=np.float32) ** 1.35
        amb_base[r0:r1] = amb_base[r0:r1] * 0.45 + riser_fit * swell

    # Silence dropouts ONLY before earlier shock beats
    dropouts = [(sonunda_t - 0.65, sonunda_t), (binme_t - 0.60, binme_t)]
    amb_L = apply_silence_dropouts(amb_base, dropouts, sr, fade_ms=25.0)
    amb_R = apply_silence_dropouts(amb_base * 0.96, dropouts, sr, fade_ms=25.0)

    sfx_L = np.zeros(total_n, dtype=np.float32)
    sfx_R = np.zeros(total_n, dtype=np.float32)
    imp_L = np.zeros(total_n, dtype=np.float32)
    imp_R = np.zeros(total_n, dtype=np.float32)

    sfx_plan = [
        {"time": 0.00,  "target": "sfx",    "req": SFXRequest(tag="fluorescent_hum", duration_max=6.0, query_override="fluorescent light hum buzz", target_db=-26.0, fade_in_ms=320.0, fade_out_ms=360.0)},
        {"time": wtime(10, "bastım", 24.30), "target": "sfx", "req": SFXRequest(tag="elevator_button_click", duration_max=1.5, target_db=-12.0)},
        {"time": wtime(11, "yedi", 27.35),   "target": "sfx", "req": SFXRequest(tag="elevator_ding", duration_max=2.5, query_override="elevator bell ding", target_db=-11.5)},
        {"time": wtime(12, "açıldı", 29.30), "target": "sfx", "req": SFXRequest(tag="elevator_door_open", duration_max=2.5, target_db=-13.0)},
        {"time": wtime(15, "koridorun", 36.60), "target": "sfx", "req": SFXRequest(tag="footstep", surface="carpet", duration_max=1.2, target_db=-12.0)},
        {"time": wtime(20, "televizyon", 46.50), "target": "sfx", "req": SFXRequest(tag="tv_muffled", query_override="radio talking", query_version=2, blacklist_ids=["585861"], duration_max=5.0, occluded=True, target_db=-15.5, fade_in_ms=260.0, fade_out_ms=260.0)},
        {"time": wtime(24, "açıldı", 54.85), "target": "sfx", "req": SFXRequest(tag="door_wood_creak", query_override="door latch", query_version=2, blacklist_ids=["588509"], duration_max=1.6, target_db=-14.0, fade_in_ms=40.0, fade_out_ms=140.0)},
        {"time": wtime(32, "kapandı", 70.65), "target": "sfx", "req": SFXRequest(tag="elevator_door_slam", duration_max=2.2, query_override="metal door slam", target_db=-8.5)},
        {"time": wtime(36, "Telefonumda", 79.15), "target": "sfx", "req": SFXRequest(tag="phone_notification_vibrate", duration_max=1.2, target_db=-12.5)},
    ]

    sfx_report = [
        {"tag": "dark_riser", "status": riser_res.status, "source_file": Path(riser_res.source_file).name if riser_res.source_file else None},
    ]
    for item in sfx_plan:
        res = sfx_mgr.resolve(item["req"])
        audio = res.audio.copy()
        if item["req"].tag == "door_wood_creak" and len(audio) > 32:
            audio = butter_lowpass(audio, sr, 2200.0, 3)
        elif item["req"].tag == "tv_muffled" and len(audio) > 32:
            audio = butter_lowpass(audio, sr, 780.0, 4)
        elif item["req"].tag == "phone_notification_vibrate" and len(audio) > 32:
            audio = butter_lowpass(audio, sr, 900.0, 3)
        if res.status in ("cache_hit", "downloaded"):
            if item["target"] == "impact":
                place(imp_L, audio, item["time"], sr, 1.0)
                place(imp_R, audio, item["time"], sr, 1.0)
            else:
                place(sfx_L, audio, item["time"], sr, 1.0)
                place(sfx_R, audio, item["time"], sr, 1.0)
        sfx_report.append({"tag": item["req"].tag, "status": res.status, "source_file": Path(res.source_file).name if res.source_file else None})

    bed_L = apply_silence_dropouts(apply_sidechain_ducking(amb_L + sfx_L, vo_proc, sr, duck_db=-6.0), dropouts, sr, fade_ms=22.0)
    bed_R = apply_silence_dropouts(apply_sidechain_ducking(amb_R + sfx_R, vo_proc, sr, duck_db=-6.0), dropouts, sr, fade_ms=22.0)

    mix_L = vo_proc * 0.96 + bed_L + imp_L * 0.95
    mix_R = vo_proc * 0.96 + bed_R + imp_R * 0.95
    raw_mix = OUT_DIR / "v43_audio_raw.wav"
    final_mix = OUT_DIR / "v43_audio_mix.wav"
    save_wav_stereo(raw_mix, mix_L, mix_R, sr)

    subprocess.run([
        "ffmpeg", "-y", "-i", str(raw_mix),
        "-af", "loudnorm=I=-14:TP=-1.0:LRA=9",
        "-ar", "44100", "-ac", "2", str(final_mix),
    ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    p = subprocess.run([
        "ffmpeg", "-nostats", "-i", str(final_mix),
        "-filter_complex", "ebur128=peak=true", "-f", "null", "-",
    ], capture_output=True, text=True)
    lufs = float(re.findall(r"I:\s+(-?\d+\.\d+)\s+LUFS", p.stderr)[-1])
    tp = float(re.findall(r"Peak:\s+(-?\d+\.\d+)\s+dBFS", p.stderr)[-1])

    spf = sr / FPS
    amp_env = [round(min(1.0, float(np.sqrt(np.mean(vo[int(f*spf):min(len(vo),int((f+1)*spf))]**2))) * 4.5), 4) if min(len(vo), int((f+1)*spf)) > int(f*spf) else 0.0 for f in range(total_frames)]

    tl_path = OUT_DIR / "timeline_v43.json"
    tl_path.write_text(json.dumps({
        "version": "v4.3",
        "series": "Bir Kat Yukarı",
        "episode": 1,
        "fps": FPS,
        "total_duration_s": total_dur,
        "total_frames": total_frames,
        "hard_cut_s": HARD_CUT_S,
        "debug_overlay": False,
        "audio_mix": str(final_mix),
        "loudness": {"integrated_lufs": lufs, "true_peak_dbtp": tp},
        "corridor_blueprint": corridor_bp,
        "shared_rooms": shared_rooms,
        "captions": captions,
        "shots": shots,
        "sfx_report": sfx_report,
        "dropouts": dropouts,
        "amp_envelope": amp_env,
        "missing_sfx_report": sfx_mgr.missing_report(),
    }, ensure_ascii=False, indent=2), encoding="utf-8")

    print(json.dumps({
        "version": "v4.3",
        "caption_cards": len(captions),
        "shot_count": len(shots),
        "sfx_report": sfx_report,
        "missing_sfx_count": sfx_mgr.missing_report()["missing_count"],
        "integrated_lufs": lufs,
        "true_peak_dbtp": tp,
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

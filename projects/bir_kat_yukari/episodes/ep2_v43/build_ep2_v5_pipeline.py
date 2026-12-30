#!/usr/bin/env python3
"""
Bir Kat Yukarı — Episode 2 (V5) Audio & Timeline Pipeline Builder.
Strictly follows 2d_animasyon_shorts_uretim_rehberi.md:
- Single narrator voice (subtle EQ/reverb on caretaker warning line only)
- 100% real CC0 stock SFX via SFXManager (zero synthetic sine drones/risers)
- Continuous room_tone crossfade loop + silence drops + real dark_riser + -6 dB final stinger
- Non-breaking Turkish captions (2-4 words, no orphan 1-word cards, tr-TR uppercase ready)
- Strict L0-L8 shot plan with shared room lighting palettes and spoiler-free phone timestamps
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
    apply_sidechain_ducking,
    apply_silence_dropouts,
    apply_uncanny_voice,
)
from engine.captions.non_breaking_tr import chunk_words_non_breaking
from engine.rendering import SceneBlueprint

VOICE_WAV = "/home/antigravity/bir-kat-yukari-ep2-v5/voice/voice.wav"
OUT_DIR = Path("/home/antigravity/bir-kat-yukari-ep2-v5/audio")
OUT_DIR.mkdir(parents=True, exist_ok=True)

FPS = 30
HARD_CUT_S = 85.22
CARD_DUR = 0.80

# Exact 33 RMS-verified speech segments from Episode 2 voice-over (85.316 s source)
SEGMENTS = [
    (1,  0.08,  2.12, "Sabah uyandığımda ilk yaptığım şey,", "narrator"),
    (2,  2.38,  4.32, "telefonumdaki fotoğrafı tekrar açmak oldu.", "narrator"),
    (3,  4.86,  7.86, "Gece gördüklerimin bir rüya olmadığından emin olmak istiyordum.", "narrator"),
    (4,  8.66,  9.48, "Fotoğrafı büyüttüm.", "narrator"),
    (5,  10.06, 11.34, "Kapıya, duvarlara,", "narrator"),
    (6,  11.68, 14.30, "hatta camdaki yansımaya kadar her detayı inceledim.", "narrator"),
    (7,  15.04, 15.88, "Sonra bir şey fark ettim.", "narrator"),
    (8,  16.70, 18.30, "Fotoğrafın camındaki yansımada", "narrator"),
    (9,  18.54, 20.22, "kapının önünde duran ben değildim.", "narrator"),
    (10, 20.82, 21.72, "İçeride birisi vardı.", "narrator"),
    (11, 22.52, 24.86, "Fotoğrafı çeken kişi dairenin içindeydi.", "narrator"),
    (12, 25.64, 27.90, "O gün apartman görevlisini bulup her şeyi anlattım.", "narrator"),
    (13, 28.58, 29.54, "Önce bana inanmadı.", "narrator"),
    (14, 29.92, 32.76, "Ama fotoğrafı gösterdiğimde yüzündeki ifade değişti.", "narrator"),
    (15, 33.42, 34.74, "Bir süre sessizce baktı,", "narrator"),
    (16, 35.18, 37.78, "sonra telefonu bana geri verip sadece şunu söyledi.", "narrator"),
    (17, 38.48, 39.48, "O kata bir daha çıkma.", "caretaker"),
    (18, 40.12, 44.00, "Nedenini sorduğumda yıllar önce aynı dairede yaşayan bir adamdan bahsetti.", "narrator"),
    (19, 44.76, 47.50, "O da geceleri asansörün yedinci kata çıktığını söylüyormuş.", "narrator"),
    (20, 48.18, 49.50, "Bir sabah ortadan kaybolmuş.", "narrator"),
    (21, 50.22, 52.02, "Eşyaları hala bodrumdaki depodaymış.", "narrator"),
    (22, 53.00, 56.44, "Akşam eve dönerken merdivenlerde eski bir fotoğraf çerçevesi buldum.", "narrator"),
    (23, 57.10, 59.46, "Apartmanın yıllar önce çekilmiş bir fotoğrafıydı.", "narrator"),
    (24, 60.02, 62.24, "İnsanların arasında duran bir adam dikkatimi çekti.", "narrator"),
    (25, 62.96, 64.08, "Yüzü bana çok benziyordu.", "narrator"),
    (26, 64.82, 68.38, "Fotoğrafı ters çevirdiğimde arkasında el yazısıyla bir cümle vardı.", "narrator"),
    (27, 69.10, 71.98, "Yedinci kata ilk kez çıkan kişi sen değilsin.", "note"),
    (28, 72.74, 75.86, "Tam o sırada telefonuma bilinmeyen bir numaradan fotoğraf geldi.", "narrator"),
    (29, 76.46, 77.58, "Apartmanın asansörüydü.", "narrator"),
    (30, 78.18, 79.58, "Ekranda yedi yazıyordu.", "narrator"),
    (31, 80.24, 81.92, "Kapının önündeyse ben duruyordum.", "narrator"),
    (32, 82.60, 84.08, "Ama fotoğrafın tarihi", "narrator"),
    (33, 84.64, 85.14, "yarındı.", "narrator"),
]

HIGHLIGHT_RED = {"değildim", "içeride", "çıkma", "kaybolmuş", "bodrumdaki", "yedinci", "yedi", "yarındı", "değilsin"}
HIGHLIGHT_CYAN = {"yansımada", "yansımaya", "fotoğrafı", "benziyordu", "bilinmeyen", "asansörüydü", "tarihi"}


def tr_lower(s: str) -> str:
    return s.replace("İ", "i").replace("I", "ı").lower()


def build_words():
    words = []
    for seg_id, t0, t1, text, speaker in SEGMENTS:
        raw_tokens = text.split()
        # Character-weighted proportional distribution across the verified RMS segment
        weights = [max(1.8, len(re.sub(r"[^\wçğıöşüÇĞİÖŞÜ]", "", tok))) + (0.6 if tok[-1] in ",." else 0.0) for tok in raw_tokens]
        total_w = sum(weights)
        dur = max(0.20, t1 - t0)
        cur = t0
        for tok, wt in zip(raw_tokens, weights):
            wdur = dur * (wt / total_w)
            clean = re.sub(r"[^\wçğıöşüÇĞİÖŞÜ]", "", tr_lower(tok))
            hl = None
            if clean in HIGHLIGHT_RED:
                hl = "red"
            elif clean in HIGHLIGHT_CYAN:
                hl = "cyan"
            words.append({
                "segment_id": seg_id,
                "word": tok,
                "start": round(cur, 3),
                "end": round(cur + wdur, 3),
                "speaker": speaker,
                "highlight": hl,
            })
            cur += wdur
    return words


def merge_orphan_captions(captions):
    """Avoid jarring 1-word caption cards except intentional dramatic climax beats."""
    KEEP_SOLO = {"yarındı."}
    out = []
    for cap in captions:
        if (
            out
            and len(cap["words"]) == 1
            and tr_lower(cap["words"][0]["word"]) not in KEEP_SOLO
            and len(out[-1]["words"]) <= 3
            and out[-1]["speaker"] == cap["speaker"]
            and (cap["start"] - out[-1]["end"]) < 0.75
        ):
            out[-1]["words"].extend(cap["words"])
            out[-1]["end"] = cap["end"]
            out[-1]["text"] = " ".join(w["word"] for w in out[-1]["words"])
        else:
            out.append(cap)
    return out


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
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(inter.tobytes())


def butter_lowpass(sig: np.ndarray, sr: int, cutoff_hz: float, order: int = 3) -> np.ndarray:
    sos = butter(order, cutoff_hz, btype="low", fs=sr, output="sos")
    return sosfilt(sos, sig).astype(np.float32)


def place(buf: np.ndarray, clip: np.ndarray, start_s: float, sr: int, gain: float = 1.0):
    i0 = int(round(start_s * sr))
    if i0 < 0 or i0 >= len(buf) or len(clip) == 0:
        return
    i1 = min(len(buf), i0 + len(clip))
    buf[i0:i1] += clip[: i1 - i0] * gain


def loop_with_crossfade(clip: np.ndarray, target_len: int, sr: int, xfade_s: float = 0.45) -> np.ndarray:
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


def main():
    words = build_words()
    (OUT_DIR / "words_ep2_v5.json").write_text(
        json.dumps({"segments": SEGMENTS, "words": words}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    captions = chunk_words_non_breaking(words, target_words=3, max_words=4, intra_gap_close_s=0.18)
    captions = merge_orphan_captions(captions)

    total_dur = round(HARD_CUT_S + CARD_DUR, 3)
    total_frames = int(round(total_dur * FPS))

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
        },
        "bedroom_morning": {
            "ambient_top": "#354150",
            "ambient_mid": "#556272",
            "ambient_low": "#2A323E",
            "key_light_color": "#F0D79A",
            "key_light_rgba": "rgba(240, 215, 154, 0.34)",
        },
        "lobby_day": {
            "ambient_top": "#3B3732",
            "ambient_mid": "#6A5F52",
            "ambient_low": "#3A332C",
            "key_light_color": "#E6CFA0",
            "key_light_rgba": "rgba(230, 207, 160, 0.30)",
        },
        "basement": {
            "ambient_top": "#1D2024",
            "ambient_mid": "#2D3136",
            "ambient_low": "#171A1E",
            "key_light_color": "#D9B45B",
            "key_light_rgba": "rgba(217, 180, 91, 0.32)",
        },
    }

    # Episode 2 Shot List — rot: 0 locked, DEBUG_OVERLAY = false, varied camera framing & warm-cool contrast
    shots = [
        # HOOK (0-2.38s): sharp thumbnail-worthy phone glass reflection teaser!
        {"id": "E2_S01_hook_glass",   "start": 0.00,  "end": 2.38,  "scene": "phone_pov",  "cam": "hook_glass_tease",     "mood": "revelation", "initial_emotion": "startled",     "target_emotion": "startled",     "outfit": "sleep",  "pose": "standing", "focus_target": "phone",     "phone_time": "08:42", "photo_timestamp": "Dün Gece • 02:13"},
        # Morning bedroom wake & phone check
        {"id": "E2_S02_phone_open",   "start": 2.38,  "end": 4.86,  "scene": "bedroom",    "cam": "medium_phone_reach",   "mood": "calm",       "initial_emotion": "waking_dazed", "target_emotion": "uneasy",       "outfit": "sleep",  "pose": "in_bed",   "focus_target": "phone",     "held_prop": "phone"},
        {"id": "E2_S03_bed_wide",     "start": 4.86,  "end": 8.66,  "scene": "bedroom",    "cam": "establishing_bed",     "mood": "calm",       "initial_emotion": "waking_dazed", "target_emotion": "uneasy",       "outfit": "sleep",  "pose": "in_bed",   "focus_target": "phone",     "held_prop": "phone"},
        # Photo zoom & inspection
        {"id": "E2_S04_photo_zoom",   "start": 8.66,  "end": 11.68, "scene": "phone_pov",  "cam": "closeup_phone",        "mood": "eerie",      "initial_emotion": "uneasy",       "target_emotion": "uneasy",       "outfit": "sleep",  "pose": "standing", "focus_target": "phone",     "phone_time": "08:42", "photo_timestamp": "Dün Gece • 02:13"},
        {"id": "E2_S05_photo_pan",    "start": 11.68, "end": 15.04, "scene": "phone_pov",  "cam": "pan_to_glass",         "mood": "eerie",      "initial_emotion": "uneasy",       "target_emotion": "startled",     "outfit": "sleep",  "pose": "standing", "focus_target": "phone",     "phone_time": "08:42", "photo_timestamp": "Dün Gece • 02:13"},
        {"id": "E2_S06_mert_react",   "start": 15.04, "end": 16.70, "scene": "bedroom",    "cam": "closeup_mert_bed",     "mood": "eerie",      "initial_emotion": "uneasy",       "target_emotion": "startled",     "outfit": "sleep",  "pose": "in_bed",   "focus_target": "phone",     "held_prop": "phone"},
        {"id": "E2_S07_glass_reveal", "start": 16.70, "end": 20.82, "scene": "phone_pov",  "cam": "zoom_glass_shadow",    "mood": "revelation", "initial_emotion": "startled",     "target_emotion": "terrified",    "outfit": "sleep",  "pose": "standing", "focus_target": "phone",     "phone_time": "08:42", "photo_timestamp": "Dün Gece • 02:13"},
        {"id": "E2_S08_inside_shock", "start": 20.82, "end": 22.52, "scene": "phone_pov",  "cam": "extreme_glass_figure", "mood": "climax",     "initial_emotion": "terrified",    "target_emotion": "terrified",    "outfit": "sleep",  "pose": "standing", "focus_target": "phone",     "phone_time": "08:42", "photo_timestamp": "Dün Gece • 02:13", "silence_drop": True},
        {"id": "E2_S09_inside_pov",   "start": 22.52, "end": 25.64, "scene": "bedroom",    "cam": "detail_phone_glow",    "mood": "eerie",      "initial_emotion": "terrified",    "target_emotion": "terrified",    "outfit": "sleep",  "pose": "in_bed",   "focus_target": "phone",     "held_prop": "phone"},
        # Meeting the caretaker (apartman görevlisi) in the apartment lobby
        {"id": "E2_S10_lobby_wide",   "start": 25.64, "end": 28.58, "scene": "lobby",      "cam": "two_shot_wide",        "mood": "calm",       "initial_emotion": "uneasy",       "target_emotion": "uneasy",       "outfit": "jacket", "pose": "standing", "focus_target": "caretaker"},
        {"id": "E2_S11_ct_skeptic",   "start": 28.58, "end": 29.92, "scene": "lobby",      "cam": "closeup_caretaker",    "mood": "calm",       "initial_emotion": "neutral",      "target_emotion": "neutral",      "outfit": "vest",   "pose": "standing", "focus_target": "mert"},
        {"id": "E2_S12_show_phone",   "start": 29.92, "end": 33.42, "scene": "lobby",      "cam": "ots_show_phone",       "mood": "eerie",      "initial_emotion": "neutral",      "target_emotion": "startled",     "outfit": "jacket", "pose": "standing", "focus_target": "phone",     "held_prop": "phone", "emotion_trigger_s": 31.10},
        {"id": "E2_S13_ct_silent",    "start": 33.42, "end": 35.18, "scene": "lobby",      "cam": "closeup_caretaker",    "mood": "eerie",      "initial_emotion": "uneasy",       "target_emotion": "uneasy",       "outfit": "vest",   "pose": "standing", "focus_target": "phone"},
        {"id": "E2_S14_hand_back",    "start": 35.18, "end": 38.48, "scene": "lobby",      "cam": "two_shot_tense",       "mood": "eerie",      "initial_emotion": "uneasy",       "target_emotion": "uneasy",       "outfit": "jacket", "pose": "standing", "focus_target": "caretaker", "held_prop": "phone"},
        {"id": "E2_S15_ct_warning",   "start": 38.48, "end": 40.12, "scene": "lobby",      "cam": "closeup_ct_talk",      "mood": "eerie",      "initial_emotion": "startled",     "target_emotion": "terrified",    "outfit": "vest",   "pose": "standing", "focus_target": "front",     "speaker": "caretaker", "silence_drop": True},
        # Former tenant story & flashbacks
        {"id": "E2_S16_story_lobby",  "start": 40.12, "end": 44.76, "scene": "lobby",      "cam": "medium_mert_listen",   "mood": "eerie",      "initial_emotion": "uneasy",       "target_emotion": "uneasy",       "outfit": "jacket", "pose": "standing", "focus_target": "caretaker"},
        {"id": "E2_S17_flash_elev7",  "start": 44.76, "end": 48.18, "scene": "elevator",   "cam": "flash_elev_7",         "mood": "eerie",      "initial_emotion": "uneasy",       "target_emotion": "uneasy",       "outfit": "jacket", "pose": "standing", "focus_target": "panel",     "floor": "7", "btn7_lit": True},
        {"id": "E2_S18_empty_door",   "start": 48.18, "end": 50.22, "scene": "corridor_7", "cam": "empty_door_6b",        "mood": "eerie",      "initial_emotion": "neutral",      "target_emotion": "neutral",      "outfit": "jacket", "pose": "standing", "focus_target": "door",      "door6b_open": False},
        {"id": "E2_S19_basement",     "start": 50.22, "end": 53.00, "scene": "basement",   "cam": "basement_storage",     "mood": "eerie",      "initial_emotion": "neutral",      "target_emotion": "neutral",      "outfit": "jacket", "pose": "standing", "focus_target": "none"},
        # Evening stairwell & vintage framed photo
        {"id": "E2_S20_stair_find",   "start": 53.00, "end": 57.10, "scene": "stairwell",  "cam": "stair_wide",           "mood": "eerie",      "initial_emotion": "neutral",      "target_emotion": "uneasy",       "outfit": "jacket", "pose": "standing", "focus_target": "down"},
        {"id": "E2_S21_vintage_pic",  "start": 57.10, "end": 60.02, "scene": "vintage",    "cam": "photo_full",           "mood": "eerie",      "initial_emotion": "uneasy",       "target_emotion": "uneasy",       "outfit": "jacket", "pose": "standing", "focus_target": "front"},
        {"id": "E2_S22_vintage_man",  "start": 60.02, "end": 62.96, "scene": "vintage",    "cam": "photo_zoom_man",       "mood": "revelation", "initial_emotion": "startled",     "target_emotion": "startled",     "outfit": "jacket", "pose": "standing", "focus_target": "front"},
        {"id": "E2_S23_face_match",   "start": 62.96, "end": 64.82, "scene": "vintage",    "cam": "photo_face_tight",     "mood": "revelation", "initial_emotion": "terrified",    "target_emotion": "terrified",    "outfit": "jacket", "pose": "standing", "focus_target": "front"},
        # Flip animation revealing Turkish handwritten note
        {"id": "E2_S24_frame_flip",   "start": 64.82, "end": 69.10, "scene": "vintage",    "cam": "frame_flip_to_back",   "mood": "eerie",      "initial_emotion": "startled",     "target_emotion": "startled",     "outfit": "jacket", "pose": "standing", "focus_target": "front"},
        {"id": "E2_S25_note_read",    "start": 69.10, "end": 72.74, "scene": "vintage",    "cam": "note_closeup",         "mood": "revelation", "initial_emotion": "terrified",    "target_emotion": "terrified",    "outfit": "jacket", "pose": "standing", "focus_target": "front"},
        # Finale: unknown number photo from TOMORROW
        {"id": "E2_S26_msg_buzz",     "start": 72.74, "end": 76.46, "scene": "stairwell",  "cam": "stair_phone_buzz",     "mood": "eerie",      "initial_emotion": "startled",     "target_emotion": "terrified",    "outfit": "jacket", "pose": "standing", "focus_target": "phone",     "held_prop": "phone"},
        {"id": "E2_S27_final_elev",   "start": 76.46, "end": 80.24, "scene": "final_phone","cam": "final_photo_elev7",    "mood": "revelation", "initial_emotion": "terrified",    "target_emotion": "terrified",    "outfit": "jacket", "pose": "standing", "focus_target": "phone",     "phone_time": "21:14", "photo_timestamp": "26 Ara • 02:13"},
        {"id": "E2_S28_final_mert",   "start": 80.24, "end": 82.60, "scene": "final_phone","cam": "final_photo_mert",     "mood": "revelation", "initial_emotion": "terrified",    "target_emotion": "terrified",    "outfit": "jacket", "pose": "standing", "focus_target": "phone",     "phone_time": "21:14", "photo_timestamp": "26 Ara • 02:13"},
        {"id": "E2_S29_final_date",   "start": 82.60, "end": HARD_CUT_S, "scene": "final_phone", "cam": "final_photo_date", "mood": "climax",     "initial_emotion": "terrified",    "target_emotion": "terrified",    "outfit": "jacket", "pose": "standing", "focus_target": "phone",     "phone_time": "21:14", "photo_timestamp": "26 Ara • 02:13", "silence_drop": True},
        {"id": "E2_S30_end_card",     "start": HARD_CUT_S, "end": total_dur, "scene": "end_card", "cam": "static_black", "mood": "eerie",      "initial_emotion": "neutral",      "target_emotion": "neutral",      "outfit": "jacket", "pose": "standing", "focus_target": "none",      "bridge": "hard_cut_black"},
    ]

    vo, sr = load_wav_mono(VOICE_WAV)
    total_n = int(round(total_dur * sr))
    vo_proc = np.zeros(total_n, dtype=np.float32)
    n_copy = min(len(vo), int(round(HARD_CUT_S * sr)))
    vo_proc[:n_copy] = vo[:n_copy]

    # Single narrator rule: apply subtle grave cold room reverb ONLY to the caretaker warning line (seg 17)
    ct0, ct1 = max(0, int((38.48 - 0.04) * sr)), min(total_n, int((39.48 + 0.14) * sr))
    vo_proc[ct0:ct1] = apply_uncanny_voice(vo_proc[ct0:ct1], sr, wet=0.24, semitones=-0.35)

    sfx_mgr = SFXManager()

    # room_tone disabled per user request (clean silence between lines, zero hum)
    amb_base = np.zeros(total_n, dtype=np.float32)

    # Real CC0 stock dark tension riser for final revelation (72.7 -> 84.96s)
    riser_res = sfx_mgr.resolve(SFXRequest(
        tag="dark_riser",
        query_override="horror tension riser",
        duration_min=2.0,
        duration_max=15.0,
        target_db=-16.0,
        fade_in_ms=600.0,
        fade_out_ms=80.0,
    ))
    r0, r1 = int(72.74 * sr), int(HARD_CUT_S * sr)
    r_len = r1 - r0
    if len(riser_res.audio) > 32:
        idx = np.linspace(0, len(riser_res.audio) - 1, r_len)
        riser_fit = np.interp(idx, np.arange(len(riser_res.audio)), riser_res.audio).astype(np.float32)
        swell = np.linspace(0.28, 1.0, r_len, dtype=np.float32) ** 1.4
        amb_base[r0:r1] = amb_base[r0:r1] * 0.45 + riser_fit * swell

    # Silence dropouts before major reveals
    dropouts = [
        (20.24, 20.80),   # before "İçeride birisi vardı."
        (37.84, 38.46),   # before "O kata bir daha çıkma."
        (84.10, 84.64),   # before "yarındı."
    ]
    amb_L = apply_silence_dropouts(amb_base, dropouts, sr, fade_ms=25.0)
    amb_R = apply_silence_dropouts(amb_base * 0.96, dropouts, sr, fade_ms=25.0)

    sfx_L = np.zeros(total_n, dtype=np.float32)
    sfx_R = np.zeros(total_n, dtype=np.float32)
    imp_L = np.zeros(total_n, dtype=np.float32)
    imp_R = np.zeros(total_n, dtype=np.float32)

    sfx_plan = [
        {"time": 2.42,  "target": "sfx",    "req": SFXRequest(tag="phone_notification_vibrate", duration_max=1.2, target_db=-14.0)},
        {"time": 45.20, "target": "sfx",    "req": SFXRequest(tag="elevator_ding", duration_max=2.5, query_override="elevator bell ding", target_db=-15.0)},
        {"time": 50.35, "target": "sfx",    "req": SFXRequest(tag="door_wood_creak", query_override="door latch", query_version=2, blacklist_ids=["588509"], duration_max=1.6, target_db=-15.0, fade_in_ms=40.0, fade_out_ms=140.0)},
        {"time": 53.30, "target": "sfx",    "req": SFXRequest(tag="footstep", surface="carpet", duration_max=1.2, target_db=-15.0)},
        {"time": 65.10, "target": "sfx",    "req": SFXRequest(tag="door_wood_creak", query_override="door latch", query_version=2, blacklist_ids=["588509"], duration_max=1.6, target_db=-18.0, fade_in_ms=40.0, fade_out_ms=140.0)},
        {"time": 72.78, "target": "sfx",    "req": SFXRequest(tag="phone_notification_vibrate", duration_max=1.2, target_db=-11.5)},
    ]

    sfx_report = [
        {"tag": "dark_riser", "status": riser_res.status, "source_file": Path(riser_res.source_file).name if riser_res.source_file else None},
    ]
    for item in sfx_plan:
        res = sfx_mgr.resolve(item["req"])
        audio = res.audio.copy()
        if item["req"].tag == "door_wood_creak" and len(audio) > 32:
            audio = butter_lowpass(audio, sr, 2200.0, 3)
        elif item["req"].tag == "phone_notification_vibrate" and len(audio) > 32:
            audio = butter_lowpass(audio, sr, 900.0, 3)
        if res.status in ("cache_hit", "downloaded"):
            if item["target"] == "impact":
                place(imp_L, audio, item["time"], sr, 1.0)
                place(imp_R, audio, item["time"], sr, 1.0)
            else:
                place(sfx_L, audio, item["time"], sr, 1.0)
                place(sfx_R, audio, item["time"], sr, 1.0)
        sfx_report.append({
            "tag": item["req"].tag,
            "status": res.status,
            "source_file": Path(res.source_file).name if res.source_file else None,
        })

    bed_L = apply_silence_dropouts(apply_sidechain_ducking(amb_L + sfx_L, vo_proc, sr, duck_db=-6.0), dropouts, sr, fade_ms=22.0)
    bed_R = apply_silence_dropouts(apply_sidechain_ducking(amb_R + sfx_R, vo_proc, sr, duck_db=-6.0), dropouts, sr, fade_ms=22.0)

    mix_L = vo_proc * 0.96 + bed_L + imp_L * 0.95
    mix_R = vo_proc * 0.96 + bed_R + imp_R * 0.95
    raw_mix = OUT_DIR / "ep2_v5_audio_raw.wav"
    final_mix = OUT_DIR / "ep2_v5_audio_mix.wav"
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
    amp_env = [
        round(min(1.0, float(np.sqrt(np.mean(vo[int(f * spf):min(len(vo), int((f + 1) * spf))] ** 2))) * 4.5), 4)
        if min(len(vo), int((f + 1) * spf)) > int(f * spf) else 0.0
        for f in range(total_frames)
    ]

    tl_path = OUT_DIR / "timeline_ep2_v5.json"
    tl_path.write_text(json.dumps({
        "version": "ep2-v5",
        "series": "Bir Kat Yukarı",
        "episode": 2,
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
        "version": "ep2-v5",
        "total_duration_s": total_dur,
        "total_frames": total_frames,
        "caption_cards": len(captions),
        "shot_count": len(shots),
        "sfx_report": sfx_report,
        "missing_sfx_count": sfx_mgr.missing_report()["missing_count"],
        "integrated_lufs": lufs,
        "true_peak_dbtp": tp,
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

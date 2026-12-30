#!/usr/bin/env python3
"""
Bir Kat Yukarı — Episode 3 (V4.3 Continuity-Locked) Audio & Timeline Pipeline Builder.
Strictly follows BOLUM_DEVAMLILIK_KAYDI.md & 2d_animasyon_shorts_uretim_rehberi.md:
- Single narrator voice (uses uploaded MP3 verbatim; keeps baked-in breaths, whispers & door SFX at ~57.4s)
- 100% real CC0 stock SFX via SFXManager (zero synthetic sine drones/risers)
- Continuous room_tone loop + silence dropouts before whisper twists + real dark_riser + -6 dB final stinger
- Non-breaking Turkish captions (2-4 words, no orphan 1-word cards, tr-TR uppercase ready)
- Strict L0-L8 shot plan with exact Ep1/Ep2 1:1 bedroom continuity (converted to night lighting)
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
)
from engine.captions.non_breaking_tr import chunk_words_non_breaking
from engine.rendering import SceneBlueprint

VOICE_WAV = "/home/antigravity/bir-kat-yukari-ep3/voice/voice.wav"
OUT_DIR = Path("/home/antigravity/bir-kat-yukari-ep3/audio")
OUT_DIR.mkdir(parents=True, exist_ok=True)

FPS = 30
HARD_CUT_S = 118.48
CARD_DUR = 0.88

# Exact 42 RMS-verified speech segments from Episode 3 voice-over (118.674 s source)
SEGMENTS = [
    (1,   0.16,   3.28, "Fotoğrafın arkasındaki yazıyı günlerdir aklımdan çıkaramıyordum.", "narrator"),
    (2,   4.12,   6.48, "Yedinci kata ilk kez çıkan kişi sen değilsin.", "note"),
    (3,   7.22,   9.66, "Bunun basit bir tesadüf olmadığına artık emindim.", "narrator"),
    (4,  11.14,  16.58, "Ertesi sabah, eski kiracının geride bıraktığı eşyaları bulabileceğimi düşünerek apartmanın bodrumuna indim.", "narrator"),
    (5,  17.08,  20.94, "Depoda üzerleri kalın bir toz tabakasıyla kaplanmış birkaç kutu vardı.", "narrator"),
    (6,  21.42,  23.26, "İçlerinden sararmış fotoğraflar,", "narrator"),
    (7,  23.50,  27.24, "el yazısıyla doldurulmuş defterler ve eski apartman kayıtları çıktı.", "narrator"),
    (8,  27.78,  30.88, "Fotoğrafları karıştırırken bir tanesinde aniden duraksadım.", "narrator"),
    (9,  31.40,  32.72, "Karşımdaki yüz bendim.", "narrator"),
    (10, 33.18,  36.56, "Fotoğrafın tarihi ise benim henüz doğmadığım bir zamana aitti.", "narrator"),
    (11, 37.02,  40.70, "Bunun nasıl mümkün olabileceğini anlamaya çalışırken defterlerden birini açtım.", "narrator"),
    (12, 42.22,  44.92, "Sayfalarda asansörün kendi kendine durmasından,", "narrator"),
    (13, 45.24,  47.94, "geceleri boş koridorlardan gelen ayak seslerinden", "narrator"),
    (14, 48.26,  51.68, "ve insanın kendi sesini başka bir odadan duymasından bahsediliyordu.", "narrator"),
    (15, 52.12,  53.80, "Bir cümle özellikle dikkatimi çekti.", "narrator"),
    (16, 54.50,  55.00, "Onu gördüm.", "note"),
    (17, 55.60,  56.56, "Ama bu kez beni tanımıyordu.", "note"),
    (18, 58.26,  60.12, "Tam o sırada bodrumun kapısı açıldı.", "narrator"),
    (19, 60.46,  62.00, "Apartman görevlisi karşımdaydı.", "narrator"),
    (20, 62.34,  64.86, "Elimdeki defteri görünce yüzündeki ifade değişti.", "narrator"),
    (21, 65.26,  67.36, "Sana buraya inmemen gerektiğini söylemiştim,", "caretaker"),
    (22, 67.64,  67.88, "dedi.", "narrator"),
    (23, 68.30,  69.56, "İlk kez geri adım atmadım.", "narrator"),
    (24, 69.92,  71.56, "Eski kiracının nerede olduğunu sordum.", "narrator"),
    (25, 72.12,  74.84, "Bir süre sessiz kaldı, sonra gözlerini kaçırarak,", "narrator"),
    (26, 75.34,  76.74, "O da senin gibi cevap arıyordu,", "caretaker"),
    (27, 77.24,  78.10, "diye karşılık verdi.", "narrator"),
    (28, 78.60,  83.00, "Daha fazlasını öğrenmeye çalıştım ama kutuları kapatmamı ve oradan ayrılmamı istedi.", "narrator"),
    (29, 83.44,  87.06, "Tam çıkmak üzereyken defterin arasına sıkışmış küçük bir kağıt fark ettim.", "narrator"),
    (30, 87.62,  90.10, "Üzerinde yalnızca bir tarih ve saat yazıyordu.", "narrator"),
    (31, 90.62,  91.46, "02:13.", "note"),
    (32, 92.14,  94.34, "Hemen altındaysa kendi daire numaram vardı.", "narrator"),
    (33, 95.86,  98.88, "O gece defterdeki diğer sayfaları okumak için odama çekildim.", "narrator"),
    (34, 99.38, 101.50, "Son sayfalardan birinde şu cümle yazılıydı.", "narrator"),
    (35, 102.10, 104.76, "Eğer kendi sesini duyarsan sakın cevap verme.", "note"),
    (36, 105.38, 108.20, "Cümleyi tekrar okuduğum sırada koridordan bir ses yükseldi.", "narrator"),
    (37, 108.84, 109.22, "Mert,", "whisper"),
    (38, 109.62, 110.32, "kapıyı aç.", "whisper"),
    (39, 110.70, 112.10, "Olduğum yerde donup kaldım.", "narrator"),
    (40, 112.42, 114.18, "Çünkü duyduğum ses bana aitti.", "narrator"),
    (41, 114.50, 115.98, "Ama ses kapının dışından değil,", "narrator"),
    (42, 116.34, 118.40, "dairemin içindeki boş odadan geliyordu.", "narrator"),
]

HIGHLIGHT_RED = {"değilsin", "yedinci", "bendim", "doğmadığım", "tanımıyordu", "inmemen", "02:13", "sakın", "aç", "donup", "aitti", "boş", "odadan"}
HIGHLIGHT_CYAN = {"fotoğrafın", "bodrumuna", "defterler", "asansörün", "görevlisi", "kiracının", "cevabı", "mert", "kapıyı", "ses", "koridordan"}


def tr_lower(s: str) -> str:
    return s.replace("İ", "i").replace("I", "ı").lower()


def build_words():
    words = []
    for seg_id, t0, t1, text, speaker in SEGMENTS:
        raw_tokens = text.split()
        weights = [max(1.8, len(re.sub(r"[^\wçğıöşüÇĞİÖŞÜ]", "", tok))) + (0.6 if tok[-1] in ",." else 0.0) for tok in raw_tokens]
        total_w = sum(weights)
        dur = max(0.18, t1 - t0)
        cur = t0
        for tok, wt in zip(raw_tokens, weights):
            wdur = dur * (wt / total_w)
            clean = re.sub(r"[^\wçğıöşüÇĞİÖŞÜ:]", "", tr_lower(tok))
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
    KEEP_SOLO = {"02:13.", "mert,"}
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
    (OUT_DIR / "words_ep3.json").write_text(
        json.dumps({"segments": SEGMENTS, "words": words}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    captions = chunk_words_non_breaking(words, target_words=3, max_words=4, intra_gap_close_s=0.18)
    captions = merge_orphan_captions(captions)

    total_dur = round(HARD_CUT_S + CARD_DUR, 3)
    total_frames = int(round(total_dur * FPS))

    shared_rooms = {
        "apt_6b": {
            "ambient_top": "#1E2D38",
            "ambient_mid": "#2E4656",
            "ambient_low": "#19242E",
            "key_light_color": "#6ACAE0",
            "key_light_rgba": "rgba(106, 202, 224, 0.42)",
        },
        "basement": {
            "ambient_top": "#1D2024",
            "ambient_mid": "#2D3136",
            "ambient_low": "#171A1E",
            "key_light_color": "#D9B45B",
            "key_light_rgba": "rgba(217, 180, 91, 0.34)",
        },
    }

    # Episode 3 Shot List — rot: 0 locked, zero zoom-in on static photo frames
    shots = [
        # 1. Opening hook: 1998 photo back note callback
        {"id": "E3_S01_note_hook",         "start":   0.00, "end":   9.80, "scene": "vintage_note_closeup", "cam": "static_desk",      "mood": "tense"},
        # 2. Basement descent & dusty archive boxes
        {"id": "E3_S02_basement_enter",    "start":   9.80, "end":  21.10, "scene": "basement_boxes",       "cam": "wide_enter",       "mood": "mystery",  "outfit": "jacket", "emotion": "cautious"},
        {"id": "E3_S03_basement_search",   "start":  21.10, "end":  27.50, "scene": "basement_boxes",       "cam": "med_search",       "mood": "mystery",  "outfit": "jacket", "emotion": "curious"},
        # 3. Old 1984 photograph showing Mert's own face
        {"id": "E3_S04_old_photo_1984",    "start":  27.50, "end":  36.80, "scene": "old_photo_pov",        "cam": "static_photo",     "mood": "dread"},
        # 4. Reading the yellowed handwritten notebook
        {"id": "E3_S05_notebook_entries",  "start":  36.80, "end":  52.00, "scene": "notebook_pov",         "cam": "page_entries",     "mood": "tense"},
        {"id": "E3_S06_notebook_reveal",   "start":  52.00, "end":  57.10, "scene": "notebook_pov",         "cam": "page_saw_him",     "mood": "dread"},
        # 5. Basement door opens (baked door SFX at 57.42s) -> Caretaker confrontation
        {"id": "E3_S07_door_caretaker",    "start":  57.10, "end":  65.00, "scene": "basement_confront",    "cam": "door_reveal",      "mood": "tense",    "caretaker_emo": "stern",   "mert_emo": "startled"},
        {"id": "E3_S08_caretaker_warn",    "start":  65.00, "end":  68.10, "scene": "basement_confront",    "cam": "cu_caretaker",     "mood": "tense",    "caretaker_emo": "stern",   "mert_emo": "serious"},
        {"id": "E3_S09_mert_stands",       "start":  68.10, "end":  71.90, "scene": "basement_confront",    "cam": "cu_mert",          "mood": "tense",    "caretaker_emo": "stern",   "mert_emo": "determined"},
        {"id": "E3_S10_caretaker_averts",  "start":  71.90, "end":  83.20, "scene": "basement_confront",    "cam": "med_two_shot",     "mood": "mystery",  "caretaker_emo": "averted", "mert_emo": "serious"},
        # 6. Tucked paper slip: 02:13 / 6B
        {"id": "E3_S11_slip_0213",         "start":  83.20, "end":  95.10, "scene": "slip_note_closeup",    "cam": "static_slip",      "mood": "dread"},
        # 7. Exact 1:1 Ep1/Ep2 bedroom at NIGHT reading the notebook
        {"id": "E3_S12_bedroom_night",     "start":  95.10, "end": 101.90, "scene": "bedroom_night",        "cam": "med_bed",          "mood": "night",    "emotion": "tired"},
        {"id": "E3_S13_notebook_warning",  "start": 101.90, "end": 105.10, "scene": "notebook_pov",         "cam": "page_no_answer",   "mood": "dread"},
        {"id": "E3_S14_bedroom_look",      "start": 105.10, "end": 108.50, "scene": "bedroom_night",        "cam": "med_alert",        "mood": "tense",    "emotion": "alert"},
        # 8. Whisper "Mert, kapıyı aç." + hallway/door listening
        {"id": "E3_S15_door_whisper",      "start": 108.50, "end": 112.25, "scene": "hallway_door_whisper", "cam": "door_listen",      "mood": "dread"},
        # 9. Twist climax: voice is coming from the EMPTY ROOM inside apartment 6B!
        {"id": "E3_S16_empty_room_twist",  "start": 112.25, "end": HARD_CUT_S, "scene": "empty_room_twist", "cam": "interior_reveal",  "mood": "climax"},
        # 10. End card
        {"id": "E3_S17_end_card",          "start": HARD_CUT_S, "end": total_dur, "scene": "end_card",       "cam": "static",           "mood": "end"},
    ]

    vo, sr = load_wav_mono(VOICE_WAV)
    total_n = int(round(total_dur * sr))
    vo_pad = np.zeros(total_n, dtype=np.float32)
    n_copy = min(len(vo), int(round(HARD_CUT_S * sr)))
    vo_pad[:n_copy] = vo[:n_copy]

    sfx_mgr = SFXManager(cache_dir=Path(REPO) / "assets" / "sfx_cache")

    # room_tone disabled per user request (clean silence between lines, zero hum)
    amb_base = np.zeros(total_n, dtype=np.float32)

    # Real dark riser building toward the twist climax (110.5s -> 118.48s)
    riser_res = sfx_mgr.resolve(SFXRequest(
        tag="dark_riser",
        duration_max=15.0,
        target_db=-16.5,
        fade_in_ms=700.0,
        fade_out_ms=80.0,
    ))
    r0, r1 = int(110.5 * sr), int(HARD_CUT_S * sr)
    r_len = r1 - r0
    if len(riser_res.audio) > 32 and r_len > 32:
        idx = np.linspace(0, len(riser_res.audio) - 1, r_len)
        riser_fit = np.interp(idx, np.arange(len(riser_res.audio)), riser_res.audio).astype(np.float32)
        swell = np.linspace(0.25, 1.0, r_len, dtype=np.float32) ** 1.4
        amb_base[r0:r1] = amb_base[r0:r1] * 0.45 + riser_fit * swell

    # Silence dropouts right before whispered/climax moments (preserving baked door SFX at ~57.42s!)
    dropouts = [
        (53.95, 54.48),   # before whispered "Onu gördüm."
        (108.25, 108.82), # before whispered "Mert, kapıyı aç."
    ]
    amb_L = apply_silence_dropouts(amb_base, dropouts, sr, fade_ms=25.0)
    amb_R = apply_silence_dropouts(amb_base * 0.96, dropouts, sr, fade_ms=25.0)

    sfx_L = np.zeros(total_n, dtype=np.float32)
    sfx_R = np.zeros(total_n, dtype=np.float32)
    imp_L = np.zeros(total_n, dtype=np.float32)
    imp_R = np.zeros(total_n, dtype=np.float32)

    # Note: door opening sound at ~57.42s is ALREADY baked into the user's MP3, so we do NOT double it!
    sfx_plan = [
        {"time": 14.80,  "target": "sfx",    "req": SFXRequest(tag="footstep", surface="carpet", duration_max=1.2, target_db=-16.0)},
        {"time": 15.45,  "target": "sfx",    "req": SFXRequest(tag="footstep", surface="carpet", duration_max=1.2, target_db=-16.5)},
    ]

    sfx_report = [
        {"tag": "dark_riser", "status": riser_res.status, "source_file": Path(riser_res.source_file).name if riser_res.source_file else None},
    ]
    for item in sfx_plan:
        res = sfx_mgr.resolve(item["req"])
        audio = res.audio.copy()
        if item["req"].tag == "footstep" and len(audio) > 32:
            audio = butter_lowpass(audio, sr, 1800.0, 2)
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

    bed_L = apply_silence_dropouts(apply_sidechain_ducking(amb_L + sfx_L, vo_pad, sr, duck_db=-6.0), dropouts, sr, fade_ms=22.0)
    bed_R = apply_silence_dropouts(apply_sidechain_ducking(amb_R + sfx_R, vo_pad, sr, duck_db=-6.0), dropouts, sr, fade_ms=22.0)

    mix_L = vo_pad * 0.96 + bed_L + imp_L * 0.95
    mix_R = vo_pad * 0.96 + bed_R + imp_R * 0.95
    raw_mix = OUT_DIR / "ep3_audio_raw.wav"
    final_mix = OUT_DIR / "ep3_audio_mix.wav"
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
        round(min(1.0, float(np.sqrt(np.mean(vo_pad[int(f * spf):min(len(vo_pad), int((f + 1) * spf))] ** 2))) * 4.5), 4)
        if min(len(vo_pad), int((f + 1) * spf)) > int(f * spf) else 0.0
        for f in range(total_frames)
    ]

    tl_path = OUT_DIR / "timeline_ep3.json"
    tl_path.write_text(json.dumps({
        "version": "ep3-v43-consistent",
        "series": "Bir Kat Yukarı",
        "episode": 3,
        "fps": FPS,
        "total_duration_s": total_dur,
        "total_frames": total_frames,
        "hard_cut_s": HARD_CUT_S,
        "debug_overlay": False,
        "audio_mix": str(final_mix),
        "loudness": {"integrated_lufs": lufs, "true_peak_dbtp": tp},
        "shared_rooms": shared_rooms,
        "captions": captions,
        "shots": shots,
        "sfx_report": sfx_report,
        "dropouts": dropouts,
        "amp_envelope": amp_env,
        "missing_sfx_report": sfx_mgr.missing_report(),
    }, ensure_ascii=False, indent=2), encoding="utf-8")

    print(json.dumps({
        "version": "ep3-v43-consistent",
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

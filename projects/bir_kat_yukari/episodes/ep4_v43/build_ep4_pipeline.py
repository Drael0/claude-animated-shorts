#!/usr/bin/env python3
"""
Bir Kat Yukarı — Episode 4 (V4.3 Continuity-Locked) Audio & Timeline Pipeline Builder.
Strictly follows BOLUM_DEVAMLILIK_KAYDI.md:
- Single narrator voice (uses uploaded MP3 verbatim; keeps baked-in breaths & whispers)
- 100% real CC0 stock SFX via SFXManager (NO sub_bass_impact!)
- Continuous room_tone loop + silence dropouts before whisper twists + real dark_riser
- NO closing end_card (ends directly on final chilling story frame with 60ms audio fade-out)
- Non-breaking Turkish captions (2-4 words, tr-TR uppercase ready)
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

VOICE_WAV = "/home/antigravity/bir-kat-yukari-ep4/voice/voice.wav"
OUT_DIR = Path("/home/antigravity/bir-kat-yukari-ep4/audio")
OUT_DIR.mkdir(parents=True, exist_ok=True)

FPS = 30
HARD_CUT_S = 164.30 # Ends cleanly right after final whisper "Onu bu kez de buldun." (NO end_card!)

# Exact 65 RMS-verified speech segments from Episode 4 voice-over (164.441 s source)
SEGMENTS = [
    (1,    0.22,   0.54, "Mert,", "whisper"),
    (2,    1.06,   1.76, "kapıyı aç.", "whisper"),
    (3,    2.56,   3.92, "Kendi sesimi duyduğum o an", "narrator"),
    (4,    4.18,   5.10, "bir süre hareket edemedim.", "narrator"),
    (5,    6.70,   9.16, "Ses, dairenin içindeki boş odadan geliyordu.", "narrator"),
    (6,    9.78,  12.02, "Elimdeki defteri sıkıca tutarak kapıya yaklaştım.", "narrator"),
    (7,   12.64,  15.70, "Birkaç saniye bekledim ama içeriden başka bir ses gelmedi.", "narrator"),
    (8,   16.14,  17.52, "Sonunda kapıyı yavaşça açtım.", "narrator"),
    (9,   18.16,  18.88, "Oda bomboştu.", "narrator"),
    (10,  19.44,  21.66, "Pencere kapalıydı, perdeler kıpırdamıyordu.", "narrator"),
    (11,  22.20,  23.76, "İçeride benden başka kimse yoktu.", "narrator"),
    (12,  25.32,  28.22, "Yine de az önce duyduğum sesin gerçek olduğundan emindim.", "narrator"),
    (13,  28.74,  30.40, "Telefonumu çıkarıp ses kaydını açtım.", "narrator"),
    (14,  30.80,  32.64, "Belki de duyduklarımın bir açıklaması vardı.", "narrator"),
    (15,  33.12,  34.14, "Bir süre odada bekledim.", "narrator"),
    (16,  34.52,  37.46, "Tam kaydı durduracağım sırada aynı ses yeniden duyuldu.", "narrator"),
    (17,  38.20,  39.30, "Bu sefer beni duydun.", "whisper"),
    (18,  39.94,  41.14, "Ardından sessizlik çöktü.", "narrator"),
    (19,  41.80,  43.22, "Kaydı baştan dinlemeye başladım.", "narrator"),
    (20,  43.64,  46.06, "İlk başta yalnızca kendi nefesimi duyabiliyordum.", "narrator"),
    (21,  46.54,  48.68, "Fakat kaydın sonuna geldiğimde kanım dondu.", "narrator"),
    (22,  49.38,  49.82, "Ses,", "narrator"),
    (23,  50.04,  50.56, "benim sesimdi.", "narrator"),
    (24,  51.34,  53.50, "Üstelik kayıtta söylediğim cümleleri hatırlamıyordum.", "narrator"),
    (25,  54.06,  55.58, "Kaydı tekrar tekrar dinledim.", "narrator"),
    (26,  56.02,  57.80, "Her seferinde aynı sözleri duyuyordum.", "narrator"),
    (27,  58.44,  59.48, "Asansöre binme.", "whisper"),
    (28,  60.04,  62.42, "Ertesi gün bu olayın peşini bırakmamaya karar verdim.", "narrator"),
    (29,  62.94,  65.96, "Apartmanda uzun zamandır yaşayan bir komşuyla karşılaştığımda,", "narrator"),
    (30,  66.26,  69.18, "ona asansörün bazen kendi kendine durup durmadığını sordum.", "narrator"),
    (31,  69.72,  71.00, "Önce sorumu geçiştirdi.", "narrator"),
    (32,  71.24,  74.62, "Ancak yedinci kattan bahsettiğimde yüzündeki ifade değişti.", "narrator"),
    (33,  75.02,  77.00, "Bir süre etrafına baktıktan sonra bana,", "narrator"),
    (34,  77.34,  80.10, "O katı gördüysen artık görmemiş gibi davranamazsın, dedi.", "neighbor"),
    (35,  81.00,  83.84, "Daha fazlasını sormama fırsat vermeden yanımdan uzaklaştı.", "narrator"),
    (36,  84.38,  87.06, "O akşam defterdeki notları yeniden incelemeye başladım.", "narrator"),
    (37,  87.52,  91.38, "Eski kiracının yazdıkları arasında asansörle ilgili birkaç çizim vardı.", "narrator"),
    (38,  91.74,  93.36, "Birinin yanında şu cümle yazılıydı.", "narrator"),
    (39,  93.80,  95.96, "Bazı geceler asansör seni götürmez.", "note"),
    (40,  96.28,  97.88, "Seni hatırladığın yere geri getirir.", "note"),
    (41,  98.52, 104.00, "Ne anlama geldiğini çözmeye çalışırken koridordan asansörün çalıştığını gösteren o tanıdık ses geldi.", "narrator"),
    (42, 104.54, 105.72, "Kapımı açıp dışarı çıktım.", "narrator"),
    (43, 106.14, 109.12, "Asansörün kapısı aralanmıştı ama içeride kimse yoktu.", "narrator"),
    (44, 109.52, 110.68, "Kat göstergesine baktım.", "narrator"),
    (45, 111.06, 115.28, "Önce bulunduğum katı gösterdi, sonra rakamlar birer birer değişmeye başladı.", "narrator"),
    (46, 115.74, 121.90, "Asansörün yukarı çıktığını biliyordum ama göstergede gördüğüm rakamlar arasında yedinin belirmesiyle her şey durdu.", "narrator"),
    (47, 122.42, 123.04, "İçeri girmedim.", "narrator"),
    (48, 123.48, 125.48, "Bunun yerine koridorun sonundaki aynaya baktım.", "narrator"),
    (49, 126.06, 127.02, "Kendi yansımamı gördüm.", "narrator"),
    (50, 127.54, 131.22, "Fakat arkamda, koridorun karanlığında duran başka bir silüet daha vardı.", "narrator"),
    (51, 131.78, 132.16, "Hızla", "narrator"),
    (52, 132.50, 133.46, "arkamı döndüm.", "narrator"),
    (53, 133.82, 134.42, "Kimse yoktu.", "narrator"),
    (54, 134.76, 136.92, "Yeniden aynaya baktığımda silüet kaybolmuştu.", "narrator"),
    (55, 137.56, 139.86, "O gece odama döndüğümde tek bir şeyi düşünüyordum.", "narrator"),
    (56, 140.42, 142.78, "Defterdeki eski kiracı da bunları yaşamış mıydı?", "narrator"),
    (57, 143.26, 145.58, "Ve eğer yaşadıysa sonunda ne olmuştu?", "narrator"),
    (58, 145.82, 147.88, "Telefonumdaki ses kaydını son kez açtım.", "narrator"),
    (59, 148.52, 150.96, "Bu kez daha önce fark etmediğim bir ayrıntı duydum.", "narrator"),
    (60, 151.74, 153.82, "Kendi sesim konuşmayı bitirdikten sonra", "narrator"),
    (61, 154.18, 156.54, "kaydın en sonunda başka bir ses daha vardı.", "narrator"),
    (62, 157.14, 157.60, "Çok kısık,", "narrator"),
    (63, 158.14, 159.78, "neredeyse fısıltı kadar uzaktı.", "narrator"),
    (64, 160.34, 162.30, "Ama söylediği şeyi açıkça duyabiliyordum.", "narrator"),
    (65, 163.02, 164.08, "Onu bu kez de buldun.", "whisper"),
]

HIGHLIGHT_RED = {
    "boş", "bomboştu", "dondu", "hatırlamıyordum", "binme", "yedinci",
    "davranamazsın", "götürmez", "yedinin", "durdu", "silüet", "kaybolmuştu",
    "buldun", "duydun", "yoktu", "aç", "kimse",
}
HIGHLIGHT_CYAN = {
    "mert", "ses", "sesimdi", "defteri", "kaydını", "telefonumu", "komşuyla",
    "asansör", "asansörün", "aynaya", "yansımamı", "fısıltı", "kiracı", "kapıyı",
}


def tr_lower(s: str) -> str:
    return s.replace("İ", "i").replace("I", "ı").lower()


def build_words():
    words = []
    for seg_id, t0, t1, text, speaker in SEGMENTS:
        raw_tokens = text.split()
        weights = [max(1.8, len(re.sub(r"[^\wçğıöşüÇĞİÖŞÜ]", "", tok))) + (0.6 if tok[-1] in ",.?" else 0.0) for tok in raw_tokens]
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
    KEEP_SOLO = {"mert,", "ses,", "hızla"}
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
    (OUT_DIR / "words_ep4.json").write_text(
        json.dumps({"segments": SEGMENTS, "words": words}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    captions = chunk_words_non_breaking(words, target_words=3, max_words=4, intra_gap_close_s=0.18)
    captions = merge_orphan_captions(captions)

    total_dur = round(HARD_CUT_S, 3)
    total_frames = int(round(total_dur * FPS))

    # Episode 4 Shot List — 22 distinct shots, NO end_card, rot: 0 locked!
    shots = [
        # 1. Exact EP3 ending callback: ajar empty room door ("Mert, kapıyı aç.")
        {"id": "E4_S01_ep3_callback",      "start":   0.00, "end":   9.40, "scene": "empty_room_twist",  "cam": "ajar_freeze",       "mood": "dread"},
        # 2. Mert approaches with notebook & slowly opens empty room door
        {"id": "E4_S02_approach_door",     "start":   9.40, "end":  17.75, "scene": "empty_room_twist",  "cam": "approach_open",     "mood": "tense"},
        # 3. Empty room inside — closed window, still curtains, nobody there
        {"id": "E4_S03_empty_room_in",     "start":  17.75, "end":  28.45, "scene": "empty_room_inside", "cam": "wide_empty",        "mood": "eerie"},
        # 4. Phone voice recorder — recording in the empty room
        {"id": "E4_S04_recorder_rec",      "start":  28.45, "end":  37.80, "scene": "voice_recorder",    "cam": "recording_live",    "mood": "mystery"},
        # 5. Whisper twist: "Bu sefer beni duydun."
        {"id": "E4_S05_recorder_spike1",   "start":  37.80, "end":  41.45, "scene": "voice_recorder",    "cam": "spike_heard",       "mood": "dread"},
        # 6. Replaying the recording — Mert freezes hearing his own voice
        {"id": "E4_S06_recorder_play",     "start":  41.45, "end":  57.95, "scene": "voice_recorder",    "cam": "playback_own",      "mood": "tense"},
        # 7. Whisper twist: "Asansöre binme."
        {"id": "E4_S07_recorder_warn",     "start":  57.95, "end":  59.85, "scene": "voice_recorder",    "cam": "spike_elevator",    "mood": "dread"},
        # 8. Next day lobby confrontation with longtime neighbor
        {"id": "E4_S08_neighbor_wide",     "start":  59.85, "end":  69.50, "scene": "neighbor_lobby",    "cam": "two_shot_talk",     "mood": "day",     "nb_emo": "neutral", "mert_emo": "curious"},
        {"id": "E4_S09_neighbor_shift",    "start":  69.50, "end":  77.20, "scene": "neighbor_lobby",    "cam": "cu_neighbor",       "mood": "tense",   "nb_emo": "uneasy",  "mert_emo": "serious"},
        {"id": "E4_S10_neighbor_warn",     "start":  77.20, "end":  84.10, "scene": "neighbor_lobby",    "cam": "cu_neighbor_warn",  "mood": "dread",   "nb_emo": "serious", "mert_emo": "startled"},
        # 9. Evening notebook review — exact 1:1 EP3 notebook style + elevator sketch!
        {"id": "E4_S11_notebook_sketch",   "start":  84.10, "end":  98.20, "scene": "notebook_sketch",   "cam": "elevator_sketch",   "mood": "mystery"},
        # 10. Corridor elevator arrives empty, floor display climbs to red 7
        {"id": "E4_S12_corridor_exit",     "start":  98.20, "end": 109.30, "scene": "corridor_elevator", "cam": "doors_ajar_empty",  "mood": "tense"},
        {"id": "E4_S13_display_to_7",      "start": 109.30, "end": 122.20, "scene": "corridor_elevator", "cam": "display_climb_7",   "mood": "dread"},
        # 11. Corridor mirror — shadowy silhouette standing behind Mert!
        {"id": "E4_S14_mirror_look",       "start": 122.20, "end": 127.30, "scene": "corridor_mirror",   "cam": "mirror_self",       "mood": "mystery"},
        {"id": "E4_S15_mirror_silhouette", "start": 127.30, "end": 131.60, "scene": "corridor_mirror",   "cam": "mirror_sil_appear", "mood": "dread"},
        {"id": "E4_S16_turn_empty",        "start": 131.60, "end": 134.60, "scene": "corridor_mirror",   "cam": "turn_empty_hall",   "mood": "tense"},
        {"id": "E4_S17_mirror_gone",       "start": 134.60, "end": 137.30, "scene": "corridor_mirror",   "cam": "mirror_empty_back", "mood": "mystery"},
        # 12. Exact 1:1 EP1/EP2/EP3 bedroom at NIGHT thinking about former tenant
        {"id": "E4_S18_bedroom_night",     "start": 137.30, "end": 145.70, "scene": "bedroom_night",     "cam": "med_bed_think",     "mood": "night"},
        # 13. Final phone voice recorder replay — faint whisper at the very end!
        {"id": "E4_S19_final_rec_play",    "start": 145.70, "end": 156.80, "scene": "voice_recorder",    "cam": "final_replay",      "mood": "tense"},
        {"id": "E4_S20_final_whisper",     "start": 156.80, "end": HARD_CUT_S, "scene": "voice_recorder", "cam": "final_found_you",  "mood": "climax"},
    ]

    vo, sr = load_wav_mono(VOICE_WAV)
    total_n = int(round(total_dur * sr))
    vo_pad = np.zeros(total_n, dtype=np.float32)
    n_copy = min(len(vo), total_n)
    vo_pad[:n_copy] = vo[:n_copy]

    sfx_mgr = SFXManager(cache_dir=Path(REPO) / "assets" / "sfx_cache")

    # room_tone disabled per user request (clean silence between lines, zero hum)
    amb_base = np.zeros(total_n, dtype=np.float32)

    # Real dark riser building smoothly toward the final whisper twist (154.0 -> 164.3s)
    riser_res = sfx_mgr.resolve(SFXRequest(
        tag="dark_riser",
        duration_max=15.0,
        target_db=-17.0,
        fade_in_ms=800.0,
        fade_out_ms=90.0,
    ))
    r0, r1 = int(154.0 * sr), total_n
    r_len = r1 - r0
    if len(riser_res.audio) > 32 and r_len > 32:
        idx = np.linspace(0, len(riser_res.audio) - 1, r_len)
        riser_fit = np.interp(idx, np.arange(len(riser_res.audio)), riser_res.audio).astype(np.float32)
        swell = np.linspace(0.22, 0.95, r_len, dtype=np.float32) ** 1.4
        amb_base[r0:r1] = amb_base[r0:r1] * 0.45 + riser_fit * swell

    # Silence dropouts right before major whispered twists
    dropouts = [
        (37.55, 38.18),   # before "Bu sefer beni duydun."
        (57.86, 58.42),   # before "Asansöre binme."
        (162.40, 163.00), # before "Onu bu kez de buldun."
    ]
    amb_L = apply_silence_dropouts(amb_base, dropouts, sr, fade_ms=25.0)
    amb_R = apply_silence_dropouts(amb_base * 0.96, dropouts, sr, fade_ms=25.0)

    sfx_L = np.zeros(total_n, dtype=np.float32)
    sfx_R = np.zeros(total_n, dtype=np.float32)

    # Real CC0 stock SFX ONLY — ZERO sub_bass_impact!
    sfx_plan = [
        {"time": 16.45,  "req": SFXRequest(tag="door_wood_creak", query_override="door latch", query_version=2, blacklist_ids=["588509"], duration_max=1.6, target_db=-16.5, fade_in_ms=40.0, fade_out_ms=140.0)},
        {"time": 102.90, "req": SFXRequest(tag="elevator_ding", duration_max=2.5, query_override="elevator bell ding", target_db=-14.5)},
        {"time": 104.80, "req": SFXRequest(tag="elevator_door_open", duration_max=2.5, target_db=-15.0)},
        {"time": 119.50, "req": SFXRequest(tag="elevator_ding", duration_max=2.5, query_override="elevator bell ding", target_db=-13.5)},
        {"time": 124.00, "req": SFXRequest(tag="footstep", surface="carpet", duration_max=1.2, target_db=-16.5)},
        {"time": 124.65, "req": SFXRequest(tag="footstep", surface="carpet", duration_max=1.2, target_db=-17.0)},
    ]

    sfx_report = [
        {"tag": "dark_riser", "status": riser_res.status, "source_file": Path(riser_res.source_file).name if riser_res.source_file else None},
    ]
    for item in sfx_plan:
        res = sfx_mgr.resolve(item["req"])
        audio = res.audio.copy()
        if item["req"].tag == "door_wood_creak" and len(audio) > 32:
            audio = butter_lowpass(audio, sr, 2100.0, 3)
        elif item["req"].tag == "footstep" and len(audio) > 32:
            audio = butter_lowpass(audio, sr, 1800.0, 2)
        if res.status in ("cache_hit", "downloaded"):
            place(sfx_L, audio, item["time"], sr, 1.0)
            place(sfx_R, audio, item["time"], sr, 1.0)
        sfx_report.append({
            "tag": item["req"].tag,
            "status": res.status,
            "source_file": Path(res.source_file).name if res.source_file else None,
        })

    bed_L = apply_silence_dropouts(apply_sidechain_ducking(amb_L + sfx_L, vo_pad, sr, duck_db=-6.0), dropouts, sr, fade_ms=22.0)
    bed_R = apply_silence_dropouts(apply_sidechain_ducking(amb_R + sfx_R, vo_pad, sr, duck_db=-6.0), dropouts, sr, fade_ms=22.0)

    mix_L = vo_pad * 0.96 + bed_L
    mix_R = vo_pad * 0.96 + bed_R

    # Gentle 60ms fade-out at exact end (zero click/pop)
    fn = int(0.06 * sr)
    if fn > 1 and total_n > fn:
        fade = np.linspace(1.0, 0.0, fn, dtype=np.float32)
        mix_L[-fn:] *= fade
        mix_R[-fn:] *= fade

    raw_mix = OUT_DIR / "ep4_audio_raw.wav"
    final_mix = OUT_DIR / "ep4_audio_mix.wav"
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

    tl_path = OUT_DIR / "timeline_ep4.json"
    tl_path.write_text(json.dumps({
        "version": "ep4-v43-consistent",
        "series": "Bir Kat Yukarı",
        "episode": 4,
        "fps": FPS,
        "total_duration_s": total_dur,
        "total_frames": total_frames,
        "hard_cut_s": HARD_CUT_S,
        "debug_overlay": False,
        "audio_mix": str(final_mix),
        "loudness": {"integrated_lufs": lufs, "true_peak_dbtp": tp},
        "captions": captions,
        "shots": shots,
        "sfx_report": sfx_report,
        "dropouts": dropouts,
        "amp_envelope": amp_env,
        "missing_sfx_report": sfx_mgr.missing_report(),
    }, ensure_ascii=False, indent=2), encoding="utf-8")

    print(json.dumps({
        "version": "ep4-v43-consistent",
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

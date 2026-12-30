"""
Reusable Stock SFX Manager (V4) — Zero Procedural/Oscillator Fallback.

Lookup priority for every semantic SFX request:
  1. Local verified cache (`assets/sfx_cache/manifest.json`).
  2. Configured royalty-free API client (Freesound API via `FREESOUND_API_KEY`).
  3. If offline / no API key / no match: record a clear warning in `missing_sfx`
     and return clean silence (NEVER synthesize ugly oscillator sounds).

Includes:
  - Leading/trailing dead silence trimming
  - Normalization to target peak/dBFS
  - Soft fade-in / fade-out
  - Surface-aware EQ filtering for footsteps (`carpet | wood | tile | concrete`)
  - Occlusion filter for behind-door/wall audio (low-pass 950 Hz + subtle reverb)
  - Sidechain ducking (-5 dB to -8 dB while VO speaks)
  - Dramatic silence dropout (`interrupt_ambience: true`)
"""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
import urllib.parse
import urllib.request
import wave
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
from scipy.signal import butter, sosfilt

DEFAULT_CACHE_DIR = Path(__file__).resolve().parents[2] / "assets" / "sfx_cache"

SURFACE_LOWPASS_HZ: Dict[str, Optional[float]] = {
    "carpet": 1100.0,
    "wood": 2800.0,
    "tile": 6500.0,
    "concrete": 5000.0,
}


@dataclass
class SFXRequest:
    tag: str
    duration_max: float = 4.0
    duration_min: float = 0.2
    mood: Optional[str] = None
    surface: Optional[str] = None  # carpet | wood | tile | concrete
    occluded: bool = False         # True => behind door/wall low-pass + reverb
    target_db: float = -10.0
    fade_in_ms: float = 12.0
    fade_out_ms: float = 65.0
    query_override: Optional[str] = None
    query_version: int = 1
    blacklist_ids: List[str] = field(default_factory=list)
    max_high_freq_ratio: Optional[float] = None  # optional acoustic filter (>2.5 kHz ratio)


@dataclass
class SFXCacheEntry:
    tag: str
    surface: Optional[str]
    file: str
    source: str          # "freesound" | "local_library"
    source_id: Optional[str] = None
    license: Optional[str] = None
    duration_s: float = 0.0
    attribution: Optional[str] = None
    query_version: int = 1
    blacklist: List[str] = field(default_factory=list)


@dataclass
class SFXResolveResult:
    request: SFXRequest
    audio: np.ndarray
    sample_rate: int
    status: str          # "cache_hit" | "downloaded" | "missing_silent"
    source_file: Optional[str] = None
    warning: Optional[str] = None


def _db_to_lin(db: float) -> float:
    return float(10.0 ** (db / 20.0))


def _butter_lowpass(sig: np.ndarray, sr: int, cutoff_hz: float, order: int = 4) -> np.ndarray:
    nyq = sr * 0.5
    if cutoff_hz >= nyq * 0.95 or len(sig) < 16:
        return sig
    sos = butter(order, cutoff_hz, btype="low", fs=sr, output="sos")
    return sosfilt(sos, sig).astype(np.float32)


def _butter_highpass(sig: np.ndarray, sr: int, cutoff_hz: float, order: int = 3) -> np.ndarray:
    nyq = sr * 0.5
    if cutoff_hz <= 0 or cutoff_hz >= nyq * 0.95 or len(sig) < 16:
        return sig
    sos = butter(order, cutoff_hz, btype="high", fs=sr, output="sos")
    return sosfilt(sos, sig).astype(np.float32)


def add_room_reverb(sig: np.ndarray, sr: int, decay: float = 0.35, wet: float = 0.26, tail_s: float = 0.0) -> np.ndarray:
    taps = [(23, 0.45), (47, 0.32), (89, 0.22), (149, 0.16), (233, 0.11), (347, 0.07)]
    extra = int(sr * tail_s) if tail_s > 0 else 0
    buf = np.zeros(len(sig) + extra, dtype=np.float32)
    buf[:len(sig)] = sig
    out = buf.copy()
    for ms, gain in taps:
        d = int(sr * ms / 1000.0)
        if 0 < d < len(buf):
            out[d:] += buf[:-d] * gain * decay
    return (buf * (1.0 - wet) + out * wet).astype(np.float32)


def apply_occlusion(sig: np.ndarray, sr: int, cutoff_hz: float = 950.0, wet: float = 0.28) -> np.ndarray:
    """Behind-door / through-wall low-pass + subtle room reverb."""
    filtered = _butter_lowpass(sig, sr, cutoff_hz=cutoff_hz, order=4)
    return add_room_reverb(filtered, sr, decay=0.42, wet=wet)


def apply_uncanny_voice(sig: np.ndarray, sr: int, wet: float = 0.32, semitones: float = -0.4) -> np.ndarray:
    """
    Audible uncanny/doppelganger voice treatment:
      - 180 Hz high-pass (thins chest warmth)
      - -0.4 semitone subtle pitch shift preserving length roughly via linear interp
      - Cold small room reverb (wet ~28-35%, decay 0.9s)
    """
    if len(sig) < 32:
        return sig
    shifted = sig.astype(np.float32)
    if abs(semitones) > 0.01:
        ratio = 2.0 ** (semitones / 12.0)  # < 1 lowers pitch
        idx = np.linspace(0, len(shifted) - 1, int(round(len(shifted) / ratio)))
        shifted = np.interp(idx, np.arange(len(shifted)), shifted).astype(np.float32)
        # Fit cleanly back to original segment length
        if len(shifted) > len(sig):
            shifted = shifted[:len(sig)]
        elif len(shifted) < len(sig):
            shifted = np.pad(shifted, (0, len(sig) - len(shifted)))
    thinned = _butter_highpass(shifted, sr, cutoff_hz=180.0, order=3)
    return (add_room_reverb(thinned, sr, decay=0.90, wet=wet) * 1.02).astype(np.float32)


def apply_surface_filter(sig: np.ndarray, sr: int, surface: Optional[str]) -> np.ndarray:
    if not surface:
        return sig
    cutoff = SURFACE_LOWPASS_HZ.get(surface.lower())
    if cutoff is None:
        return sig
    gain = 0.82 if surface.lower() == "carpet" else 1.0
    return (_butter_lowpass(sig, sr, cutoff_hz=cutoff, order=3) * gain).astype(np.float32)


def trim_silence(sig: np.ndarray, sr: int, threshold_db: float = -42.0, pad_ms: float = 15.0) -> np.ndarray:
    if len(sig) == 0:
        return sig
    thr = _db_to_lin(threshold_db)
    idx = np.where(np.abs(sig) > thr)[0]
    if len(idx) == 0:
        return sig
    pad = int(sr * pad_ms / 1000.0)
    i0 = max(0, int(idx[0]) - pad)
    i1 = min(len(sig), int(idx[-1]) + pad + 1)
    return sig[i0:i1]


def normalize_and_fade(
    sig: np.ndarray,
    sr: int,
    target_db: float = -10.0,
    fade_in_ms: float = 12.0,
    fade_out_ms: float = 65.0,
    max_duration_s: Optional[float] = None,
) -> np.ndarray:
    out = trim_silence(sig.astype(np.float32), sr)
    if len(out) == 0:
        return out
    if max_duration_s is not None and len(out) > int(sr * max_duration_s):
        out = out[: int(sr * max_duration_s)].copy()

    peak = float(np.max(np.abs(out)))
    if peak > 1e-6:
        out = out * (_db_to_lin(target_db) / peak)

    n_in = min(len(out) // 2, int(sr * fade_in_ms / 1000.0))
    n_out = min(len(out) // 2, int(sr * fade_out_ms / 1000.0))
    if n_in > 1:
        out[:n_in] *= np.linspace(0.0, 1.0, n_in, dtype=np.float32)
    if n_out > 1:
        out[-n_out:] *= np.linspace(1.0, 0.0, n_out, dtype=np.float32)
    return out


def apply_sidechain_ducking(
    bed: np.ndarray,
    vo_mono: np.ndarray,
    sr: int,
    duck_db: float = -6.5,
    threshold: float = 0.025,
    attack_ms: float = 35.0,
    release_ms: float = 140.0,
) -> np.ndarray:
    """Smoothly duck ambient/music/continuous SFX by -5..-8 dB whenever VO speaks."""
    n = min(len(bed), len(vo_mono))
    if n == 0:
        return bed
    win = max(1, int(sr * 0.04))
    env = np.convolve(np.abs(vo_mono[:n].astype(np.float32)), np.ones(win, dtype=np.float32) / win, mode="same")
    target = np.where(env > threshold, _db_to_lin(duck_db), 1.0).astype(np.float32)
    smooth_win = max(1, int(sr * ((attack_ms + release_ms) * 0.5) / 1000.0))
    curve = np.convolve(target, np.ones(smooth_win, dtype=np.float32) / smooth_win, mode="same")
    out = bed.copy().astype(np.float32)
    out[:n] *= curve
    return out


def apply_silence_dropouts(
    bed: np.ndarray,
    dropouts: List[Tuple[float, float]],
    sr: int,
    fade_ms: float = 18.0,
) -> np.ndarray:
    """Hard-cut ambient/TV/music beds on dramatic silence beats (`interrupt_ambience: true`)."""
    out = bed.copy().astype(np.float32)
    fade_n = max(1, int(sr * fade_ms / 1000.0))
    for d0, d1 in dropouts:
        a = max(0, int(round(d0 * sr)))
        b = min(len(out), int(round(d1 * sr)))
        if b <= a:
            continue
        out[a:b] = 0.0
        f0 = max(0, a - fade_n)
        if a > f0:
            out[f0:a] *= np.linspace(1.0, 0.0, a - f0, dtype=np.float32)
    return out


def decode_audio_to_mono(path: Path, target_sr: int = 44100) -> np.ndarray:
    """Decode .wav/.mp3/.ogg/.flac into mono float32 numpy array via ffmpeg."""
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf:
        tmp_wav = Path(tf.name)
    try:
        subprocess.run(
            [
                "ffmpeg", "-y", "-i", str(path),
                "-ar", str(target_sr), "-ac", "1", "-c:a", "pcm_s16le",
                str(tmp_wav),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        with wave.open(str(tmp_wav), "rb") as w:
            raw = w.readframes(w.getnframes())
            return np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    finally:
        if tmp_wav.exists():
            tmp_wav.unlink()


class FreesoundClient:
    """Minimal zero-dependency Freesound API v2 client for CC0 royalty-free SFX."""

    BASE_URL = "https://freesound.org/apiv2"

    def __init__(self, api_key: Optional[str] = None, timeout_s: float = 15.0):
        self.api_key = api_key if api_key is not None else os.environ.get("FREESOUND_API_KEY", "").strip()
        self.timeout_s = timeout_s

    @property
    def configured(self) -> bool:
        return bool(self.api_key)

    def search_best(self, req: SFXRequest) -> Optional[dict]:
        if not self.configured:
            return None
        query = req.query_override or req.tag.replace("_", " ")
        if req.surface:
            query = f"{query} {req.surface}"
        if req.mood:
            query = f"{query} {req.mood}"
        flt = f'duration:[{req.duration_min:.1f} TO {req.duration_max:.1f}] license:"Creative Commons 0"'
        params = urllib.parse.urlencode({
            "query": query,
            "filter": flt,
            "sort": "score",
            "fields": "id,name,duration,license,username,previews,num_downloads,avg_rating",
            "page_size": "15",
            "token": self.api_key,
        })
        url = f"{self.BASE_URL}/search/text/?{params}"
        with urllib.request.urlopen(url, timeout=self.timeout_s) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        results = data.get("results") or []
        if not results:
            return None
        q_words = {w.lower() for w in query.split() if len(w) >= 3}
        banned = {"gun", "shot", "ak-47", "rifle", "pistol", "kalashnikov", "explosion", "laser", "robot", "wrestling"}
        scored = []
        for r in results:
            name_l = (r.get("name") or "").lower()
            if any(b in name_l for b in banned) and not (q_words & banned):
                continue
            overlap = sum(1 for w in q_words if w in name_l)
            rating = float(r.get("avg_rating") or 0.0)
            downloads = float(r.get("num_downloads") or 0.0)
            scored.append((overlap * 10.0 + rating + min(downloads, 500.0) * 0.005, r))
        if not scored:
            return None
        scored.sort(key=lambda x: x[0], reverse=True)
        return scored[0][1]

    def download_preview(self, sound_meta: dict, dest_path: Path) -> Path:
        previews = sound_meta.get("previews") or {}
        url = previews.get("preview-hq-mp3") or previews.get("preview-lq-mp3")
        if not url:
            raise RuntimeError(f"No downloadable preview for Freesound ID {sound_meta.get('id')}")
        dest_path.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(url, timeout=self.timeout_s) as resp:
            dest_path.write_bytes(resp.read())
        return dest_path


class SFXManager:
    """
    Central reusable SFX resolver with local manifest cache, optional Freesound API,
    automatic trim/normalize/fade, surface & occlusion filters, and strict
    no-oscillator missing-asset reporting.
    """

    def __init__(
        self,
        cache_dir: Optional[Path] = None,
        sample_rate: int = 44100,
        client: Optional[FreesoundClient] = None,
    ):
        self.cache_dir = Path(cache_dir) if cache_dir else DEFAULT_CACHE_DIR
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.manifest_path = self.cache_dir / "manifest.json"
        self.sample_rate = sample_rate
        self.client = client if client is not None else FreesoundClient()
        self.missing_sfx: List[dict] = []
        self._manifest: Dict[str, dict] = self._load_manifest()

    def _load_manifest(self) -> Dict[str, dict]:
        if not self.manifest_path.exists():
            return {}
        try:
            data = json.loads(self.manifest_path.read_text(encoding="utf-8"))
            return data.get("entries", {}) if isinstance(data, dict) else {}
        except Exception:
            return {}

    def _save_manifest(self) -> None:
        payload = {
            "version": 1,
            "description": "Verified local CC0/royalty-free stock SFX cache manifest.",
            "entries": self._manifest,
        }
        self.manifest_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    @staticmethod
    def _cache_key(tag: str, surface: Optional[str] = None) -> str:
        return f"{tag.strip().lower()}::{surface.strip().lower()}" if surface else tag.strip().lower()

    def register_local_file(
        self,
        tag: str,
        file_path: Path,
        surface: Optional[str] = None,
        license_name: str = "user_provided",
        attribution: Optional[str] = None,
    ) -> SFXCacheEntry:
        """Register an existing verified .wav/.mp3 file in the local SFX cache."""
        p = Path(file_path).resolve()
        if not p.exists():
            raise FileNotFoundError(f"SFX file not found: {p}")
        audio = decode_audio_to_mono(p, self.sample_rate)
        entry = SFXCacheEntry(
            tag=tag,
            surface=surface,
            file=str(p),
            source="local_library",
            license=license_name,
            duration_s=round(len(audio) / self.sample_rate, 3),
            attribution=attribution,
        )
        self._manifest[self._cache_key(tag, surface)] = asdict(entry)
        self._save_manifest()
        return entry

    def _process_clip(self, audio: np.ndarray, req: SFXRequest) -> np.ndarray:
        clip = normalize_and_fade(
            audio,
            self.sample_rate,
            target_db=req.target_db,
            fade_in_ms=req.fade_in_ms,
            fade_out_ms=req.fade_out_ms,
            max_duration_s=req.duration_max,
        )
        if req.surface:
            clip = apply_surface_filter(clip, self.sample_rate, req.surface)
        if req.occluded:
            clip = apply_occlusion(clip, self.sample_rate)
        return clip

    def resolve(self, req: SFXRequest) -> SFXResolveResult:
        # 1. Local cache lookup (exact tag+surface, then tag fallback) with version & blacklist guard
        for key in (self._cache_key(req.tag, req.surface), self._cache_key(req.tag, None)):
            meta = self._manifest.get(key)
            if meta:
                cached_ver = int(meta.get("query_version", 1))
                cached_id = str(meta.get("source_id") or "")
                bl = {str(b) for b in (list(meta.get("blacklist") or []) + list(req.blacklist_ids))}
                if cached_ver < req.query_version or (cached_id and cached_id in bl):
                    # Auto-invalidate stale or blacklisted cache entry
                    continue
                fpath = Path(meta["file"])
                if not fpath.is_absolute():
                    fpath = self.cache_dir / fpath
                if fpath.exists():
                    raw = decode_audio_to_mono(fpath, self.sample_rate)
                    return SFXResolveResult(
                        request=req,
                        audio=self._process_clip(raw, req),
                        sample_rate=self.sample_rate,
                        status="cache_hit",
                        source_file=str(fpath),
                    )

        # 2. Royalty-free API lookup (Freesound)
        if self.client.configured:
            try:
                hit = self.client.search_best(req)
                if hit and str(hit["id"]) in {str(b) for b in req.blacklist_ids}:
                    hit = None
                if hit:
                    safe_name = self._cache_key(req.tag, req.surface).replace("::", "__")
                    dest = self.cache_dir / f"{safe_name}_fs{hit['id']}.mp3"
                    self.client.download_preview(hit, dest)
                    raw = decode_audio_to_mono(dest, self.sample_rate)
                    entry = SFXCacheEntry(
                        tag=req.tag,
                        surface=req.surface,
                        file=dest.name,
                        source="freesound",
                        source_id=str(hit["id"]),
                        license=hit.get("license"),
                        duration_s=round(len(raw) / self.sample_rate, 3),
                        attribution=f"{hit.get('name')} by {hit.get('username')} (Freesound #{hit['id']})",
                        query_version=req.query_version,
                        blacklist=list(req.blacklist_ids),
                    )
                    self._manifest[self._cache_key(req.tag, req.surface)] = asdict(entry)
                    self._save_manifest()
                    return SFXResolveResult(
                        request=req,
                        audio=self._process_clip(raw, req),
                        sample_rate=self.sample_rate,
                        status="downloaded",
                        source_file=str(dest),
                    )
            except Exception as exc:
                warn = f"SFX API fetch failed for '{req.tag}': {exc}"
                self.missing_sfx.append({"tag": req.tag, "surface": req.surface, "reason": warn})
                return SFXResolveResult(
                    request=req,
                    audio=np.zeros(0, dtype=np.float32),
                    sample_rate=self.sample_rate,
                    status="missing_silent",
                    warning=warn,
                )

        # 3. Clean silent fallback + explicit warning (NO oscillator/procedural beep!)
        reason = (
            "FREESOUND_API_KEY not configured and no local cache entry found"
            if not self.client.configured
            else "No matching CC0 sound returned from Freesound API"
        )
        warn = f"MISSING_SFX [{self._cache_key(req.tag, req.surface)}]: {reason}. Silent fallback used (no procedural oscillator)."
        self.missing_sfx.append({"tag": req.tag, "surface": req.surface, "reason": reason})
        return SFXResolveResult(
            request=req,
            audio=np.zeros(0, dtype=np.float32),
            sample_rate=self.sample_rate,
            status="missing_silent",
            warning=warn,
        )

    def missing_report(self) -> dict:
        return {
            "missing_count": len(self.missing_sfx),
            "freesound_configured": self.client.configured,
            "cache_dir": str(self.cache_dir),
            "missing_tags": self.missing_sfx,
        }

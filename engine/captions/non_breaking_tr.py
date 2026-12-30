"""
Non-breaking Turkish subtitle tokenizer (V4).

Prevents compound numbers, clock expressions, floor references, and door/code
identifiers from splitting across two separate caption cards:
  - "ikiyi on üç", "on üç", "yirmi dört", "altıncı kat", "7. kat", "6B", "02:13"
"""

from __future__ import annotations

import re
from typing import Dict, List

TR_LOWER_MAP = str.maketrans({"İ": "i", "I": "ı"})

# Ordered longest-first so compound expressions group greedily
NON_BREAKING_PHRASES = [
    ("ikiyi", "on", "üç"),
    ("bir", "kat", "yukarı"),
    ("on", "bir"),
    ("on", "iki"),
    ("on", "üç"),
    ("on", "dört"),
    ("on", "beş"),
    ("on", "altı"),
    ("on", "yedi"),
    ("on", "sekiz"),
    ("on", "dokuz"),
    ("yirmi", "dört"),
    ("altıncı", "kat"),
    ("altıncı", "kata"),
    ("yedinci", "kat"),
    ("yedinci", "kata"),
    ("yedi", "numaralı"),
    ("altı", "katlı"),
    ("daire", "6b"),
    ("7.", "kat"),
    ("6.", "kat"),
]


def _clean_token(w: str) -> str:
    s = w.translate(TR_LOWER_MAP).lower()
    return re.sub(r"[^a-zçğıöşü0-9.:]", "", s)


def chunk_words_non_breaking(
    words: List[Dict],
    target_words: int = 3,
    max_words: int = 4,
    intra_gap_close_s: float = 0.18,
) -> List[Dict]:
    """
    Group word-level timing dicts into continuous 2-4 word caption cards while
    NEVER splitting non-breaking Turkish compound tokens across cards.
    """
    # Step 1: group by segment_id preserving original order
    by_seg: List[List[Dict]] = []
    cur_seg_id = None
    for w in words:
        sid = w.get("segment_id")
        if cur_seg_id is None or sid != cur_seg_id:
            by_seg.append([w])
            cur_seg_id = sid
        else:
            by_seg[-1].append(w)

    cards: List[Dict] = []

    for seg_words in by_seg:
        # Step 2: collapse non-breaking phrases into atomic groups
        groups: List[List[Dict]] = []
        i = 0
        n = len(seg_words)
        cleaned = [_clean_token(w["word"]) for w in seg_words]
        while i < n:
            matched_len = 0
            for phrase in NON_BREAKING_PHRASES:
                L = len(phrase)
                if i + L <= n and all(cleaned[i + k].rstrip(".,!?;:") == phrase[k] for k in range(L)):
                    matched_len = L
                    break
            # Also keep "N. kat" or bare digits + "kat"/"numaralı" together
            if matched_len == 0 and i + 1 < n:
                t0 = cleaned[i].rstrip(".,")
                t1 = cleaned[i + 1].rstrip(".,")
                if re.fullmatch(r"\d+\.?", t0) and t1 in {"kat", "kata", "katlı", "numaralı", "bölüm"}:
                    matched_len = 2
            if matched_len > 0:
                groups.append(seg_words[i:i + matched_len])
                i += matched_len
            else:
                groups.append([seg_words[i]])
                i += 1

        # Step 3: pack atomic groups into cards without splitting any group
        bucket: List[Dict] = []
        for grp in groups:
            if bucket and len(bucket) + len(grp) > max_words:
                cards.append(_make_card(bucket))
                bucket = []
            bucket.extend(grp)
            if len(bucket) >= target_words and len(bucket) >= 2:
                # Only flush if remaining isn't a lone single-word orphan
                pass
        if bucket:
            cards.append(_make_card(bucket))

    # Close tiny micro-gaps so captions stay continuous through speech
    for k in range(len(cards) - 1):
        gap = cards[k + 1]["start"] - cards[k]["end"]
        if 0 < gap < intra_gap_close_s:
            cards[k]["end"] = cards[k + 1]["start"]

    return cards


def _make_card(chunk: List[Dict]) -> Dict:
    return {
        "segment_id": chunk[0].get("segment_id"),
        "start": chunk[0]["start"],
        "end": chunk[-1]["end"],
        "speaker": chunk[0].get("speaker", "narrator"),
        "text": " ".join(w["word"] for w in chunk),
        "words": [
            {
                "word": w["word"],
                "start": w["start"],
                "end": w["end"],
                "highlight": w.get("highlight", "normal"),
            }
            for w in chunk
        ],
    }

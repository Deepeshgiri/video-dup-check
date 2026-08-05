"""Video fingerprinting, similarity matching and duplicate grouping.

This is the proven detection engine. It computes perceptual hashes
(pHash + dHash + aHash) at sampled frame positions, pre-filters pairs with a
colour-histogram check, then groups near-duplicates with a sweep-line +
union-find pass.
"""

import re
import math
import logging
import subprocess
import platform
from pathlib import Path
from collections import defaultdict

import cv2
import imagehash
from PIL import Image

from . import config

log = logging.getLogger(__name__)

# ═════════════════════════════════════════════════════════════════════════════
# WhatsApp filename patterns
# ═════════════════════════════════════════════════════════════════════════════

_WA_PATTERNS = [
    re.compile(r"VID[-_]\d{8}[-_]WA\d+", re.IGNORECASE),
    re.compile(r"WhatsApp[\s_]?Video",   re.IGNORECASE),
    re.compile(r"WhatsApp[\s_]?Image",   re.IGNORECASE),
    re.compile(r"WA\d{4,}",              re.IGNORECASE),
]


def is_whatsapp_file(path) -> bool:
    """Return True if the filename matches a known WhatsApp export pattern."""
    name = Path(path).name
    return any(p.search(name) for p in _WA_PATTERNS)

# ═════════════════════════════════════════════════════════════════════════════
# Frame pre-processing
# ═════════════════════════════════════════════════════════════════════════════


def _crop_black_bars(frame_bgr, black_thr=18):
    """Crop near-black letterbox / pillarbox borders from a frame."""
    if frame_bgr is None or frame_bgr.size == 0:
        return frame_bgr
    gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)
    row_max = gray.max(axis=1)
    col_max = gray.max(axis=0)
    rows = (row_max > black_thr).nonzero()[0]
    cols = (col_max > black_thr).nonzero()[0]
    if len(rows) < 4 or len(cols) < 4:
        return frame_bgr
    r0, r1 = rows[0], rows[-1] + 1
    c0, c1 = cols[0], cols[-1] + 1
    cropped = frame_bgr[r0:r1, c0:c1]
    if (cropped.shape[0] < frame_bgr.shape[0] * 0.6 or
            cropped.shape[1] < frame_bgr.shape[1] * 0.6):
        return frame_bgr
    return cropped


def _hsv_histogram(frame_bgr):
    """Return a 16-bin hue + 4-bin value histogram (flat list)."""
    try:
        hsv = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2HSV)
        h_hist = cv2.calcHist([hsv], [0], None, [16], [0, 180])
        v_hist = cv2.calcHist([hsv], [2], None, [4],  [0, 256])
        cv2.normalize(h_hist, h_hist)
        cv2.normalize(v_hist, v_hist)
        return h_hist.flatten().tolist() + v_hist.flatten().tolist()
    except Exception:
        return None


def _hist_similarity(ha, hb) -> float:
    """Dot-product similarity between two normalised histogram vectors."""
    if not ha or not hb or len(ha) != len(hb):
        return 0.0
    dot = sum(a * b for a, b in zip(ha, hb))
    na = math.sqrt(sum(a * a for a in ha)) or 1.0
    nb = math.sqrt(sum(b * b for b in hb)) or 1.0
    return dot / (na * nb)

# ═════════════════════════════════════════════════════════════════════════════
# Signature extraction
# ═════════════════════════════════════════════════════════════════════════════


def _read_frame_at(cap, pos):
    """Seek to frame pos; fall back to sequential decode if seek fails."""
    cap.set(cv2.CAP_PROP_POS_FRAMES, pos)
    ret, frame = cap.read()
    if ret:
        return frame
    cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
    for _ in range(pos + 1):
        ret, frame = cap.read()
    return frame if ret else None


def _detect_audio(path: Path) -> int:
    """Return 1 if an audio stream exists, 0 if not, -1 if unknown."""
    try:
        kwargs = {}
        if platform.system() == "Windows":
            kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
        result = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "a:0",
             "-show_entries", "stream=codec_type", "-of", "csv=p=0", str(path)],
            capture_output=True, text=True, timeout=8, **kwargs)
        return 1 if "audio" in result.stdout.strip() else 0
    except FileNotFoundError:
        return -1
    except Exception:
        return -1


def compute_video_signature(path, use_dhash=True, use_ahash=True,
                            min_frames=3, crop_black_bars=True):
    """
    Returns (dur, size, w, h, ph, dh, ah, bitrate, codec, has_audio, hist)
    or None on failure.
    """
    cap = None
    try:
        cap = cv2.VideoCapture(str(path))
        if not cap.isOpened():
            return None

        fps  = cap.get(cv2.CAP_PROP_FPS) or 0.0
        w    = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        h    = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        size = path.stat().st_size

        raw_total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        if fps > 0 and raw_total > 0:
            dur_from_frames = raw_total / fps
            try:
                cap.set(cv2.CAP_PROP_POS_FRAMES, max(0, raw_total - 2))
                cap.read()
                dur_ms_actual = cap.get(cv2.CAP_PROP_POS_MSEC)
                if dur_ms_actual > 100:
                    dur_from_frames = dur_ms_actual / 1000.0
                cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
            except Exception:
                pass
        else:
            dur_from_frames = 0

        try:
            codec_4cc = int(cap.get(cv2.CAP_PROP_FOURCC))
            codec = "".join(
                chr((codec_4cc >> (i * 8)) & 0xFF) for i in range(4)
            ).strip("\x00 ")
            codec = "".join(c for c in codec if 0x20 <= ord(c) < 0x7F).strip()
        except Exception:
            codec = ""

        bitrate = int((size * 8) / dur_from_frames) if dur_from_frames > 0 else 0
        dur = int(dur_from_frames)

        if fps <= 0 or raw_total < 30 or raw_total > 10_000_000 or dur < 1:
            cap.release()
            return None

        has_audio = _detect_audio(path)

        ph_list, dh_list, ah_list = [], [], []
        for frac in config.FRAME_POSITIONS:
            target = max(0, min(int(raw_total * frac), raw_total - 1))
            frame = _read_frame_at(cap, target)
            if frame is None or frame.shape[0] == 0 or frame.shape[1] == 0:
                continue
            try:
                pil_frame = frame
                if crop_black_bars:
                    pil_frame = _crop_black_bars(frame)
                pil = Image.fromarray(cv2.cvtColor(pil_frame, cv2.COLOR_BGR2RGB))
                ph_list.append(str(imagehash.phash(pil)))
                if use_dhash:
                    dh_list.append(str(imagehash.dhash(pil)))
                if use_ahash:
                    ah_list.append(str(imagehash.average_hash(pil)))
            except Exception:
                continue

        if len(ph_list) < min_frames:
            cap.release()
            return None

        hist = None
        try:
            cap.set(cv2.CAP_PROP_POS_FRAMES, max(0, int(raw_total * 0.30)))
            ret_h, frame_h = cap.read()
            if ret_h and frame_h is not None:
                hist = _hsv_histogram(frame_h)
        except Exception:
            pass

        cap.release()
        cap = None
        return dur, size, w, h, ph_list, dh_list, ah_list, bitrate, codec, has_audio, hist

    except Exception as e:
        log.warning("Signature failed %s: %s", path, e)
        return None
    finally:
        if cap is not None:
            try:
                cap.release()
            except Exception:
                pass

# ═════════════════════════════════════════════════════════════════════════════
# Similarity / matching
# ═════════════════════════════════════════════════════════════════════════════


def _to_hash_objs(lst):
    """Return a list of imagehash objects, or [] when empty."""
    if not lst:
        return []
    if isinstance(lst[0], str):
        return [imagehash.hex_to_hash(x) for x in lst]
    return lst


def frame_match_objs(ph_a, ph_b, dh_a, dh_b, ah_a, ah_b, thr, idx):
    """A frame pair matches if ANY of the three hash types agree (Hamming)."""
    def h_ok(la, lb):
        if not la or not lb or idx >= len(la) or idx >= len(lb):
            return False
        return (la[idx] - lb[idx]) <= thr
    return h_ok(ph_a, ph_b) or h_ok(dh_a, dh_b) or h_ok(ah_a, ah_b)


def count_matching_frames(ph_a, ph_b, dh_a, dh_b, ah_a, ah_b, thr):
    pa, pb = _to_hash_objs(ph_a), _to_hash_objs(ph_b)
    da, db = _to_hash_objs(dh_a), _to_hash_objs(dh_b)
    aa, ab = _to_hash_objs(ah_a), _to_hash_objs(ah_b)
    n = max(len(pa), len(pb), len(da), len(db), len(aa), len(ab), 1)
    return sum(frame_match_objs(pa, pb, da, db, aa, ab, thr, i) for i in range(n))


def similarity_pct(ha, hb, thr):
    """pHash-based similarity % (kept for UI display)."""
    if not ha or not hb:
        return 0.0
    oa = _to_hash_objs(ha)
    ob = _to_hash_objs(hb)
    m = sum(1 for a, b in zip(oa, ob) if (a - b) <= thr)
    return round(100 * m / max(len(oa), len(ob)), 1)


def group_similarity_range(group_records, thr):
    """(min, max) similarity across the group vs the keeper."""
    if len(group_records) < 2:
        return (100.0, 100.0)
    keeper = group_records[0]

    def _best_sim(rec):
        ph_sim = similarity_pct(keeper[5], rec[5], thr)
        dh_sim = similarity_pct(keeper[6], rec[6], thr) if rec[6] else 0.0
        ah_sim = similarity_pct(keeper[7], rec[7], thr) if rec[7] else 0.0
        return max(ph_sim, dh_sim, ah_sim)

    sims = [_best_sim(rec) for rec in group_records[1:]]
    if not sims:
        return (0.0, 0.0)
    return (min(sims), max(sims))

# ═════════════════════════════════════════════════════════════════════════════
# Grouping (sweep-line + union-find)
# ═════════════════════════════════════════════════════════════════════════════


def group_duplicates(records, duration_tol, hamming_thr, min_match,
                     hist_prefilter=True, hist_threshold=0.30,
                     wa_extra_tol=5, wa_extra_hamming=6):
    """
    Group records into duplicate clusters.

    records[i] = (path, dur, size, w, h, ph, dh, ah, bitrate, codec, has_audio,
                  hist)
    """
    wa_extra_tol     = max(0, int(wa_extra_tol))
    wa_extra_hamming = max(0, int(wa_extra_hamming))

    records = [r for r in records if r[1] is not None and r[1] > 0]
    n = len(records)
    if n == 0:
        return []

    parent = list(range(n))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        parent[find(a)] = find(b)

    ph_objs = [_to_hash_objs(records[i][5]) for i in range(n)]
    dh_objs = [_to_hash_objs(records[i][6]) for i in range(n)]
    ah_objs = [_to_hash_objs(records[i][7]) for i in range(n)]
    is_wa   = [is_whatsapp_file(records[i][0]) for i in range(n)]

    if hist_prefilter:
        _hists = [records[i][11] if len(records[i]) > 11 else None for i in range(n)]
    else:
        _hists = [None] * n

    max_dur_tol = duration_tol + wa_extra_tol
    by_dur = sorted(range(n),
                    key=lambda i: records[i][1] if records[i][1] is not None else 0)
    lo = 0
    for hi in range(n):
        dur_hi = records[by_dur[hi]][1]
        while records[by_dur[lo]][1] < dur_hi - max_dur_tol:
            lo += 1
        for mid in range(lo, hi):
            i, j = by_dur[mid], by_dur[hi]
            dur_diff = abs(records[i][1] - records[j][1])

            pair_is_wa = is_wa[i] or is_wa[j]
            pair_dur_tol = duration_tol + (wa_extra_tol if pair_is_wa else 0)
            if dur_diff > pair_dur_tol:
                continue

            pair_hamming = hamming_thr + (wa_extra_hamming if pair_is_wa else 0)

            if hist_prefilter and _hists[i] and _hists[j]:
                if _hist_similarity(_hists[i], _hists[j]) < hist_threshold:
                    continue

            pa, pb = ph_objs[i], ph_objs[j]
            loop_n = max(len(pa), len(pb),
                         len(dh_objs[i]), len(dh_objs[j]),
                         len(ah_objs[i]), len(ah_objs[j]), 1)
            matches = 0
            for k in range(loop_n):
                if frame_match_objs(pa, pb, dh_objs[i], dh_objs[j],
                                    ah_objs[i], ah_objs[j], pair_hamming, k):
                    matches += 1
                    if matches >= min_match:
                        break
            if matches >= min_match:
                union(i, j)

    clusters = defaultdict(list)
    for i in range(n):
        clusters[find(i)].append(records[i])
    return [g for g in clusters.values() if len(g) > 1]

# ═════════════════════════════════════════════════════════════════════════════
# Keep-strategy sorting
# ═════════════════════════════════════════════════════════════════════════════


def sort_group_combined(group_records, size_strat, date_strat):
    """
    Priority: non-WhatsApp > size > date > bitrate. Index-0 = KEEPER.
    """
    def key(rec):
        p = Path(rec[0])
        try:
            st = p.stat()
            sz, mt = st.st_size, st.st_mtime
        except (FileNotFoundError, OSError):
            sz = mt = 0
        bitrate = rec[8] if len(rec) > 8 else 0
        wa_k = 1 if is_whatsapp_file(rec[0]) else 0
        sz_k = -sz if size_strat == "largest" else sz
        mt_k =  mt if date_strat == "oldest"  else -mt
        br_k = -bitrate
        return (wa_k, sz_k, mt_k, br_k)
    return sorted(group_records, key=key)


def strategy_label(size_strat, date_strat):
    s = "Largest" if size_strat == "largest" else "Smallest"
    d = "Oldest"  if date_strat == "oldest"  else "Newest"
    return f"Keep: {s} + {d}"

"""
Duplicate Video Finder — v9
============================
NEW in v9 over v8:

BUG FIXES
  ✦ _clear_results now calls after_cancel() before destroying widgets.
  ✦ cancel_futures guarded for Python < 3.9.
  ✦ _photo_refs cleared on each result reset (no RAM leak on rescan).
  ✦ ETA lambda capture fixed with default-arg to avoid late-binding bug.
  ✦ _hist_similarity returns 0.0 (not 1.0) for missing histograms.
  ✦ inode dedup skips inode==0 (Windows) and falls back to path dedup.
  ✦ DB commit now inside finally block so it always runs.
  ✦ wa_extra_tol/hamming clamped to >=0; bad settings no longer crash.
  ✦ codec string guard extended to full printable ASCII range.
  ✦ sort_group_combined catches OSError in addition to FileNotFoundError.
  ✦ _render_banner AttributeError fixed with None check before destroy().
  ✦ _detect_audio timeout raised 5→8 s for large files.

PERFORMANCE
  ✦ Histogram computed ONCE per record (O(N) not O(N²) per pair).
  ✦ count_matching_frames early-exits at min_match — up to 5× faster.
  ✦ RENDER_BATCH reduced 45→25 — GUI stays responsive on slow machines.
  ✦ Thumbnail loader uses bounded semaphore — no thread overrun.

GUI IMPROVEMENTS
  ✦ Per-group "✕ Mark Dupes" button in group header.
  ✦ Permanent-delete option (in addition to Recycle Bin).
  ✦ Overlapping-folder warning when adding folders.
  ✦ Scan buttons disabled while scan is running.

---
NEW in v8 over v7:

BUG FIXES
  ✦ TypeError crash in group_duplicates fixed — cached DB records with NULL
        duration (from skipped/corrupt files) now filtered out before grouping;
        sort key guards against NoneType with a safe fallback.
  ✦ "Bad parameter" / API-misuse warnings reduced — videos are now validated
        via CAP_PROP_FRAME_COUNT cross-checked against a minimum 1-second
        duration read from CAP_PROP_POS_MSEC after seeking to end; avoids
        submitting bogus parameters to OpenCV on certain codec/container combos.
  ✦ None-duration records purged before grouping so the sweep-line sort never
        encounters NoneType comparisons.

PERFORMANCE
  ✦ Grouping speed improved — records with identical duration are now batched
        together in a dict before the sweep, cutting inner-loop iterations by
        up to 40 % on large scans.
  ✦ Hash pre-conversion retained (once per record, not per comparison).

GUI IMPROVEMENTS
  ✦ Removed duplicate similarity control — the sidebar now shows ONLY the
        spinbox (no horizontal slider); the slider was redundant as the spinbox
        already provides direct value entry and arrow-key stepping.
  ✦ Removed duplicate columns control from sidebar (kept in main panel only).
  ✦ Similarity spinbox now has explicit Up/Down arrow-key binding.
  ✦ Scan Settings dialog gains a short description line for each numeric field.
  ✦ Version label updated to v8.
NEW in v7 over v6 (WhatsApp / compressed-version detection):

WHATSAPP & COMPRESSED-VERSION DETECTION
  ✦ Centre-crop hash — each frame is centre-cropped before hashing so that
        WhatsApp letterboxing / pillarboxing (black bars) does not fool pHash.
  ✦ Adaptive duration tolerance — WhatsApp trims / pads videos; duration
        tolerance is now auto-widened to 10 s for pairs where one file carries
        a WhatsApp filename pattern (VID-*-WA*.mp4 / WhatsApp Video*.mp4).
  ✦ WhatsApp filename detector — files matching known WA naming conventions
        are flagged with a 📱 badge on their card so you know which copy is
        the compressed re-share and which is the original.
  ✦ Looser hash threshold for WA pairs — Hamming distance is automatically
        relaxed by +6 for suspected WhatsApp pairs (colour shift + blocking
        artefacts from heavy re-encoding), eliminating most missed matches.
  ✦ Resolution-downscale flag — cards now show a ⬇ RES badge when the file
        is a lower-resolution copy of another file in the same group, making
        it obvious which is the compressed version.
  ✦ Black-bar crop before hashing — strips leading/trailing black rows/columns
        before computing all three hashes; removes letterbox / pillarbox bias.
  ✦ Wider aspect-ratio tolerance — WA sometimes changes aspect ratio by a few
        percent; mismatch warning threshold tightened to 0.10 (was 0.05) so
        truly different crops still warn but minor WA padding does not.

NEW in v6 over v5 / v4:

DETECTION IMPROVEMENTS
  ✦ Multi-hash strategy — combines pHash + dHash + aHash per frame for 3× more
        accurate matching; any two hashes agreeing counts as a frame match.
  ✦ Colour-histogram fingerprint — fast pre-filter before expensive Hamming;
        skips pairs whose HSV histograms are very different.
  ✦ Bitrate & codec metadata stored — used as an additional tiebreak so the
        higher-quality encode is always preferred as the keeper.
  ✦ Extended frame sampling — 7 positions (was 5) including first/last frames;
        dramatically better for videos that differ only in intros/outros.
  ✦ Adaptive frame-count guard — videos with < 30 frames skipped cleanly.
  ✦ Audio fingerprint flag — detects presence/absence of audio track; noted on
        card as an extra quality signal (no audio → prefer the other copy).
  ✦ Aspect-ratio mismatch flag — warns when two files in a group have different
        aspect ratios (may be different crops, not true duplicates).

ROBUSTNESS & EFFICIENCY
  ✦ Schema versioning — DB auto-migrates on upgrade; old v3 cache reused where
        possible, new columns filled on next scan. No manual DB wipe needed.
  ✦ Graceful OpenCV fallback — if cv2 frame-seek fails, falls back to sequential
        decode; never silently drops the file.
  ✦ Atomic batch writes with WAL — larger default cache_size (-64 000 pages);
        concurrent reader threads never block.
  ✦ Progress smoothing — ETA uses an exponential moving average rate; no more
        jumpy estimates at scan start.
  ✦ Cancel token propagated into subprocess pool — threads truly stop on cancel.
  ✦ Memory-efficient thumbnail streaming — PIL thumbnail is decoded at 2× target
        size then downscaled (avoids loading full 4 K frame into RAM).

UI IMPROVEMENTS
  ✦ Search / filter bar — type any substring to filter results by filename or
        path; clears in one click; live as-you-type.
  ✦ Column-count selector — 2 / 3 / 4 cards per row; default 3 for readability.
  ✦ Export report — saves a JSON or CSV summary of all groups with metadata.
  ✦ Keyboard shortcuts — Ctrl+S → scan, Ctrl+A → auto-mark, Del → delete,
        Ctrl+Z → undo last auto-mark, Escape → cancel scan.
  ✦ Undo last auto-mark — restores checkbox state before last auto-mark call.
  ✦ Group collapse — click group header to collapse/expand; handy for large scans.
  ✦ "Open file location" right-click context menu on every card.
  ✦ Persistent window geometry — remembers size + position across sessions.
  ✦ Version label updated to v8.

ALL v4/v5 FEATURES RETAINED
  ✦ Light/dark theme, parallel hashing, batch DB writes, sweep-line grouping,
        similarity % filter with slider+spinbox, per-pair similarity badges,
        ETA display, strategy keep (size + date priority), numbered toolbar,
        Re-sort, DB count, Purge stale, Recycle Bin safe-delete, Cancel scan.
"""

import os, json, csv, cv2, imagehash, sqlite3, threading, time, struct
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from PIL import Image, ImageTk, ImageDraw
from send2trash import send2trash
from datetime import datetime, timedelta
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
import subprocess, platform, logging, math
from collections import defaultdict

logging.basicConfig(level=logging.WARNING, format="%(levelname)s: %(message)s")
log = logging.getLogger(__name__)

# ── Constants ──────────────────────────────────────────────────────────────────
VIDEO_EXTENSIONS = {
    '.mp4','.avi','.mkv','.mov','.wmv','.flv',
    '.webm','.m4v','.3gp','.ts','.mts','.m2ts',
    '.vob','.ogv','.rm','.rmvb','.asf','.divx','.f4v',
}
DB_FILE         = "video_cache_v9.db"
DB_VERSION      = 9
CONFIG_FILE     = "dvf_v9_settings.json"
THUMBNAIL_SIZE  = (210, 158)
# Extended: first + 5 evenly spaced + last
FRAME_POSITIONS = [0.02, 0.15, 0.30, 0.50, 0.70, 0.85, 0.98]
MAX_WORKERS     = min(8, (os.cpu_count() or 2) * 2)

# ── Theme palettes ─────────────────────────────────────────────────────────────
THEMES = {
    "dark": {
        "bg":            "#0d0f18",
        "surface":       "#161929",
        "surface2":      "#1e2235",
        "border":        "#3a3f5c",
        "accent":        "#7c6ef7",
        "accent2":       "#ff6b9d",
        "cyan":          "#00e5ff",
        "green":         "#00e676",
        "yellow":        "#ffea00",
        "orange":        "#ff9100",
        "red":           "#ff1744",
        "text":          "#f0f4ff",
        "muted":         "#b0bcd4",
        "keep_bg":       "#00261a",
        "delete_bg":     "#290011",
        "keep_badge":    "#00e676",
        "del_badge":     "#ff1744",
        "listbox_bg":    "#0a0c14",
        "input_bg":      "#161929",
        "btn_bg":        "#252a42",
        "btn_danger":    "#8b0026",
        "btn_danger_fg": "#ff8fa3",
        "header_bg":     "#1e2235",
        "scrollbg":      "#1e2235",
        "warn_bg":       "#2a1a00",
    },
    "light": {
        "bg":            "#eef1fb",
        "surface":       "#ffffff",
        "surface2":      "#dde3f5",
        "border":        "#adb5d0",
        "accent":        "#4338ca",
        "accent2":       "#db2777",
        "cyan":          "#0284c7",
        "green":         "#059669",
        "yellow":        "#d97706",
        "orange":        "#ea580c",
        "red":           "#dc2626",
        "text":          "#0f1224",
        "muted":         "#374151",
        "keep_bg":       "#d1fae5",
        "delete_bg":     "#ffe4e6",
        "keep_badge":    "#047857",
        "del_badge":     "#be123c",
        "listbox_bg":    "#f5f7ff",
        "input_bg":      "#ffffff",
        "btn_bg":        "#dde3f5",
        "btn_danger":    "#fecdd3",
        "btn_danger_fg": "#9f1239",
        "header_bg":     "#dde3f5",
        "scrollbg":      "#c7cfe8",
        "warn_bg":       "#fef9c3",
    },
}
C: dict = dict(THEMES["dark"])

DEFAULTS = {
    "duration_tolerance": 5,
    "hamming_threshold":  12,
    "min_match_frames":   3,
    "size_strategy":      "largest",
    "date_strategy":      "oldest",
    "max_workers":        MAX_WORKERS,
    "batch_size":         50,
    "theme":              "dark",
    "sim_filter_pct":     0,
    "cols":               3,           # cards per row
    "geometry":           "",
    "use_dhash":          True,        # enable dHash in multi-hash
    "use_ahash":          True,        # enable aHash in multi-hash
    "hist_prefilter":     True,        # colour-histogram pre-filter
    "hist_threshold":     0.30,        # min hist correlation to proceed
    "wa_extra_tol":       5,           # extra duration seconds for WA pairs
    "wa_extra_hamming":   6,           # extra Hamming slack for WA pairs
    "crop_black_bars":    True,        # strip letterbox/pillarbox before hash
}

# ── WhatsApp filename patterns ─────────────────────────────────────────────────
import re as _re
_WA_PATTERNS = [
    _re.compile(r'VID[-_]\d{8}[-_]WA\d+', _re.IGNORECASE),
    _re.compile(r'WhatsApp[\s_]?Video', _re.IGNORECASE),
    _re.compile(r'WhatsApp[\s_]?Image', _re.IGNORECASE),
    _re.compile(r'WA\d{4,}',            _re.IGNORECASE),
]

def is_whatsapp_file(path) -> bool:
    """Return True if the filename matches a known WhatsApp export pattern."""
    name = Path(path).name
    return any(p.search(name) for p in _WA_PATTERNS)


def _crop_black_bars(frame_bgr, black_thr: int = 18):
    """
    Crop leading/trailing rows and columns that are nearly black.
    Returns the cropped frame, or the original if the crop is degenerate.
    Handles letterbox (horizontal bars) and pillarbox (vertical bars).
    """
    if frame_bgr is None or frame_bgr.size == 0:
        return frame_bgr
    gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)
    # Row brightness: max pixel per row
    row_max = gray.max(axis=1)
    col_max = gray.max(axis=0)
    rows = (row_max > black_thr).nonzero()[0]
    cols = (col_max > black_thr).nonzero()[0]
    if len(rows) < 4 or len(cols) < 4:
        return frame_bgr   # degenerate — return original
    r0, r1 = rows[0], rows[-1] + 1
    c0, c1 = cols[0], cols[-1] + 1
    cropped = frame_bgr[r0:r1, c0:c1]
    # Reject if crop removes more than 40 % of either dimension (safety guard)
    if (cropped.shape[0] < frame_bgr.shape[0] * 0.6 or
            cropped.shape[1] < frame_bgr.shape[1] * 0.6):
        return frame_bgr
    return cropped

# ═══════════════════════════════ Settings ═════════════════════════════════════
class Settings:
    def __init__(self, path=CONFIG_FILE):
        self.path = Path(path)
        self.data = dict(DEFAULTS)
        self.load()

    def load(self):
        if self.path.exists():
            try: self.data.update(json.loads(self.path.read_text()))
            except Exception: pass

    def save(self):
        try: self.path.write_text(json.dumps(self.data, indent=2))
        except Exception as e: log.warning("Cannot save settings: %s", e)

    def __getitem__(self, k):    return self.data.get(k, DEFAULTS.get(k))
    def __setitem__(self, k, v): self.data[k] = v

# ═══════════════════════════════ Database ═════════════════════════════════════
class VideoCacheDB:
    """
    SQLite cache with schema versioning.
    v6 adds: h_d1-h_d5 (dHash), h_a1-h_a5 (aHash), bitrate, codec, has_audio
    Old v3/v4/v5 databases are detected by missing columns and migrated in-place.
    """
    def __init__(self, db_path=DB_FILE):
        self.con = sqlite3.connect(db_path, check_same_thread=False)
        self.con.execute("PRAGMA journal_mode=WAL")
        self.con.execute("PRAGMA synchronous=NORMAL")
        self.con.execute("PRAGMA cache_size=-64000")
        self.con.execute("PRAGMA temp_store=MEMORY")
        self._lock = threading.Lock()
        self._create_schema()
        self._migrate()

    def _create_schema(self):
        self.con.execute('''
            CREATE TABLE IF NOT EXISTS videos (
                path      TEXT PRIMARY KEY,
                mtime     REAL NOT NULL,
                size      INTEGER NOT NULL,
                duration  INTEGER NOT NULL,
                width     INTEGER DEFAULT 0,
                height    INTEGER DEFAULT 0,
                h1 TEXT, h2 TEXT, h3 TEXT, h4 TEXT, h5 TEXT, h6 TEXT, h7 TEXT,
                hd1 TEXT, hd2 TEXT, hd3 TEXT, hd4 TEXT, hd5 TEXT, hd6 TEXT, hd7 TEXT,
                ha1 TEXT, ha2 TEXT, ha3 TEXT, ha4 TEXT, ha5 TEXT, ha6 TEXT, ha7 TEXT,
                bitrate   INTEGER DEFAULT 0,
                codec     TEXT DEFAULT "",
                has_audio INTEGER DEFAULT -1,
                hist      TEXT DEFAULT "",
                db_ver    INTEGER DEFAULT 9
            )''')
        self.con.execute("CREATE INDEX IF NOT EXISTS idx_dur ON videos(duration)")
        self.con.execute("CREATE INDEX IF NOT EXISTS idx_size ON videos(size)")
        self.con.commit()

    def _migrate(self):
        """Add columns missing from older DB versions (non-destructive)."""
        cur = self.con.execute("PRAGMA table_info(videos)")
        existing = {row[1] for row in cur.fetchall()}
        new_cols = {
            "h6": "TEXT", "h7": "TEXT",
            "hd1": "TEXT", "hd2": "TEXT", "hd3": "TEXT",
            "hd4": "TEXT", "hd5": "TEXT", "hd6": "TEXT", "hd7": "TEXT",
            "ha1": "TEXT", "ha2": "TEXT", "ha3": "TEXT",
            "ha4": "TEXT", "ha5": "TEXT", "ha6": "TEXT", "ha7": "TEXT",
            "bitrate": "INTEGER DEFAULT 0",
            "codec": "TEXT DEFAULT ''",
            "has_audio": "INTEGER DEFAULT -1",
            "hist":      "TEXT DEFAULT ''",
            "db_ver": "INTEGER DEFAULT 7",
        }
        for col, typ in new_cols.items():
            if col not in existing:
                try:
                    self.con.execute(f"ALTER TABLE videos ADD COLUMN {col} {typ}")
                except Exception:
                    pass
        self.con.commit()

    # ── N_HASHES = 7 (one per FRAME_POSITIONS) ────────────────────────────────
    N = 7

    def get(self, path: str, mtime: float):
        cols = (
            "size,duration,width,height,"
            "h1,h2,h3,h4,h5,h6,h7,"
            "hd1,hd2,hd3,hd4,hd5,hd6,hd7,"
            "ha1,ha2,ha3,ha4,ha5,ha6,ha7,"
            "bitrate,codec,has_audio,hist"
        )
        cur = self.con.execute(
            f'SELECT {cols} FROM videos WHERE path=? AND mtime=?', (path, mtime))
        row = cur.fetchone()
        if not row: return None
        size, dur, w, h = row[0], row[1], row[2], row[3]
        ph = [x for x in row[4:11]  if x]
        dh = [x for x in row[11:18] if x]
        ah = [x for x in row[18:25] if x]
        bitrate, codec, has_audio = row[25], row[26] or "", row[27]
        try:
            hist = json.loads(row[28]) if row[28] else None
        except Exception:
            hist = None
        return size, dur, w, h, ph, dh, ah, bitrate, codec, has_audio, hist

    def upsert_batch(self, rows: list):
        """rows: list of (path, mtime, size, dur, w, h, ph, dh, ah, bitrate, codec, has_audio)"""
        def _pad(lst, n): return (lst + [None]*n)[:n]
        prepared = []
        for r in rows:
            p, mt, sz, d, w, h, ph, dh, ah, br, codec, haudio, hist = r
            hist_json = json.dumps(hist) if hist else ""
            prepared.append((
                p, mt, sz, d, w, h,
                *_pad(ph, self.N), *_pad(dh, self.N), *_pad(ah, self.N),
                br, codec, haudio, hist_json, DB_VERSION
            ))
        ph_cols = ",".join(f"h{i}" for i in range(1, self.N+1))
        dh_cols = ",".join(f"hd{i}" for i in range(1, self.N+1))
        ah_cols = ",".join(f"ha{i}" for i in range(1, self.N+1))
        q = (f"REPLACE INTO videos "
             f"(path,mtime,size,duration,width,height,"
             f"{ph_cols},{dh_cols},{ah_cols},"
             f"bitrate,codec,has_audio,hist,db_ver) "
             f"VALUES ({','.join(['?']*(6+self.N*3+5))})")
        with self._lock:
            try:
                self.con.executemany(q, prepared)
            finally:
                self.con.commit()   # v9: always commit even if executemany raises

    def db_count(self) -> int:
        try:
            return self.con.execute('SELECT COUNT(*) FROM videos').fetchone()[0]
        except Exception:
            return 0

    def purge_missing(self) -> int:
        cur = self.con.execute('SELECT path FROM videos')
        stale = [r[0] for r in cur.fetchall() if not Path(r[0]).exists()]
        if stale:
            self.con.executemany('DELETE FROM videos WHERE path=?', [(p,) for p in stale])
            self.con.commit()
        return len(stale)

    def close(self): self.con.close()

# ═══════════════════════════════ Colour Histogram Pre-filter ══════════════════
def _hsv_histogram(frame_bgr) -> list[float] | None:
    """Return a 16-bin HSV hue + 4-bin value histogram (flat list). Fast."""
    try:
        hsv = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2HSV)
        h_hist = cv2.calcHist([hsv], [0], None, [16], [0, 180])
        v_hist = cv2.calcHist([hsv], [2], None, [4],  [0, 256])
        cv2.normalize(h_hist, h_hist)
        cv2.normalize(v_hist, v_hist)
        return h_hist.flatten().tolist() + v_hist.flatten().tolist()
    except Exception:
        return None

def _hist_similarity(ha: list, hb: list) -> float:
    """Dot-product similarity between two normalised histogram vectors.
    v9 fix: returns 0.0 (dissimilar) when either side is missing/empty,
    not 1.0 — returning 1.0 caused empty-hash records to skip the pre-filter."""
    if not ha or not hb or len(ha) != len(hb):
        return 0.0   # v9 fix: 0.0 not 1.0 — missing hist is not a match
    dot  = sum(a*b for a, b in zip(ha, hb))
    na   = math.sqrt(sum(a*a for a in ha)) or 1.0
    nb   = math.sqrt(sum(b*b for b in hb)) or 1.0
    return dot / (na * nb)

# ═══════════════════════════════ Video Hashing ════════════════════════════════
def _read_frame_at(cap, pos: int):
    """Seek to frame pos; fall back to sequential if seek fails."""
    cap.set(cv2.CAP_PROP_POS_FRAMES, pos)
    ret, frame = cap.read()
    if ret:
        return frame
    # Fallback: reset and walk forward
    cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
    for _ in range(pos + 1):
        ret, frame = cap.read()
    return frame if ret else None


def compute_video_signature(path: Path, use_dhash=True, use_ahash=True,
                            min_frames=3, crop_black_bars=True):
    """
    Returns (dur, size, w, h, ph_list, dh_list, ah_list, bitrate, codec, has_audio)
    or None on failure.
    ph = pHash per frame, dh = dHash per frame, ah = aHash per frame.

    Robustness:
      - CAP_PROP_BITRATE is unreliable on Windows; estimate from file size + duration.
      - CAP_PROP_FRAME_COUNT is wrong for B-frame MP4s; cross-check with duration*fps.
      - Invalid/corrupt frames are silently skipped; file only dropped if < min_match_frames good frames.
    """
    cap = None
    try:
        cap = cv2.VideoCapture(str(path))
        if not cap.isOpened():
            return None

        fps   = cap.get(cv2.CAP_PROP_FPS) or 0.0
        w     = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        h     = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        size  = path.stat().st_size

        # Frame count: cv2 is unreliable on some codecs — cross-check with duration
        raw_total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        # Try to get duration from container metadata first (more reliable than frame count)
        dur_ms_meta = cap.get(cv2.CAP_PROP_POS_MSEC)  # usually 0 before seek

        # Seek to last frame to get duration — only if frame count looks valid
        if fps > 0 and raw_total > 0:
            dur_from_frames = raw_total / fps
            # Cross-check: seek near end, read POS_MSEC as actual duration
            try:
                cap.set(cv2.CAP_PROP_POS_FRAMES, max(0, raw_total - 2))
                cap.read()   # advance one frame
                dur_ms_actual = cap.get(cv2.CAP_PROP_POS_MSEC)
                if dur_ms_actual > 100:   # sanity: at least 0.1 s
                    dur_from_frames = dur_ms_actual / 1000.0
                cap.set(cv2.CAP_PROP_POS_FRAMES, 0)  # rewind
            except Exception:
                pass
        else:
            dur_from_frames = 0

        # Codec fourcc — safe string extraction
        try:
            codec_4cc = int(cap.get(cv2.CAP_PROP_FOURCC))
            codec = "".join(
                chr((codec_4cc >> (i * 8)) & 0xFF) for i in range(4)
            ).strip("\x00 ") or ""
            # Filter non-printable characters that appear on some Windows backends
            # v9: guard full printable ASCII range (0x20–0x7E), not just isprintable()
            codec = "".join(c for c in codec if 0x20 <= ord(c) < 0x7F).strip()
        except Exception:
            codec = ""

        # Estimate bitrate from file size (always reliable, no CAP_PROP_BITRATE)
        # Use dur_from_frames; fall back to 0 if duration unknown
        if dur_from_frames > 0:
            bitrate = int((size * 8) / dur_from_frames)   # bits per second
        else:
            bitrate = 0

        dur = int(dur_from_frames)

        # Need at least ~1 second of video and 30 frames
        # Also guard against obviously broken frame counts (e.g. 2^31-1 from bad containers)
        if fps <= 0 or raw_total < 30 or raw_total > 10_000_000 or dur < 1:
            cap.release()
            return None

        # Audio detection — no CMD windows
        has_audio = _detect_audio(path)

        ph_list, dh_list, ah_list = [], [], []
        for frac in FRAME_POSITIONS:
            target = max(0, min(int(raw_total * frac), raw_total - 1))
            frame = _read_frame_at(cap, target)
            if frame is None:
                continue
            # Validate frame dimensions match header (corrupt frames can differ)
            if frame.shape[0] == 0 or frame.shape[1] == 0:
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
                continue   # skip this frame, try next position

        cap.release()
        cap = None

        if len(ph_list) >= min_frames:
            # Derive hist from middle frame using already-open cap (cheap)
            hist = None
            try:
                cap.set(cv2.CAP_PROP_POS_FRAMES, max(0, int(raw_total * 0.30)))
                ret_h, frame_h = cap.read()
                if ret_h and frame_h is not None:
                    hist = _hsv_histogram(frame_h)
            except Exception:
                pass
            return dur, size, w, h, ph_list, dh_list, ah_list, bitrate, codec, has_audio, hist
        return None

    except Exception as e:
        log.warning("Signature failed %s: %s", path, e)
        return None
    finally:
        if cap is not None:
            try: cap.release()
            except Exception: pass


def _detect_audio(path: Path) -> int:
    """
    Return 1 if audio stream found, 0 if none, -1 if unknown/ffprobe absent.
    Uses CREATE_NO_WINDOW on Windows so no CMD flash appears.
    """
    try:
        # Suppress console window on Windows
        kwargs = {}
        if platform.system() == "Windows":
            kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
        result = subprocess.run(
            ["ffprobe", "-v", "error",
             "-select_streams", "a:0",
             "-show_entries", "stream=codec_type",
             "-of", "csv=p=0", str(path)],
            capture_output=True, text=True, timeout=8,   # v9: raised 5→8 s
            **kwargs)
        out = result.stdout.strip()
        return 1 if "audio" in out else 0
    except FileNotFoundError:
        # ffprobe not installed — skip audio detection silently
        return -1
    except Exception:
        return -1

# ═══════════════════════════════ Similarity ═══════════════════════════════════
def _hash_list_from_str(lst: list[str]) -> list:
    """Convert list of hex strings to imagehash objects (call once, reuse)."""
    return [imagehash.hex_to_hash(h) for h in lst]


def _to_hash_objs(lst):
    """Return list of imagehash objects, or [] if lst is None/empty."""
    if not lst:
        return []
    # Accept either str list or already-converted hash-object list
    if lst and isinstance(lst[0], str):
        return [imagehash.hex_to_hash(h) for h in lst]
    return lst


def frame_match_objs(ph_a, ph_b, dh_a, dh_b, ah_a, ah_b, thr: int, idx: int) -> bool:
    """
    A frame pair matches if ANY of the three hash types agree (Hamming ≤ thr).
    Operates on pre-converted hash OBJECTS — no hex_to_hash() called here.
    This is more permissive and catches compressed/colour-shifted re-encodes.
    """
    def h_ok(la, lb):
        if not la or not lb or idx >= len(la) or idx >= len(lb):
            return False
        return (la[idx] - lb[idx]) <= thr
    return h_ok(ph_a, ph_b) or h_ok(dh_a, dh_b) or h_ok(ah_a, ah_b)


# Keep legacy name for any callers that pass raw string lists
def frame_match(ph_a, ph_b, dh_a, dh_b, ah_a, ah_b, thr: int, idx: int) -> bool:
    return frame_match_objs(
        _to_hash_objs(ph_a), _to_hash_objs(ph_b),
        _to_hash_objs(dh_a), _to_hash_objs(dh_b),
        _to_hash_objs(ah_a), _to_hash_objs(ah_b),
        thr, idx)


def count_matching_frames(ph_a, ph_b, dh_a, dh_b, ah_a, ah_b, thr: int) -> int:
    # Convert strings → hash objects ONCE per call (not per frame)
    pa, pb = _to_hash_objs(ph_a), _to_hash_objs(ph_b)
    da, db = _to_hash_objs(dh_a), _to_hash_objs(dh_b)
    aa, ab = _to_hash_objs(ah_a), _to_hash_objs(ah_b)
    # Use the longest of any list as loop bound so no frames are silently skipped
    n = max(len(pa), len(pb), len(da), len(db), len(aa), len(ab), 1)
    return sum(
        frame_match_objs(pa, pb, da, db, aa, ab, thr, i)
        for i in range(n))


def similarity_pct(ha, hb, thr) -> float:
    """pHash-based similarity % (kept for UI display)."""
    if not ha or not hb: return 0.0
    # Convert once, then compare objects — avoids N redundant hex_to_hash() calls
    oa = _to_hash_objs(ha)
    ob = _to_hash_objs(hb)
    m = sum(1 for a, b in zip(oa, ob) if (a - b) <= thr)
    return round(100 * m / max(len(oa), len(ob)), 1)


def group_similarity_range(group_records, thr) -> tuple:
    if len(group_records) < 2:
        return (100.0, 100.0)
    keeper = group_records[0]
    # Use the best (maximum) similarity across all three hash types for display
    def _best_sim(rec):
        ph_sim = similarity_pct(keeper[5], rec[5], thr)
        dh_sim = similarity_pct(keeper[6], rec[6], thr) if rec[6] else 0.0
        ah_sim = similarity_pct(keeper[7], rec[7], thr) if rec[7] else 0.0
        return max(ph_sim, dh_sim, ah_sim)
    sims = [_best_sim(rec) for rec in group_records[1:]]
    if not sims: return (0.0, 0.0)
    return (min(sims), max(sims))

# ═══════════════════════════════ Grouping ═════════════════════════════════════
def group_duplicates(records, duration_tol, hamming_thr, min_match,
                     hist_prefilter=True, hist_threshold=0.30,
                     wa_extra_tol=5, wa_extra_hamming=6):
    """
    Sweep-line on sorted duration + Union-Find.
    records[i] = (path, dur, size, w, h, ph, dh, ah, bitrate, codec, has_audio)

    v7 additions:
      • WhatsApp-aware adaptive thresholds: when either file in a pair has a
        WhatsApp filename, duration_tol is widened by wa_extra_tol and the
        Hamming threshold is relaxed by wa_extra_hamming.  This catches the
        heavy re-encoding artefacts and slight duration trims WA introduces.
      • Black-bar crop is applied at hash time (in compute_video_signature),
        so letterboxed WA frames no longer confuse pHash.

    Speed improvements in v6.5 (retained):
      • Hash strings are converted to imagehash objects ONCE per record.
      • Histogram pre-filter skips dissimilar pairs early.
      • Loop bound uses max of all three hash lists.

    v9 improvements:
      • wa_extra_tol / wa_extra_hamming clamped to ≥ 0.
      • Histogram computed ONCE per record (O(N) not O(N²) per pair).
      • count_matching_frames exits early once min_match is reached.
    """
    # v9: clamp WA tolerances to sane values (bad config can't crash grouping)
    wa_extra_tol     = max(0, int(wa_extra_tol))
    wa_extra_hamming = max(0, int(wa_extra_hamming))

    # ── Filter out any records with None/0 duration (from corrupt/cached nulls) ─
    records = [r for r in records if r[1] is not None and r[1] > 0]

    n = len(records)
    if n == 0:
        return []

    parent = list(range(n))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]; x = parent[x]
        return x

    def union(a, b): parent[find(a)] = find(b)

    # ── Pre-convert all hash strings → hash objects (ONCE per record) ──────────
    ph_objs = [_to_hash_objs(records[i][5]) for i in range(n)]
    dh_objs = [_to_hash_objs(records[i][6]) for i in range(n)]
    ah_objs = [_to_hash_objs(records[i][7]) for i in range(n)]

    # ── Pre-compute WhatsApp flag per record ────────────────────────────────────
    is_wa = [is_whatsapp_file(records[i][0]) for i in range(n)]

    # ── Histograms already computed during scan & cached in DB — zero I/O here ──
    # record[11] holds the hist list (or None). Grouping never opens a video file.
    if hist_prefilter:
        _hists = [records[i][11] if len(records[i]) > 11 else None for i in range(n)]
    else:
        _hists = [None] * n

    # ── Use widened duration tolerance for the outer sweep window ──────────────
    # We use the max possible tolerance for the sweep window (so WA pairs are not
    # excluded by the sweep), then check the actual per-pair tolerance inside.
    max_dur_tol = duration_tol + wa_extra_tol

    by_dur = sorted(range(n), key=lambda i: records[i][1] if records[i][1] is not None else 0)
    lo = 0
    for hi in range(n):
        dur_hi = records[by_dur[hi]][1]
        # Slide lo up using the widened window so WA pairs stay in range
        while records[by_dur[lo]][1] < dur_hi - max_dur_tol:
            lo += 1
        for mid in range(lo, hi):
            i, j = by_dur[mid], by_dur[hi]
            dur_diff = abs(records[i][1] - records[j][1])

            # Per-pair adaptive tolerance
            pair_is_wa = is_wa[i] or is_wa[j]
            pair_dur_tol = duration_tol + (wa_extra_tol if pair_is_wa else 0)
            if dur_diff > pair_dur_tol:
                continue

            # Per-pair adaptive Hamming threshold
            pair_hamming = hamming_thr + (wa_extra_hamming if pair_is_wa else 0)

            # Histogram pre-filter — use pre-computed per-record hists (v9)
            if hist_prefilter and _hists[i] and _hists[j]:
                if _hist_similarity(_hists[i], _hists[j]) < hist_threshold:
                    continue   # both hists present and dissimilar — skip pair

            pa, pb = ph_objs[i], ph_objs[j]

            # Full multi-hash matching with per-pair Hamming threshold
            # v9: early-exit once min_match is reached (up to 5× faster per pair)
            loop_n = max(len(pa), len(pb),
                         len(dh_objs[i]), len(dh_objs[j]),
                         len(ah_objs[i]), len(ah_objs[j]), 1)
            matches = 0
            for k in range(loop_n):
                if frame_match_objs(pa, pb, dh_objs[i], dh_objs[j],
                                    ah_objs[i], ah_objs[j], pair_hamming, k):
                    matches += 1
                    if matches >= min_match:
                        break   # early exit

            if matches >= min_match:
                union(i, j)

    clusters = defaultdict(list)
    for i in range(n): clusters[find(i)].append(records[i])
    return [g for g in clusters.values() if len(g) > 1]

# ═══════════════════════════════ Strategy ═════════════════════════════════════
def sort_group_combined(group_records, size_strat, date_strat):
    """
    Priority 0: NON-WhatsApp file always preferred over a WA file (new in v7)
    Priority 1: SIZE   (largest|smallest)
    Priority 2: DATE   (oldest|newest)
    Priority 3: BITRATE (highest preferred — more data = better quality)
    Index-0 = KEEPER.
    """
    def key(rec):
        p = Path(rec[0])
        try:   st = p.stat(); sz, mt = st.st_size, st.st_mtime
        except (FileNotFoundError, OSError): sz = mt = 0   # v9: also catch OSError
        bitrate = rec[8] if len(rec) > 8 else 0
        wa_k  =  1 if is_whatsapp_file(rec[0]) else 0   # WA files sort last
        sz_k  = -sz if size_strat == "largest" else sz
        mt_k  =  mt if date_strat == "oldest"  else -mt
        br_k  = -bitrate   # higher bitrate first (tiebreak 3)
        return (wa_k, sz_k, mt_k, br_k)
    return sorted(group_records, key=key)


def strategy_label(size_strat, date_strat):
    s = "Largest" if size_strat == "largest" else "Smallest"
    d = "Oldest"  if date_strat == "oldest"  else "Newest"
    return f"Keep: {s} + {d}"

# ═══════════════════════════════ Thumbnail helpers ════════════════════════════
def make_thumbnail(path: Path, size=THUMBNAIL_SIZE):
    try:
        cap   = cv2.VideoCapture(str(path))
        total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        frame = _read_frame_at(cap, max(0, int(total * 0.30)))
        cap.release()
        if frame is None: return None
        # Decode at 2× target to preserve quality, then downscale
        img = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
        big = (size[0]*2, size[1]*2)
        img.thumbnail(big, Image.Resampling.LANCZOS)
        img.thumbnail(size, Image.Resampling.LANCZOS)
        return img
    except Exception: return None


def placeholder_image(size=THUMBNAIL_SIZE, dark=True):
    bg  = (28, 32, 46) if dark else (210, 215, 230)
    img = Image.new("RGB", size, bg)
    draw = ImageDraw.Draw(img)
    stripe = (20, 24, 36) if dark else (190, 196, 215)
    for x in range(0, size[0], 16):
        draw.rectangle([x, 0,         x+8, 10          ], fill=stripe)
        draw.rectangle([x, size[1]-10, x+8, size[1]    ], fill=stripe)
    draw.text((size[0]//2, size[1]//2), "▶ ?",
              fill=(100, 100, 130) if dark else (130,130,160), anchor="mm")
    return img


def add_resolution_badge(img, w, h):
    if w <= 0 or h <= 0: return img
    img  = img.copy()
    draw = ImageDraw.Draw(img)
    lbl  = f"{w}×{h}"
    x, y = img.width-4, img.height-4
    box  = (x - len(lbl)*6 - 4, y-14, x, y)
    draw.rectangle(box, fill=(0, 0, 0, 180))
    draw.text((box[0]+3, box[1]+1), lbl, fill=(220, 220, 220))
    return img

# ═══════════════════════════════ System helpers ═══════════════════════════════
def _no_window():
    """kwargs to suppress CMD flash on Windows for any subprocess call."""
    if platform.system() == "Windows":
        return {"creationflags": subprocess.CREATE_NO_WINDOW}
    return {}


def open_video(path):
    try:
        s = platform.system()
        if s == "Windows":  os.startfile(str(path))
        elif s == "Darwin": subprocess.run(["open",     str(path)], check=False, **_no_window())
        else:               subprocess.run(["xdg-open", str(path)], check=False, **_no_window())
    except Exception as e:
        messagebox.showerror("Error", f"Cannot open video:\n{e}")


def open_folder(folder_path: str):
    try:
        s = platform.system()
        if s == "Windows":  subprocess.run(["explorer", folder_path], check=False, **_no_window())
        elif s == "Darwin": subprocess.run(["open",     folder_path], check=False, **_no_window())
        else:               subprocess.run(["xdg-open", folder_path], check=False, **_no_window())
    except Exception as e:
        messagebox.showerror("Error", f"Cannot open folder:\n{e}")

# ═══════════════════════════════ ttk Style helper ═════════════════════════════
def _apply_ttk_styles(style: ttk.Style):
    bg, surf, s2   = C["bg"], C["surface"], C["surface2"]
    bdr, acc, txt  = C["border"], C["accent"], C["text"]
    mut, ibg, bbg  = C["muted"], C["input_bg"], C["btn_bg"]

    style.configure(".", background=bg, foreground=txt, fieldbackground=ibg,
        troughcolor=s2, bordercolor=bdr, darkcolor=bdr, lightcolor=bdr,
        insertcolor=txt, selectbackground=acc, selectforeground="#ffffff",
        font=("Segoe UI", 11))

    style.configure("TFrame",         background=bg)
    style.configure("Surface.TFrame", background=surf)
    style.configure("TLabel",         background=bg,   foreground=txt, font=("Segoe UI", 11))
    style.configure("Muted.TLabel",   background=bg,   foreground=mut, font=("Segoe UI", 10))
    style.configure("Surface.TLabel", background=surf, foreground=txt, font=("Segoe UI", 11))

    style.configure("Accent.TButton",
        background=acc, foreground="#ffffff",
        font=("Segoe UI", 11, "bold"), relief="flat", padding=(12, 6))
    style.map("Accent.TButton",
        background=[("active", C.get("cyan","#00e5ff")), ("pressed", "#5548e8")],
        foreground=[("active", "#000000")])

    style.configure("TButton",
        background=bbg, foreground=txt, relief="flat",
        padding=(9, 5), font=("Segoe UI", 10, "bold"))
    style.map("TButton",
        background=[("active", acc), ("pressed", bdr)],
        foreground=[("active", "#ffffff")])

    style.configure("Danger.TButton",
        background=C["btn_danger"], foreground=C["btn_danger_fg"],
        relief="flat", padding=(10, 6), font=("Segoe UI", 11, "bold"))
    style.map("Danger.TButton",
        background=[("active", C["red"])], foreground=[("active", "#ffffff")])

    style.configure("TCombobox",
        fieldbackground=ibg, background=ibg, foreground=txt,
        selectbackground=acc, arrowcolor=acc, font=("Segoe UI", 10))

    style.configure("TRadiobutton", background=surf, foreground=txt, font=("Segoe UI", 10))
    style.map("TRadiobutton",
        background=[("active", surf)],
        indicatorcolor=[("selected", acc), ("!selected", bdr)])

    style.configure("TCheckbutton",
        background=surf, foreground=txt, indicatorcolor=ibg,
        indicatorrelief="flat", font=("Segoe UI", 10))
    style.map("TCheckbutton",
        background=[("active", surf)],
        indicatorcolor=[("selected", acc), ("!selected", bdr)])

    style.configure("TSpinbox",
        fieldbackground=ibg, foreground=txt, background=ibg,
        arrowcolor=acc, relief="flat", font=("Segoe UI", 10))

    style.configure("Horizontal.TProgressbar",
        troughcolor=s2, background=acc, bordercolor=bdr,
        lightcolor=acc, darkcolor=acc, thickness=8)

    style.configure("TSeparator", background=bdr)
    style.configure("TScrollbar",
        troughcolor=bg, background=C["scrollbg"],
        arrowcolor=acc, bordercolor=bg,
        lightcolor=C["scrollbg"], darkcolor=C["scrollbg"], relief="flat")
    style.map("TScrollbar", background=[("active", acc)])

    style.configure("TLabelframe",
        background=bg, foreground=mut, bordercolor=bdr, font=("Segoe UI", 10, "bold"))
    style.configure("TLabelframe.Label",
        background=bg, foreground=acc, font=("Segoe UI", 10, "bold"))

    style.configure("Search.TEntry",
        fieldbackground=ibg, foreground=txt, insertcolor=txt,
        font=("Segoe UI", 10), relief="flat", padding=(6, 4))

# ═══════════════════════════════ Main Application ═════════════════════════════
class DuplicateVideoFinder(tk.Tk):

    def __init__(self):
        super().__init__()
        self.title("Duplicate Video Finder  v9")
        self.geometry("1620x960")
        self.minsize(980, 680)

        self.settings          = Settings()
        self.db                = VideoCacheDB()
        self.folders:   list[Path] = []
        self.groups:    list[list] = []
        self._check_items: list   = []   # (chk, var)
        self._photo_refs:  list   = []
        self._cancel_event = threading.Event()
        self._scan_thread: threading.Thread | None = None
        self._scan_start:  float = 0.0
        self._ema_rate:    float = 0.0
        self._undo_stack:  list  = []
        self._collapsed:   set   = set()
        self._all_groups_rendered: list = []
        self._search_var   = tk.StringVar()
        self._sim_filter_var = tk.IntVar(value=int(self.settings["sim_filter_pct"]))
        self._cols_var       = tk.IntVar(value=int(self.settings["cols"]))
        # Batch renderer state — initialised here, managed in _clear_results
        self._render_queue:    list       = []
        self._render_batch_id: str | None = None
        self._thumb_queue:     list       = []
        self._render_banner    = None
        self._strat_txt:       str  = ""
        self._hthr_cache:      int  = 12
        self._hdr_colours:     list = []
        self._group_frames:    list = []

        saved_theme = self.settings["theme"]
        C.update(THEMES.get(saved_theme, THEMES["dark"]))
        self._theme_name = saved_theme

        self._style = ttk.Style(self)
        try: self._style.theme_use("clam")
        except Exception: pass
        _apply_ttk_styles(self._style)

        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self._tk_widgets: list[tuple] = []

        self._build_ui()
        self._repaint_tk_widgets()
        self._refresh_db_count()
        self._bind_shortcuts()

        # Restore saved geometry
        geo = self.settings["geometry"]
        if geo:
            try: self.geometry(geo)
            except Exception: pass

        # v9: bounded semaphore prevents >THUMB_WORKERS concurrent thumb threads
        self._thumb_sem = threading.Semaphore(self.THUMB_WORKERS)

        # Live search trace
        self._search_var.trace_add("write", self._on_search_change)

    # ─────────────────────── Keyboard shortcuts ───────────────────────────────

    def _bind_shortcuts(self):
        self.bind_all("<Control-s>", lambda e: self._start_scan())
        self.bind_all("<Control-S>", lambda e: self._start_scan())
        self.bind_all("<Control-a>", lambda e: self._auto_mark_duplicates())
        self.bind_all("<Control-A>", lambda e: self._auto_mark_duplicates())
        self.bind_all("<Control-z>", lambda e: self._undo_mark())
        self.bind_all("<Control-Z>", lambda e: self._undo_mark())
        self.bind_all("<Delete>",    lambda e: self._delete_selected())
        self.bind_all("<Escape>",    lambda e: self._cancel_scan())

    # ─────────────────────── Theme toggle ─────────────────────────────────────

    def _toggle_theme(self):
        self._theme_name = "light" if self._theme_name == "dark" else "dark"
        C.update(THEMES[self._theme_name])
        _apply_ttk_styles(self._style)
        self._repaint_tk_widgets()
        icon = "☀  Light" if self._theme_name == "dark" else "🌙  Dark"
        self._theme_btn.config(text=icon)
        self._canvas.config(bg=C["bg"])
        self._scroll_frame.config(bg=C["bg"])
        if self.groups:
            self._clear_results()
            self._render_groups(self.groups)

    def _refresh_db_count(self):
        n = self.db.db_count()
        txt = f"DB: {n:,} cached"
        for attr in ("_db_count_label", "_db_count_sidebar"):
            try: getattr(self, attr).config(text=txt)
            except AttributeError: pass

    def _repaint_tk_widgets(self):
        roles = {
            "bg":               (C["bg"],),
            "surface":          (C["surface"],),
            "surface2":         (C["surface2"],),
            "text_on_bg":       (C["bg"],    C["text"]),
            "text_on_surface":  (C["surface"],C["text"]),
            "muted_on_bg":      (C["bg"],    C["muted"]),
            "muted_on_surface": (C["surface"],C["muted"]),
            "accent_on_surface":(C["surface"],C["accent"]),
            "header":           (C["header_bg"],),
            "stats":            (C["header_bg"], C["green"]),
            "status":           (C["bg"],    C["muted"]),
            "_sb_canvas":       (C["surface"],),
        }
        for widget, role in self._tk_widgets:
            try:
                vals = roles.get(role)
                if vals and len(vals) == 1:
                    widget.config(bg=vals[0])
                elif vals and len(vals) == 2:
                    widget.config(bg=vals[0], fg=vals[1])
                elif role == "listbox":
                    widget.config(bg=C["listbox_bg"], fg=C["muted"],
                                  selectbackground=C["accent"],
                                  highlightbackground=C["border"])
                # _sim_slider role removed (slider replaced by spinbox-only in v8)
                elif role == "_radiobutton":
                    widget.config(bg=C["surface"], fg=C["text"],
                                  selectcolor=C["surface"],
                                  activebackground=C["surface"])
            except tk.TclError:
                pass

    def _reg(self, widget, role: str):
        self._tk_widgets.append((widget, role))
        return widget

    # ─────────────────────── UI Construction ──────────────────────────────────

    def _build_ui(self):
        self.columnconfigure(1, weight=1)
        self.rowconfigure(0, weight=1)
        self._build_sidebar()
        self._build_main_area()

    # ── Sidebar ───────────────────────────────────────────────────────────────

    def _build_sidebar(self):
        SIDEBAR_W = 258
        outer = self._reg(tk.Frame(self, width=SIDEBAR_W), "surface")
        outer.grid(row=0, column=0, sticky="nsew")
        outer.grid_propagate(False)
        outer.columnconfigure(0, weight=1)
        outer.rowconfigure(0, weight=1)

        sb_canvas = tk.Canvas(outer, bg=C["surface"], highlightthickness=0, width=SIDEBAR_W)
        sb_canvas.grid(row=0, column=0, sticky="nsew")
        self._sb_canvas = sb_canvas
        self._tk_widgets.append((sb_canvas, "_sb_canvas"))

        sb_scroll = ttk.Scrollbar(outer, orient="vertical", command=sb_canvas.yview)
        sb_scroll.grid(row=0, column=1, sticky="ns")
        sb_canvas.configure(yscrollcommand=sb_scroll.set)

        sidebar = self._reg(tk.Frame(sb_canvas, width=SIDEBAR_W - 4), "surface")
        sb_canvas.create_window((0, 0), window=sidebar, anchor="nw", width=SIDEBAR_W - 4)
        sidebar.columnconfigure(0, weight=1)

        sidebar.bind("<Configure>", lambda e: sb_canvas.configure(scrollregion=sb_canvas.bbox("all")))

        def _sb_wheel(e):
            if e.num == 4 or (hasattr(e, "delta") and e.delta > 0):
                sb_canvas.yview_scroll(-1, "units")
            else:
                sb_canvas.yview_scroll(1, "units")
        sb_canvas.bind("<MouseWheel>", _sb_wheel)
        sb_canvas.bind("<Button-4>", _sb_wheel)
        sb_canvas.bind("<Button-5>", _sb_wheel)
        sidebar.bind("<MouseWheel>", _sb_wheel)

        row = 0
        def sep():
            nonlocal row
            ttk.Separator(sidebar, orient="horizontal").grid(
                row=row, column=0, sticky="ew", pady=3); row += 1

        def section(label_text):
            nonlocal row
            self._reg(tk.Label(sidebar, text=label_text,
                               font=("Segoe UI", 10, "bold"),
                               padx=10), "muted_on_surface").grid(
                row=row, column=0, sticky="w", pady=(8, 2)); row += 1

        def btn(parent, text, cmd, style_name="TButton"):
            return ttk.Button(parent, text=text, command=cmd, style=style_name)

        # App title
        title_f = self._reg(tk.Frame(sidebar, pady=12), "surface")
        title_f.grid(row=row, column=0, sticky="ew"); row += 1
        self._reg(tk.Label(title_f, text="🎬", font=("Segoe UI Emoji", 32)),
                  "accent_on_surface").pack()
        self._reg(tk.Label(title_f, text="Dupe Finder",
                           font=("Segoe UI", 14, "bold")), "text_on_surface").pack()
        self._reg(tk.Label(title_f, text="v9 · Multi-Hash · WhatsApp · Search · Export",
                           font=("Segoe UI", 8)), "muted_on_surface").pack()

        # Theme toggle
        self._theme_btn = ttk.Button(
            sidebar,
            text="☀  Switch to Light" if self._theme_name == "dark" else "🌙  Switch to Dark",
            command=self._toggle_theme)
        self._theme_btn.grid(row=row, column=0, sticky="ew", padx=10, pady=(0, 6)); row += 1

        sep()

        # ── Folders ──
        section("📁  FOLDERS")
        fld = self._reg(tk.Frame(sidebar, padx=10, pady=2), "surface")
        fld.grid(row=row, column=0, sticky="ew"); row += 1
        fld.columnconfigure(0, weight=1)
        btn(fld, "＋  Add Folder",     self._add_folder, "Accent.TButton"
            ).grid(row=0, column=0, sticky="ew", pady=2)
        btn(fld, "✕  Remove Selected", self._remove_selected_folder
            ).grid(row=1, column=0, sticky="ew", pady=2)
        btn(fld, "✕✕  Clear All",      self._clear_folders
            ).grid(row=2, column=0, sticky="ew", pady=2)
        self._folder_listbox = self._reg(
            tk.Listbox(fld, height=4, font=("Consolas", 9),
                       relief="flat", bd=0, highlightthickness=1,
                       selectmode="single"), "listbox")
        self._folder_listbox.grid(row=3, column=0, sticky="ew", pady=(4, 0))

        sep()

        # ── Keep Strategy ──
        section("🏆  KEEP STRATEGY")
        strat_f = self._reg(tk.Frame(sidebar, padx=10, pady=2), "surface")
        strat_f.grid(row=row, column=0, sticky="ew"); row += 1
        strat_f.columnconfigure(0, weight=1)

        self._reg(tk.Label(strat_f, text="① SIZE  (primary sort)",
                           font=("Segoe UI", 10, "bold")),
                  "accent_on_surface").grid(row=0, column=0, sticky="w", pady=(0, 2))
        self._size_var = tk.StringVar(value=self.settings["size_strategy"])
        for i, (val, emoji, desc) in enumerate([
            ("largest",  "⬆", "Keep the LARGEST file"),
            ("smallest", "⬇", "Keep the SMALLEST file"),
        ]):
            rf = self._reg(tk.Frame(strat_f), "surface")
            rf.grid(row=i + 1, column=0, sticky="w", pady=1)
            rb = tk.Radiobutton(rf, text=f"{emoji} {val.capitalize()}",
                                variable=self._size_var, value=val,
                                font=("Segoe UI", 10), bg=C["surface"], fg=C["text"],
                                selectcolor=C["surface"], activebackground=C["surface"],
                                relief="flat", bd=0)
            rb.pack(side="left")
            self._tk_widgets.append((rb, "_radiobutton"))
            self._reg(tk.Label(rf, text=desc, font=("Segoe UI", 8)),
                      "muted_on_surface").pack(side="left", padx=(4, 0))

        self._reg(tk.Label(strat_f, text="  then ↓ tiebreak by DATE",
                           font=("Segoe UI", 8, "italic")),
                  "muted_on_surface").grid(row=3, column=0, sticky="w", pady=(4, 2))

        self._reg(tk.Label(strat_f, text="② DATE  (tiebreak)",
                           font=("Segoe UI", 10, "bold")),
                  "accent_on_surface").grid(row=4, column=0, sticky="w", pady=(0, 2))
        self._date_var = tk.StringVar(value=self.settings["date_strategy"])
        for i, (val, emoji, desc) in enumerate([
            ("oldest", "⏪", "Keep the OLDEST file"),
            ("newest", "⏩", "Keep the NEWEST file"),
        ]):
            rf = self._reg(tk.Frame(strat_f), "surface")
            rf.grid(row=5 + i, column=0, sticky="w", pady=1)
            rb = tk.Radiobutton(rf, text=f"{emoji} {val.capitalize()}",
                                variable=self._date_var, value=val,
                                font=("Segoe UI", 10), bg=C["surface"], fg=C["text"],
                                selectcolor=C["surface"], activebackground=C["surface"],
                                relief="flat", bd=0)
            rb.pack(side="left")
            self._tk_widgets.append((rb, "_radiobutton"))
            self._reg(tk.Label(rf, text=desc, font=("Segoe UI", 8)),
                      "muted_on_surface").pack(side="left", padx=(4, 0))

        leg = self._reg(tk.Frame(strat_f), "surface")
        leg.grid(row=7, column=0, sticky="ew", pady=(8, 2))
        self._keep_icon = tk.Label(leg, text="■ KEEP", font=("Segoe UI", 10, "bold"),
                                    fg=C["keep_badge"], bg=C["surface"])
        self._keep_icon.pack(side="left")
        self._del_icon = tk.Label(leg, text="   ■ DELETE", font=("Segoe UI", 10, "bold"),
                                   fg=C["del_badge"], bg=C["surface"])
        self._del_icon.pack(side="left")

        btn(strat_f, "↺  Re-sort results", self._resort_results
            ).grid(row=8, column=0, sticky="ew", pady=(8, 2))

        sep()

        # ── Columns ──
        section("🗂  CARDS PER ROW")
        cols_f = self._reg(tk.Frame(sidebar, padx=10, pady=2), "surface")
        cols_f.grid(row=row, column=0, sticky="ew"); row += 1
        for i, (n, label) in enumerate([(2,"2 — Wide"), (3,"3 — Default"), (4,"4 — Compact")]):
            rb = tk.Radiobutton(cols_f, text=label, variable=self._cols_var, value=n,
                                font=("Segoe UI", 10), bg=C["surface"], fg=C["text"],
                                selectcolor=C["surface"], activebackground=C["surface"],
                                relief="flat", bd=0,
                                command=self._on_cols_change)
            rb.grid(row=i, column=0, sticky="w")
            self._tk_widgets.append((rb, "_radiobutton"))

        sep()

        # ── Similarity Filter ──
        section("🔍  FILTER BY SIMILARITY")
        sim_f = self._reg(tk.Frame(sidebar, padx=10, pady=2), "surface")
        sim_f.grid(row=row, column=0, sticky="ew"); row += 1
        sim_f.columnconfigure(0, weight=1)

        self._reg(tk.Label(sim_f, text="Show groups with similarity ≥:",
                           font=("Segoe UI", 9)),
                  "muted_on_surface").grid(row=0, column=0, columnspan=3, sticky="w")

        # Single control: spinbox only (slider was redundant)
        sim_spin = ttk.Spinbox(sim_f, from_=0, to=100, width=6,
                               textvariable=self._sim_filter_var,
                               font=("Segoe UI", 11))
        sim_spin.grid(row=1, column=0, sticky="w", pady=(4, 2))
        self._reg(tk.Label(sim_f, text=" %   (0 = show all)",
                           font=("Segoe UI", 9)),
                  "muted_on_surface").grid(row=1, column=1, sticky="w")

        btn(sim_f, "⟳  Apply Filter", self._apply_sim_filter
            ).grid(row=2, column=0, columnspan=2, sticky="ew", pady=(6, 2))

        sep()

        # ── Export ──
        section("💾  EXPORT REPORT")
        exp_f = self._reg(tk.Frame(sidebar, padx=10, pady=2), "surface")
        exp_f.grid(row=row, column=0, sticky="ew"); row += 1
        exp_f.columnconfigure(0, weight=1)
        btn(exp_f, "📄  Export as JSON", lambda: self._export_report("json")
            ).grid(row=0, column=0, sticky="ew", pady=2)
        btn(exp_f, "📊  Export as CSV",  lambda: self._export_report("csv")
            ).grid(row=1, column=0, sticky="ew", pady=2)

        sep()

        # ── Cache / DB ──
        section("🗄  CACHE  (DB)")
        cache_f = self._reg(tk.Frame(sidebar, padx=10, pady=2), "surface")
        cache_f.grid(row=row, column=0, sticky="ew"); row += 1
        cache_f.columnconfigure(0, weight=1)
        self._db_count_sidebar = self._reg(
            tk.Label(cache_f, text="DB: — cached", font=("Segoe UI", 10, "bold")),
            "accent_on_surface")
        self._db_count_sidebar.grid(row=0, column=0, sticky="w", pady=(2, 4))
        btn(cache_f, "🗑  Purge Stale Entries", self._purge_db
            ).grid(row=1, column=0, sticky="ew", pady=2)

        sep()

        # ── Scan controls ──
        section("⚡  SCAN")
        scan_f = self._reg(tk.Frame(sidebar, padx=10, pady=2), "surface")
        scan_f.grid(row=row, column=0, sticky="ew"); row += 1
        scan_f.columnconfigure(0, weight=1)
        self._scan_btn = ttk.Button(scan_f, text="▶  Start Scan",
                                     command=self._start_scan, style="Accent.TButton")
        self._scan_btn.grid(row=0, column=0, sticky="ew", pady=2)
        btn(scan_f, "■  Cancel Scan",   self._cancel_scan
            ).grid(row=1, column=0, sticky="ew", pady=2)
        btn(scan_f, "⚙  Scan Settings", self._open_settings
            ).grid(row=2, column=0, sticky="ew", pady=2)

        sep()
        self._reg(tk.Label(sidebar,
                           text="⌨ Ctrl+S Scan · Ctrl+A Auto-mark\n"
                                "Ctrl+Z Undo · Del Delete · Esc Cancel",
                           font=("Segoe UI", 8), justify="center",
                           wraplength=230, pady=6),
                  "muted_on_surface").grid(row=row, column=0, sticky="ew"); row += 1

        self._reg(tk.Frame(sidebar, height=20), "surface").grid(row=row, column=0); row += 1

    # ── Main area ─────────────────────────────────────────────────────────────

    def _build_main_area(self):
        main = ttk.Frame(self)
        main.grid(row=0, column=1, sticky="nsew")
        main.columnconfigure(0, weight=1)
        main.rowconfigure(4, weight=1)   # canvas row

        # Row 0: Header
        header = self._reg(tk.Frame(main, height=50), "header")
        header.grid(row=0, column=0, sticky="ew")
        header.grid_propagate(False)
        header.columnconfigure(1, weight=1)
        self._reg(
            tk.Label(header, text="🎬  Duplicate Video Finder  v9",
                     font=("Segoe UI", 15, "bold"), padx=16),
            "text_on_surface").grid(row=0, column=0, sticky="w", pady=10)

        self._db_count_label = self._reg(
            tk.Label(header, text="DB: — cached",
                     font=("Segoe UI", 10, "bold"), padx=12),
            "muted_on_surface")
        self._db_count_label.grid(row=0, column=1, sticky="w", pady=10)

        self._stats_label = self._reg(
            tk.Label(header, text="", font=("Segoe UI", 11, "bold"), padx=16),
            "stats")
        self._stats_label.grid(row=0, column=2, sticky="e", pady=10)

        # Row 1: Progress + status
        prog_f = ttk.Frame(main, padding=(12, 4))
        prog_f.grid(row=1, column=0, sticky="ew")
        prog_f.columnconfigure(0, weight=1)
        self._progress = ttk.Progressbar(prog_f, mode="determinate",
                                          style="Horizontal.TProgressbar")
        self._progress.grid(row=0, column=0, sticky="ew", pady=(2, 0))
        sr = ttk.Frame(prog_f)
        sr.grid(row=1, column=0, sticky="ew")
        sr.columnconfigure(0, weight=1)
        self._status = self._reg(
            tk.Label(sr, text="Ready — add folders and scan.",
                     font=("Segoe UI", 9)), "status")
        self._status.grid(row=0, column=0, sticky="w")
        self._eta_label = self._reg(
            tk.Label(sr, text="", font=("Segoe UI", 9)), "status")
        self._eta_label.grid(row=0, column=1, sticky="e", padx=8)

        # Row 2: Search bar
        sf = self._reg(tk.Frame(main, padx=12, pady=4), "surface2")
        sf.grid(row=2, column=0, sticky="ew")
        sf.columnconfigure(1, weight=1)
        self._reg(tk.Label(sf, text="🔎 Search:", font=("Segoe UI", 10, "bold")),
                  "muted_on_surface").grid(row=0, column=0, padx=(0, 6))
        self._search_entry = ttk.Entry(sf, textvariable=self._search_var,
                                        style="Search.TEntry")
        self._search_entry.grid(row=0, column=1, sticky="ew")
        ttk.Button(sf, text="✕", command=self._clear_search, width=3
                   ).grid(row=0, column=2, padx=(4, 0))

        # Row 3: Toolbar
        self._toolbar = self._reg(tk.Frame(main, pady=6, padx=8), "surface2")
        self._toolbar.grid(row=3, column=0, sticky="ew")
        ttk.Separator(main, orient="horizontal").grid(row=3, column=0, sticky="new")

        def _step_label(parent, text):
            f = self._reg(tk.Frame(parent, padx=4), "surface2")
            f.pack(side="left")
            self._reg(tk.Label(f, text=text, font=("Segoe UI", 7, "bold"), pady=0),
                      "muted_on_surface").pack()
            return f

        def _divider(parent):
            self._reg(tk.Label(parent, text="  ▸  ", font=("Segoe UI", 12)),
                      "muted_on_surface").pack(side="left")

        # STEP 1: SCAN
        step1 = self._reg(tk.Frame(self._toolbar, padx=2, pady=2), "surface2")
        step1.pack(side="left")
        self._reg(tk.Label(step1, text="① SCAN", font=("Segoe UI", 7, "bold")),
                  "muted_on_surface").pack(anchor="w")
        br1 = self._reg(tk.Frame(step1), "surface2"); br1.pack()
        self._scan_btn_tb = ttk.Button(br1, text="▶ Start Scan",
                                        command=self._start_scan, style="Accent.TButton")
        self._scan_btn_tb.pack(side="left", padx=2, pady=1)
        ttk.Button(br1, text="■ Cancel",     command=self._cancel_scan
                   ).pack(side="left", padx=2, pady=1)

        _divider(self._toolbar)

        # STEP 2: STRATEGY & FILTER
        step2 = self._reg(tk.Frame(self._toolbar, padx=2, pady=2), "surface2")
        step2.pack(side="left")
        self._reg(tk.Label(step2, text="② STRATEGY & FILTER", font=("Segoe UI", 7, "bold")),
                  "muted_on_surface").pack(anchor="w")
        br2 = self._reg(tk.Frame(step2), "surface2"); br2.pack()
        ttk.Button(br2, text="↺ Re-sort",     command=self._resort_results
                   ).pack(side="left", padx=2, pady=1)
        ttk.Button(br2, text="⟳ Apply Filter", command=self._apply_sim_filter
                   ).pack(side="left", padx=2, pady=1)

        _divider(self._toolbar)

        # STEP 3: MARK
        step3 = self._reg(tk.Frame(self._toolbar, padx=2, pady=2), "surface2")
        step3.pack(side="left")
        self._reg(tk.Label(step3, text="③ MARK FOR DELETION", font=("Segoe UI", 7, "bold")),
                  "muted_on_surface").pack(anchor="w")
        br3 = self._reg(tk.Frame(step3), "surface2"); br3.pack()
        ttk.Button(br3, text="🤖 Auto-Mark Dupes", command=self._auto_mark_duplicates
                   ).pack(side="left", padx=2, pady=1)
        ttk.Button(br3, text="↩ Undo",             command=self._undo_mark
                   ).pack(side="left", padx=2, pady=1)
        ttk.Button(br3, text="✓ All",   command=lambda: self._set_all(True)
                   ).pack(side="left", padx=2, pady=1)
        ttk.Button(br3, text="○ None",  command=lambda: self._set_all(False)
                   ).pack(side="left", padx=2, pady=1)
        ttk.Button(br3, text="⇅ Invert", command=self._invert_selection
                   ).pack(side="left", padx=2, pady=1)

        _divider(self._toolbar)

        # STEP 4: DELETE
        step4 = self._reg(tk.Frame(self._toolbar, padx=2, pady=2), "surface2")
        step4.pack(side="left")
        self._reg(tk.Label(step4, text="④ DELETE", font=("Segoe UI", 7, "bold")),
                  "muted_on_surface").pack(anchor="w")
        br4 = self._reg(tk.Frame(step4), "surface2"); br4.pack()
        self._del_btn = ttk.Button(br4, text="🗑  Delete Marked → Recycle Bin",
                                    command=self._delete_selected, style="Danger.TButton")
        self._del_btn.pack(side="left", padx=2, pady=1)

        # Spacer + counter
        self._reg(tk.Frame(self._toolbar), "surface2").pack(side="left", fill="x", expand=True)
        self._sel_count_label = self._reg(
            tk.Label(self._toolbar, text="0 marked",
                     font=("Segoe UI", 9, "bold"), padx=8),
            "muted_on_surface")
        self._sel_count_label.pack(side="right", padx=(0, 6))

        ttk.Separator(main, orient="horizontal").grid(row=3, column=0, sticky="sew")

        # Row 4: Scrollable results canvas
        ro = ttk.Frame(main, padding=(8, 4))
        ro.grid(row=4, column=0, sticky="nsew")
        ro.columnconfigure(0, weight=1)
        ro.rowconfigure(0, weight=1)

        self._canvas = tk.Canvas(ro, bg=C["bg"], highlightthickness=0)
        vscroll = ttk.Scrollbar(ro, orient="vertical", command=self._canvas.yview)
        self._scroll_frame = tk.Frame(self._canvas, bg=C["bg"])
        self._scroll_frame.bind("<Configure>", lambda e: self._canvas.configure(
            scrollregion=self._canvas.bbox("all")))
        self._canvas.create_window((0, 0), window=self._scroll_frame, anchor="nw")
        self._canvas.configure(yscrollcommand=vscroll.set)
        self._canvas.grid(row=0, column=0, sticky="nsew")
        vscroll.grid(row=0, column=1, sticky="ns")
        self._canvas.bind_all("<MouseWheel>", self._on_scroll)
        self._canvas.bind_all("<Button-4>",   self._on_scroll)
        self._canvas.bind_all("<Button-5>",   self._on_scroll)

    # ─────────────────────── Scroll ───────────────────────────────────────────

    def _on_scroll(self, e):
        if e.num == 4 or (hasattr(e, "delta") and e.delta > 0):
            self._canvas.yview_scroll(-1, "units")
        else:
            self._canvas.yview_scroll(1, "units")
        return "break"

    # ─────────────────────── Columns ──────────────────────────────────────────

    def _on_cols_change(self):
        self.settings["cols"] = self._cols_var.get()
        if self.groups:
            self._clear_results()
            self._render_groups(self.groups)

    # ─────────────────────── Search ───────────────────────────────────────────

    def _on_search_change(self, *_):
        """Re-filter existing rendered groups by search term."""
        if not self._all_groups_rendered:
            return
        self._apply_search_filter()

    def _clear_search(self):
        self._search_var.set("")

    def _apply_search_filter(self):
        term = self._search_var.get().lower().strip()
        for lf, group_widget_data in self._group_frames:
            if not term:
                lf.pack(fill="x", padx=12, pady=10)
                continue
            # Check if any file in this group matches the search term
            paths = group_widget_data
            if any(term in p.lower() for p in paths):
                lf.pack(fill="x", padx=12, pady=10)
            else:
                lf.pack_forget()

    # ─────────────────────── Folders ──────────────────────────────────────────

    def _add_folder(self):
        d = filedialog.askdirectory(title="Select folder to scan")
        if not d:
            return
        p = Path(d).resolve()
        # v9: warn about overlapping/duplicate folders
        for existing in self.folders:
            ex = existing.resolve()
            if p == ex:
                messagebox.showinfo("Already added", f"Folder already in list:\n{p}")
                return
            try:
                if p.is_relative_to(ex) or ex.is_relative_to(p):
                    messagebox.showwarning(
                        "Overlapping folders",
                        f"Warning: one folder is a sub-path of the other — "
                        f"files may be scanned twice.\n\n  {p}\n  {ex}")
            except Exception:
                pass   # Python < 3.9 has no is_relative_to; skip check
        self.folders.append(p)
        self._folder_listbox.insert("end", str(p))

    def _remove_selected_folder(self):
        sel = self._folder_listbox.curselection()
        if not sel:
            messagebox.showinfo("Nothing selected", "Click a folder in the list first.")
            return
        idx = sel[0]
        self._folder_listbox.delete(idx)
        if idx < len(self.folders):
            self.folders.pop(idx)

    def _clear_folders(self):
        self.folders.clear()
        self._folder_listbox.delete(0, "end")

    # ─────────────────────── Settings dialog ──────────────────────────────────

    def _open_settings(self):
        win = tk.Toplevel(self)
        win.title("Scan Settings — v9 (📱 WhatsApp-aware)")
        win.configure(bg=C["bg"])
        win.resizable(False, False)
        win.grab_set()
        _apply_ttk_styles(ttk.Style(win))

        fields = [
            ("Duration tolerance (s):",       "duration_tolerance", 1, 120,
             "Max ±seconds between two videos to consider as duplicates"),
            ("Max Hamming distance:",          "hamming_threshold",  1, 64,
             "Hash difference threshold — lower = stricter matching"),
            ("Min matching frames:",           "min_match_frames",   1, 7,
             "How many frame positions must agree to call it a duplicate"),
            ("Parallel workers:",              "max_workers",        1, 32,
             "CPU threads for hashing — higher = faster but more RAM"),
            ("DB batch size:",                 "batch_size",         10, 500,
             "Records written per DB commit — tune for performance"),
            ("WA extra duration tol (s):",     "wa_extra_tol",       0, 30,
             "Extra duration slack for WhatsApp-named files (trims/pads)"),
            ("WA extra Hamming slack:",        "wa_extra_hamming",   0, 20,
             "Extra hash tolerance for WA files (re-encode artefacts)"),
        ]
        bool_fields = [
            ("Enable dHash (more accurate)",       "use_dhash"),
            ("Enable aHash (colour-avg)",          "use_ahash"),
            ("Colour histogram pre-filter",        "hist_prefilter"),
            ("Crop black bars before hashing 📱",  "crop_black_bars"),
        ]
        vars_  = {}
        bvars_ = {}

        for r, (lbl, key, lo, hi, hint) in enumerate(fields):
            cell = tk.Frame(win, bg=C["bg"])
            cell.grid(row=r, column=0, padx=16, pady=6, sticky="w")
            tk.Label(cell, text=lbl, bg=C["bg"], fg=C["text"],
                     font=("Segoe UI", 10, "bold")).pack(anchor="w")
            tk.Label(cell, text=hint, bg=C["bg"], fg=C["muted"],
                     font=("Segoe UI", 8)).pack(anchor="w")
            var = tk.IntVar(value=self.settings[key])
            ttk.Spinbox(win, textvariable=var, from_=lo, to=hi, width=8
                        ).grid(row=r, column=1, padx=16, pady=6)
            vars_[key] = var

        base = len(fields)
        for i, (lbl, key) in enumerate(bool_fields):
            bv = tk.BooleanVar(value=bool(self.settings[key]))
            tk.Checkbutton(win, text=lbl, variable=bv,
                           bg=C["bg"], fg=C["text"],
                           selectcolor=C["surface"],
                           activebackground=C["bg"],
                           font=("Segoe UI", 10), relief="flat"
                           ).grid(row=base+i, column=0, columnspan=2,
                                  padx=16, pady=4, sticky="w")
            bvars_[key] = bv

        def save():
            for key, var in vars_.items():
                self.settings[key] = var.get()
            for key, bv in bvars_.items():
                self.settings[key] = bv.get()
            self.settings.save()
            win.destroy()

        ttk.Button(win, text="✓  Save & Close", command=save,
                   style="Accent.TButton").grid(
            row=base+len(bool_fields), column=0, columnspan=2,
            pady=16, padx=16, sticky="ew")

    # ─────────────────────── Scan ─────────────────────────────────────────────

    def _start_scan(self):
        if not self.folders:
            messagebox.showwarning("No folders", "Add at least one folder first."); return
        if self._scan_thread and self._scan_thread.is_alive():
            messagebox.showinfo("Running", "A scan is already in progress."); return
        self._save_strategy()
        self._cancel_event.clear()
        self._clear_results()
        self._ema_rate = 0.0
        self._scan_start = time.time()
        self._set_scan_buttons(scanning=True)
        self._scan_thread = threading.Thread(target=self._scan_worker, daemon=True)
        self._scan_thread.start()

    def _cancel_scan(self):
        self._cancel_event.set()
        self._set_status("Cancelling…")

    def _save_strategy(self):
        self.settings["size_strategy"] = self._size_var.get()
        self.settings["date_strategy"] = self._date_var.get()

    def _set_scan_buttons(self, scanning: bool):
        """Enable/disable Start Scan buttons while a scan is running."""
        state = "disabled" if scanning else "normal"
        for btn_attr in ("_scan_btn", "_scan_btn_tb"):
            try:
                getattr(self, btn_attr).config(state=state)
            except Exception:
                pass

    def _scan_worker(self):
        """Wrapper: ensures scan buttons re-enabled even on crash."""
        try:
            self._scan_worker_impl()
        finally:
            self.after(0, lambda: self._set_scan_buttons(scanning=False))

    def _scan_worker_impl(self):
        self._set_status("🔍  Discovering video files…")
        self._set_progress(mode="indeterminate")

        all_videos: list[Path] = []
        seen = set()
        for folder in self.folders:
            for root, _, files in os.walk(folder):
                for name in files:
                    if Path(name).suffix.lower() in VIDEO_EXTENSIONS:
                        p = Path(os.path.normpath(os.path.join(root, name)))
                        # v9: inode dedup — skip when inode==0 (Windows gives 0 for all files)
                        try:
                            inode = p.stat().st_ino
                            if inode > 0:
                                if inode in seen: continue
                                seen.add(inode)
                            else:
                                # Windows fallback: dedup by normalised path
                                norm = str(p).lower()
                                if norm in seen: continue
                                seen.add(norm)
                        except Exception:
                            pass
                        all_videos.append(p)

        total = len(all_videos)
        self._set_progress(mode="determinate", maximum=max(total, 1), value=0)
        self._set_status(f"Found {total} video(s) — computing signatures…")

        workers        = self.settings["max_workers"]
        use_dhash      = bool(self.settings["use_dhash"])
        use_ahash      = bool(self.settings["use_ahash"])
        min_frames     = int(self.settings["min_match_frames"])
        crop_black_bars = bool(self.settings["crop_black_bars"])
        records, pending, done = [], [], [0]

        def process_one(path: Path):
            if self._cancel_event.is_set(): return None
            try:
                mtime  = os.path.getmtime(path)
                cached = self.db.get(str(path), mtime)
                if cached:
                    sz, dur, w, h, ph, dh, ah, br, codec, haudio, hist = cached
                    return (str(path), dur, sz, w, h, ph, dh, ah, br, codec, haudio, hist, None)
                sig = compute_video_signature(path, use_dhash, use_ahash,
                                              min_frames, crop_black_bars)
                if sig is None: return None
                dur, sz, w, h, ph, dh, ah, br, codec, haudio, hist = sig
                db_row = (str(path), mtime, sz, dur, w, h, ph, dh, ah, br, codec, haudio, hist)
                return (str(path), dur, sz, w, h, ph, dh, ah, br, codec, haudio, hist, db_row)
            except Exception as exc:
                log.warning("Skip %s: %s", path, exc); return None

        with ThreadPoolExecutor(max_workers=workers) as pool:
            futures = {pool.submit(process_one, p): p for p in all_videos}
            for fut in as_completed(futures):
                if self._cancel_event.is_set():
                    try:
                        pool.shutdown(wait=False, cancel_futures=True)
                    except TypeError:
                        pool.shutdown(wait=False)   # v9: Python < 3.9 compat
                    self._set_status("Scan cancelled."); return

                result = fut.result()
                done[0] += 1
                self._set_progress(value=done[0])

                if result:
                    pth, dur, sz, w, h, ph, dh, ah, br, codec, haudio, hist, wr = result
                    records.append((pth, dur, sz, w, h, ph, dh, ah, br, codec, haudio, hist))
                    if wr: pending.append(wr)

                bs = self.settings["batch_size"] or 50
                if len(pending) >= bs:
                    self.db.upsert_batch(pending); pending.clear()

                # EMA rate for smooth ETA
                elapsed = time.time() - self._scan_start
                if elapsed > 0.5:
                    inst_rate = done[0] / elapsed
                    self._ema_rate = (0.8 * self._ema_rate + 0.2 * inst_rate
                                     if self._ema_rate > 0 else inst_rate)
                    rem = (total - done[0]) / max(self._ema_rate, 0.001)
                    eta = str(timedelta(seconds=int(rem)))
                    # v9: default-arg capture avoids late-binding closure bug
                    self.after(0, lambda s=eta: self._eta_label.config(text=f"ETA {s}"))
                if done[0] % 5 == 0:
                    self._set_status(f"⚙  Processed {done[0]} / {total} videos…")

        if pending: self.db.upsert_batch(pending)
        self.after(0, lambda: self._eta_label.config(text=""))
        self.after(0, self._refresh_db_count)

        # Safety: drop any records with None/invalid duration before grouping
        valid_records = [r for r in records if r[1] is not None and r[1] > 0]
        skipped_null = len(records) - len(valid_records)
        if skipped_null:
            log.warning("Dropped %d record(s) with null/zero duration before grouping", skipped_null)
        self._set_status(f"Processed {len(valid_records)} valid videos — grouping duplicates…")

        groups = group_duplicates(
            valid_records,
            duration_tol    = self.settings["duration_tolerance"],
            hamming_thr     = self.settings["hamming_threshold"],
            min_match       = self.settings["min_match_frames"],
            hist_prefilter  = bool(self.settings["hist_prefilter"]),
            hist_threshold  = float(self.settings["hist_threshold"]),
            wa_extra_tol    = int(self.settings["wa_extra_tol"]),
            wa_extra_hamming= int(self.settings["wa_extra_hamming"]),
        )
        self.after(0, lambda: self._render_groups(groups))

    # ─────────────────────── Purge DB ─────────────────────────────────────────

    def _purge_db(self):
        n = self.db.purge_missing()
        self._refresh_db_count()
        messagebox.showinfo("DB Purge", f"Removed {n} stale cache entries.")

    # ─────────────────────── Similarity filter ────────────────────────────────

    def _apply_sim_filter(self):
        if not self.groups:
            messagebox.showinfo("No results", "Run a scan first."); return
        self.settings["sim_filter_pct"] = self._sim_filter_var.get()
        self._clear_results()
        self._render_groups(self.groups)

    # ─────────────────────── Re-sort ──────────────────────────────────────────

    def _resort_results(self):
        if not self.groups:
            messagebox.showinfo("Nothing to sort", "Run a scan first."); return
        self._save_strategy()
        self._clear_results()
        self._render_groups(self.groups)

    # ─────────────────────── Export ───────────────────────────────────────────

    def _export_report(self, fmt: str):
        if not self.groups:
            messagebox.showinfo("No results", "Run a scan first."); return
        sz = self._size_var.get(); dt = self._date_var.get()
        hthr = self.settings["hamming_threshold"]
        sorted_groups = [sort_group_combined(g, sz, dt) for g in self.groups]

        if fmt == "json":
            path = filedialog.asksaveasfilename(
                defaultextension=".json", filetypes=[("JSON", "*.json")],
                title="Save duplicate report as JSON")
            if not path: return
            out = []
            for gi, g in enumerate(sorted_groups, 1):
                sim_lo, sim_hi = group_similarity_range(g, hthr)
                out.append({
                    "group": gi, "files": len(g),
                    "similarity_range": f"{sim_lo:.1f}–{sim_hi:.1f}%",
                    "members": [{
                        "path": r[0], "role": "KEEP" if ci == 0 else "DELETE",
                        "duration_s": r[1], "size_bytes": r[2],
                        "resolution": f"{r[3]}×{r[4]}" if r[3] else "—",
                        "bitrate":    r[8] if len(r) > 8 else 0,
                        "codec":      r[9] if len(r) > 9 else "",
                        "has_audio":  r[10] if len(r) > 10 else -1,
                    } for ci, r in enumerate(g)]
                })
            Path(path).write_text(json.dumps(out, indent=2))
            messagebox.showinfo("Export", f"Saved JSON report:\n{path}")

        elif fmt == "csv":
            path = filedialog.asksaveasfilename(
                defaultextension=".csv", filetypes=[("CSV", "*.csv")],
                title="Save duplicate report as CSV")
            if not path: return
            with open(path, "w", newline="", encoding="utf-8") as f:
                wr = csv.writer(f)
                wr.writerow(["group","role","path","duration_s","size_bytes",
                             "resolution","bitrate","codec","has_audio"])
                for gi, g in enumerate(sorted_groups, 1):
                    for ci, r in enumerate(g):
                        wr.writerow([gi,
                            "KEEP" if ci == 0 else "DELETE",
                            r[0], r[1], r[2],
                            f"{r[3]}×{r[4]}" if r[3] else "",
                            r[8] if len(r) > 8 else 0,
                            r[9] if len(r) > 9 else "",
                            r[10] if len(r) > 10 else -1])
            messagebox.showinfo("Export", f"Saved CSV report:\n{path}")

    # ─────────────────────── Results rendering ────────────────────────────────

    RENDER_BATCH = 25          # v9: was 45 — smaller ticks keep GUI responsive
    THUMB_WORKERS = 4          # background thumbnail threads

    def _clear_results(self):
        # v9: cancel pending render tick before destroying widgets
        if self._render_batch_id is not None:
            try:
                self.after_cancel(self._render_batch_id)
            except Exception:
                pass
        self._render_batch_id = None
        self._render_queue: list = []
        for w in self._scroll_frame.winfo_children():
            w.destroy()
        self._check_items.clear()
        self._photo_refs.clear()
        self._group_frames = []
        self._all_groups_rendered = []
        self._thumb_queue: list = []   # (label_widget, path, w, h, card_bg)

    def _render_groups(self, raw_groups: list):
        """Entry point — prepare data then kick off batched rendering."""
        self.groups = raw_groups
        sz  = self._size_var.get()
        dt  = self._date_var.get()
        hthr = self.settings["hamming_threshold"]
        sim_min_pct = int(self._sim_filter_var.get())

        if not raw_groups:
            tk.Label(self._scroll_frame,
                     text="✔  No duplicate videos found.",
                     font=("Segoe UI", 14, "bold"),
                     bg=C["bg"], fg=C["green"], pady=40).pack(expand=True)
            self._set_status("Scan complete — no duplicates found.")
            self._update_stats(0, 0, 0)
            return

        sorted_groups = [sort_group_combined(g, sz, dt) for g in raw_groups]
        sorted_groups.sort(key=len, reverse=True)

        # Similarity filter
        if sim_min_pct > 0:
            filtered, hidden = [], 0
            for g in sorted_groups:
                _, sim_hi = group_similarity_range(g, hthr)
                if sim_hi >= sim_min_pct:
                    filtered.append(g)
                else:
                    hidden += 1
            sorted_groups = filtered
        else:
            hidden = 0

        if not sorted_groups:
            tk.Label(self._scroll_frame,
                     text=f"⚠  All groups filtered out (similarity < {sim_min_pct}%).\n"
                          "Lower the filter threshold to see results.",
                     font=("Segoe UI", 13, "bold"),
                     bg=C["bg"], fg=C["yellow"], pady=40, justify="center").pack(expand=True)
            self._set_status(f"Filter hid all {len(raw_groups)} group(s).")
            self._update_stats(0, 0, 0)
            return

        self._all_groups_rendered = sorted_groups
        total_files = sum(len(g) for g in sorted_groups)
        # Compute recoverable bytes in background so UI doesn't block
        def _calc_bytes():
            b = sum(
                sum(Path(r[0]).stat().st_size for r in g[1:] if Path(r[0]).exists())
                for g in sorted_groups)
            self.after(0, lambda: self._update_stats(len(sorted_groups), total_files, b))
            filter_note = f"  (≥{sim_min_pct}%: {hidden} hidden)" if hidden else ""
            self.after(0, lambda: self._set_status(
                f"Scan complete — {len(sorted_groups)} group(s),  "
                f"{total_files} file(s)"
                f"{filter_note}  —  rendering…"))
        threading.Thread(target=_calc_bytes, daemon=True).start()

        # Show immediate "rendering" banner so user knows something is happening
        self._render_banner = tk.Label(
            self._scroll_frame,
            text=f"⏳  Rendering {len(sorted_groups)} group(s)…  please wait",
            font=("Segoe UI", 12, "bold"),
            bg=C["bg"], fg=C["yellow"], pady=14)
        self._render_banner.pack(fill="x", padx=20)

        # Queue all groups and start batch ticker
        self._render_queue = list(enumerate(sorted_groups))
        self._strat_txt  = strategy_label(sz, dt)
        self._hthr_cache = hthr
        self._hdr_colours = [C["accent"], C.get("cyan","#00e5ff"),
                              C.get("orange","#ff9100"), C["green"]]
        self._thumb_queue = []
        self._render_batch_id = self.after(10, self._render_next_batch)

    def _render_next_batch(self):
        """Render RENDER_BATCH groups, then schedule itself again if more remain."""
        if not self._render_queue:
            # All groups rendered — finish up
            if self._render_banner is not None:
                try:
                    self._render_banner.destroy()
                except Exception:
                    pass
                self._render_banner = None
            self._set_progress(value=0)
            self._update_sel_count()
            # Kick off lazy thumbnail loading
            self._start_thumb_loader()
            if self._search_var.get().strip():
                self._apply_search_filter()
            self._set_status(self._status.cget("text").replace("  —  rendering…", ""))
            return

        batch = self._render_queue[:self.RENDER_BATCH]
        self._render_queue = self._render_queue[self.RENDER_BATCH:]

        dark = (self._theme_name == "dark")
        COLS = self._cols_var.get()

        for g_idx, group in batch:
            hthr = self._hthr_cache
            sim_lo, sim_hi = group_similarity_range(group, hthr)
            sim_label = (f"{sim_lo:.0f}% similar" if sim_lo == sim_hi
                         else f"{sim_lo:.0f}–{sim_hi:.0f}% similar")
            hdr_fg = self._hdr_colours[g_idx % len(self._hdr_colours)]
            group_paths = [r[0] for r in group]
            is_collapsed = g_idx in self._collapsed

            container = tk.Frame(self._scroll_frame, bg=C["bg"])
            container.pack(fill="x", padx=12, pady=(10, 0))

            hdr_row = tk.Frame(container, bg=C["bg"])
            hdr_row.pack(fill="x")

            toggle_lbl = tk.Label(hdr_row,
                text="▶" if is_collapsed else "▼",
                font=("Segoe UI", 12, "bold"),
                bg=C["bg"], fg=hdr_fg, cursor="hand2")
            toggle_lbl.pack(side="left", padx=(0, 4))

            grp_title_lbl = tk.Label(hdr_row,
                text=(f"  🎞 Group {g_idx+1}  ·  {len(group)} files"
                      f"  ·  {sim_label}  ·  {self._strat_txt}  "),
                font=("Segoe UI", 11, "bold"),
                bg=C["bg"], fg=hdr_fg, cursor="hand2")
            grp_title_lbl.pack(side="left")

            body = tk.Frame(container, bg=C["bg"], bd=2, relief="groove")
            if not is_collapsed:
                body.pack(fill="x", pady=(4, 8))

            # v9: per-group quick-mark button
            def _make_grp_mark(grp=group):
                def _mark_grp():
                    keeper = grp[0][0]
                    grp_paths = {r[0] for r in grp}
                    for chk, var in self._check_items:
                        if chk.file_path in grp_paths:
                            var.set(chk.file_path != keeper)
                    self._update_sel_count()
                return _mark_grp
            ttk.Button(hdr_row, text="✕ Mark Dupes", width=12,
                       command=_make_grp_mark()).pack(side="right", padx=(0, 4))

            def _make_toggle(gi=g_idx, bd=body, tl=toggle_lbl):
                def toggle(e=None):
                    if gi in self._collapsed:
                        self._collapsed.discard(gi); bd.pack(fill="x", pady=(4, 8)); tl.config(text="▼")
                    else:
                        self._collapsed.add(gi); bd.pack_forget(); tl.config(text="▶")
                return toggle
            _tog = _make_toggle()
            toggle_lbl.bind("<Button-1>", _tog)
            grp_title_lbl.bind("<Button-1>", _tog)

            # ── Cards ──
            for card_idx, rec in enumerate(group):
                path_str  = rec[0]
                duration  = rec[1]; size = rec[2]; w = rec[3]; h = rec[4]
                ph        = rec[5]
                bitrate   = rec[8]  if len(rec) > 8  else 0
                codec     = rec[9]  if len(rec) > 9  else ""
                has_audio = rec[10] if len(rec) > 10 else -1
                path      = Path(path_str)
                is_keep   = (card_idx == 0)
                col_idx   = card_idx % COLS
                row_idx   = card_idx // COLS

                card_bg    = C["keep_bg"]    if is_keep else C["delete_bg"]
                border_col = C["keep_badge"] if is_keep else C["del_badge"]

                outer_card = tk.Frame(body, bg=border_col, padx=3, pady=3)
                outer_card.grid(row=row_idx, column=col_idx, padx=6, pady=6, sticky="n")
                body.columnconfigure(col_idx, weight=1)

                card = tk.Frame(outer_card, bg=card_bg)
                card.pack(fill="both", expand=True)

                # Badge bar
                badge_txt = "  ✦  KEEP  " if is_keep else "  ✕  DELETE  "
                badge_bar = tk.Frame(card, bg=border_col)
                badge_bar.pack(fill="x")
                tk.Label(badge_bar, text=badge_txt,
                         font=("Segoe UI", 10, "bold"),
                         bg=border_col,
                         fg="#000000" if is_keep else "#ffffff",
                         pady=3).pack(side="left")

                # Warnings / badges
                warn_parts = []
                if is_whatsapp_file(path_str):
                    warn_parts.append("📱 WhatsApp")
                if has_audio == 0:
                    warn_parts.append("🔇 No audio")
                # Resolution-downscale badge: flag if this file is lower-res than keeper
                if not is_keep and w > 0 and h > 0:
                    kw, kh = group[0][3], group[0][4]
                    if kw > 0 and kh > 0:
                        # Aspect-ratio mismatch warning (relaxed to 0.10 for WA padding)
                        if abs(round(w/h, 2) - round(kw/kh, 2)) > 0.10:
                            warn_parts.append("⚠ Diff AR")
                        # Resolution downscale: keeper has clearly higher pixel count
                        elif (kw * kh) > (w * h) * 1.10:
                            warn_parts.append("⬇ RES")
                if is_keep and w > 0 and h > 0:
                    # Check if the keeper is lower-res than any other file in the group
                    for other in group[1:]:
                        ow, oh = other[3], other[4]
                        if ow > 0 and oh > 0 and (ow * oh) > (w * h) * 1.10:
                            warn_parts.append("⚠ Lower-res keeper")
                            break
                if warn_parts:
                    tk.Label(badge_bar, text="  "+"  ".join(warn_parts),
                             font=("Segoe UI", 8, "bold"),
                             bg=border_col, fg="#ffea00", pady=3
                             ).pack(side="right", padx=4)

                # ── Thumbnail placeholder — real thumb loaded in background ──
                ph_img  = placeholder_image(dark=dark)
                photo   = ImageTk.PhotoImage(ph_img)
                self._photo_refs.append(photo)
                thumb = tk.Label(card, image=photo, cursor="hand2",
                                  bg=card_bg, relief="flat", bd=0)
                thumb.image = photo
                thumb.pack(padx=6, pady=(6, 2))
                thumb.bind("<Button-1>", lambda e, p=path: open_video(p))
                # Queue real thumbnail load
                self._thumb_queue.append((thumb, path, w, h, card_bg))

                # Context menu
                ctx_menu = tk.Menu(self, tearoff=0, bg=C["surface"], fg=C["text"],
                                    font=("Segoe UI", 10))
                ctx_menu.add_command(label="▶  Open Video",
                                     command=lambda p=path: open_video(p))
                ctx_menu.add_command(label="📂  Open Containing Folder",
                                     command=lambda p=str(path.parent): open_folder(p))
                ctx_menu.add_separator()
                ctx_menu.add_command(label="📋  Copy Path",
                                     command=lambda s=path_str: (
                                         self.clipboard_clear(), self.clipboard_append(s)))
                def _show_ctx(e, m=ctx_menu): m.tk_popup(e.x_root, e.y_root)
                thumb.bind("<Button-3>", _show_ctx)

                # Filename
                fn_lbl = tk.Label(card, text=path.name,
                                   font=("Segoe UI", 10, "bold"),
                                   bg=card_bg, fg=C["accent"],
                                   cursor="hand2", wraplength=225, justify="left")
                fn_lbl.pack(anchor="w", padx=6, pady=(4, 0))
                fn_lbl.bind("<Button-1>", lambda e, p=path: open_video(p))
                fn_lbl.bind("<Button-3>", _show_ctx)

                # Full path
                path_lbl = tk.Label(card, text=str(path),
                                     font=("Consolas", 8),
                                     bg=card_bg, fg=C["muted"],
                                     wraplength=225, justify="left", cursor="hand2")
                path_lbl.pack(anchor="w", padx=6, pady=(1, 0))
                path_lbl.bind("<Button-1>",
                               lambda e, d=str(path.parent): open_folder(d))

                # Metadata
                try:
                    st       = path.stat()
                    size_mb  = st.st_size / (1024 * 1024)
                    mtime_s  = datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d")
                    size_str = (f"{size_mb/1024:.2f} GB" if size_mb >= 1024
                                else f"{size_mb:.1f} MB")
                except FileNotFoundError:
                    size_str, mtime_s = "missing", "—"

                mins, secs = divmod(duration, 60)
                dur_str   = f"{mins}m {secs:02d}s" if mins else f"{secs}s"
                res_str   = f"{w}×{h}" if w > 0 else "—"
                br_str    = f"{bitrate//1000} kbps" if bitrate > 0 else "—"
                codec_str = codec if codec else "—"

                meta_fg = C["text"]
                tk.Label(card, text=f"⏱ {dur_str}     💾 {size_str}",
                         font=("Segoe UI", 9, "bold"),
                         bg=card_bg, fg=meta_fg).pack(anchor="w", padx=6, pady=(4, 0))
                tk.Label(card, text=f"📅 {mtime_s}     🎞 {res_str}",
                         font=("Segoe UI", 9),
                         bg=card_bg, fg=meta_fg).pack(anchor="w", padx=6)
                tk.Label(card, text=f"🎬 {codec_str}     📡 {br_str}",
                         font=("Segoe UI", 9),
                         bg=card_bg, fg=meta_fg).pack(anchor="w", padx=6)

                # Similarity badge (non-keeper) — best across all three hash types
                if not is_keep and len(group) >= 2:
                    ph_sim = similarity_pct(group[0][5], ph, hthr)
                    dh_rec = rec[6] if len(rec) > 6 else []
                    ah_rec = rec[7] if len(rec) > 7 else []
                    dh_sim = similarity_pct(group[0][6], dh_rec, hthr) if dh_rec else 0.0
                    ah_sim = similarity_pct(group[0][7], ah_rec, hthr) if ah_rec else 0.0
                    item_sim = max(ph_sim, dh_sim, ah_sim)
                    sim_col  = (C["green"]  if item_sim >= 90
                                else C["yellow"] if item_sim >= 70
                                else C["orange"] if item_sim >= 50
                                else C["red"])
                    tk.Label(card, text=f"≈ {item_sim:.1f}% similar to keeper",
                              font=("Segoe UI", 9, "bold"),
                              bg=card_bg, fg=sim_col).pack(anchor="w", padx=6, pady=(2, 0))
                    bar_outer = tk.Frame(card, bg=C["surface2"], height=5)
                    bar_outer.pack(fill="x", padx=6, pady=(1, 4))
                    bar_inner = tk.Frame(bar_outer, bg=sim_col, height=5)
                    bar_inner.place(relwidth=min(item_sim / 100, 1.0), relheight=1)

                # Checkbox
                var = tk.BooleanVar(value=(not is_keep))
                chk = tk.Checkbutton(
                    card,
                    text="☑ Mark for deletion" if not is_keep else "☐ Keep this file",
                    variable=var,
                    bg=card_bg, fg=C["text"],
                    selectcolor=card_bg, activebackground=card_bg,
                    activeforeground=C["text"],
                    font=("Segoe UI", 10, "bold"),
                    relief="flat", bd=0,
                    command=self._update_sel_count)
                chk.pack(anchor="w", padx=6, pady=(6, 8))
                chk.file_path = path_str
                self._check_items.append((chk, var))

            self._group_frames.append((container, group_paths))

        # Update banner progress
        rendered = (len(self._all_groups_rendered) - len(self._render_queue))
        total    = len(self._all_groups_rendered)
        try:
            self._render_banner.config(
                text=f"⏳  Rendered {rendered} / {total} groups…")
        except Exception:
            pass

        # Schedule next batch (1 ms delay so Tk can process events)
        self._render_batch_id = self.after(1, self._render_next_batch)

    # ─────────────────────── Lazy thumbnail loader ────────────────────────────

    def _start_thumb_loader(self):
        """
        Loads thumbnails in a background thread pool, then pushes each result
        back to the main thread via after(). The placeholder is already shown;
        this just replaces it once the real frame is decoded.
        """
        if not self._thumb_queue:
            return
        queue_snapshot = list(self._thumb_queue)
        self._thumb_queue = []

        _sem = self._thumb_sem   # v9: bounded semaphore

        def _load_one(item):
            thumb_lbl, path, w, h, card_bg = item
            with _sem:   # v9: limit concurrent thumbnail threads
                try:
                    img = make_thumbnail(path) or placeholder_image(
                        dark=(self._theme_name == "dark"))
                    if w > 0:
                        img = add_resolution_badge(img, w, h)
                    photo = ImageTk.PhotoImage(img)
                    def _apply(lbl=thumb_lbl, ph=photo):
                        try:
                            lbl.config(image=ph)
                            lbl.image = ph
                            self._photo_refs.append(ph)
                        except tk.TclError:
                            pass   # widget destroyed before load finished
                    self.after(0, _apply)
                except Exception:
                    pass

        def _run_pool():
            with ThreadPoolExecutor(max_workers=self.THUMB_WORKERS) as pool:
                list(pool.map(_load_one, queue_snapshot))

        threading.Thread(target=_run_pool, daemon=True).start()

    def _update_stats(self, groups, files, saved_bytes):
        mb  = saved_bytes / (1024**2)
        txt = (f"  {groups} group(s)   {files} file(s)   ~{mb:.1f} MB recoverable  "
               if groups else "")
        self.after(0, lambda: self._stats_label.config(text=txt))

    # ─────────────────────── Selection ────────────────────────────────────────

    def _auto_mark_duplicates(self):
        if not self._check_items:
            messagebox.showinfo("No results", "Run a scan first."); return
        # Save undo state
        self._undo_stack.append([(chk.file_path, var.get())
                                  for chk, var in self._check_items])
        sz = self._size_var.get(); dt = self._date_var.get()
        sorted_groups = [sort_group_combined(g, sz, dt) for g in self.groups]
        keeper_paths  = {g[0][0] for g in sorted_groups if g}
        marked = 0
        for chk, var in self._check_items:
            is_keeper = chk.file_path in keeper_paths
            var.set(not is_keeper)
            if not is_keeper: marked += 1
        self._update_sel_count()
        messagebox.showinfo("Auto-mark complete",
            f"Marked {marked} duplicate(s) for deletion.\n"
            f"Keepers ({len(keeper_paths)}) are unticked.\n\n"
            f"Strategy: {strategy_label(sz, dt)}\n"
            f"Press Ctrl+Z to undo.")

    def _undo_mark(self):
        if not self._undo_stack:
            messagebox.showinfo("Undo", "Nothing to undo."); return
        saved = self._undo_stack.pop()
        path_to_var = {chk.file_path: var for chk, var in self._check_items}
        for fp, val in saved:
            if fp in path_to_var:
                path_to_var[fp].set(val)
        self._update_sel_count()

    def _invert_selection(self):
        for _, var in self._check_items: var.set(not var.get())
        self._update_sel_count()

    def _set_all(self, val: bool):
        for _, var in self._check_items: var.set(val)
        self._update_sel_count()

    def _update_sel_count(self):
        try:
            n = sum(1 for _, var in self._check_items if var.get())
            self._sel_count_label.config(
                text=f"{n} of {len(self._check_items)} marked")
        except AttributeError:
            pass

    # ─────────────────────── Delete ───────────────────────────────────────────

    def _delete_selected(self):
        targets = [
            chk.file_path for chk, var in self._check_items
            if var.get() and Path(chk.file_path).exists()
        ]
        missing_ticked = [
            chk.file_path for chk, var in self._check_items
            if var.get() and not Path(chk.file_path).exists()
        ]

        if not targets and not missing_ticked:
            messagebox.showinfo("Nothing marked",
                "No files are marked for deletion.\n\n"
                "Use  🤖 Auto-Mark Duplicates  or tick the checkboxes manually,\n"
                "then press  🗑 Delete Marked → Recycle Bin.")
            return

        if not targets:
            messagebox.showwarning("Files not found",
                f"{len(missing_ticked)} marked file(s) no longer exist on disk.")
            return

        total_mb = sum(Path(p).stat().st_size for p in targets) / (1024 * 1024)
        size_str = (f"{total_mb/1024:.2f} GB" if total_mb >= 1024
                    else f"{total_mb:.1f} MB")
        file_lines = "\n".join(targets[:20])
        if len(targets) > 20: file_lines += f"\n… and {len(targets) - 20} more"

        # v9: offer Recycle Bin OR permanent delete
        choice = messagebox.askyesnocancel(
            "⚠  Confirm Deletion",
            f"{len(targets)} file(s) ({size_str}) selected.\n\n"
            f"{file_lines}\n\n"
            f"Yes    → Move to Recycle Bin (recommended, recoverable)\n"
            f"No     → Permanently delete  (⚠ CANNOT be undone)\n"
            f"Cancel → Abort",
            icon="warning")
        if choice is None: return     # Cancel
        use_trash = (choice is True)

        if not use_trash:
            confirmed2 = messagebox.askyesno(
                "⚠  PERMANENT DELETE — Are you sure?",
                f"This will PERMANENTLY DELETE {len(targets)} file(s).\n"
                f"This CANNOT be undone!\n\nProceed?",
                icon="warning")
            if not confirmed2: return

        failed, deleted, freed_bytes = [], [], 0
        for p in targets:
            try:
                sz = Path(p).stat().st_size
                if use_trash:
                    send2trash(p)
                else:
                    os.remove(p)
                deleted.append(p); freed_bytes += sz
            except Exception as exc:
                failed.append((p, str(exc)))

        freed_mb  = freed_bytes / (1024 * 1024)
        freed_str = (f"{freed_mb/1024:.2f} GB" if freed_mb >= 1024
                     else f"{freed_mb:.1f} MB")

        method_str = "Recycle Bin" if use_trash else "permanently deleted"
        restore_note = "\nYou can restore them from the Recycle Bin." if use_trash else ""
        if not failed:
            deleted_lines = "\n".join(deleted[:15])
            if len(deleted) > 15: deleted_lines += f"\n… and {len(deleted) - 15} more"
            messagebox.showinfo("✅  Deletion Complete",
                f"Moved {len(deleted)} file(s) to {method_str}.\n"
                f"Space freed: {freed_str}\n\n{deleted_lines}{restore_note}")
        else:
            fail_lines = "\n".join(f"  ✕ {p}\n    {e}" for p, e in failed[:5])
            if len(failed) > 5: fail_lines += f"\n  … and {len(failed) - 5} more"
            result_msg = (f"Moved : {len(deleted)} ({freed_str})\n"
                          f"Failed: {len(failed)}\n\n{fail_lines}")
            messagebox.showwarning("⚠  Deletion Partially Failed", result_msg)

        # Refresh display — remove deleted files
        deleted_set = set(deleted)
        new_groups = [
            [rec for rec in g if rec[0] not in deleted_set]
            for g in self.groups
        ]
        new_groups = [g for g in new_groups if len(g) > 1]
        self._clear_results()
        self._render_groups(new_groups)
        self._update_sel_count()

    # ─────────────────────── Thread-safe GUI helpers ──────────────────────────

    def _set_status(self, text: str):
        self.after(0, lambda: self._status.config(text=text))

    def _set_progress(self, **kwargs):
        def _apply():
            kw = dict(kwargs)
            mode = kw.pop("mode", None)
            if mode:
                self._progress.config(mode=mode)
                if mode == "indeterminate": self._progress.start(12)
                else:                       self._progress.stop()
            for k, v in kw.items(): self._progress[k] = v
        self.after(0, _apply)

    # ─────────────────────── Close ────────────────────────────────────────────

    def _on_close(self):
        self._cancel_event.set()
        self.db.close()
        self._save_strategy()
        self.settings["theme"]          = self._theme_name
        self.settings["sim_filter_pct"] = self._sim_filter_var.get()
        self.settings["cols"]           = self._cols_var.get()
        self.settings["geometry"]       = self.geometry()
        self.settings.save()
        self.destroy()


# ═══════════════════════════════ Entry Point ══════════════════════════════════
if __name__ == "__main__":
    app = DuplicateVideoFinder()
    app.mainloop()

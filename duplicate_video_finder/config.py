"""Application-wide constants and defaults."""

import os

APP_NAME    = "Dupe Finder"
APP_VERSION = "v10"
APP_TAG     = "Duplicate Video Finder"

DB_FILE      = "video_cache_v10.db"
DB_VERSION   = 10
CONFIG_FILE  = "dvf_v10_settings.json"
ACTIVITY_LOG = "dvf_v10_activity.json"

VIDEO_EXTENSIONS = {
    ".mp4", ".avi", ".mkv", ".mov", ".wmv", ".flv",
    ".webm", ".m4v", ".3gp", ".ts", ".mts", ".m2ts",
    ".vob", ".ogv", ".rm", ".rmvb", ".asf", ".divx", ".f4v",
}

THUMBNAIL_SIZE = (210, 158)

# Frame positions (as fractions of total frames) sampled for hashing.
FRAME_POSITIONS = [0.02, 0.15, 0.30, 0.50, 0.70, 0.85, 0.98]

MAX_WORKERS = min(8, (os.cpu_count() or 2) * 2)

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
    "cols":               3,
    "geometry":           "",
    "use_dhash":          True,
    "use_ahash":          True,
    "hist_prefilter":     True,
    "hist_threshold":     0.30,
    "wa_extra_tol":       5,
    "wa_extra_hamming":   6,
    "crop_black_bars":    True,
}

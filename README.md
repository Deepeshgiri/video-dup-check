# Duplicate Video Finder

A production-grade desktop app that finds duplicate and near-duplicate videos
(including WhatsApp-transcoded files, re-encodes and gamma-shifted copies) using
perceptual hashing.

## Features

- **Perceptual fingerprinting** — multi-hash (pHash + dHash + aHash) sampled at
  7 frame positions, with black-bar cropping and a histogram pre-filter.
- **Adaptive matching** — tolerant thresholds for WhatsApp-transcoded files,
  and a sweep-line + union-find algorithm that groups duplicates into families.
- **Modern tabbed UI** — Overview / Scan / Results / Activity / Settings,
  keyboard shortcuts (`Ctrl+1..5`, `Ctrl+S`, `Ctrl+A`, `Ctrl+Z`, `Delete`, `Esc`).
- **Dark & light themes** with instant switching.
- **Safe deletion** — moves files to the OS trash by default; permanent delete
  requires an explicit second confirmation.
- **Report export** — JSON and CSV duplicate reports.
- **Local cache** — SQLite (WAL) hash cache so rescanning is fast.

## Requirements

- Python 3.9+
- A display (Tkinter). On headless Linux, run under `xvfb-run`.
- Optional: `ffprobe` (from ffmpeg) for accurate audio-detection metadata.

## Install

```bash
# Install Python dependencies
python -m pip install -r requirements.txt
```

## Run

```bash
python run.py
```

or as a module:

```bash
python -m duplicate_video_finder
```

## Usage

1. Open the **Scan** tab, add one or more folders, pick a strategy
   (e.g. *Largest / Oldest / Keep One*) and click **Scan**.
2. Duplicate families appear in the **Results** tab; each file has a
   checkmark (auto-marked keep-candidates pre-selected), a similarity
   percentage, resolution badge and thumbnail.
3. Uncheck the files you want to keep, then click **Delete selected** —
   files are moved to the trash. Use **Undo mark** (`Ctrl+Z`) to revert marks.
4. Review what happened in the **Activity** tab and manage the hash cache
   (purge) from **Settings**.

## Project layout

```
duplicate_video_finder/
├── __init__.py   # public API (run(), DuplicateVideoFinder, engine fns)
├── __main__.py   # python -m duplicate_video_finder
├── config.py     # constants, defaults, extension lists
├── theme.py      # palettes, fonts, design tokens
├── engine.py     # signatures, similarity, grouping, sorting
├── media.py      # thumbnails, placeholders, badges
├── storage.py    # Settings, ActivityLog, VideoCacheDB (SQLite/WAL)
├── system.py     # OS open-video/open-folder helpers
├── widgets.py    # canvas-drawn modern widgets
└── app.py        # DuplicateVideoFinder main window (tabs, scan, results)
run.py            # launcher script
```

## How detection works

1. `compute_video_signature()` decodes the file and samples frames at 7
   normalized positions; each frame is cropped for black bars and reduced to
   a grid hash (pHash/dHash/aHash) plus a coarse HSV histogram.
2. `group_duplicates()` first filters candidates with a cheap histogram
   pre-check, then uses a sweep over the sorted distance axis with adaptive
   WhatsApp tolerances, merging into families via union-find.
3. `sort_group_combined()` orders each family by the chosen strategy so the
   "best" keeper is first and the rest are pre-marked for deletion.

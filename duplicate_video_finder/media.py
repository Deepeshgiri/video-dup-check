"""Thumbnail generation and placeholder artwork."""

import cv2
from PIL import Image, ImageDraw

from . import config
from .engine import _read_frame_at


def make_thumbnail(path, size=config.THUMBNAIL_SIZE):
    """Extract a representative frame and downscale it to the target size."""
    cap = None
    try:
        cap = cv2.VideoCapture(str(path))
        total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        frame = _read_frame_at(cap, max(0, int(total * 0.30)))
        if frame is None:
            return None
        img = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
        big = (size[0] * 2, size[1] * 2)
        img.thumbnail(big, Image.Resampling.LANCZOS)
        img.thumbnail(size, Image.Resampling.LANCZOS)
        return img
    except Exception:
        return None
    finally:
        if cap is not None:
            try:
                cap.release()
            except Exception:
                pass


def placeholder_image(size=config.THUMBNAIL_SIZE, dark=True):
    """Simple placeholder used while the real thumbnail is decoded."""
    bg = (24, 28, 40) if dark else (214, 220, 235)
    stripe = (32, 38, 54) if dark else (192, 199, 220)
    img = Image.new("RGB", size, bg)
    draw = ImageDraw.Draw(img)
    for x in range(0, size[0], 16):
        draw.rectangle([x, 0, x + 8, 10], fill=stripe)
        draw.rectangle([x, size[1] - 10, x + 8, size[1]], fill=stripe)
    draw.text((size[0] // 2, size[1] // 2), "No preview",
              fill=(110, 118, 150) if dark else (120, 128, 155), anchor="mm")
    return img


def add_resolution_badge(img, w, h):
    """Draw a small resolution badge in the corner of a thumbnail."""
    if w <= 0 or h <= 0:
        return img
    img = img.copy()
    draw = ImageDraw.Draw(img)
    lbl = f"{w}x{h}"
    x, y = img.width - 4, img.height - 4
    box = (x - len(lbl) * 6 - 4, y - 14, x, y)
    draw.rectangle(box, fill=(0, 0, 0, 180))
    draw.text((box[0] + 3, box[1] + 1), lbl, fill=(220, 220, 220))
    return img

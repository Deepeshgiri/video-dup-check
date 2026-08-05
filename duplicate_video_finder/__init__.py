"""Duplicate Video Finder - a modern, tab-navigated video duplicate detector.

Public API:
    run()                    - launch the desktop application
    compute_video_signature  - perceptual hash signature for one video
    group_duplicates         - group paths into duplicate families
"""

__version__ = "10.0.0"

from . import config, theme
from .engine import compute_video_signature, group_duplicates
from .app import DuplicateVideoFinder


def run():
    """Launch the application main loop."""
    from .app import DuplicateVideoFinder
    app = DuplicateVideoFinder()
    app.mainloop()


__all__ = [
    "__version__",
    "config",
    "theme",
    "compute_video_signature",
    "group_duplicates",
    "DuplicateVideoFinder",
    "run",
]

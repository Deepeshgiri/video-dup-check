"""Design tokens (dark/light palettes) and font helpers."""

import tkinter.font as tkfont

THEMES = {
    "dark": {
        "bg":           "#0B0E13",
        "surface":      "#141924",
        "surface2":     "#1C2230",
        "surface3":     "#242C3E",
        "border":       "#2A3347",
        "text":         "#E6EBF5",
        "muted":        "#8FA1BD",
        "accent":       "#6C8CFF",
        "accent_hover": "#86A0FF",
        "accent_press": "#5470E8",
        "accent_text":  "#FFFFFF",
        "danger":       "#F2545B",
        "danger_hover": "#FF6B72",
        "danger_press": "#D63A41",
        "danger_text":  "#FFFFFF",
        "green":        "#35C77D",
        "green_dim":    "#14301F",
        "yellow":       "#F2C94C",
        "orange":       "#F2994A",
        "red":          "#F2545B",
        "keep_bg":      "#0F2419",
        "del_bg":       "#2A1216",
        "keep_badge":   "#35C77D",
        "del_badge":    "#F2545B",
        "track":        "#0A0D12",
        "thumb":        "#8FA1BD",
        "scroll":       "#2A3347",
        "warn":         "#3A2D00",
    },
    "light": {
        "bg":           "#F3F5FB",
        "surface":      "#FFFFFF",
        "surface2":     "#E9EDF7",
        "surface3":     "#DDE3F1",
        "border":       "#C9D2E4",
        "text":         "#10162A",
        "muted":        "#5A6B8C",
        "accent":       "#4F6BFF",
        "accent_hover": "#3A57E8",
        "accent_press": "#3A57E8",
        "accent_text":  "#FFFFFF",
        "danger":       "#D43A45",
        "danger_hover": "#BF2F3A",
        "danger_press": "#A92832",
        "danger_text":  "#FFFFFF",
        "green":        "#1FA56B",
        "green_dim":    "#E3F5EC",
        "yellow":       "#B8860B",
        "orange":       "#C96A1D",
        "red":          "#D43A45",
        "keep_bg":      "#EAF7F0",
        "del_bg":       "#FCEEF0",
        "keep_badge":   "#1FA56B",
        "del_badge":    "#D43A45",
        "track":        "#D8DFEE",
        "thumb":        "#5A6B8C",
        "scroll":       "#C9D2E4",
        "warn":         "#FBF1D8",
    },
}

_current_theme = "dark"
_FONT_FAMILY = "TkDefaultFont"


def set_current_theme(name):
    """Set the active theme name (used by canvas-drawn widgets)."""
    global _current_theme
    _current_theme = name


def current_theme():
    return _current_theme


def colors():
    """Return the palette of the currently active theme."""
    return THEMES.get(_current_theme, THEMES["dark"])


def _pick_font_family(root):
    """Choose the most modern font family available on this OS."""
    global _FONT_FAMILY
    try:
        families = set(tkfont.families(root))
        for cand in ("Segoe UI Variable", "Segoe UI", "SF Pro Display",
                     "Helvetica Neue", "Noto Sans", "Inter", "DejaVu Sans",
                     "Arial"):
            if cand in families:
                _FONT_FAMILY = cand
                return
        _FONT_FAMILY = next(iter(families), "TkDefaultFont")
    except Exception:
        _FONT_FAMILY = "TkDefaultFont"


def font_family():
    return _FONT_FAMILY


def F(size, weight="normal"):
    """Return a font tuple for the current family."""
    return (_FONT_FAMILY, size, weight)


def FM(root, size, weight="normal"):
    """Return a measured tkinter Font object."""
    return tkfont.Font(family=_FONT_FAMILY, size=size, weight=weight)

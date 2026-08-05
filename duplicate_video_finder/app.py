"""The main tab-navigated desktop application."""

import os
import csv
import json
import time
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path
from datetime import datetime, timedelta
from concurrent.futures import ThreadPoolExecutor, as_completed

from . import config, theme
from .theme import THEMES, F, FM
from .engine import (
    compute_video_signature,
    group_duplicates,
    sort_group_combined,
    strategy_label,
    similarity_pct,
    group_similarity_range,
    is_whatsapp_file,
)
from .media import make_thumbnail, placeholder_image, add_resolution_badge
from .storage import Settings, VideoCacheDB, ActivityLog
from .system import open_video, open_folder
from .widgets import RoundedButton, SegmentedControl, ToggleSwitch, StatCard

try:
    from PIL import ImageTk
except ImportError:
    ImageTk = None

from send2trash import send2trash

import logging

log = logging.getLogger(__name__)


class DuplicateVideoFinder(tk.Tk):

    RENDER_BATCH = 25
    THUMB_WORKERS = 4

    def __init__(self):
        super().__init__()
        self.title(f"{config.APP_TAG}  {config.APP_VERSION}")
        self.geometry("1560x940")
        self.minsize(1080, 700)

        self.settings = Settings()
        self.db = VideoCacheDB()
        self.activity = ActivityLog()

        self.folders: list = []
        self.groups: list = []
        self._check_items: list = []
        self._photo_refs: list = []
        self._thumb_cache: dict = {}          # path -> PhotoImage (resize-safe)
        self._cancel_event = threading.Event()
        self._scan_thread = None
        self._scan_start = 0.0
        self._ema_rate = 0.0
        self._undo_stack: list = []
        self._collapsed: set = set()
        self._all_groups_rendered: list = []
        self._search_var = tk.StringVar()
        self._sim_filter_var = tk.IntVar(value=int(self.settings["sim_filter_pct"]))
        self._cols_var = tk.IntVar(value=int(self.settings["cols"]))
        self._size_var = str(self.settings["size_strategy"])
        self._date_var = str(self.settings["date_strategy"])
        self._render_queue: list = []
        self._render_batch_id = None
        self._thumb_queue: list = []
        self._render_banner = None
        self._strat_txt = ""
        self._hthr_cache = 12
        self._hdr_colours: list = []
        self._group_frames: list = []
        self._resize_job = None
        self._render_lock = False
        self._scan_btn_widgets: list = []
        self._current_tab = "overview"

        saved_theme = self.settings["theme"]
        theme.set_current_theme(saved_theme if saved_theme in THEMES else "dark")
        self._theme_name = theme.current_theme()

        theme._pick_font_family(self)
        self._style = ttk.Style(self)
        try:
            self._style.theme_use("clam")
        except Exception:
            pass

        self.protocol("WM_DELETE_WINDOW", self._on_close)

        self._tk_widgets: list = []
        self._redraw_on_theme: list = []
        self._build_chrome()
        self._build_pages()
        self._show_tab("overview")
        self._refresh_db_count()
        self._bind_shortcuts()
        self._render_activity()
        self._update_overview_stats()

        geo = self.settings["geometry"]
        if geo:
            try:
                self.geometry(geo)
            except Exception:
                pass

        self._thumb_sem = threading.Semaphore(self.THUMB_WORKERS)
        self.bind("<Configure>", self._on_window_configure)
        self.bind_all("<MouseWheel>", self._global_wheel)
        self.bind_all("<Button-4>", self._global_wheel)
        self.bind_all("<Button-5>", self._global_wheel)

    # ─────────────────────── Shortcuts ───────────────────────────────────────

    def _global_wheel(self, e):
        for canvas in (getattr(self, "_canvas", None),
                       getattr(self, "_activity_canvas", None)):
            if canvas is None:
                continue
            try:
                if canvas.winfo_ismapped() and canvas.winfo_width() > 100:
                    if e.num == 4 or (hasattr(e, "delta") and e.delta > 0):
                        canvas.yview_scroll(-1, "units")
                    else:
                        canvas.yview_scroll(1, "units")
                    return "break"
            except tk.TclError:
                pass

    def _bind_shortcuts(self):
        self.bind_all("<Control-s>", lambda e: self._start_scan())
        self.bind_all("<Control-S>", lambda e: self._start_scan())
        self.bind_all("<Control-a>", lambda e: self._auto_mark_duplicates())
        self.bind_all("<Control-A>", lambda e: self._auto_mark_duplicates())
        self.bind_all("<Control-z>", lambda e: self._undo_mark())
        self.bind_all("<Control-Z>", lambda e: self._undo_mark())
        self.bind_all("<Delete>", lambda e: self._delete_selected())
        self.bind_all("<Escape>", lambda e: self._cancel_scan())
        self.bind_all("<Control-1>", lambda e: self._show_tab("overview"))
        self.bind_all("<Control-2>", lambda e: self._show_tab("scan"))
        self.bind_all("<Control-3>", lambda e: self._show_tab("results"))
        self.bind_all("<Control-4>", lambda e: self._show_tab("activity"))
        self.bind_all("<Control-5>", lambda e: self._show_tab("settings"))

    # ─────────────────────── Theme ───────────────────────────────────────────

    def _toggle_theme(self):
        self._theme_name = "light" if self._theme_name == "dark" else "dark"
        self.apply_theme()

    def apply_theme(self):
        theme.set_current_theme(self._theme_name)
        C = THEMES[self._theme_name]
        self._style.theme_use("clam")
        self._apply_ttk_styles()
        self.configure(bg=C["bg"])
        self._repaint_tk_widgets()
        self._theme_btn.set_text("Light" if self._theme_name == "dark" else "Dark")
        self._draw_tab_bar()
        if self._current_tab in ("overview", "activity"):
            self._rebuild_page(self._current_tab)
        elif self._current_tab == "scan":
            self._refresh_scan_summary()
        if self.groups:
            self._clear_results()
            self._render_groups(self.groups)

    def _prune_registry(self):
        try:
            self._tk_widgets = [p for p in self._tk_widgets if p[0].winfo_exists()]
        except Exception:
            pass
        try:
            self._redraw_on_theme = [w for w in self._redraw_on_theme
                                     if w.winfo_exists()]
        except Exception:
            pass

    def _rebuild_page(self, name):
        page = self._pages[name]
        self._prune_registry()
        for child in page.winfo_children():
            child.destroy()

        def _descendant(widget):
            w = widget
            while w is not None:
                if w is page:
                    return True
                try:
                    w = w.master
                except Exception:
                    break
            return False

        self._tk_widgets = [p for p in self._tk_widgets if not _descendant(p[0])]
        self._redraw_on_theme = [w for w in self._redraw_on_theme
                                 if not _descendant(w)]
        if name == "overview":
            self._build_overview(page)
        elif name == "activity":
            self._build_activity(page)
        self._show_tab(name)

    # ─────────────────────── ttk styles ──────────────────────────────────────

    def _apply_ttk_styles(self):
        C = THEMES[self._theme_name]
        st = self._style
        st.configure(".",
                     background=C["bg"], foreground=C["text"],
                     fieldbackground=C["surface2"], bordercolor=C["border"],
                     troughcolor=C["surface3"], insertcolor=C["text"],
                     selectbackground=C["accent"], selectforeground="#FFFFFF",
                     font=F(10))
        st.configure("TFrame", background=C["bg"])
        st.configure("TLabel", background=C["bg"], foreground=C["text"], font=F(10))
        st.configure("TEntry", fieldbackground=C["surface2"], foreground=C["text"],
                     insertcolor=C["text"], bordercolor=C["border"])
        st.configure("TSpinbox", fieldbackground=C["surface2"], foreground=C["text"],
                     arrowcolor=C["accent"], insertcolor=C["text"],
                     bordercolor=C["border"])
        st.configure("TCombobox", fieldbackground=C["surface2"], foreground=C["text"],
                     arrowcolor=C["accent"], bordercolor=C["border"])
        st.configure("Vertical.TScrollbar", background=C["scroll"],
                     troughcolor=C["bg"], bordercolor=C["bg"],
                     arrowcolor=C["accent"], relief="flat")
        st.map("Vertical.TScrollbar", background=[("active", C["accent"])])
        st.configure("Horizontal.TProgressbar",
                     troughcolor=C["surface3"], background=C["accent"],
                     bordercolor=C["border"], lightcolor=C["accent"],
                     darkcolor=C["accent"], thickness=6)

    # ─────────────────────── Widget repaint registry ─────────────────────────

    def _reg(self, widget, role):
        self._tk_widgets.append((widget, role))
        return widget

    def _repaint_tk_widgets(self):
        C = THEMES[self._theme_name]
        roles = {
            "bg":               (C["bg"],),
            "surface":          (C["surface"],),
            "surface2":         (C["surface2"],),
            "text_on_bg":       (C["bg"],     C["text"]),
            "text_on_surface":  (C["surface"], C["text"]),
            "muted_on_bg":      (C["bg"],     C["muted"]),
            "muted_on_surface": (C["surface"], C["muted"]),
            "accent_on_surface": (C["surface"], C["accent"]),
            "header":           (C["surface"],),
            "stats":            (C["surface"], C["green"]),
            "status":           (C["bg"],     C["muted"]),
        }
        for widget, role in self._tk_widgets:
            try:
                vals = roles.get(role)
                if not vals:
                    continue
                if len(vals) == 1:
                    widget.config(bg=vals[0])
                else:
                    widget.config(bg=vals[0], fg=vals[1])
            except tk.TclError:
                pass
        for widget in getattr(self, "_redraw_on_theme", []):
            try:
                if isinstance(widget, tk.Listbox):
                    widget.config(bg=C["surface2"], fg=C["text"],
                                  selectbackground=C["accent"],
                                  selectforeground="#FFFFFF",
                                  highlightbackground=C["border"])
                elif isinstance(widget, RoundedButton):
                    widget._draw()
                elif isinstance(widget, SegmentedControl):
                    widget._draw()
                elif isinstance(widget, ToggleSwitch):
                    widget._draw()
            except Exception:
                pass

    # ─────────────────────── Chrome: top bar + tabs + status bar ─────────────

    def _build_chrome(self):
        C = THEMES[self._theme_name]

        top = self._reg(tk.Frame(self, bg=C["surface"], height=64), "surface")
        top.pack(fill="x", side="top")
        top.pack_propagate(False)
        top.columnconfigure(2, weight=1)

        brand = tk.Frame(top, bg=C["surface"])
        brand.grid(row=0, column=0, sticky="w", padx=(20, 18))
        self._reg(tk.Label(brand, text=config.APP_NAME, font=F(17, "bold"),
                           fg=C["text"], bg=C["surface"]), "text_on_surface").pack(anchor="w")
        self._reg(tk.Label(brand, text=f"{config.APP_TAG}  {config.APP_VERSION}  ·  "
                                       f"multi-hash · WhatsApp-aware",
                           font=F(8), fg=C["muted"], bg=C["surface"]),
                  "muted_on_surface").pack(anchor="w")

        self._tab_bar = tk.Frame(top, bg=C["surface"])
        self._tab_bar.grid(row=0, column=1, sticky="w")
        self._tab_buttons: dict = {}
        self._draw_tab_bar()

        self._theme_btn = RoundedButton(top, style="secondary", height=32,
                                        font_size=9, padx=14,
                                        text="Light" if self._theme_name == "dark" else "Dark")
        self._theme_btn.grid(row=0, column=3, sticky="e", padx=(10, 18))
        self._theme_btn.set_command(self._toggle_theme)

        statusbar = self._reg(tk.Frame(self, bg=C["surface"]), "surface")
        statusbar.pack(fill="x", side="bottom")
        statusbar.columnconfigure(0, weight=1)

        self._progress = ttk.Progressbar(statusbar, mode="determinate",
                                         style="Horizontal.TProgressbar")
        self._progress.grid(row=0, column=0, columnspan=3, sticky="ew",
                            padx=14, pady=(8, 0))

        self._status = self._reg(
            tk.Label(statusbar, text="Ready — add folders on the Scan tab and start a scan.",
                     font=F(9), bg=C["surface"], fg=C["muted"]),
            "muted_on_surface")
        self._status.grid(row=1, column=0, sticky="w", padx=14, pady=(4, 10))

        self._eta_label = self._reg(
            tk.Label(statusbar, text="", font=F(9), bg=C["surface"], fg=C["muted"]),
            "muted_on_surface")
        self._eta_label.grid(row=1, column=1, sticky="e", padx=8, pady=(4, 10))

        self._db_count_label = self._reg(
            tk.Label(statusbar, text="Cache: —", font=F(9, "bold"),
                     bg=C["surface"], fg=C["accent"]),
            "accent_on_surface")
        self._db_count_label.grid(row=1, column=2, sticky="e", padx=(8, 14),
                                  pady=(4, 10))

    def _draw_tab_bar(self):
        C = THEMES[self._theme_name]
        for child in self._tab_bar.winfo_children():
            child.destroy()
        self._tab_buttons.clear()
        tabs = [
            ("overview", "Overview"),
            ("scan", "Scan"),
            ("results", "Results"),
            ("activity", "Activity"),
            ("settings", "Settings"),
        ]
        for i, (key, label) in enumerate(tabs):
            btn = tk.Label(self._tab_bar, text=label, font=F(11, "bold"),
                           padx=16, pady=8, cursor="hand2")
            active = (key == self._current_tab)
            btn.configure(
                bg=C["accent"] if active else C["surface"],
                fg=C["accent_text"] if active else C["muted"])
            btn.bind("<Button-1>", lambda e, k=key: self._show_tab(k))
            btn.grid(row=0, column=i, padx=(0, 2))
            self._tab_buttons[key] = btn

    # ─────────────────────── Tab navigation ──────────────────────────────────

    def _show_tab(self, name):
        if name not in self._pages:
            return
        self._current_tab = name
        for key, page in self._pages.items():
            if key == name:
                page.pack(fill="both", expand=True)
            else:
                page.pack_forget()
        self._draw_tab_bar()
        if name == "overview":
            self._update_overview_stats()
        elif name == "scan":
            self._refresh_scan_summary()
        elif name == "results":
            self._apply_search_filter()
        elif name == "activity":
            self._render_activity()

    # ─────────────────────── Page containers ─────────────────────────────────

    def _build_pages(self):
        C = THEMES[self._theme_name]
        self._pages = {}
        for name in ("overview", "scan", "results", "activity", "settings"):
            page = self._reg(tk.Frame(self, bg=C["bg"]), "bg")
            self._pages[name] = page
        self._build_overview(self._pages["overview"])
        self._build_scan(self._pages["scan"])
        self._build_results(self._pages["results"])
        self._build_activity(self._pages["activity"])
        self._build_settings(self._pages["settings"])

    # ─────────────────────── Overview page ───────────────────────────────────

    def _build_overview(self, page):
        C = THEMES[self._theme_name]

        page.columnconfigure(0, weight=1)
        page.rowconfigure(3, weight=1)

        self._reg(tk.Label(page, text="Duplicate Video Finder",
                           font=F(24, "bold"), bg=C["bg"], fg=C["text"]),
                  "text_on_bg").grid(row=0, column=0, sticky="w", padx=28, pady=(26, 2))
        self._reg(tk.Label(page,
                           text="Scan folders, spot duplicate videos with perceptual hashing, "
                                "and remove the copies you don't need.",
                           font=F(11), bg=C["bg"], fg=C["muted"]),
                  "muted_on_bg").grid(row=1, column=0, sticky="w", padx=28, pady=(0, 18))

        self._stat_values = {}
        cards = [
            ("folders",   "Folders to scan",   C["accent"]),
            ("cached",    "Cached videos",     C["green"]),
            ("groups",    "Duplicate groups",  C["yellow"] if "yellow" in C else C["orange"]),
            ("space",     "Recoverable space", C["green"]),
        ]
        cards_frame = tk.Frame(page, bg=C["bg"])
        cards_frame.grid(row=2, column=0, sticky="ew", padx=28)
        for i, (key, label, accent) in enumerate(cards):
            card = StatCard(cards_frame, label, accent, self._theme_name == "dark")
            card.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 6, 0),
                      ipady=4)
            cards_frame.columnconfigure(i, weight=1)
            self._stat_values[key] = card

        body = self._reg(tk.Frame(page, bg=C["bg"]), "bg")
        body.grid(row=3, column=0, sticky="nsew", padx=28, pady=(24, 0))
        body.columnconfigure(0, weight=3)
        body.columnconfigure(1, weight=2)
        body.rowconfigure(0, weight=1)

        actions = tk.Frame(body, bg=C["surface"],
                           highlightthickness=1, highlightbackground=C["border"])
        actions.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        self._reg(tk.Label(actions, text="Quick start", font=F(13, "bold"),
                           bg=C["surface"], fg=C["text"]),
                  "text_on_surface").grid(row=0, column=0, sticky="w", padx=18, pady=(16, 4))
        self._reg(tk.Label(actions,
                           text="Add one or more folders, then run a scan. "
                                "Duplicates appear on the Results tab.",
                           font=F(9), bg=C["surface"], fg=C["muted"],
                           wraplength=520, justify="left"),
                  "muted_on_surface").grid(row=1, column=0, sticky="w",
                                           padx=18, pady=(0, 12))

        b1 = RoundedButton(actions, text="Add folder", style="primary", height=36,
                           font_size=11, command=self._add_folder)
        b1.grid(row=2, column=0, sticky="ew", padx=18, pady=4)
        b2 = RoundedButton(actions, text="Start scan", style="primary", height=36,
                           font_size=11, command=self._overview_start_scan)
        b2.grid(row=3, column=0, sticky="ew", padx=18, pady=4)
        b3 = RoundedButton(actions, text="Open results", style="secondary", height=36,
                           font_size=11, command=lambda: self._show_tab("results"))
        b3.grid(row=4, column=0, sticky="ew", padx=18, pady=4)
        self._overview_start_btn = b2

        recent_card = tk.Frame(body, bg=C["surface"],
                               highlightthickness=1, highlightbackground=C["border"])
        recent_card.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        self._reg(tk.Label(recent_card, text="Recent activity", font=F(13, "bold"),
                           bg=C["surface"], fg=C["text"]),
                  "text_on_surface").grid(row=0, column=0, sticky="w", padx=18, pady=(16, 8))
        self._activity_preview = tk.Frame(recent_card, bg=C["surface"])
        self._activity_preview.grid(row=1, column=0, sticky="nsew", padx=12, pady=(0, 12))
        self._activity_preview.columnconfigure(0, weight=1)
        recent_card.rowconfigure(1, weight=1)

        hint = self._reg(tk.Label(page,
                                  text="Shortcuts: Ctrl+1..5 switch tabs · Ctrl+S scan · "
                                       "Ctrl+A auto-mark · Ctrl+Z undo · Del delete · Esc cancel",
                                  font=F(8), bg=C["bg"], fg=C["muted"]),
                         "muted_on_bg")
        hint.grid(row=4, column=0, sticky="w", padx=28, pady=(18, 16))

    def _overview_start_scan(self):
        if not self.folders:
            messagebox.showinfo("No folders", "Add at least one folder first.",
                                parent=self)
            self._show_tab("scan")
            return
        self._show_tab("scan")
        self._start_scan()

    def _update_overview_stats(self):
        if not hasattr(self, "_stat_values"):
            return
        cached = self.db.db_count()
        groups = len(self.groups)
        self._stat_values["folders"].set_value(str(len(self.folders)))
        self._stat_values["cached"].set_value(f"{cached:,}")
        self._stat_values["groups"].set_value(str(groups))
        try:
            total = 0
            for g in self.groups:
                for r in g[1:]:
                    p = Path(r[0])
                    if p.exists():
                        total += p.stat().st_size
            mb = total / (1024 * 1024)
            self._stat_values["space"].set_value(
                f"{mb/1024:.2f} GB" if mb >= 1024 else f"{mb:.1f} MB")
        except Exception:
            self._stat_values["space"].set_value("—")

    def _render_activity_preview(self):
        if not hasattr(self, "_activity_preview"):
            return
        C = THEMES[self._theme_name]
        for w in self._activity_preview.winfo_children():
            w.destroy()
        entries = self.activity.entries[-6:]
        if not entries:
            self._reg(tk.Label(self._activity_preview, text="No activity yet.",
                               font=F(9), bg=C["surface"], fg=C["muted"]),
                      "muted_on_surface").pack(anchor="w", padx=6, pady=4)
            return
        for ent in entries:
            kind = ent.get("kind", "")
            msg = ent.get("message", "")
            ts = ent.get("ts", "")
            color = {"scan": C["accent"], "delete": C["green"],
                     "purge": C["orange"], "export": C["yellow"],
                     "settings": C["muted"]}.get(kind, C["muted"])
            row = tk.Frame(self._activity_preview, bg=C["surface"])
            row.pack(fill="x", padx=6, pady=2)
            tk.Label(row, text=ts, font=F(7), bg=C["surface"],
                     fg=C["muted"]).pack(side="left", padx=(0, 8))
            tk.Label(row, text=msg, font=F(8, "bold"), bg=C["surface"],
                     fg=color, wraplength=340, justify="left").pack(side="left")

    # ─────────────────────── Scan page ───────────────────────────────────────

    def _build_scan(self, page):
        C = THEMES[self._theme_name]
        page.columnconfigure(0, weight=0)
        page.columnconfigure(1, weight=1)
        page.rowconfigure(0, weight=1)

        left = tk.Frame(page, bg=C["bg"])
        left.grid(row=0, column=0, sticky="nsew", padx=24, pady=24)
        left.columnconfigure(0, weight=1)

        folder_card = tk.Frame(left, bg=C["surface"],
                               highlightthickness=1, highlightbackground=C["border"])
        folder_card.grid(row=0, column=0, sticky="ew")
        folder_card.columnconfigure(0, weight=1)
        self._reg(tk.Label(folder_card, text="Folders to scan", font=F(13, "bold"),
                           bg=C["surface"], fg=C["text"]),
                  "text_on_surface").grid(row=0, column=0, sticky="w",
                                          padx=16, pady=(14, 4))
        self._reg(tk.Label(folder_card, text="All sub-folders are included.",
                           font=F(8), bg=C["surface"], fg=C["muted"]),
                  "muted_on_surface").grid(row=1, column=0, sticky="w",
                                           padx=16, pady=(0, 8))

        self._folder_listbox = tk.Listbox(folder_card, height=8, font=F(9),
                                          relief="flat", bd=0, highlightthickness=1,
                                          highlightbackground=C["border"],
                                          selectmode="single", activestyle="none",
                                          bg=C["surface2"], fg=C["text"],
                                          selectbackground=C["accent"],
                                          selectforeground="#FFFFFF")
        self._folder_listbox.grid(row=2, column=0, sticky="ew", padx=16, pady=(0, 8))
        self._redraw_on_theme.append(self._folder_listbox)

        fbtns = tk.Frame(folder_card, bg=C["surface"])
        fbtns.grid(row=3, column=0, sticky="ew", padx=16, pady=(0, 14))
        RoundedButton(fbtns, text="Add folder", style="primary", height=32,
                      font_size=9, command=self._add_folder
                      ).pack(side="left", padx=(0, 6))
        RoundedButton(fbtns, text="Remove", style="secondary", height=32,
                      font_size=9, command=self._remove_selected_folder
                      ).pack(side="left", padx=(0, 6))
        RoundedButton(fbtns, text="Clear all", style="secondary", height=32,
                      font_size=9, command=self._clear_folders
                      ).pack(side="left")

        strat_card = tk.Frame(left, bg=C["surface"],
                              highlightthickness=1, highlightbackground=C["border"])
        strat_card.grid(row=1, column=0, sticky="ew", pady=(16, 0))
        strat_card.columnconfigure(0, weight=1)
        self._reg(tk.Label(strat_card, text="Keep strategy", font=F(13, "bold"),
                           bg=C["surface"], fg=C["text"]),
                  "text_on_surface").grid(row=0, column=0, sticky="w",
                                          padx=16, pady=(14, 2))
        self._reg(tk.Label(strat_card, text="The first file in each group is kept; "
                                            "the rest are marked for deletion.",
                           font=F(8), bg=C["surface"], fg=C["muted"], wraplength=340,
                           justify="left"),
                  "muted_on_surface").grid(row=1, column=0, sticky="w",
                                           padx=16, pady=(0, 10))

        self._reg(tk.Label(strat_card, text="Primary — size", font=F(9, "bold"),
                           bg=C["surface"], fg=C["muted"]),
                  "muted_on_surface").grid(row=2, column=0, sticky="w",
                                           padx=16, pady=(2, 4))
        self._size_seg = SegmentedControl(
            strat_card,
            [("largest", "Keep largest"), ("smallest", "Keep smallest")],
            value=self._size_var,
            command=lambda v: self._on_size_change(v))
        self._size_seg.grid(row=3, column=0, sticky="w", padx=16, pady=(0, 4))
        self._redraw_on_theme.append(self._size_seg)

        self._reg(tk.Label(strat_card, text="Tiebreak — date", font=F(9, "bold"),
                           bg=C["surface"], fg=C["muted"]),
                  "muted_on_surface").grid(row=4, column=0, sticky="w",
                                           padx=16, pady=(8, 4))
        self._date_seg = SegmentedControl(
            strat_card,
            [("oldest", "Keep oldest"), ("newest", "Keep newest")],
            value=self._date_var,
            command=lambda v: self._on_date_change(v))
        self._date_seg.grid(row=5, column=0, sticky="w", padx=16, pady=(0, 14))
        self._redraw_on_theme.append(self._date_seg)

        right = tk.Frame(page, bg=C["bg"])
        right.grid(row=0, column=1, sticky="nsew", padx=(0, 24), pady=24)
        right.columnconfigure(0, weight=1)
        right.rowconfigure(1, weight=1)

        scan_card = tk.Frame(right, bg=C["surface"],
                             highlightthickness=1, highlightbackground=C["border"])
        scan_card.grid(row=0, column=0, sticky="ew")
        scan_card.columnconfigure(0, weight=1)

        self._reg(tk.Label(scan_card, text="Run a scan", font=F(13, "bold"),
                           bg=C["surface"], fg=C["text"]),
                  "text_on_surface").grid(row=0, column=0, columnspan=2, sticky="w",
                                          padx=16, pady=(14, 4))
        self._reg(tk.Label(scan_card,
                           text="Computes perceptual hashes for every video, caches them, "
                                "then groups similar files together.",
                           font=F(8), bg=C["surface"], fg=C["muted"], wraplength=420,
                           justify="left"),
                  "muted_on_surface").grid(row=1, column=0, columnspan=2, sticky="w",
                                           padx=16, pady=(0, 12))

        self._scan_btn = RoundedButton(scan_card, text="Start scan", style="primary",
                                       height=38, font_size=12,
                                       command=self._start_scan)
        self._scan_btn.grid(row=2, column=0, sticky="ew", padx=16, pady=(0, 8))
        self._scan_btn_widgets.append(self._scan_btn)
        self._cancel_btn = RoundedButton(scan_card, text="Cancel", style="secondary",
                                         height=38, font_size=12,
                                         command=self._cancel_scan)
        self._cancel_btn.grid(row=3, column=0, sticky="ew", padx=16, pady=(0, 16))
        self._scan_btn_widgets.append(self._cancel_btn)

        summary_card = tk.Frame(right, bg=C["surface"],
                                highlightthickness=1, highlightbackground=C["border"])
        summary_card.grid(row=1, column=0, sticky="nsew", pady=(16, 0))
        summary_card.columnconfigure(1, weight=1)
        self._reg(tk.Label(summary_card, text="Current settings", font=F(13, "bold"),
                           bg=C["surface"], fg=C["text"]),
                  "text_on_surface").grid(row=0, column=0, columnspan=2, sticky="w",
                                          padx=16, pady=(14, 8))
        self._scan_summary_frame = tk.Frame(summary_card, bg=C["surface"])
        self._scan_summary_frame.grid(row=1, column=0, columnspan=2, sticky="ew",
                                      padx=16, pady=(0, 8))
        self._scan_summary_frame.columnconfigure(0, weight=1)
        self._reg(tk.Label(summary_card, text="Tune these on the Settings tab.",
                           font=F(8), bg=C["surface"], fg=C["muted"]),
                  "muted_on_surface").grid(row=2, column=0, columnspan=2, sticky="w",
                                           padx=16, pady=(0, 14))

        self._refresh_scan_summary()

    def _refresh_scan_summary(self):
        if not hasattr(self, "_scan_summary_frame"):
            return
        C = THEMES[self._theme_name]
        for w in self._scan_summary_frame.winfo_children():
            w.destroy()
        rows = [
            ("Duration tolerance", f"{self.settings['duration_tolerance']} s"),
            ("Hamming threshold",  f"{self.settings['hamming_threshold']}"),
            ("Min matching frames", f"{self.settings['min_match_frames']} / 7"),
            ("Parallel workers",   str(self.settings["max_workers"])),
            ("WhatsApp tolerance", f"+{self.settings['wa_extra_tol']} s / "
                                   f"+{self.settings['wa_extra_hamming']} hamming"),
            ("Pre-filters",        ", ".join(
                n for n, k in [("dHash", "use_dhash"), ("aHash", "use_ahash"),
                               ("histogram", "hist_prefilter"),
                               ("black-bar crop", "crop_black_bars")]
                if self.settings[k])),
        ]
        for i, (label, value) in enumerate(rows):
            tk.Label(self._scan_summary_frame, text=label, font=F(9),
                     bg=C["surface"], fg=C["muted"]).grid(
                row=i, column=0, sticky="w", pady=1)
            tk.Label(self._scan_summary_frame, text=value, font=F(9, "bold"),
                     bg=C["surface"], fg=C["text"]).grid(
                row=i, column=1, sticky="w", pady=1, padx=(12, 0))

    def _on_size_change(self, value):
        self._size_var = value
        self.settings["size_strategy"] = value
        self.settings.save()
        if self.groups:
            self._clear_results()
            self._render_groups(self.groups)

    def _on_date_change(self, value):
        self._date_var = value
        self.settings["date_strategy"] = value
        self.settings.save()
        if self.groups:
            self._clear_results()
            self._render_groups(self.groups)

    # ─────────────────────── Results page ────────────────────────────────────

    def _build_results(self, page):
        C = THEMES[self._theme_name]
        page.columnconfigure(0, weight=1)
        page.rowconfigure(3, weight=1)

        toolbar = self._reg(tk.Frame(page, bg=C["surface2"]), "surface2")
        toolbar.grid(row=0, column=0, sticky="ew")
        toolbar.columnconfigure(0, weight=1)

        left_tb = tk.Frame(toolbar, bg=C["surface2"])
        left_tb.grid(row=0, column=0, sticky="w", padx=12, pady=8)

        RoundedButton(left_tb, text="Auto-mark dupes", style="primary", height=32,
                      font_size=9, command=self._auto_mark_duplicates
                      ).pack(side="left", padx=(0, 6))
        RoundedButton(left_tb, text="Undo", style="secondary", height=32,
                      font_size=9, command=self._undo_mark
                      ).pack(side="left", padx=(0, 6))
        RoundedButton(left_tb, text="Mark all", style="secondary", height=32,
                      font_size=9, command=lambda: self._set_all(True)
                      ).pack(side="left", padx=(0, 6))
        RoundedButton(left_tb, text="Clear marks", style="secondary", height=32,
                      font_size=9, command=lambda: self._set_all(False)
                      ).pack(side="left", padx=(0, 6))
        RoundedButton(left_tb, text="Invert", style="secondary", height=32,
                      font_size=9, command=self._invert_selection
                      ).pack(side="left", padx=(0, 6))
        RoundedButton(left_tb, text="Re-sort", style="secondary", height=32,
                      font_size=9, command=self._resort_results
                      ).pack(side="left", padx=(0, 6))
        RoundedButton(left_tb, text="Export", style="secondary", height=32,
                      font_size=9, command=lambda: self._export_report("json")
                      ).pack(side="left")

        self._del_btn = RoundedButton(toolbar, text="Move marked to trash", style="danger",
                                      height=32, font_size=9,
                                      command=self._delete_selected)
        self._del_btn.grid(row=0, column=1, sticky="e", padx=(8, 12), pady=8)

        self._sel_count_label = tk.Label(toolbar, text="0 marked",
                                         font=F(9, "bold"), bg=C["surface2"],
                                         fg=C["muted"])
        self._sel_count_label.grid(row=0, column=2, sticky="e", padx=(4, 12), pady=8)

        filter_bar = self._reg(tk.Frame(page, bg=C["surface"]), "surface")
        filter_bar.grid(row=1, column=0, sticky="ew")
        filter_bar.columnconfigure(2, weight=1)

        tk.Label(filter_bar, text="Search:", font=F(9, "bold"), bg=C["surface"],
                 fg=C["muted"]).grid(row=0, column=0, sticky="w", padx=(14, 6), pady=8)
        self._search_entry = ttk.Entry(filter_bar, textvariable=self._search_var,
                                       font=F(10), width=36)
        self._search_entry.grid(row=0, column=1, sticky="w", pady=8)
        tk.Label(filter_bar, text="Min similarity %:", font=F(9, "bold"),
                 bg=C["surface"], fg=C["muted"]).grid(row=0, column=3,
                                                      sticky="e", padx=(24, 6), pady=8)
        self._sim_spin = ttk.Spinbox(filter_bar, from_=0, to=100, width=6,
                                     textvariable=self._sim_filter_var, font=F(10))
        self._sim_spin.grid(row=0, column=4, sticky="e", pady=8)
        RoundedButton(filter_bar, text="Apply", style="primary", height=30,
                      font_size=9, command=self._apply_sim_filter
                      ).grid(row=0, column=5, sticky="e", padx=(8, 14), pady=5)

        tk.Label(filter_bar, text="Columns:", font=F(9, "bold"),
                 bg=C["surface"], fg=C["muted"]).grid(row=0, column=6,
                                                      sticky="e", padx=(16, 6), pady=8)
        self._cols_seg = SegmentedControl(
            filter_bar, [(2, "2"), (3, "3"), (4, "4")],
            value=int(self._cols_var.get()), command=self._on_cols_change)
        self._cols_seg.grid(row=0, column=7, sticky="e", padx=(0, 14), pady=6)
        self._redraw_on_theme.append(self._cols_seg)

        ro = self._reg(tk.Frame(page, bg=C["bg"]), "bg")
        ro.grid(row=3, column=0, sticky="nsew")
        ro.columnconfigure(0, weight=1)
        ro.rowconfigure(0, weight=1)

        self._canvas = tk.Canvas(ro, bg=C["bg"], highlightthickness=0)
        vscroll = ttk.Scrollbar(ro, orient="vertical", command=self._canvas.yview,
                                style="Vertical.TScrollbar")
        self._scroll_frame = tk.Frame(self._canvas, bg=C["bg"])
        self._scroll_frame.bind("<Configure>", lambda e: self._canvas.configure(
            scrollregion=self._canvas.bbox("all")))
        self._canvas.create_window((0, 0), window=self._scroll_frame, anchor="nw")
        self._canvas.configure(yscrollcommand=vscroll.set)
        self._canvas.grid(row=0, column=0, sticky="nsew")
        vscroll.grid(row=0, column=1, sticky="ns")

    def _on_window_configure(self, _e):
        if not getattr(self, "_canvas", None):
            return
        try:
            w = self._canvas.winfo_width()
            if not self._canvas.winfo_ismapped() or w < 200:
                return
            old = getattr(self, "_last_canvas_width", 0)
            if abs(old - w) < 40:
                return
            self._last_canvas_width = w
        except Exception:
            return
        if self._render_lock or not self.groups:
            return
        if self._resize_job is not None:
            try:
                self.after_cancel(self._resize_job)
            except Exception:
                pass
        self._resize_job = self.after(250, self._relayout_results)

    def _relayout_results(self):
        self._resize_job = None
        if not self.groups or self._render_lock:
            return
        self._clear_results()
        self._render_groups(self.groups)

    # ─────────────────────── Activity page ───────────────────────────────────

    def _build_activity(self, page):
        C = THEMES[self._theme_name]
        page.columnconfigure(0, weight=1)
        page.rowconfigure(1, weight=1)

        header = self._reg(tk.Frame(page, bg=C["bg"]), "bg")
        header.grid(row=0, column=0, sticky="ew", padx=24, pady=(20, 8))
        self._reg(tk.Label(header, text="Activity log", font=F(20, "bold"),
                           bg=C["bg"], fg=C["text"]),
                  "text_on_bg").pack(side="left")
        RoundedButton(header, text="Clear log", style="secondary", height=30,
                      font_size=9, command=self._clear_activity).pack(side="right")
        RoundedButton(header, text="Purge stale cache", style="secondary", height=30,
                      font_size=9, command=self._purge_db).pack(side="right", padx=(0, 8))

        body = self._reg(tk.Frame(page, bg=C["bg"]), "bg")
        body.grid(row=1, column=0, sticky="nsew", padx=24, pady=(0, 16))
        body.columnconfigure(0, weight=1)
        body.rowconfigure(0, weight=1)

        self._activity_canvas = cv = tk.Canvas(body, bg=C["bg"], highlightthickness=0)
        vscroll = ttk.Scrollbar(body, orient="vertical", command=cv.yview,
                                style="Vertical.TScrollbar")
        self._activity_frame = tk.Frame(cv, bg=C["bg"])
        self._activity_frame.bind("<Configure>", lambda e: cv.configure(
            scrollregion=cv.bbox("all")))
        cv.create_window((0, 0), window=self._activity_frame, anchor="nw")
        cv.configure(yscrollcommand=vscroll.set)
        cv.grid(row=0, column=0, sticky="nsew")
        vscroll.grid(row=0, column=1, sticky="ns")

    def _render_activity(self):
        if not hasattr(self, "_activity_frame"):
            return
        C = THEMES[self._theme_name]
        for w in self._activity_frame.winfo_children():
            w.destroy()
        entries = self.activity.entries
        if not entries:
            self._reg(tk.Label(self._activity_frame, text="Nothing logged yet.",
                               font=F(12), bg=C["bg"], fg=C["muted"]),
                      "muted_on_bg").pack(anchor="w", padx=8, pady=12)
            self._render_activity_preview()
            return
        for ent in reversed(entries):
            kind = ent.get("kind", "")
            msg = ent.get("message", "")
            ts = ent.get("ts", "")
            color = {"scan": C["accent"], "delete": C["green"],
                     "purge": C["orange"], "export": C["yellow"],
                     "settings": C["muted"]}.get(kind, C["muted"])
            row = tk.Frame(self._activity_frame, bg=C["surface"],
                           highlightthickness=1, highlightbackground=C["border"])
            row.pack(fill="x", pady=3)
            tk.Label(row, text=ts, font=F(8), bg=C["surface"],
                     fg=C["muted"]).pack(side="left", padx=12, pady=8)
            tk.Label(row, text=msg, font=F(9, "bold"), bg=C["surface"],
                     fg=color, justify="left", anchor="w").pack(
                side="left", padx=(4, 12), pady=8, fill="x", expand=True)
        self._render_activity_preview()

    def _clear_activity(self):
        if messagebox.askyesno("Clear activity", "Clear the activity log?", parent=self):
            self.activity.clear()
            self._render_activity()

    # ─────────────────────── Settings page ───────────────────────────────────

    def _build_settings(self, page):
        C = THEMES[self._theme_name]
        page.columnconfigure(0, weight=1)
        page.rowconfigure(0, weight=1)

        body = self._reg(tk.Frame(page, bg=C["bg"]), "bg")
        body.grid(row=0, column=0, sticky="nsew", padx=24, pady=24)
        body.columnconfigure(0, weight=1)
        body.rowconfigure(1, weight=1)

        self._reg(tk.Label(body, text="Settings", font=F(20, "bold"),
                           bg=C["bg"], fg=C["text"]),
                  "text_on_bg").grid(row=0, column=0, sticky="w", pady=(0, 12))

        scroll_area = tk.Frame(body, bg=C["bg"])
        scroll_area.grid(row=1, column=0, sticky="nsew")
        scroll_area.columnconfigure(0, weight=1)
        scroll_area.rowconfigure(0, weight=1)
        self._settings_canvas = scv = tk.Canvas(scroll_area, bg=C["bg"],
                                                highlightthickness=0)
        svscroll = ttk.Scrollbar(scroll_area, orient="vertical", command=scv.yview,
                                 style="Vertical.TScrollbar")
        cards = tk.Frame(scv, bg=C["bg"])
        cards.bind("<Configure>", lambda e: scv.configure(
            scrollregion=scv.bbox("all")))
        scv.create_window((0, 0), window=cards, anchor="nw")
        scv.configure(yscrollcommand=svscroll.set)
        scv.grid(row=0, column=0, sticky="nsew")
        svscroll.grid(row=0, column=1, sticky="ns")
        cards.columnconfigure(0, weight=1)
        cards.columnconfigure(1, weight=1)

        det = tk.Frame(cards, bg=C["surface"], highlightthickness=1,
                       highlightbackground=C["border"])
        det.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        det.columnconfigure(1, weight=1)
        self._reg(tk.Label(det, text="Detection", font=F(13, "bold"),
                           bg=C["surface"], fg=C["text"]),
                  "text_on_surface").grid(row=0, column=0, columnspan=2, sticky="w",
                                          padx=16, pady=(14, 6))

        numeric_fields = [
            ("duration_tolerance", "Duration tolerance (s)", 1, 120,
             "Max ±seconds between two videos to be considered duplicates"),
            ("hamming_threshold", "Hamming threshold", 1, 64,
             "Hash difference — lower is stricter, higher catches more re-encodes"),
            ("min_match_frames", "Min matching frames", 1, 7,
             "How many of the 7 sampled frames must agree"),
            ("max_workers", "Parallel workers", 1, 32,
             "CPU threads used for hashing"),
            ("batch_size", "DB batch size", 10, 500,
             "Cache writes per commit"),
            ("wa_extra_tol", "WhatsApp extra duration (s)", 0, 30,
             "Extra duration slack for WhatsApp-named files"),
            ("wa_extra_hamming", "WhatsApp extra Hamming", 0, 20,
             "Extra hash tolerance for WhatsApp files"),
            ("hist_threshold", "Histogram threshold", 0.05, 1.0,
             "Min colour-histogram correlation to compare a pair"),
        ]
        self._settings_numeric_vars = {}
        row = 1
        for key, label, lo, hi, hint in numeric_fields:
            cur = self.settings[key]
            var = (tk.DoubleVar(value=float(cur)) if isinstance(cur, float)
                   else tk.IntVar(value=int(cur)))
            self._settings_numeric_vars[key] = var
            tk.Label(det, text=label, font=F(9, "bold"), bg=C["surface"],
                     fg=C["text"]).grid(row=row, column=0, sticky="w",
                                        padx=16, pady=(6, 0))
            tk.Label(det, text=hint, font=F(7), bg=C["surface"], fg=C["muted"],
                     wraplength=360, justify="left").grid(
                row=row + 1, column=0, sticky="w", padx=16, pady=(0, 2))
            spin = ttk.Spinbox(det, textvariable=var, from_=lo, to=hi, width=10,
                               font=F(10),
                               increment=0.05 if isinstance(cur, float) else 1)
            spin.grid(row=row, column=1, sticky="w", padx=(12, 16), pady=(4, 0))
            row += 2

        beh = tk.Frame(cards, bg=C["surface"], highlightthickness=1,
                       highlightbackground=C["border"])
        beh.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        beh.columnconfigure(0, weight=1)
        self._reg(tk.Label(beh, text="Behaviour", font=F(13, "bold"),
                           bg=C["surface"], fg=C["text"]),
                  "text_on_surface").grid(row=0, column=0, sticky="w",
                                          padx=16, pady=(14, 8))

        bool_fields = [
            ("use_dhash", "Enable dHash", "More accurate, recommended"),
            ("use_ahash", "Enable aHash", "Colour-average hash"),
            ("hist_prefilter", "Histogram pre-filter", "Skip visually-different pairs early"),
            ("crop_black_bars", "Crop black bars", "Remove letterbox before hashing"),
        ]
        self._settings_bool_vars = {}
        brow = 1
        for key, label, hint in bool_fields:
            tk.Label(beh, text=label, font=F(10, "bold"), bg=C["surface"],
                     fg=C["text"]).grid(row=brow, column=0, sticky="w",
                                        padx=16, pady=(4, 0))
            tk.Label(beh, text=hint, font=F(8), bg=C["surface"],
                     fg=C["muted"]).grid(row=brow + 1, column=0, sticky="w",
                                         padx=16, pady=(0, 2))
            sw = ToggleSwitch(beh, value=bool(self.settings[key]))
            sw.grid(row=brow, column=1, sticky="e", padx=(8, 16), pady=(8, 0))
            self._settings_bool_vars[key] = sw
            brow += 2

        tk.Label(beh, text="Theme", font=F(10, "bold"), bg=C["surface"],
                 fg=C["text"]).grid(row=brow, column=0, sticky="w",
                                    padx=16, pady=(12, 4))
        theme_seg = SegmentedControl(
            beh, [("dark", "Dark"), ("light", "Light")],
            value=self._theme_name, command=self._on_theme_setting)
        theme_seg.grid(row=brow + 1, column=0, sticky="w", padx=16, pady=(0, 4))
        self._theme_seg = theme_seg
        self._redraw_on_theme.append(theme_seg)
        brow += 2

        tk.Label(beh, text="Result columns", font=F(10, "bold"), bg=C["surface"],
                 fg=C["text"]).grid(row=brow, column=0, sticky="w",
                                    padx=16, pady=(12, 4))
        cols_seg = SegmentedControl(
            beh, [(2, "2"), (3, "3"), (4, "4")],
            value=int(self.settings["cols"]),
            command=lambda v: (self._cols_var.set(v),
                               self.settings.__setitem__("cols", v),
                               self.settings.save()))
        cols_seg.grid(row=brow + 1, column=0, sticky="w", padx=16, pady=(0, 4))
        self._redraw_on_theme.append(cols_seg)

        bottom = self._reg(tk.Frame(body, bg=C["bg"]), "bg")
        bottom.grid(row=2, column=0, sticky="ew", pady=(16, 0))
        RoundedButton(bottom, text="Save settings", style="primary", height=36,
                      font_size=11, command=self._save_settings_page).pack(side="left")
        RoundedButton(bottom, text="Restore defaults", style="secondary", height=36,
                      font_size=11, command=self._reset_defaults).pack(side="left", padx=(8, 0))
        self._reg(tk.Label(bottom, text="Settings are saved automatically on close.",
                           font=F(8), bg=C["bg"], fg=C["muted"]),
                  "muted_on_bg").pack(side="left", padx=16)

    def _on_theme_setting(self, value):
        self._theme_name = value
        self.apply_theme()
        try:
            self._theme_seg.set(value)
        except Exception:
            pass
        self.settings["theme"] = value
        self.settings.save()

    def _save_settings_page(self):
        try:
            for key, var in self._settings_numeric_vars.items():
                self.settings[key] = (round(float(var.get()), 2)
                                      if isinstance(self.settings[key], float)
                                      else int(var.get()))
        except (tk.TclError, ValueError):
            messagebox.showerror("Invalid value",
                                 "One of the numeric settings is invalid.", parent=self)
            return
        for key, sw in self._settings_bool_vars.items():
            self.settings[key] = sw.get()
        self.settings.save()
        self._refresh_scan_summary()
        self.activity.add("settings", "Settings updated.")
        self._render_activity()
        messagebox.showinfo("Settings", "Settings saved.", parent=self)

    def _reset_defaults(self):
        if not messagebox.askyesno("Restore defaults",
                                   "Reset all settings to their default values?",
                                   parent=self):
            return
        for key, val in config.DEFAULTS.items():
            self.settings[key] = val
        self.settings.save()
        for key, var in self._settings_numeric_vars.items():
            try:
                if isinstance(self.settings[key], float):
                    var.set(float(self.settings[key]))
                else:
                    var.set(int(self.settings[key]))
            except Exception:
                pass
        for key, sw in self._settings_bool_vars.items():
            sw.set(bool(self.settings[key]))
        self._theme_name = self.settings["theme"]
        theme.set_current_theme(self._theme_name)
        self.apply_theme()
        try:
            self._theme_seg.set(self._theme_name)
        except Exception:
            pass
        self._cols_var.set(int(self.settings["cols"]))
        self._sim_filter_var.set(int(self.settings["sim_filter_pct"]))
        self._refresh_scan_summary()
        self.activity.add("settings", "Settings restored to defaults.")
        self._render_activity()

    # ─────────────────────── Folders ─────────────────────────────────────────

    def _add_folder(self):
        d = filedialog.askdirectory(title="Select folder to scan", parent=self)
        if not d:
            return
        p = Path(d).resolve()
        for existing in self.folders:
            ex = existing.resolve()
            if p == ex:
                messagebox.showinfo("Already added",
                                    f"Folder already in list:\n{p}", parent=self)
                return
            try:
                if p.is_relative_to(ex) or ex.is_relative_to(p):
                    messagebox.showwarning(
                        "Overlapping folders",
                        f"One folder is a sub-path of the other — files may be "
                        f"scanned twice.\n\n  {p}\n  {ex}", parent=self)
            except Exception:
                pass
        self.folders.append(p)
        self._folder_listbox.insert("end", str(p))
        self._update_overview_stats()

    def _remove_selected_folder(self):
        sel = self._folder_listbox.curselection()
        if not sel:
            messagebox.showinfo("Nothing selected",
                                "Click a folder in the list first.", parent=self)
            return
        idx = sel[0]
        self._folder_listbox.delete(idx)
        if idx < len(self.folders):
            self.folders.pop(idx)
        self._update_overview_stats()

    def _clear_folders(self):
        self.folders.clear()
        self._folder_listbox.delete(0, "end")
        self._update_overview_stats()

    # ─────────────────────── Scan ────────────────────────────────────────────

    def _start_scan(self):
        if not self.folders:
            messagebox.showwarning("No folders",
                                   "Add at least one folder first.", parent=self)
            self._show_tab("scan")
            return
        if self._scan_thread and self._scan_thread.is_alive():
            messagebox.showinfo("Running", "A scan is already in progress.", parent=self)
            return
        self.settings["size_strategy"] = self._size_var
        self.settings["date_strategy"] = self._date_var
        self._cancel_event.clear()
        self._clear_results()
        self._ema_rate = 0.0
        self._scan_start = time.time()
        self._set_scan_buttons(True)
        self.activity.add("scan", f"Scan started across {len(self.folders)} folder(s).")
        self._scan_thread = threading.Thread(target=self._scan_worker, daemon=True)
        self._scan_thread.start()

    def _cancel_scan(self):
        self._cancel_event.set()
        self._set_status("Cancelling...")

    def _set_scan_buttons(self, scanning: bool):
        try:
            self._scan_btn.set_state(scanning)
            self._cancel_btn.set_state(not scanning)
        except Exception:
            pass

    def _scan_worker(self):
        try:
            self._scan_worker_impl()
        except Exception:
            log.exception("Scan worker crashed")
        finally:
            self.after(0, lambda: self._set_scan_buttons(False))

    def _scan_worker_impl(self):
        self._set_status("Discovering video files...")
        self._set_progress(mode="indeterminate")

        all_videos = []
        seen = set()
        for folder in self.folders:
            for root, _dirs, files in os.walk(folder):
                for name in files:
                    if Path(name).suffix.lower() in config.VIDEO_EXTENSIONS:
                        p = Path(os.path.normpath(os.path.join(root, name)))
                        try:
                            inode = p.stat().st_ino
                            if inode > 0:
                                if inode in seen:
                                    continue
                                seen.add(inode)
                            else:
                                norm = str(p).lower()
                                if norm in seen:
                                    continue
                                seen.add(norm)
                        except Exception:
                            pass
                        all_videos.append(p)

        total = len(all_videos)
        self._set_progress(mode="determinate", maximum=max(total, 1), value=0)
        self._set_status(f"Found {total} video(s) - computing signatures...")

        workers = self.settings["max_workers"]
        use_dhash = bool(self.settings["use_dhash"])
        use_ahash = bool(self.settings["use_ahash"])
        min_frames = int(self.settings["min_match_frames"])
        crop_black_bars = bool(self.settings["crop_black_bars"])
        records, pending, done = [], [], [0]

        def process_one(path):
            if self._cancel_event.is_set():
                return None
            try:
                mtime = os.path.getmtime(path)
                cached = self.db.get(str(path), mtime)
                if cached:
                    sz, dur, w, h, ph, dh, ah, br, codec, haudio, hist = cached
                    return (str(path), dur, sz, w, h, ph, dh, ah, br, codec, haudio,
                            hist, None)
                sig = compute_video_signature(path, use_dhash, use_ahash,
                                              min_frames, crop_black_bars)
                if sig is None:
                    return None
                dur, sz, w, h, ph, dh, ah, br, codec, haudio, hist = sig
                db_row = (str(path), mtime, sz, dur, w, h, ph, dh, ah, br, codec,
                          haudio, hist)
                return (str(path), dur, sz, w, h, ph, dh, ah, br, codec, haudio,
                        hist, db_row)
            except Exception as exc:
                log.warning("Skip %s: %s", path, exc)
                return None

        with ThreadPoolExecutor(max_workers=workers) as pool:
            futures = {pool.submit(process_one, p): p for p in all_videos}
            for fut in as_completed(futures):
                if self._cancel_event.is_set():
                    try:
                        pool.shutdown(wait=False, cancel_futures=True)
                    except TypeError:
                        pool.shutdown(wait=False)
                    self._set_status("Scan cancelled.")
                    self.activity.add("scan", "Scan cancelled.")
                    return

                result = fut.result()
                done[0] += 1
                self._set_progress(value=done[0])

                if result:
                    pth, dur, sz, w, h, ph, dh, ah, br, codec, haudio, hist, wr = result
                    records.append((pth, dur, sz, w, h, ph, dh, ah, br, codec,
                                    haudio, hist))
                    if wr:
                        pending.append(wr)

                bs = self.settings["batch_size"] or 50
                if len(pending) >= bs:
                    self.db.upsert_batch(pending)
                    pending.clear()

                elapsed = time.time() - self._scan_start
                if elapsed > 0.5:
                    inst_rate = done[0] / elapsed
                    self._ema_rate = (0.8 * self._ema_rate + 0.2 * inst_rate
                                      if self._ema_rate > 0 else inst_rate)
                    rem = (total - done[0]) / max(self._ema_rate, 0.001)
                    eta = str(timedelta(seconds=int(rem)))
                    self.after(0, lambda s=eta: self._eta_label.config(text=f"ETA {s}"))
                if done[0] % 5 == 0:
                    self._set_status(f"Processed {done[0]} / {total} videos...")

        if pending:
            self.db.upsert_batch(pending)
        self.after(0, lambda: self._eta_label.config(text=""))
        self.after(0, self._refresh_db_count)

        valid_records = [r for r in records if r[1] is not None and r[1] > 0]
        skipped_null = len(records) - len(valid_records)
        if skipped_null:
            log.warning("Dropped %d record(s) with null/zero duration before grouping",
                        skipped_null)
        self._set_status(f"Processed {len(valid_records)} valid videos - "
                         "grouping duplicates...")

        groups = group_duplicates(
            valid_records,
            duration_tol=self.settings["duration_tolerance"],
            hamming_thr=self.settings["hamming_threshold"],
            min_match=self.settings["min_match_frames"],
            hist_prefilter=bool(self.settings["hist_prefilter"]),
            hist_threshold=float(self.settings["hist_threshold"]),
            wa_extra_tol=int(self.settings["wa_extra_tol"]),
            wa_extra_hamming=int(self.settings["wa_extra_hamming"]),
        )
        n_groups = len(groups)
        n_files = sum(len(g) for g in groups)
        self.after(0, lambda: self._scan_finished(groups, n_groups, n_files))

    def _scan_finished(self, groups, n_groups, n_files):
        self.activity.add("scan",
                          f"Scan complete: {n_groups} group(s), {n_files} file(s).")
        self._render_groups(groups)
        self._update_overview_stats()
        if n_groups:
            self._show_tab("results")
            self._set_status(f"Scan complete - {n_groups} duplicate group(s) found.")
        else:
            self._set_status("Scan complete - no duplicate videos found.")
            self._show_tab("results")

    # ─────────────────────── Purge DB ────────────────────────────────────────

    def _purge_db(self):
        n = self.db.purge_missing()
        self._refresh_db_count()
        self.activity.add("purge",
                          f"Purged {n} stale cache entr{('y' if n == 1 else 'ies')}.")
        self._render_activity()
        messagebox.showinfo("DB Purge",
                            f"Removed {n} stale cache entr{('y' if n == 1 else 'ies')}.",
                            parent=self)

    # ─────────────────────── Results rendering ───────────────────────────────

    def _clear_results(self):
        if self._render_batch_id is not None:
            try:
                self.after_cancel(self._render_batch_id)
            except Exception:
                pass
        self._render_batch_id = None
        self._render_queue = []
        for w in self._scroll_frame.winfo_children():
            w.destroy()
        self._check_items.clear()
        self._photo_refs.clear()
        self._group_frames = []
        self._all_groups_rendered = []
        self._thumb_queue = []

    def _render_groups(self, raw_groups):
        self._render_lock = True
        try:
            self._render_groups_impl(raw_groups)
        finally:
            self._render_lock = False

    def _render_groups_impl(self, raw_groups):
        self.groups = raw_groups
        sz = self._size_var
        dt = self._date_var
        hthr = self.settings["hamming_threshold"]
        sim_min_pct = int(self._sim_filter_var.get())
        C = THEMES[self._theme_name]

        if not raw_groups:
            self._reg(tk.Label(self._scroll_frame,
                               text="No duplicate videos found.",
                               font=F(15, "bold"), bg=C["bg"],
                               fg=C["green"], pady=40),
                      "text_on_bg").pack(expand=True)
            self._set_status("No duplicate videos found.")
            self._update_stats(0, 0, 0)
            return

        sorted_groups = [sort_group_combined(g, sz, dt) for g in raw_groups]
        sorted_groups.sort(key=len, reverse=True)

        if sim_min_pct > 0:
            filtered, hidden = [], 0
            for g in sorted_groups:
                _lo, sim_hi = group_similarity_range(g, hthr)
                if sim_hi >= sim_min_pct:
                    filtered.append(g)
                else:
                    hidden += 1
            sorted_groups = filtered
        else:
            hidden = 0

        if not sorted_groups:
            self._reg(tk.Label(self._scroll_frame,
                               text=f"All groups filtered out (similarity < {sim_min_pct}%).\n"
                                    "Lower the filter threshold to see results.",
                               font=F(13, "bold"), bg=C["bg"],
                               fg=C["yellow"], pady=40, justify="center"),
                      "text_on_bg").pack(expand=True)
            self._set_status(f"Filter hid all {len(raw_groups)} group(s).")
            self._update_stats(0, 0, 0)
            return

        self._all_groups_rendered = sorted_groups
        total_files = sum(len(g) for g in sorted_groups)

        def _calc_bytes():
            b = sum(sum(Path(r[0]).stat().st_size for r in g[1:] if Path(r[0]).exists())
                    for g in sorted_groups)
            self.after(0, lambda: self._update_stats(len(sorted_groups), total_files, b))
            filter_note = f"  (>= {sim_min_pct}%: {hidden} hidden)" if hidden else ""
            self.after(0, lambda: self._set_status(
                f"Scan complete - {len(sorted_groups)} group(s), {total_files} file(s)"
                f"{filter_note}  -  rendering..."))
        threading.Thread(target=_calc_bytes, daemon=True).start()

        self._render_banner = tk.Label(
            self._scroll_frame,
            text=f"Rendering {len(sorted_groups)} group(s)... please wait",
            font=F(12, "bold"), bg=C["bg"], fg=C["yellow"], pady=14)
        self._render_banner.pack(fill="x", padx=20)

        self._render_queue = list(enumerate(sorted_groups))
        self._strat_txt = strategy_label(sz, dt)
        self._hthr_cache = hthr
        self._hdr_colours = [C["accent"], C["accent"], C["accent"], C["green"]]
        self._thumb_queue = []
        self._render_batch_id = self.after(10, self._render_next_batch)

    def _render_next_batch(self):
        if not self._render_queue:
            if self._render_banner is not None:
                try:
                    self._render_banner.destroy()
                except Exception:
                    pass
                self._render_banner = None
            self._set_progress(value=0)
            self._update_sel_count()
            self._start_thumb_loader()
            if self._search_var.get().strip():
                self._apply_search_filter()
            return

        batch = self._render_queue[:self.RENDER_BATCH]
        self._render_queue = self._render_queue[self.RENDER_BATCH:]

        C = THEMES[self._theme_name]
        COLS = self._cols_var.get()
        try:
            canvas_w = self._canvas.winfo_width()
        except Exception:
            canvas_w = 900
        card_w = max(240, int((canvas_w - 24 - 8 * (COLS - 1) - 12 * COLS) / COLS))

        for g_idx, group in batch:
            hthr = self._hthr_cache
            sim_lo, sim_hi = group_similarity_range(group, hthr)
            sim_label = (f"{sim_lo:.0f}% similar" if sim_lo == sim_hi
                         else f"{sim_lo:.0f}-{sim_hi:.0f}% similar")
            hdr_fg = self._hdr_colours[g_idx % len(self._hdr_colours)]
            group_paths = [r[0] for r in group]
            is_collapsed = g_idx in self._collapsed

            container = tk.Frame(self._scroll_frame, bg=C["bg"])
            container.pack(fill="x", padx=12, pady=(10, 0))

            hdr_row = tk.Frame(container, bg=C["surface"], highlightthickness=1,
                               highlightbackground=C["border"])
            hdr_row.pack(fill="x")
            hdr_row.columnconfigure(0, weight=1)

            toggle_lbl = tk.Label(hdr_row, text="\u25be" if not is_collapsed else "\u25b8",
                                  font=F(11, "bold"), bg=C["surface"], fg=hdr_fg,
                                  cursor="hand2")
            toggle_lbl.grid(row=0, column=0, sticky="w", padx=(14, 4), pady=10)

            grp_title = tk.Label(hdr_row,
                                 text=f"Group {g_idx + 1}   {len(group)} file(s)   "
                                      f"{sim_label}   {self._strat_txt}",
                                 font=F(10, "bold"), bg=C["surface"], fg=hdr_fg,
                                 cursor="hand2")
            grp_title.grid(row=0, column=1, sticky="w", pady=10)

            def _make_toggle(gi=g_idx, body=None):
                def toggle(_e=None):
                    if gi in self._collapsed:
                        self._collapsed.discard(gi)
                        if body is not None:
                            body.pack(fill="x", pady=(8, 4), padx=1)
                        toggle_lbl.config(text="\u25be")
                    else:
                        self._collapsed.add(gi)
                        if body is not None:
                            body.pack_forget()
                        toggle_lbl.config(text="\u25b8")
                return toggle

            def _make_grp_mark(grp=group):
                def mark():
                    keeper = grp[0][0]
                    grp_paths = {r[0] for r in grp}
                    for chk, var in self._check_items:
                        if chk.file_path in grp_paths:
                            var.set(chk.file_path != keeper)
                    self._update_sel_count()
                return mark

            RoundedButton(hdr_row, text="Mark dupes", style="secondary",
                          height=28, font_size=8, command=_make_grp_mark()
                          ).grid(row=0, column=2, sticky="e", padx=(8, 14), pady=6)

            body = tk.Frame(container, bg=C["bg"])
            if not is_collapsed:
                body.pack(fill="x", pady=(8, 4), padx=1)

            _tog = _make_toggle(body=body)
            toggle_lbl.bind("<Button-1>", _tog)
            grp_title.bind("<Button-1>", _tog)

            for card_idx, rec in enumerate(group):
                path_str = rec[0]
                duration = rec[1]
                size = rec[2]
                w = rec[3]
                h = rec[4]
                ph = rec[5]
                bitrate = rec[8] if len(rec) > 8 else 0
                codec = rec[9] if len(rec) > 9 else ""
                has_audio = rec[10] if len(rec) > 10 else -1
                path = Path(path_str)
                is_keep = (card_idx == 0)
                col_idx = card_idx % COLS
                row_idx = card_idx // COLS

                card_bg = C["keep_bg"] if is_keep else C["del_bg"]
                border_col = C["keep_badge"] if is_keep else C["del_badge"]

                outer_card = tk.Frame(body, bg=border_col, padx=2, pady=2)
                outer_card.grid(row=row_idx, column=col_idx, padx=4, pady=4, sticky="n")
                body.grid_columnconfigure(col_idx, weight=1)

                card = tk.Frame(outer_card, bg=card_bg)
                card.pack(fill="both", expand=True)

                badge_txt = "KEEP" if is_keep else "DELETE"
                badge_bar = tk.Frame(card, bg=border_col)
                badge_bar.pack(fill="x")
                tk.Label(badge_bar, text=f"  {badge_txt}  ",
                         font=F(9, "bold"), bg=border_col,
                         fg="#FFFFFF", pady=3).pack(side="left")

                warn_parts = []
                if is_whatsapp_file(path_str):
                    warn_parts.append("WhatsApp")
                if has_audio == 0:
                    warn_parts.append("No audio")
                if not is_keep and w > 0 and h > 0:
                    kw, kh = group[0][3], group[0][4]
                    if kw > 0 and kh > 0:
                        if abs(round(w / h, 2) - round(kw / kh, 2)) > 0.10:
                            warn_parts.append("Diff AR")
                        elif (kw * kh) > (w * h) * 1.10:
                            warn_parts.append("Lower res")
                if is_keep and w > 0 and h > 0:
                    for other in group[1:]:
                        ow, oh = other[3], other[4]
                        if ow > 0 and oh > 0 and (ow * oh) > (w * h) * 1.10:
                            warn_parts.append("Lower-res keeper")
                            break
                if warn_parts:
                    tk.Label(badge_bar, text="  " + "  ".join(warn_parts),
                             font=F(8, "bold"), bg=border_col, fg=C["yellow"],
                             pady=3).pack(side="right", padx=4)

                ph_img = placeholder_image(dark=(self._theme_name == "dark"))
                photo = ImageTk.PhotoImage(ph_img)
                self._photo_refs.append(photo)
                thumb = tk.Label(card, image=photo, cursor="hand2",
                                 bg=card_bg, relief="flat", bd=0)
                thumb.image = photo
                thumb.pack(padx=6, pady=(6, 2))
                thumb.bind("<Button-1>", lambda e, p=path: open_video(p, self))
                self._thumb_queue.append((thumb, path, w, h, card_bg))

                ctx_menu = tk.Menu(self, tearoff=0, bg=C["surface"], fg=C["text"],
                                   font=F(9))
                ctx_menu.add_command(label="Open Video",
                                     command=lambda p=path: open_video(p, self))
                ctx_menu.add_command(label="Open Containing Folder",
                                     command=lambda p=str(path.parent): open_folder(p, self))
                ctx_menu.add_separator()
                ctx_menu.add_command(label="Copy Path",
                                     command=lambda s=path_str: (
                                         self.clipboard_clear(),
                                         self.clipboard_append(s)))

                def _show_ctx(e, m=ctx_menu):
                    try:
                        m.tk_popup(e.x_root, e.y_root)
                    finally:
                        m.grab_release()
                thumb.bind("<Button-3>", _show_ctx)

                fn_lbl = tk.Label(card, text=path.name, font=F(10, "bold"),
                                  bg=card_bg, fg=C["accent"], cursor="hand2",
                                  wraplength=max(card_w - 30, 120), justify="left")
                fn_lbl.pack(anchor="w", padx=6, pady=(4, 0))
                fn_lbl.bind("<Button-1>", lambda e, p=path: open_video(p, self))
                fn_lbl.bind("<Button-3>", _show_ctx)

                path_lbl = tk.Label(card, text=str(path), font=F(7),
                                    bg=card_bg, fg=C["muted"],
                                    wraplength=max(card_w - 30, 120), justify="left",
                                    cursor="hand2")
                path_lbl.pack(anchor="w", padx=6, pady=(1, 0))
                path_lbl.bind("<Button-1>",
                              lambda e, d=str(path.parent): open_folder(d, self))
                path_lbl.bind("<Button-3>", _show_ctx)

                try:
                    st = path.stat()
                    size_mb = st.st_size / (1024 * 1024)
                    mtime_s = datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d")
                    size_str = (f"{size_mb/1024:.2f} GB" if size_mb >= 1024
                                else f"{size_mb:.1f} MB")
                except (FileNotFoundError, OSError):
                    size_str, mtime_s = "missing", "-"

                mins, secs = divmod(duration, 60)
                dur_str = f"{mins}m {secs:02d}s" if mins else f"{secs}s"
                res_str = f"{w}x{h}" if w > 0 else "-"
                br_str = f"{bitrate // 1000} kbps" if bitrate > 0 else "-"
                codec_str = codec if codec else "-"

                tk.Label(card, text=f"Duration {dur_str}   Size {size_str}",
                         font=F(9, "bold"), bg=card_bg, fg=C["text"],
                         ).pack(anchor="w", padx=6, pady=(4, 0))
                tk.Label(card, text=f"Date {mtime_s}   Resolution {res_str}",
                         font=F(9), bg=card_bg, fg=C["text"]).pack(anchor="w", padx=6)
                tk.Label(card, text=f"Codec {codec_str}   Bitrate {br_str}",
                         font=F(9), bg=card_bg, fg=C["text"]).pack(anchor="w", padx=6)

                if not is_keep and len(group) >= 2:
                    ph_sim = similarity_pct(group[0][5], ph, hthr)
                    dh_rec = rec[6] if len(rec) > 6 else []
                    ah_rec = rec[7] if len(rec) > 7 else []
                    dh_sim = similarity_pct(group[0][6], dh_rec, hthr) if dh_rec else 0.0
                    ah_sim = similarity_pct(group[0][7], ah_rec, hthr) if ah_rec else 0.0
                    item_sim = max(ph_sim, dh_sim, ah_sim)
                    sim_col = (C["green"] if item_sim >= 90
                               else C["yellow"] if item_sim >= 70
                               else C["orange"] if item_sim >= 50
                               else C["red"])
                    tk.Label(card, text=f"{item_sim:.1f}% similar to keeper",
                             font=F(9, "bold"), bg=card_bg, fg=sim_col,
                             ).pack(anchor="w", padx=6, pady=(2, 0))
                    bar_outer = tk.Frame(card, bg=C["surface2"], height=5)
                    bar_outer.pack(fill="x", padx=6, pady=(1, 4))
                    bar_inner = tk.Frame(bar_outer, bg=sim_col, height=5)
                    bar_inner.place(relwidth=min(item_sim / 100, 1.0), relheight=1)

                var = tk.BooleanVar(value=(not is_keep))
                chk = tk.Checkbutton(
                    card,
                    text="Mark for deletion" if not is_keep else "Keep this file",
                    variable=var, bg=card_bg, fg=C["text"],
                    selectcolor=card_bg, activebackground=card_bg,
                    activeforeground=C["text"], font=F(10, "bold"),
                    relief="flat", bd=0, command=self._update_sel_count)
                chk.pack(anchor="w", padx=6, pady=(6, 8))
                chk.file_path = path_str
                self._check_items.append((chk, var))

            self._group_frames.append((container, group_paths))

        rendered = (len(self._all_groups_rendered) - len(self._render_queue))
        total = len(self._all_groups_rendered)
        if self._render_banner is not None:
            try:
                self._render_banner.config(
                    text=f"Rendered {rendered} / {total} groups...")
            except Exception:
                pass
        self._render_batch_id = self.after(1, self._render_next_batch)

    # ─────────────────────── Lazy thumbnail loader ───────────────────────────

    def _start_thumb_loader(self):
        if not self._thumb_queue:
            return
        queue_snapshot = list(self._thumb_queue)
        self._thumb_queue = []
        _sem = self._thumb_sem

        def _load_one(item):
            thumb_lbl, path, w, h, card_bg = item
            with _sem:
                try:
                    key = str(path)
                    if key in self._thumb_cache:
                        photo = self._thumb_cache[key]
                    else:
                        img = make_thumbnail(path) or placeholder_image(
                            dark=(self._theme_name == "dark"))
                        if w > 0:
                            img = add_resolution_badge(img, w, h)
                        photo = ImageTk.PhotoImage(img)
                        self._thumb_cache[key] = photo

                    def _apply(lbl=thumb_lbl, ph=photo):
                        try:
                            lbl.config(image=ph)
                            lbl.image = ph
                        except tk.TclError:
                            pass
                    self.after(0, _apply)
                except Exception:
                    pass

        def _run_pool():
            with ThreadPoolExecutor(max_workers=self.THUMB_WORKERS) as pool:
                list(pool.map(_load_one, queue_snapshot))

        threading.Thread(target=_run_pool, daemon=True).start()

    def _update_stats(self, groups, files, saved_bytes):
        mb = saved_bytes / (1024 ** 2)
        txt = (f"{groups} group(s)   {files} file(s)   ~{mb:.1f} MB recoverable"
               if groups else "")
        self.after(0, lambda: self._stats_label.config(text=txt) if hasattr(
            self, "_stats_label") else None)

    # ─────────────────────── Search & filter ─────────────────────────────────

    def _on_search_change(self, *_):
        if not self._all_groups_rendered:
            return
        self._apply_search_filter()

    def _apply_search_filter(self):
        if not hasattr(self, "_group_frames"):
            return
        term = self._search_var.get().lower().strip()
        for lf, group_paths in self._group_frames:
            if not term:
                lf.pack(fill="x", padx=12, pady=(10, 0))
                continue
            if any(term in p.lower() for p in group_paths):
                lf.pack(fill="x", padx=12, pady=(10, 0))
            else:
                lf.pack_forget()

    def _on_cols_change(self, value):
        self._cols_var.set(value)
        self.settings["cols"] = value
        self.settings.save()
        if self.groups:
            self._clear_results()
            self._render_groups(self.groups)

    def _apply_sim_filter(self):
        if not self.groups:
            messagebox.showinfo("No results", "Run a scan first.", parent=self)
            return
        self.settings["sim_filter_pct"] = self._sim_filter_var.get()
        self.settings.save()
        self._clear_results()
        self._render_groups(self.groups)

    def _resort_results(self):
        if not self.groups:
            messagebox.showinfo("Nothing to sort", "Run a scan first.", parent=self)
            return
        self._clear_results()
        self._render_groups(self.groups)

    # ─────────────────────── Export ──────────────────────────────────────────

    def _export_report(self, fmt):
        if not self.groups:
            messagebox.showinfo("No results", "Run a scan first.", parent=self)
            return
        sz = self._size_var
        dt = self._date_var
        hthr = self.settings["hamming_threshold"]
        sorted_groups = [sort_group_combined(g, sz, dt) for g in self.groups]

        if fmt == "json":
            path = filedialog.asksaveasfilename(
                parent=self, defaultextension=".json",
                filetypes=[("JSON", "*.json")], title="Save duplicate report as JSON")
            if not path:
                return
            out = []
            for gi, g in enumerate(sorted_groups, 1):
                sim_lo, sim_hi = group_similarity_range(g, hthr)
                out.append({
                    "group": gi, "files": len(g),
                    "similarity_range": f"{sim_lo:.1f}-{sim_hi:.1f}%",
                    "members": [{
                        "path": r[0], "role": "KEEP" if ci == 0 else "DELETE",
                        "duration_s": r[1], "size_bytes": r[2],
                        "resolution": f"{r[3]}x{r[4]}" if r[3] else "-",
                        "bitrate": r[8] if len(r) > 8 else 0,
                        "codec": r[9] if len(r) > 9 else "",
                        "has_audio": r[10] if len(r) > 10 else -1,
                    } for ci, r in enumerate(g)],
                })
            try:
                Path(path).write_text(json.dumps(out, indent=2))
            except OSError as e:
                messagebox.showerror("Export failed", str(e), parent=self)
                return
            self.activity.add("export", f"Exported JSON report ({len(out)} group(s)).")
            self._render_activity()
            messagebox.showinfo("Export", f"Saved JSON report:\n{path}", parent=self)

        elif fmt == "csv":
            path = filedialog.asksaveasfilename(
                parent=self, defaultextension=".csv",
                filetypes=[("CSV", "*.csv")], title="Save duplicate report as CSV")
            if not path:
                return
            try:
                with open(path, "w", newline="", encoding="utf-8") as f:
                    wr = csv.writer(f)
                    wr.writerow(["group", "role", "path", "duration_s", "size_bytes",
                                 "resolution", "bitrate", "codec", "has_audio"])
                    for gi, g in enumerate(sorted_groups, 1):
                        for ci, r in enumerate(g):
                            wr.writerow([gi, "KEEP" if ci == 0 else "DELETE",
                                         r[0], r[1], r[2],
                                         f"{r[3]}x{r[4]}" if r[3] else "",
                                         r[8] if len(r) > 8 else 0,
                                         r[9] if len(r) > 9 else "",
                                         r[10] if len(r) > 10 else -1])
            except OSError as e:
                messagebox.showerror("Export failed", str(e), parent=self)
                return
            self.activity.add("export",
                              f"Exported CSV report ({len(sorted_groups)} group(s)).")
            self._render_activity()
            messagebox.showinfo("Export", f"Saved CSV report:\n{path}", parent=self)

    # ─────────────────────── Selection ───────────────────────────────────────

    def _auto_mark_duplicates(self):
        if not self._check_items:
            messagebox.showinfo("No results", "Run a scan first.", parent=self)
            return
        self._undo_stack.append([(chk.file_path, var.get())
                                 for chk, var in self._check_items])
        sz = self._size_var
        dt = self._date_var
        sorted_groups = [sort_group_combined(g, sz, dt) for g in self.groups]
        keeper_paths = {g[0][0] for g in sorted_groups if g}
        marked = 0
        for chk, var in self._check_items:
            is_keeper = chk.file_path in keeper_paths
            var.set(not is_keeper)
            if not is_keeper:
                marked += 1
        self._update_sel_count()
        messagebox.showinfo(
            "Auto-mark complete",
            f"Marked {marked} duplicate(s) for deletion.\n"
            f"Keepers ({len(keeper_paths)}) are left unticked.\n\n"
            f"Strategy: {strategy_label(sz, dt)}\n"
            f"Press Ctrl+Z to undo.", parent=self)

    def _undo_mark(self):
        if not self._undo_stack:
            messagebox.showinfo("Undo", "Nothing to undo.", parent=self)
            return
        saved = self._undo_stack.pop()
        path_to_var = {chk.file_path: var for chk, var in self._check_items}
        for fp, val in saved:
            if fp in path_to_var:
                path_to_var[fp].set(val)
        self._update_sel_count()

    def _invert_selection(self):
        for _chk, var in self._check_items:
            var.set(not var.get())
        self._update_sel_count()

    def _set_all(self, val):
        for _chk, var in self._check_items:
            var.set(val)
        self._update_sel_count()

    def _update_sel_count(self):
        try:
            n = sum(1 for _chk, var in self._check_items if var.get())
            self._sel_count_label.config(text=f"{n} marked")
        except (AttributeError, tk.TclError):
            pass

    # ─────────────────────── Delete (safe: trash first) ──────────────────────

    def _delete_selected(self):
        targets = [chk.file_path for chk, var in self._check_items
                   if var.get() and Path(chk.file_path).exists()]
        missing = [chk.file_path for chk, var in self._check_items
                   if var.get() and not Path(chk.file_path).exists()]

        if not targets and not missing:
            messagebox.showinfo(
                "Nothing marked",
                "No files are marked for deletion.\n\n"
                "Use Auto-mark or tick checkboxes, then press "
                "Move marked to trash.", parent=self)
            return
        if not targets:
            messagebox.showwarning("Files not found",
                                   f"{len(missing)} marked file(s) no longer exist.",
                                   parent=self)
            return

        total_mb = sum(Path(p).stat().st_size for p in targets) / (1024 * 1024)
        size_str = (f"{total_mb/1024:.2f} GB" if total_mb >= 1024
                    else f"{total_mb:.1f} MB")
        file_lines = "\n".join(targets[:15])
        if len(targets) > 15:
            file_lines += f"\n... and {len(targets) - 15} more"

        choice = messagebox.askyesnocancel(
            "Confirm deletion",
            f"{len(targets)} file(s) ({size_str}) selected.\n\n{file_lines}\n\n"
            f"Yes    -> Move to trash (recoverable, recommended)\n"
            f"No     -> Permanently delete (cannot be undone)\n"
            f"Cancel -> Abort",
            icon="warning", parent=self)
        if choice is None:
            return
        use_trash = bool(choice)

        if not use_trash:
            if not messagebox.askyesno(
                    "PERMANENT DELETE",
                    f"This will PERMANENTLY DELETE {len(targets)} file(s).\n"
                    f"This CANNOT be undone!\n\nProceed?",
                    icon="warning", parent=self):
                return

        failed, deleted, freed_bytes = [], [], 0
        for p in targets:
            try:
                sz = Path(p).stat().st_size
                if use_trash:
                    send2trash(p)
                else:
                    os.remove(p)
                deleted.append(p)
                freed_bytes += sz
            except Exception as exc:
                failed.append((p, str(exc)))

        freed_mb = freed_bytes / (1024 * 1024)
        freed_str = (f"{freed_mb/1024:.2f} GB" if freed_mb >= 1024
                     else f"{freed_mb:.1f} MB")
        method_str = "trash" if use_trash else "permanently deleted"

        if not failed:
            self.activity.add(
                "delete", f"Moved {len(deleted)} file(s) to {method_str} "
                          f"({freed_str}).")
        else:
            self.activity.add(
                "delete", f"Moved {len(deleted)} file(s) to {method_str} "
                          f"({freed_str}), {len(failed)} failed.")
        self._render_activity()

        if not failed:
            msg = (f"Moved {len(deleted)} file(s) to {method_str}.\n"
                   f"Space freed: {freed_str}")
            if use_trash:
                msg += "\nYou can restore them from the Recycle Bin / trash."
            messagebox.showinfo("Deletion complete", msg, parent=self)
        else:
            fail_lines = "\n".join(f"  X {p}\n    {e}" for p, e in failed[:5])
            if len(failed) > 5:
                fail_lines += f"\n  ... and {len(failed) - 5} more"
            messagebox.showwarning(
                "Deletion partially failed",
                f"Moved: {len(deleted)} ({freed_str})\nFailed: {len(failed)}\n\n"
                f"{fail_lines}", parent=self)

        deleted_set = set(deleted)
        new_groups = [[rec for rec in g if rec[0] not in deleted_set]
                      for g in self.groups]
        new_groups = [g for g in new_groups if len(g) > 1]
        self._clear_results()
        self._render_groups(new_groups)
        self._update_sel_count()
        self._update_overview_stats()

    # ─────────────────────── Thread-safe GUI helpers ─────────────────────────

    def _set_status(self, text):
        try:
            self.after(0, lambda: self._status.config(text=text))
        except Exception:
            pass

    def _set_progress(self, **kwargs):
        def _apply():
            try:
                kw = dict(kwargs)
                mode = kw.pop("mode", None)
                if mode:
                    self._progress.config(mode=mode)
                    if mode == "indeterminate":
                        self._progress.start(12)
                    else:
                        self._progress.stop()
                for k, v in kw.items():
                    self._progress[k] = v
            except Exception:
                pass
        try:
            self.after(0, _apply)
        except Exception:
            pass

    def _refresh_db_count(self):
        n = self.db.db_count()
        try:
            self._db_count_label.config(text=f"Cache: {n:,}")
        except tk.TclError:
            pass

    # ─────────────────────── Close ───────────────────────────────────────────

    def _on_close(self):
        try:
            self._cancel_event.set()
        except Exception:
            pass
        try:
            if self._render_batch_id is not None:
                self.after_cancel(self._render_batch_id)
        except Exception:
            pass
        try:
            self.settings["theme"] = self._theme_name
            self.settings["sim_filter_pct"] = self._sim_filter_var.get()
            self.settings["cols"] = self._cols_var.get()
            self.settings["size_strategy"] = self._size_var
            self.settings["date_strategy"] = self._date_var
            self.settings["geometry"] = self.geometry()
            self.settings.save()
        except Exception:
            pass
        try:
            self.db.close()
        except Exception:
            pass
        try:
            self.destroy()
        except Exception:
            pass

"""Canvas-drawn modern widgets: buttons, segmented controls, toggles, cards.

These are drawn with tk.Canvas (rounded rectangles, hover/press states), so the
app's look is consistent and does not depend on the native Tk theme.
"""

import tkinter as tk

from . import theme


def _round_rect_points(x1, y1, x2, y2, r):
    pts = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r,
           x2, y2 - r, x2, y2, x2 - r, y2, x1 + r, y2,
           x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
    return pts


class RoundedButton(tk.Canvas):
    """Modern rounded rectangle button with hover / press states."""

    def __init__(self, master, text="", command=None, style="primary",
                 height=34, font_size=10, width=None, radius=17, padx=16):
        self._style = style
        self._text = text
        self._command = command
        self._disabled = False
        self._hovered = False
        self._pressed = False
        self._font_size = font_size
        self._radius = radius
        self._padx = padx

        if width is None:
            f = theme.FM(master, font_size, "bold")
            width = f.measure(text) + padx * 2
            if width < 64:
                width = 64
        self._logical_w = width
        self._logical_h = height

        super().__init__(master, width=width, height=height,
                         highlightthickness=0, bd=0, cursor="hand2",
                         bg=master.cget("bg"))
        self._draw()
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<ButtonPress-1>", self._on_press)
        self.bind("<ButtonRelease-1>", self._on_release)

    def _palette(self):
        C = theme.colors()
        if self._style == "primary":
            return (C["accent"], C["accent_hover"], C["accent_press"],
                    C["accent_text"])
        if self._style == "danger":
            return (C["danger"], C["danger_hover"], C["danger_press"],
                    C["danger_text"])
        return (C["surface2"], C["surface3"], C["surface3"], C["text"])

    def _draw(self):
        try:
            self.configure(bg=self.master.cget("bg"))
        except tk.TclError:
            pass
        self.delete("all")
        C = theme.colors()
        W = self._logical_w
        H = self._logical_h
        if self._disabled:
            fill, fg = C["surface2"], C["muted"]
        else:
            fill, _h, _p, fg = self._palette()
            if self._pressed:
                fill = _p
            elif self._hovered:
                fill = _h
        self.create_polygon(_round_rect_points(1, 1, W - 1, H - 1, self._radius),
                            smooth=True, fill=fill, outline=fill)
        self.create_text(W // 2, H // 2, text=self._text,
                         fill=fg, font=theme.F(self._font_size, "bold"))

    def _on_enter(self, _):
        self._hovered = True
        self._draw()

    def _on_leave(self, _):
        self._hovered = False
        self._pressed = False
        self._draw()

    def _on_press(self, _):
        if self._disabled:
            return
        self._pressed = True
        self._draw()

    def _on_release(self, _):
        was_pressed = self._pressed
        self._pressed = False
        self._draw()
        if was_pressed and not self._disabled and self._command:
            try:
                self._command()
            except Exception:
                import logging
                logging.getLogger(__name__).exception("Button command failed")

    def set_text(self, text):
        self._text = text
        self._draw()

    def set_command(self, command):
        self._command = command

    def set_state(self, disabled):
        self._disabled = disabled
        self.configure(cursor="arrow" if disabled else "hand2")
        self._draw()


class SegmentedControl(tk.Canvas):
    """Modern segmented control. options = [(value, label), ...]."""

    def __init__(self, master, options, value=None, height=32, command=None):
        self._opts = list(options)
        self._height = height
        self._command = command
        self._value = value if value is not None else options[0][0]

        f = theme.FM(master, 10, "bold")
        w = sum(f.measure(lbl) + 34 for _val, lbl in options)
        super().__init__(master, width=w, height=height,
                         highlightthickness=0, bd=0, cursor="hand2",
                         bg=master.cget("bg"))
        self._draw()
        self.bind("<Configure>", lambda e: self._draw())
        self.bind("<ButtonPress-1>", self._on_click)

    def _seg_width(self):
        n = max(len(self._opts), 1)
        return self.winfo_width() / n

    def _draw(self):
        try:
            self.configure(bg=self.master.cget("bg"))
        except tk.TclError:
            pass
        self.delete("all")
        C = theme.colors()
        W = self.winfo_width()
        H = self._height
        if W < 10:
            return
        sw = self._seg_width()
        f = theme.FM(self, 10, "bold")
        for i, (_val, label) in enumerate(self._opts):
            x0 = i * sw
            x1 = x0 + sw
            active = (_val == self._value)
            self.create_polygon(
                _round_rect_points(x0 + 2, 1, x1 - 2, H - 1, 10),
                smooth=True,
                fill=C["accent"] if active else C["surface2"],
                outline=C["accent"] if active else C["border"])
            fg = C["accent_text"] if active else C["muted"]
            self.create_text((x0 + x1) / 2, H / 2, text=label, fill=fg, font=f)

    def _on_click(self, e):
        idx = min(max(int(e.x // self._seg_width()), 0), len(self._opts) - 1)
        self.set(self._opts[idx][0])

    def get(self):
        return self._value

    def set(self, value):
        self._value = value
        self._draw()
        if self._command:
            try:
                self._command(value)
            except Exception:
                import logging
                logging.getLogger(__name__).exception(
                    "Segmented control callback failed")

    def width_request(self):
        f = theme.FM(self, 10, "bold")
        return sum(f.measure(lbl) + 34 for _v, lbl in self._opts)


class ToggleSwitch(tk.Canvas):
    """Modern on/off switch."""

    def __init__(self, master, value=False, command=None, width=44, height=24):
        self._value = bool(value)
        self._command = command
        super().__init__(master, width=width, height=height,
                         highlightthickness=0, bd=0, cursor="hand2",
                         bg=master.cget("bg"))
        self._draw()
        self.bind("<Button-1>", lambda e: self.toggle())

    def _draw(self):
        try:
            self.configure(bg=self.master.cget("bg"))
        except tk.TclError:
            pass
        self.delete("all")
        C = theme.colors()
        W, H = self.winfo_width(), self.winfo_height()
        track = C["accent"] if self._value else C["track"]
        border = C["border"]
        self.create_polygon(_round_rect_points(1, 1, W - 1, H - 1, H // 2),
                            smooth=True, fill=track, outline=border)
        r = (H - 6) / 2
        cx = (W - 3 - r) if self._value else (3 + r)
        cy = H / 2
        self.create_oval(cx - r, cy - r, cx + r, cy + r, fill="#FFFFFF", outline="")

    def get(self):
        return self._value

    def set(self, value):
        self._value = bool(value)
        self._draw()

    def toggle(self):
        self._value = not self._value
        self._draw()
        if self._command:
            try:
                self._command(self._value)
            except Exception:
                import logging
                logging.getLogger(__name__).exception("Toggle callback failed")


class StatCard(tk.Frame):
    """Dashboard metric card with a colored accent strip."""

    def __init__(self, master, label, accent, dark):
        C = theme.colors()
        super().__init__(master, bg=C["surface"], highlightthickness=1,
                         highlightbackground=C["border"])
        self.grid_columnconfigure(0, weight=1)

        strip = tk.Frame(self, bg=accent, height=3)
        strip.grid(row=0, column=0, sticky="ew")

        self._value_lbl = tk.Label(self, text="—", bg=C["surface"],
                                   font=theme.F(22, "bold"), fg=C["text"])
        self._value_lbl.grid(row=1, column=0, sticky="w", padx=14, pady=(10, 0))

        self._label_lbl = tk.Label(self, text=label, bg=C["surface"],
                                   font=theme.F(9), fg=C["muted"])
        self._label_lbl.grid(row=2, column=0, sticky="w", padx=14, pady=(0, 10))

    def set_value(self, text):
        try:
            self._value_lbl.config(text=text)
        except tk.TclError:
            pass


class Pill(tk.Frame):
    """Small rounded label used for status chips."""

    def __init__(self, master, text, fg, bg, font_size=8, padx=8, pady=2):
        super().__init__(master, bg=bg, highlightthickness=0)
        lbl = tk.Label(self, text=text, bg=bg, fg=fg,
                       font=theme.F(font_size, "bold"), padx=padx, pady=pady)
        lbl.pack()
        self._lbl = lbl

    def set_text(self, text):
        try:
            self._lbl.config(text=text)
        except tk.TclError:
            pass

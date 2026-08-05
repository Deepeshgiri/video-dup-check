"""OS-level helpers: opening videos/folders with the default application."""

import os
import platform
import subprocess
from tkinter import messagebox


def _no_window():
    """kwargs that suppress a CMD flash window on Windows."""
    if platform.system() == "Windows":
        return {"creationflags": subprocess.CREATE_NO_WINDOW}
    return {}


def open_video(path, parent=None):
    try:
        s = platform.system()
        if s == "Windows":
            os.startfile(str(path))
        elif s == "Darwin":
            subprocess.run(["open", str(path)], check=False, **_no_window())
        else:
            subprocess.run(["xdg-open", str(path)], check=False, **_no_window())
    except Exception as e:
        try:
            messagebox.showerror("Error", f"Cannot open video:\n{e}", parent=parent)
        except Exception:
            pass


def open_folder(folder_path, parent=None):
    try:
        s = platform.system()
        if s == "Windows":
            subprocess.run(["explorer", folder_path], check=False, **_no_window())
        elif s == "Darwin":
            subprocess.run(["open", folder_path], check=False, **_no_window())
        else:
            subprocess.run(["xdg-open", folder_path], check=False, **_no_window())
    except Exception as e:
        try:
            messagebox.showerror("Error", f"Cannot open folder:\n{e}", parent=parent)
        except Exception:
            pass

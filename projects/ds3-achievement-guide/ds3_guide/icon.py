"""Shared workspace logo for the packaged exe and Tk windows."""

from __future__ import annotations

from pathlib import Path
import sys
import tkinter as tk


def app_icon_path() -> Path | None:
    candidates: list[Path] = []
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        candidates.append(Path(getattr(sys, "_MEIPASS")) / "app.ico")
    here = Path(__file__).resolve()
    for parent in here.parents:
        candidates.append(parent / "logo" / "app.ico")
    for path in candidates:
        if path.is_file():
            return path
    return None


def apply_window_icon(window: tk.Misc) -> None:
    path = app_icon_path()
    if path is None:
        return
    try:
        window.iconbitmap(default=str(path))
    except tk.TclError:
        try:
            window.iconbitmap(str(path))
        except tk.TclError:
            pass

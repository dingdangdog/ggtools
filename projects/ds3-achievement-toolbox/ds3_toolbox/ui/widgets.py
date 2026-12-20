"""Reusable custom dark-gold Tkinter widgets with zero external dependencies."""

from __future__ import annotations

import tkinter as tk
from typing import Callable, Optional

from .theme import (
    BADGE_PIN_BG,
    BG_CARD,
    BG_CARD_HOVER,
    BG_DEEP,
    BG_PANEL,
    BORDER,
    BORDER_GOLD,
    EMBER,
    FONT_SMALL,
    FONT_SMALL_BOLD,
    GOLD_BRIGHT,
    OK,
    TEXT_MUTED,
    TEXT_SUB,
)


class ProgressBar(tk.Canvas):
    """Crisp Canvas-drawn horizontal progress bar."""

    def __init__(
        self,
        parent: tk.Misc,
        *,
        height: int = 6,
        track_color: str = "#221d17",
        fill_color: str = EMBER,
        done_color: str = OK,
        bg: str = BG_PANEL,
    ) -> None:
        super().__init__(
            parent,
            height=height,
            bg=bg,
            highlightthickness=0,
            bd=0,
        )
        self._height = height
        self._track = track_color
        self._fill = fill_color
        self._done = done_color
        self._ratio = 0.0
        self.bind("<Configure>", lambda _e: self._redraw())

    def set_progress(self, current: int, total: int) -> None:
        self._ratio = max(0.0, min(1.0, (current / total) if total > 0 else 0.0))
        self._redraw()

    def _redraw(self) -> None:
        self.delete("all")
        w = max(self.winfo_width(), 2)
        h = max(self._height, 2)
        self.create_rectangle(0, 0, w, h, fill=self._track, outline="")
        fill_w = int(round(w * self._ratio))
        if fill_w > 0:
            color = self._done if self._ratio >= 0.999 else self._fill
            self.create_rectangle(0, 0, fill_w, h, fill=color, outline="")


class ScrollArea(tk.Frame):
    """Frameless scrollable container with a thin dark-gold custom scrollbar."""

    def __init__(self, parent: tk.Misc, *, bg: str = BG_PANEL) -> None:
        super().__init__(parent, bg=bg, bd=0, highlightthickness=0)
        self._bg = bg

        self.canvas = tk.Canvas(self, bg=bg, bd=0, highlightthickness=0, yscrollincrement=24)
        self.inner = tk.Frame(self.canvas, bg=bg, bd=0, highlightthickness=0)
        self._win_id = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")

        self.thumb_canvas = tk.Canvas(self, width=7, bg=bg, bd=0, highlightthickness=0)
        self.thumb_canvas.pack(side="right", fill="y", padx=(2, 2), pady=2)
        self.canvas.pack(side="left", fill="both", expand=True)

        self._thumb_drag_y = 0
        self._thumb_dragging = False

        self.canvas.configure(yscrollcommand=self._on_yscroll)
        self.inner.bind("<Configure>", self._on_inner_configure)
        self.canvas.bind("<Configure>", self._on_canvas_configure)
        self.thumb_canvas.bind("<ButtonPress-1>", self._on_thumb_press)
        self.thumb_canvas.bind("<B1-Motion>", self._on_thumb_drag)
        self.thumb_canvas.bind("<ButtonRelease-1>", self._on_thumb_release)

    def _on_inner_configure(self, _event: object = None) -> None:
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        self._draw_thumb(*self.canvas.yview())

    def _on_canvas_configure(self, event: tk.Event) -> None:  # type: ignore[type-arg]
        self.canvas.itemconfigure(self._win_id, width=event.width)
        self._draw_thumb(*self.canvas.yview())

    def _on_yscroll(self, first: str, last: str) -> None:
        self._draw_thumb(float(first), float(last))

    def _draw_thumb(self, first: float, last: float) -> None:
        self.thumb_canvas.delete("all")
        if last - first >= 0.995:
            return
        h = max(self.thumb_canvas.winfo_height(), 1)
        y0 = int(first * h)
        y1 = max(y0 + 24, int(last * h))
        if y1 > h:
            y0 = max(0, h - (y1 - y0))
            y1 = h
        self.thumb_canvas.create_rectangle(1, y0, 6, y1, fill="#51402a", outline="")

    def _on_thumb_press(self, event: tk.Event) -> None:  # type: ignore[type-arg]
        self._thumb_dragging = True
        self._thumb_drag_y = event.y
        h = max(self.thumb_canvas.winfo_height(), 1)
        first, last = self.canvas.yview()
        span = last - first
        if span < 0.995:
            target = max(0.0, min(1.0 - span, (event.y / h) - span / 2))
            self.canvas.yview_moveto(target)

    def _on_thumb_drag(self, event: tk.Event) -> None:  # type: ignore[type-arg]
        if not self._thumb_dragging:
            return
        h = max(self.thumb_canvas.winfo_height(), 1)
        first, last = self.canvas.yview()
        span = last - first
        if span < 0.995:
            dy = (event.y - self._thumb_drag_y) / h
            self._thumb_drag_y = event.y
            target = max(0.0, min(1.0 - span, first + dy))
            self.canvas.yview_moveto(target)

    def _on_thumb_release(self, _event: object = None) -> None:
        self._thumb_dragging = False

    def scroll_units(self, delta: int) -> None:
        first, last = self.canvas.yview()
        if last - first >= 0.995:
            return
        self.canvas.yview_scroll(delta, "units")

    def scroll_to_top(self) -> None:
        self.canvas.yview_moveto(0.0)


class PillButton(tk.Label):
    """Dark-gold hoverable button with active and enabled states."""

    def __init__(
        self,
        parent: tk.Misc,
        text: str,
        command: Callable[[], None],
        *,
        bg: str = BG_CARD,
        hover_bg: str = BG_CARD_HOVER,
        fg: str = TEXT_SUB,
        hover_fg: str = GOLD_BRIGHT,
        font: tuple = FONT_SMALL,
        padx: int = 10,
        pady: int = 4,
        border: str = BORDER,
    ) -> None:
        super().__init__(
            parent,
            text=text,
            bg=bg,
            fg=fg,
            font=font,
            padx=padx,
            pady=pady,
            cursor="hand2",
            highlightthickness=1,
            highlightbackground=border,
            highlightcolor=border,
        )
        self._command = command
        self._base_bg = bg
        self._hover_bg = hover_bg
        self._base_fg = fg
        self._hover_fg = hover_fg
        self._base_border = border
        self._active = False
        self._enabled = True

        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<Button-1>", self._on_click)

    def _on_enter(self, _e: object) -> None:
        if self._enabled and not self._active:
            self.configure(bg=self._hover_bg, fg=self._hover_fg)

    def _on_leave(self, _e: object) -> None:
        if self._enabled and not self._active:
            self.configure(bg=self._base_bg, fg=self._base_fg)

    def _on_click(self, _e: object) -> None:
        if self._enabled:
            self._command()

    def set_palette(
        self,
        *,
        bg: Optional[str] = None,
        fg: Optional[str] = None,
        border: Optional[str] = None,
        hover_bg: Optional[str] = None,
        hover_fg: Optional[str] = None,
    ) -> None:
        if bg is not None:
            self._base_bg = bg
        if fg is not None:
            self._base_fg = fg
        if border is not None:
            self._base_border = border
        if hover_bg is not None:
            self._hover_bg = hover_bg
        if hover_fg is not None:
            self._hover_fg = hover_fg
        if self._enabled:
            self.configure(
                bg=self._base_bg,
                fg=self._base_fg,
                highlightbackground=self._base_border,
                highlightcolor=self._base_border,
            )

    def set_active(
        self,
        active: bool,
        *,
        active_bg: str = BADGE_PIN_BG,
        active_fg: str = GOLD_BRIGHT,
        active_border: str = BORDER_GOLD,
    ) -> None:
        self._active = active
        if active:
            self.configure(
                bg=active_bg,
                fg=active_fg,
                highlightbackground=active_border,
                highlightcolor=active_border,
            )
        else:
            self.configure(
                bg=self._base_bg,
                fg=self._base_fg if self._enabled else TEXT_MUTED,
                highlightbackground=self._base_border,
                highlightcolor=self._base_border,
            )

    def set_enabled(self, enabled: bool) -> None:
        self._enabled = enabled
        self.configure(
            cursor="hand2" if enabled else "arrow",
            fg=self._base_fg if enabled else TEXT_MUTED,
            bg=self._base_bg if enabled else BG_PANEL,
        )


def make_badge(
    parent: tk.Misc,
    text: str,
    *,
    bg: str = BG_CARD,
    fg: str = TEXT_SUB,
    border: Optional[str] = None,
    font: tuple = FONT_SMALL_BOLD,
    padx: int = 7,
    pady: int = 2,
) -> tk.Label:
    kw: dict = {
        "text": text,
        "bg": bg,
        "fg": fg,
        "font": font,
        "padx": padx,
        "pady": pady,
    }
    if border:
        kw["highlightthickness"] = 1
        kw["highlightbackground"] = border
    return tk.Label(parent, **kw)


def bind_window_drag(
    widget: tk.Misc,
    win: tk.Wm,
    *,
    can_drag: Optional[Callable[[], bool]] = None,
    on_moved: Optional[Callable[[], None]] = None,
) -> None:
    """Attach smooth frameless window dragging to a widget."""
    origin = [0, 0]

    def _start(e: tk.Event) -> None:  # type: ignore[type-arg]
        if can_drag and not can_drag():
            return
        origin[0] = e.x_root - win.winfo_x()  # type: ignore[attr-defined]
        origin[1] = e.y_root - win.winfo_y()  # type: ignore[attr-defined]

    def _motion(e: tk.Event) -> None:  # type: ignore[type-arg]
        if can_drag and not can_drag():
            return
        nx = e.x_root - origin[0]
        ny = e.y_root - origin[1]
        win.geometry(f"+{nx}+{ny}")  # type: ignore[attr-defined]
        if on_moved:
            on_moved()

    widget.bind("<ButtonPress-1>", _start)
    widget.bind("<B1-Motion>", _motion)


def bind_subtree_click(widget: tk.Misc, handler: Callable[[object], None], *, exclude: tuple[tk.Misc, ...] = ()) -> None:
    """Bind left-click recursively to a card and its non-interactive children."""
    if widget in exclude:
        return
    widget.bind("<Button-1>", handler)
    for child in widget.winfo_children():
        if isinstance(child, PillButton) or child in exclude:
            continue
        bind_subtree_click(child, handler, exclude=exclude)


def clear_children(container: tk.Misc) -> None:
    for child in container.winfo_children():
        child.destroy()


def spacer(parent: tk.Misc, height: int = 8, bg: str = BG_DEEP) -> tk.Frame:
    f = tk.Frame(parent, bg=bg, height=height)
    f.pack(fill="x")
    return f


def auto_wrap(label: tk.Label, *, pad: int = 24, min_width: int = 160) -> None:
    """Keep a Label's wraplength synced with its container width on resize."""

    def _on_cfg(event: tk.Event) -> None:  # type: ignore[type-arg]
        w = max(min_width, int(event.width) - pad)
        if abs(int(label.cget("wraplength") or 0) - w) >= 6:
            label.configure(wraplength=w)

    label.bind("<Configure>", _on_cfg)

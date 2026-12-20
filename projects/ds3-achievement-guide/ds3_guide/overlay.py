"""Modern dark-gold gaming overlay & click-through Mini HUD for DS3 Achievement Guide."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
import tkinter as tk
from typing import Callable, List, Optional, Tuple

from .icon import apply_window_icon
from .tracker import AchievementStatus, CATEGORY_LABELS, CollectibleStatus, GuideReport, build_report
from .win32_overlay import (
    DWMWCP_ROUND,
    DWMWCP_ROUNDSMALL,
    VK_F8,
    VK_F9,
    VK_F10,
    apply_dwm_modern_style,
    apply_overlay_exstyle,
    configure_ds3_borderless_graphics_xml,
    enable_dpi_awareness,
    ensure_topmost_noactivate,
    get_ds3_window_status,
    get_monitor_bounds,
    get_root_hwnd,
    is_key_down,
    read_graphics_config,
    toggle_ds3_borderless,
)

# ── Palette: Ember Obsidian & Antique Gold ──────────────────────────────────
BG_DEEP = "#0c0b0a"
BG_PANEL = "#13110f"
BG_CARD = "#1a1714"
BG_CARD_HOVER = "#231e19"
BG_CARD_ACTIVE = "#2b2319"
BG_INPUT = "#181512"
BG_CALLOUT = "#1c1813"

BORDER = "#2b241c"
BORDER_SUBTLE = "#211c16"
BORDER_GOLD = "#5c4727"

GOLD = "#d8b46c"
GOLD_BRIGHT = "#f2d699"
GOLD_DIM = "#8f7545"
EMBER = "#e07a3a"

TEXT = "#efe6d5"
TEXT_SUB = "#b8a991"
TEXT_MUTED = "#7e715e"

OK = "#6bc082"
OK_BG = "#16261b"
MISS = "#e07466"
MISS_BG = "#2b1715"
BADGE_NG_BG = "#261f15"
BADGE_PIN_BG = "#2e2415"

FONT_FAMILY = "Microsoft YaHei UI"
FONT_TITLE = (FONT_FAMILY, 11, "bold")
FONT_HERO = (FONT_FAMILY, 13, "bold")
FONT_SECTION = (FONT_FAMILY, 9, "bold")
FONT_BODY = (FONT_FAMILY, 9)
FONT_BODY_BOLD = (FONT_FAMILY, 9, "bold")
FONT_SMALL = (FONT_FAMILY, 8)
FONT_SMALL_BOLD = (FONT_FAMILY, 8, "bold")

COLLECTIBLE_CHIPS: Tuple[Tuple[str, str], ...] = (
    ("ACH10", "魔法"),
    ("ACH11", "咒术"),
    ("ACH12", "奇迹"),
    ("ACH13", "戒指"),
    ("ACH14", "肢体"),
)

DRAWER_ALPHAS = (0.94, 0.84, 0.74)
MINI_LOGICAL_WIDTH = 340


def _display_name(status: AchievementStatus) -> str:
    return status.steam.name_zh if status.steam and status.steam.name_zh else status.definition.name_zh


def _display_desc(status: AchievementStatus) -> str:
    return status.steam.desc_zh if status.steam and status.steam.desc_zh else status.definition.desc_zh


def _ng_badge_text(ng_cycle: int) -> str:
    return {0: "一周目", 1: "二周目", 2: "三周目"}.get(ng_cycle, f"周目{ng_cycle + 1}")


def _truncate(text: str, limit: int) -> str:
    text = text.strip()
    if len(text) <= limit:
        return text
    return text[: limit - 1].rstrip() + "…"


class ProgressBar(tk.Canvas):
    """Crisp Canvas-drawn horizontal progress bar without native OS styling."""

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
    """Smooth frameless scrollable container with a thin dark-gold Canvas scrollbar."""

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
        self.thumb_canvas.create_rectangle(1, y0, 6, y1, fill="#4c3d29", outline="")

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


def _make_pill_button(
    parent: tk.Misc,
    text: str,
    command: Callable[[], None],
    *,
    bg: str = BG_CARD,
    hover_bg: str = BG_CARD_HOVER,
    fg: str = TEXT_SUB,
    hover_fg: str = GOLD_BRIGHT,
    font: tuple = FONT_SMALL,
    padx: int = 9,
    pady: int = 4,
    border: str = BORDER,
) -> tk.Label:
    btn = tk.Label(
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
    btn._base_bg = bg  # type: ignore[attr-defined]
    btn._hover_bg = hover_bg  # type: ignore[attr-defined]
    btn._base_fg = fg  # type: ignore[attr-defined]
    btn._hover_fg = hover_fg  # type: ignore[attr-defined]
    btn._active = False  # type: ignore[attr-defined]

    def _enter(_e: object) -> None:
        if not getattr(btn, "_active", False):
            btn.configure(bg=btn._hover_bg, fg=btn._hover_fg)  # type: ignore[attr-defined]

    def _leave(_e: object) -> None:
        if not getattr(btn, "_active", False):
            btn.configure(bg=btn._base_bg, fg=btn._base_fg)  # type: ignore[attr-defined]

    btn.bind("<Enter>", _enter)
    btn.bind("<Leave>", _leave)
    btn.bind("<Button-1>", lambda _e: command())
    return btn


class GuideOverlay:
    """Modern two-mode DS3 Achievement Overlay: Docked Side Drawer + Click-Through Mini HUD."""

    def __init__(self, *, start_mini: bool = False) -> None:
        enable_dpi_awareness()
        self.root = tk.Tk()
        self.root.title("黑暗之魂 3 全成就指引")
        apply_window_icon(self.root)
        self.root.configure(bg=BORDER_GOLD)
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        try:
            self._dpi = max(1.0, float(self.root.tk.call("tk", "scaling")) / 1.3333333)
        except Exception:
            self._dpi = 1.0
        self._mini_width = self._px(MINI_LOGICAL_WIDTH)

        # State
        self.report: Optional[GuideReport] = None
        self.slot_index: Optional[int] = None
        self.filter_mode: str = "missing"  # missing | collectible | all
        self.ng_filter: Optional[int] = None  # None = all, 0/1/2 = specific NG cycle
        self.selected_ach_id: Optional[str] = None
        self.pinned_ach_id: Optional[str] = None
        self.show_collected: bool = False
        self.search_var = tk.StringVar()
        self._search_placeholder_active = False

        self.mode: str = "mini" if start_mini else "drawer"  # drawer | mini | hidden
        self._last_visible_mode: str = self.mode
        self.dock_side: str = "right"  # right | left
        self.alpha_index: int = 0
        self.mini_click_through: bool = True
        self._mini_pos: Optional[Tuple[int, int]] = None
        self._fullscreen_dialog: Optional[tk.Toplevel] = None

        self._save_mtime = 0.0
        self._steam_mtime = 0.0
        self._poll_tick = 0
        self._f8_down = False
        self._f9_down = False
        self._f10_down = False
        self._drag_origin = (0, 0)
        self._resize_origin = (0, 0, 0, 0)
        self._toast_after_id: Optional[str] = None

        self._list_cards: dict[str, tk.Frame] = {}
        self._filter_buttons: dict[str, tk.Label] = {}
        self._chip_widgets: dict[str, tk.Label] = {}

        # Build both windows
        self._build_drawer_ui()
        self._build_mini_ui()

        # Position windows cleanly on active monitor
        self._position_drawer()
        self._position_mini()

        # Bind global shortcuts within app & smooth wheel scrolling
        self.root.bind_all("<MouseWheel>", self._on_mouse_wheel)
        self.root.bind("<F5>", lambda _e: self.refresh(user_initiated=True))
        self.root.bind("<Escape>", lambda _e: self.switch_mode("mini"))

        # Load data & apply initial mode
        self.refresh()
        self.root.update_idletasks()
        self._apply_window_styles()
        self.switch_mode(self.mode, force=True)

        # Start lightweight polling loop (80ms for crisp hotkeys, 1.2s for save/Steam mtime)
        self.root.after(80, self._poll)

    def _px(self, logical: int) -> int:
        """Scale a logical 96-DPI pixel size to physical pixels for the current monitor DPI."""
        return max(1, int(round(logical * self._dpi)))

    # ── Drawer UI Construction ──────────────────────────────────────────────
    def _build_drawer_ui(self) -> None:
        self.shell = tk.Frame(self.root, bg=BG_DEEP, bd=0, highlightthickness=0)
        self.shell.pack(fill="both", expand=True, padx=1, pady=1)

        # Top golden hairline accent
        tk.Frame(self.shell, bg=GOLD_DIM, height=2).pack(fill="x")

        # Custom draggable header bar
        header = tk.Frame(self.shell, bg=BG_PANEL, height=self._px(44))
        header.pack(fill="x")
        header.pack_propagate(False)
        self._bind_drag(header, self.root)

        brand_wrap = tk.Frame(header, bg=BG_PANEL)
        brand_wrap.pack(side="left", padx=(14, 8), fill="y")
        self._bind_drag(brand_wrap, self.root)

        ember_dot = tk.Label(brand_wrap, text="◆", bg=BG_PANEL, fg=EMBER, font=(FONT_FAMILY, 11, "bold"))
        ember_dot.pack(side="left", padx=(0, 6))
        self._bind_drag(ember_dot, self.root)

        title_lbl = tk.Label(brand_wrap, text="黑暗之魂 3 · 全成就指引", bg=BG_PANEL, fg=GOLD_BRIGHT, font=FONT_TITLE)
        title_lbl.pack(side="left")
        self._bind_drag(title_lbl, self.root)

        # Character selector pill (custom popup menu)
        self.char_btn = _make_pill_button(
            header,
            "读取角色中… ▾",
            self._open_character_menu,
            bg=BG_CARD,
            hover_bg=BG_CARD_HOVER,
            fg=TEXT,
            hover_fg=GOLD_BRIGHT,
            font=FONT_SMALL_BOLD,
            padx=10,
            pady=3,
            border=BORDER_GOLD,
        )
        self.char_btn.pack(side="left", padx=(8, 4), pady=8)

        # Right-side action pills
        actions = tk.Frame(header, bg=BG_PANEL)
        actions.pack(side="right", padx=(4, 10), pady=8)

        self.borderless_btn = _make_pill_button(
            actions,
            "全屏适配",
            self._open_fullscreen_dialog,
            padx=8,
            pady=3,
        )
        self.borderless_btn.pack(side="left", padx=2)

        self.alpha_btn = _make_pill_button(
            actions,
            f"{int(DRAWER_ALPHAS[self.alpha_index] * 100)}%",
            self._cycle_alpha,
            padx=7,
            pady=3,
        )
        self.alpha_btn.pack(side="left", padx=2)

        self.dock_btn = _make_pill_button(
            actions,
            "靠左",
            self._toggle_dock_side,
            padx=7,
            pady=3,
        )
        self.dock_btn.pack(side="left", padx=2)

        _make_pill_button(
            actions,
            "刷新",
            lambda: self.refresh(user_initiated=True),
            padx=7,
            pady=3,
        ).pack(side="left", padx=2)

        _make_pill_button(
            actions,
            "迷你 F8",
            lambda: self.switch_mode("mini"),
            bg=BADGE_PIN_BG,
            hover_bg="#3d2f1b",
            fg=GOLD_BRIGHT,
            hover_fg="#fff2d0",
            border=BORDER_GOLD,
            padx=9,
            pady=3,
        ).pack(side="left", padx=(4, 2))

        _make_pill_button(
            actions,
            "✕",
            self._quit,
            bg=BG_PANEL,
            hover_bg="#3a1b19",
            fg=TEXT_MUTED,
            hover_fg="#ffd4ce",
            border=BG_PANEL,
            padx=7,
            pady=3,
        ).pack(side="left", padx=(4, 0))

        tk.Frame(self.shell, bg=BORDER, height=1).pack(fill="x")

        # ── Overview + Quick-Jump Collection Strip ──────────────────────────
        overview = tk.Frame(self.shell, bg=BG_DEEP)
        overview.pack(fill="x", padx=14, pady=(10, 8))

        ov_row = tk.Frame(overview, bg=BG_DEEP)
        ov_row.pack(fill="x")
        self.overall_label = tk.Label(ov_row, text="Steam 成就  0 / 43", bg=BG_DEEP, fg=TEXT, font=FONT_BODY_BOLD)
        self.overall_label.pack(side="left")
        self.overall_pct = tk.Label(ov_row, text="0%", bg=BG_DEEP, fg=GOLD, font=FONT_SMALL_BOLD)
        self.overall_pct.pack(side="left", padx=(8, 0))

        # Quick-jump collectible chips cleanly aligned on right of summary row
        chips_wrap = tk.Frame(ov_row, bg=BG_DEEP)
        chips_wrap.pack(side="right")
        for ach_id, short_label in COLLECTIBLE_CHIPS:
            chip = _make_pill_button(
                chips_wrap,
                f"{short_label} --",
                lambda aid=ach_id: self._jump_to_achievement(aid),
                bg=BG_CARD,
                hover_bg=BG_CARD_HOVER,
                fg=TEXT_SUB,
                hover_fg=GOLD_BRIGHT,
                font=FONT_SMALL_BOLD,
                padx=8,
                pady=3,
            )
            chip.pack(side="left", padx=2)
            self._chip_widgets[ach_id] = chip

        self.overall_bar = ProgressBar(overview, height=self._px(6), bg=BG_DEEP, fill_color=EMBER, done_color=OK)
        self.overall_bar.pack(fill="x", pady=(7, 0))

        # ── Filter Pills & Search Input ─────────────────────────────────────
        toolbar = tk.Frame(self.shell, bg=BG_DEEP)
        toolbar.pack(fill="x", padx=14, pady=(0, 8))

        tabs = tk.Frame(toolbar, bg=BG_DEEP)
        tabs.pack(side="left")
        for key, label in (("missing", "未完成"), ("collectible", "收集类"), ("all", "全部 43 项")):
            btn = _make_pill_button(
                tabs,
                label,
                lambda k=key: self._set_filter(k),
                padx=10,
                pady=4,
                font=FONT_SMALL_BOLD,
            )
            btn.pack(side="left", padx=(0, 4))
            self._filter_buttons[key] = btn

        # Search box
        search_box = tk.Frame(toolbar, bg=BG_INPUT, highlightthickness=1, highlightbackground=BORDER)
        search_box.pack(side="right", fill="y")
        tk.Label(search_box, text="⌕", bg=BG_INPUT, fg=TEXT_MUTED, font=(FONT_FAMILY, 10)).pack(side="left", padx=(8, 4))
        self.search_entry = tk.Entry(
            search_box,
            textvariable=self.search_var,
            bg=BG_INPUT,
            fg=TEXT,
            insertbackground=GOLD,
            relief="flat",
            bd=0,
            width=24,
            font=FONT_BODY,
        )
        self.search_entry.pack(side="left", pady=4)
        self.search_clear = tk.Label(
            search_box,
            text="✕",
            bg=BG_INPUT,
            fg=TEXT_MUTED,
            font=FONT_SMALL,
            padx=7,
            cursor="hand2",
        )
        self.search_clear.pack(side="right")
        self.search_clear.bind("<Button-1>", lambda _e: self._clear_search())
        self.search_entry.bind("<FocusIn>", self._on_search_focus_in)
        self.search_entry.bind("<FocusOut>", self._on_search_focus_out)
        self._set_search_placeholder()
        self.search_var.trace_add("write", lambda *_: self._on_search_change())

        tk.Frame(self.shell, bg=BORDER, height=1).pack(fill="x")

        # ── Split Content Area (Left Cards | Right Rich Detail) ─────────────
        body = tk.Frame(self.shell, bg=BG_DEEP)
        body.pack(fill="both", expand=True)

        left_col = tk.Frame(body, bg=BG_PANEL, width=self._px(292))
        left_col.pack(side="left", fill="y")
        left_col.pack_propagate(False)

        self.list_scroll = ScrollArea(left_col, bg=BG_PANEL)
        self.list_scroll.pack(fill="both", expand=True, padx=(8, 2), pady=6)

        tk.Frame(body, bg=BORDER, width=1).pack(side="left", fill="y")

        right_col = tk.Frame(body, bg=BG_DEEP)
        right_col.pack(side="left", fill="both", expand=True)

        self.detail_scroll = ScrollArea(right_col, bg=BG_DEEP)
        self.detail_scroll.pack(fill="both", expand=True, padx=(10, 4), pady=6)

        # ── Footer Status & Hotkeys + Resize Grip ───────────────────────────
        tk.Frame(self.shell, bg=BORDER, height=1).pack(fill="x")
        footer = tk.Frame(self.shell, bg=BG_PANEL, height=self._px(28))
        footer.pack(fill="x")
        footer.pack_propagate(False)

        self.status_lbl = tk.Label(
            footer,
            text="● 只读同步 · 营火休息后自动刷新",
            bg=BG_PANEL,
            fg=TEXT_MUTED,
            font=FONT_SMALL,
            anchor="w",
        )
        self.status_lbl.pack(side="left", padx=(12, 8), fill="y")

        grip = tk.Label(footer, text="◢", bg=BG_PANEL, fg=GOLD_DIM, font=(FONT_FAMILY, 9), cursor="size_nw_se")
        grip.pack(side="right", padx=(4, 6))
        grip.bind("<ButtonPress-1>", self._on_resize_start)
        grip.bind("<B1-Motion>", self._on_resize_drag)

        tk.Label(
            footer,
            text="F8 迷你/展开   ·   F9 穿透/拖动   ·   F10 隐藏",
            bg=BG_PANEL,
            fg=TEXT_MUTED,
            font=FONT_SMALL,
        ).pack(side="right", padx=(0, 8))

        self._update_filter_styles()

    # ── Mini Click-Through HUD Construction ─────────────────────────────────
    def _build_mini_ui(self) -> None:
        self.mini_win = tk.Toplevel(self.root)
        self.mini_win.title("DS3 迷你浮窗")
        self.mini_win.configure(bg=BORDER_GOLD)
        self.mini_win.overrideredirect(True)
        self.mini_win.attributes("-topmost", True)

        self.mini_shell = tk.Frame(self.mini_win, bg=BG_DEEP, bd=0, highlightthickness=0)
        self.mini_shell.pack(fill="both", expand=True, padx=1, pady=1)

        tk.Frame(self.mini_shell, bg=GOLD_DIM, height=2).pack(fill="x")

        # Mini header (draggable when unlocked)
        m_head = tk.Frame(self.mini_shell, bg=BG_PANEL)
        m_head.pack(fill="x", padx=10, pady=(7, 5))
        self._bind_drag(m_head, self.mini_win, on_moved=self._record_mini_pos)

        dot = tk.Label(m_head, text="◆", bg=BG_PANEL, fg=EMBER, font=FONT_SMALL_BOLD)
        dot.pack(side="left")
        self._bind_drag(dot, self.mini_win, on_moved=self._record_mini_pos)

        self.mini_title = tk.Label(m_head, text="DS3 全成就", bg=BG_PANEL, fg=GOLD_BRIGHT, font=FONT_SMALL_BOLD)
        self.mini_title.pack(side="left", padx=(5, 6))
        self._bind_drag(self.mini_title, self.mini_win, on_moved=self._record_mini_pos)

        self.mini_total = tk.Label(m_head, text="0/43", bg=BG_PANEL, fg=TEXT, font=FONT_SMALL_BOLD)
        self.mini_total.pack(side="left")
        self._bind_drag(self.mini_total, self.mini_win, on_moved=self._record_mini_pos)

        self.mini_lock_badge = tk.Label(
            m_head,
            text="穿透锁定",
            bg=BG_CARD,
            fg=GOLD,
            font=FONT_SMALL,
            padx=6,
            pady=1,
        )
        self.mini_lock_badge.pack(side="right")

        # Interactive mini action bar (shown cleanly when unlocked)
        self.mini_ctrl_row = tk.Frame(self.mini_shell, bg=BG_PANEL)
        _make_pill_button(self.mini_ctrl_row, "◀ 上一项", lambda: self._cycle_pinned(-1), padx=6, pady=2).pack(side="left", padx=(0, 3))
        _make_pill_button(self.mini_ctrl_row, "下一项 ▶", lambda: self._cycle_pinned(1), padx=6, pady=2).pack(side="left", padx=3)
        _make_pill_button(
            self.mini_ctrl_row,
            "展开面板",
            lambda: self.switch_mode("drawer"),
            bg=BADGE_PIN_BG,
            fg=GOLD_BRIGHT,
            border=BORDER_GOLD,
            padx=7,
            pady=2,
        ).pack(side="right")

        self.mini_bar = ProgressBar(self.mini_shell, height=4, bg=BG_DEEP, fill_color=EMBER, done_color=OK)
        self.mini_bar.pack(fill="x", padx=10, pady=(0, 6))

        # Tracked achievement body
        self.mini_body = tk.Frame(self.mini_shell, bg=BG_DEEP)
        self.mini_body.pack(fill="both", expand=True, padx=10, pady=(0, 6))
        self._bind_drag(self.mini_body, self.mini_win, on_moved=self._record_mini_pos)

        tk.Frame(self.mini_shell, bg=BORDER_SUBTLE, height=1).pack(fill="x", padx=10)
        m_foot = tk.Label(
            self.mini_shell,
            text="F8 展开  ·  F9 穿透/拖动  ·  F10 隐藏",
            bg=BG_DEEP,
            fg=TEXT_MUTED,
            font=FONT_SMALL,
            anchor="w",
        )
        m_foot.pack(fill="x", padx=10, pady=(4, 6))
        self._bind_drag(m_foot, self.mini_win, on_moved=self._record_mini_pos)

    # ── Positioning & Win32 Styling ─────────────────────────────────────────
    def _position_drawer(self) -> None:
        _, work = get_monitor_bounds()
        wl, wt, wr, wb = work
        ww, wh = wr - wl, wb - wt
        self.root.update_idletasks()
        target_w = max(self._px(840), self.shell.winfo_reqwidth() + self._px(16))
        width = min(int(ww * 0.55), target_w)
        height = min(int(wh * 0.88), max(self._px(640), int(wh * 0.82)))
        margin = self._px(16)
        x = (wr - width - margin) if self.dock_side == "right" else (wl + margin)
        y = wt + max(margin, (wh - height) // 2)
        self.root.geometry(f"{width}x{height}+{x}+{y}")

    def _position_mini(self) -> None:
        self.mini_win.update_idletasks()
        mw = max(self._mini_width, self.mini_shell.winfo_reqwidth() + 4)
        req_h = max(self._px(136), self.mini_win.winfo_reqheight())
        if self._mini_pos is not None:
            x, y = self._mini_pos
        else:
            _, work = get_monitor_bounds()
            wl, wt, wr, _ = work
            margin = self._px(16)
            x = max(wl + margin, wr - mw - margin)
            y = wt + margin
        self.mini_win.geometry(f"{mw}x{req_h}+{x}+{y}")

    def _record_mini_pos(self) -> None:
        self._mini_pos = (self.mini_win.winfo_x(), self.mini_win.winfo_y())

    def _apply_window_styles(self) -> None:
        # Drawer style: rounded corners, dark gold border, interactive, no taskbar clutter
        drawer_hwnd = get_root_hwnd(self.root)
        apply_dwm_modern_style(drawer_hwnd, corner=DWMWCP_ROUND, border_hex=BORDER_GOLD)
        apply_overlay_exstyle(drawer_hwnd, click_through=False, no_activate=False, tool_window=True)
        self.root.attributes("-alpha", DRAWER_ALPHAS[self.alpha_index])

        # Mini HUD style: rounded small corners, click-through + no-activate when locked
        mini_hwnd = get_root_hwnd(self.mini_win)
        apply_dwm_modern_style(mini_hwnd, corner=DWMWCP_ROUNDSMALL, border_hex=BORDER_GOLD)
        apply_overlay_exstyle(
            mini_hwnd,
            click_through=self.mini_click_through,
            no_activate=self.mini_click_through,
            tool_window=True,
        )
        self.mini_win.attributes("-alpha", 0.80 if self.mini_click_through else 0.93)

    def switch_mode(self, target: str, *, force: bool = False) -> None:
        if target == self.mode and not force:
            return
        if target in ("drawer", "mini"):
            self._last_visible_mode = target
        self.mode = target

        if target == "drawer":
            self.mini_win.withdraw()
            self.root.deiconify()
            self.root.attributes("-topmost", True)
            self.root.update_idletasks()
            self._apply_window_styles()
            self.root.lift()
        elif target == "mini":
            self.root.withdraw()
            self._render_mini()
            self.mini_win.deiconify()
            self.mini_win.attributes("-topmost", True)
            self.mini_win.update_idletasks()
            self._position_mini()
            self._apply_window_styles()
        else:  # hidden
            self.root.withdraw()
            self.mini_win.withdraw()

    def _toggle_mini_lock(self) -> None:
        self.mini_click_through = not self.mini_click_through
        self._render_mini()
        if self.mode == "mini":
            self.mini_win.update_idletasks()
            self._position_mini()
            self._apply_window_styles()
        else:
            state = "穿透锁定" if self.mini_click_through else "已解锁可拖动"
            self._toast(f"迷你浮窗已切换为：{state}")

    def _toggle_hide(self) -> None:
        if self.mode == "hidden":
            self.switch_mode(self._last_visible_mode or "mini")
        else:
            self.switch_mode("hidden")

    # ── Drag & Resize Handlers ──────────────────────────────────────────────
    def _bind_drag(
        self,
        widget: tk.Misc,
        win: tk.Wm,
        on_moved: Optional[Callable[[], None]] = None,
    ) -> None:
        def _start(e: tk.Event) -> None:  # type: ignore[type-arg]
            if win is self.mini_win and self.mini_click_through:
                return
            self._drag_origin = (e.x_root - win.winfo_x(), e.y_root - win.winfo_y())  # type: ignore[attr-defined]

        def _motion(e: tk.Event) -> None:  # type: ignore[type-arg]
            if win is self.mini_win and self.mini_click_through:
                return
            nx = e.x_root - self._drag_origin[0]
            ny = e.y_root - self._drag_origin[1]
            win.geometry(f"+{nx}+{ny}")  # type: ignore[attr-defined]
            if on_moved:
                on_moved()

        widget.bind("<ButtonPress-1>", _start)
        widget.bind("<B1-Motion>", _motion)

    def _on_resize_start(self, e: tk.Event) -> None:  # type: ignore[type-arg]
        self._resize_origin = (e.x_root, e.y_root, self.root.winfo_width(), self.root.winfo_height())

    def _on_resize_drag(self, e: tk.Event) -> None:  # type: ignore[type-arg]
        ox, oy, ow, oh = self._resize_origin
        nw = max(self._px(720), ow + (e.x_root - ox))
        nh = max(self._px(520), oh + (e.y_root - oy))
        self.root.geometry(f"{nw}x{nh}")

    def _on_mouse_wheel(self, event: tk.Event) -> None:  # type: ignore[type-arg]
        if self.mode != "drawer":
            return
        delta = -1 if event.delta > 0 else 1
        x, y = self.root.winfo_pointerxy()
        target = self.root.winfo_containing(x, y)
        cur = target
        while cur is not None:
            if cur is self.list_scroll:
                self.list_scroll.scroll_units(delta * 2)
                return
            if cur is self.detail_scroll:
                self.detail_scroll.scroll_units(delta * 2)
                return
            cur = getattr(cur, "master", None)

    # ── Toolbar Actions ─────────────────────────────────────────────────────
    def _cycle_alpha(self) -> None:
        self.alpha_index = (self.alpha_index + 1) % len(DRAWER_ALPHAS)
        alpha = DRAWER_ALPHAS[self.alpha_index]
        self.root.attributes("-alpha", alpha)
        self.alpha_btn.configure(text=f"{int(alpha * 100)}%")

    def _toggle_dock_side(self) -> None:
        self.dock_side = "left" if self.dock_side == "right" else "right"
        self.dock_btn.configure(text="靠右" if self.dock_side == "left" else "靠左")
        self._position_drawer()

    def _on_toggle_borderless(self) -> None:
        ok, msg = toggle_ds3_borderless()
        self._toast(msg, color=OK if ok else GOLD)
        self._update_ds3_button_state()

    def _update_ds3_button_state(self) -> None:
        status, _ = get_ds3_window_status()
        if status == "borderless":
            self.borderless_btn.configure(text="已无边框", fg=OK, highlightbackground="#294a32")
            self.borderless_btn._base_fg = OK  # type: ignore[attr-defined]
        elif status == "exclusive_fullscreen":
            self.borderless_btn.configure(text="独占全屏!", fg=MISS, highlightbackground=MISS)
            self.borderless_btn._base_fg = MISS  # type: ignore[attr-defined]
        elif status == "windowed":
            self.borderless_btn.configure(text="全屏适配", fg=GOLD_BRIGHT, highlightbackground=BORDER_GOLD)
            self.borderless_btn._base_fg = GOLD_BRIGHT  # type: ignore[attr-defined]
        else:
            self.borderless_btn.configure(text="全屏适配", fg=TEXT_SUB, highlightbackground=BORDER)
            self.borderless_btn._base_fg = TEXT_SUB  # type: ignore[attr-defined]

    def _open_fullscreen_dialog(self) -> None:
        if self._fullscreen_dialog is not None and self._fullscreen_dialog.winfo_exists():
            self._fullscreen_dialog.lift()
            return

        dlg = tk.Toplevel(self.root)
        dlg.title("全屏悬浮适配")
        dlg.configure(bg=BORDER_GOLD)
        dlg.overrideredirect(True)
        dlg.attributes("-topmost", True)
        self._fullscreen_dialog = dlg

        box = tk.Frame(dlg, bg=BG_DEEP)
        box.pack(fill="both", expand=True, padx=1, pady=1)
        tk.Frame(box, bg=GOLD_DIM, height=2).pack(fill="x")

        # Dialog header
        head = tk.Frame(box, bg=BG_PANEL)
        head.pack(fill="x")
        self._bind_drag(head, dlg)
        t = tk.Label(head, text="◆  全屏游玩悬浮适配（无边框全屏方案）", bg=BG_PANEL, fg=GOLD_BRIGHT, font=FONT_BODY_BOLD, padx=12, pady=9)
        t.pack(side="left")
        self._bind_drag(t, dlg)
        _make_pill_button(
            head,
            "✕",
            dlg.destroy,
            bg=BG_PANEL,
            hover_bg="#3a1b19",
            fg=TEXT_MUTED,
            hover_fg="#ffd4ce",
            border=BG_PANEL,
            padx=8,
            pady=4,
        ).pack(side="right", padx=6)

        tk.Frame(box, bg=BORDER, height=1).pack(fill="x")

        body = tk.Frame(box, bg=BG_DEEP)
        body.pack(fill="both", expand=True, padx=14, pady=12)

        wrap_w = self._px(460)
        status_lbl = tk.Label(body, text="", bg=BG_CARD, fg=TEXT, font=FONT_SMALL_BOLD, anchor="w", justify="left", wraplength=wrap_w - 20, padx=10, pady=8)
        status_lbl.pack(fill="x", pady=(0, 10))

        why_text = (
            "为什么游戏「全屏」模式看不到弹窗？\n"
            "《黑暗之魂 3》自带的「全屏」是 DX11 独占全屏，系统会跳过桌面合成器并屏蔽所有非注入式外部窗口（注入 DLL 又有联机封号风险）。\n\n"
            "安全使用步骤（绝不在启动阶段干预游戏窗口，零崩溃、零封号风险）：\n"
            "1. 正常启动《黑暗之魂 3》，等待完全进入主菜单 / 游戏画面；\n"
            "2. 在游戏「系统 → 画面设定」中设为「窗口模式」+ 本机分辨率（或在未运行游戏时点击下方写入显示配置）；\n"
            "3. 进入游戏画面后，手动点击「立即切换无边框 / 恢复窗口」即可去除边框铺满全屏，浮窗与穿透 HUD 稳定置顶。"
        )
        tk.Label(body, text=why_text, bg=BG_DEEP, fg=TEXT_SUB, font=FONT_SMALL, anchor="w", justify="left", wraplength=wrap_w).pack(fill="x", pady=(0, 10))

        msg_lbl = tk.Label(body, text="", bg=BG_DEEP, fg=OK, font=FONT_SMALL_BOLD, anchor="w", justify="left", wraplength=wrap_w)
        msg_lbl.pack(fill="x", pady=(0, 8))

        btn_row1 = tk.Frame(body, bg=BG_DEEP)
        btn_row1.pack(fill="x", pady=(0, 6))
        btn_row2 = tk.Frame(body, bg=BG_DEEP)
        btn_row2.pack(fill="x")

        def _refresh_dlg() -> None:
            st, _ = get_ds3_window_status()
            mon, _ = get_monitor_bounds()
            mw, mh = mon[2] - mon[0], mon[3] - mon[1]
            cfg = read_graphics_config()
            st_map = {
                "not_running": ("《黑暗之魂 3》当前未运行", TEXT_SUB),
                "exclusive_fullscreen": ("检测到 DX11 独占全屏 —— 系统正在屏蔽所有外部浮窗！", MISS),
                "windowed": ("检测到窗口模式 —— 进入游戏主菜单后可点击下方按钮无边框铺满", GOLD_BRIGHT),
                "borderless": ("已处于无边框全屏 —— 悬浮窗与穿透 HUD 可正常置顶", OK),
            }
            st_text, st_col = st_map.get(st, ("未知状态", TEXT_SUB))
            if cfg:
                cfg_line = f"当前显示配置：{cfg['screen_mode']}（窗口 {cfg['win_w']}×{cfg['win_h']}）  ·  本机显示器：{mw}×{mh}"
            else:
                cfg_line = f"本机显示器：{mw}×{mh}（未找到 GraphicsConfig.xml）"
            status_lbl.configure(text=f"窗口状态：{st_text}\n{cfg_line}", fg=st_col)
            self._update_ds3_button_state()

        def _do_write_xml() -> None:
            ok, msg = configure_ds3_borderless_graphics_xml()
            msg_lbl.configure(text=msg, fg=OK if ok else MISS)
            self._toast(msg, color=OK if ok else MISS)
            _refresh_dlg()

        def _do_toggle_now() -> None:
            ok, msg = toggle_ds3_borderless()
            msg_lbl.configure(text=msg, fg=OK if ok else GOLD)
            self._toast(msg, color=OK if ok else GOLD)
            _refresh_dlg()

        _make_pill_button(
            btn_row1,
            "写入本机分辨率窗口配置（未开游戏时用）",
            _do_write_xml,
            bg=BADGE_PIN_BG,
            hover_bg="#3d2f1b",
            fg=GOLD_BRIGHT,
            hover_fg="#fff2d0",
            border=BORDER_GOLD,
            font=FONT_SMALL_BOLD,
            padx=10,
            pady=5,
        ).pack(side="left", padx=(0, 6))

        _make_pill_button(
            btn_row1,
            "立即切换无边框 / 恢复窗口",
            _do_toggle_now,
            padx=10,
            pady=5,
            font=FONT_SMALL_BOLD,
        ).pack(side="left")

        _make_pill_button(
            btn_row2,
            "关闭",
            dlg.destroy,
            padx=12,
            pady=5,
            font=FONT_SMALL_BOLD,
        ).pack(side="right")

        _refresh_dlg()
        dlg.update_idletasks()
        dw = max(self._px(500), dlg.winfo_reqwidth())
        dh = dlg.winfo_reqheight()
        rx = self.root.winfo_x() + max(20, (self.root.winfo_width() - dw) // 2)
        ry = self.root.winfo_y() + max(40, (self.root.winfo_height() - dh) // 3)
        dlg.geometry(f"{dw}x{dh}+{rx}+{ry}")
        apply_dwm_modern_style(get_root_hwnd(dlg), corner=DWMWCP_ROUND, border_hex=BORDER_GOLD)
        dlg.attributes("-alpha", 0.97)

    def _open_character_menu(self) -> None:
        if not self.report or not self.report.characters:
            self._toast("未检测到可用角色存档。", color=MISS)
            return
        menu = tk.Menu(
            self.root,
            tearoff=0,
            bg=BG_CARD,
            fg=TEXT,
            activebackground=BG_CARD_ACTIVE,
            activeforeground=GOLD_BRIGHT,
            bd=1,
            relief="solid",
            font=FONT_BODY,
        )
        for c in self.report.characters:
            ng = {0: "一周目", 1: "二周目", 2: "三周目"}.get(c.ng_cycle, f"周目{c.ng_cycle + 1}")
            if c.cleared_current_cycle:
                ng += "（已通关）"
            mark = "✓ " if self.report.character and c.index == self.report.character.index else "   "
            label = f"{mark}{c.index + 1}. {c.name or '未命名'}  Lv{c.level} · {ng}"
            menu.add_command(label=label, command=lambda idx=c.index: self._select_slot(idx))
        x = self.char_btn.winfo_rootx()
        y = self.char_btn.winfo_rooty() + self.char_btn.winfo_height() + 2
        try:
            menu.tk_popup(x, y)
        finally:
            menu.grab_release()

    def _select_slot(self, idx: int) -> None:
        self.slot_index = idx
        self.refresh(user_initiated=True)

    def _set_filter(self, mode: str) -> None:
        self.filter_mode = mode
        self._update_filter_styles()
        self._render_list()

    def _update_filter_styles(self) -> None:
        for key, btn in self._filter_buttons.items():
            active = key == self.filter_mode
            btn._active = active  # type: ignore[attr-defined]
            if active:
                btn.configure(
                    bg=BADGE_PIN_BG,
                    fg=GOLD_BRIGHT,
                    highlightbackground=BORDER_GOLD,
                    highlightcolor=BORDER_GOLD,
                )
            else:
                btn.configure(
                    bg=BG_CARD,
                    fg=TEXT_SUB,
                    highlightbackground=BORDER,
                    highlightcolor=BORDER,
                )

    def _set_search_placeholder(self) -> None:
        self._search_placeholder_active = True
        self.search_var.set("搜索成就 / 物品 / 动作…")
        self.search_entry.configure(fg=TEXT_MUTED)

    def _on_search_focus_in(self, _e: object = None) -> None:
        if self._search_placeholder_active:
            self._search_placeholder_active = False
            self.search_var.set("")
            self.search_entry.configure(fg=TEXT)

    def _on_search_focus_out(self, _e: object = None) -> None:
        if not self.search_var.get().strip():
            self._set_search_placeholder()

    def _clear_search(self) -> None:
        self._search_placeholder_active = False
        self.search_var.set("")
        self.search_entry.configure(fg=TEXT)
        self._render_list()

    def _on_search_change(self) -> None:
        if self._search_placeholder_active:
            return
        self._render_list()

    def _get_query(self) -> str:
        if self._search_placeholder_active:
            return ""
        return self.search_var.get().strip().lower()

    def _jump_to_achievement(self, ach_id: str) -> None:
        if not self.report:
            return
        status = self._find_status(ach_id)
        if not status:
            return
        if self.filter_mode == "missing" and status.unlocked and not status.missing:
            self.filter_mode = "collectible"
            self._update_filter_styles()
        self.selected_ach_id = ach_id
        self.ng_filter = None
        self._render_list()

    def _toggle_pin(self, ach_id: str) -> None:
        self.pinned_ach_id = None if self.pinned_ach_id == ach_id else ach_id
        self._render_list()
        if self.selected_ach_id:
            self._render_detail(self.selected_ach_id)
        self._render_mini()
        if self.pinned_ach_id:
            st = self._find_status(self.pinned_ach_id)
            if st:
                self._toast(f"已将「{_display_name(st)}」钉到迷你浮窗", color=GOLD_BRIGHT)
        else:
            self._toast("已取消固定，迷你浮窗将自动追踪未完成收集项", color=TEXT_SUB)

    def _cycle_pinned(self, step: int) -> None:
        if not self.report:
            return
        candidates = [
            st.definition.ach_id
            for st in self.report.achievements
            if (not st.unlocked) or st.missing
        ]
        if not candidates:
            candidates = [st.definition.ach_id for st in self.report.achievements]
        cur = self._resolved_pinned_id()
        idx = candidates.index(cur) if cur in candidates else 0
        self.pinned_ach_id = candidates[(idx + step) % len(candidates)]
        self._render_mini()
        if self.mode == "mini":
            self._position_mini()

    def _toast(self, message: str, *, color: str = TEXT_SUB, duration_ms: int = 4200) -> None:
        self.status_lbl.configure(text=f"● {message}", fg=color)
        if self._toast_after_id is not None:
            try:
                self.root.after_cancel(self._toast_after_id)
            except Exception:
                pass
        self._toast_after_id = self.root.after(duration_ms, self._restore_status_line)

    def _restore_status_line(self) -> None:
        self._toast_after_id = None
        if not self.report:
            self.status_lbl.configure(text="● 只读同步中", fg=TEXT_MUTED)
            return
        if not self.report.save_path:
            self.status_lbl.configure(text="● 未找到本地存档（请先启动游戏生成 DS30000.sl2）", fg=MISS)
        elif not self.report.steam_available:
            self.status_lbl.configure(text=f"● 只读存档已加载 · Steam 缓存不可用（{self.report.steam_error}）", fg=GOLD)
        else:
            stamp = datetime.now().strftime("%H:%M:%S")
            self.status_lbl.configure(text=f"● 只读同步正常 · 上次同步 {stamp} · 营火休息自动刷新", fg=TEXT_MUTED)

    # ── Data Loading & Rendering ────────────────────────────────────────────
    def _find_status(self, ach_id: str) -> Optional[AchievementStatus]:
        if not self.report:
            return None
        return next((item for item in self.report.achievements if item.definition.ach_id == ach_id), None)

    def _resolved_pinned_id(self) -> Optional[str]:
        if not self.report:
            return None
        if self.pinned_ach_id and self._find_status(self.pinned_ach_id):
            return self.pinned_ach_id
        # Prefer incomplete collectible achievement with fewest remaining items (most actionable!)
        collectible_incomplete = [
            st
            for st in self.report.achievements
            if st.definition.collect_category and (not st.unlocked) and st.missing
        ]
        if collectible_incomplete:
            collectible_incomplete.sort(key=lambda s: (len(s.missing), s.total_count))
            return collectible_incomplete[0].definition.ach_id
        any_incomplete = [st for st in self.report.achievements if not st.unlocked]
        if any_incomplete:
            return any_incomplete[0].definition.ach_id
        return self.report.achievements[0].definition.ach_id if self.report.achievements else None

    def refresh(self, *, user_initiated: bool = False) -> None:
        self.report = build_report(slot_index=self.slot_index)
        if self.report.save_path and self.report.save_path.is_file():
            self._save_mtime = self.report.save_path.stat().st_mtime
        if self.report.steam_stats_path and self.report.steam_stats_path.is_file():
            self._steam_mtime = self.report.steam_stats_path.stat().st_mtime

        if self.report.character:
            self.slot_index = self.report.character.index
            c = self.report.character
            self.char_btn.configure(text=f"{c.name or '未命名'} · Lv{c.level} · {self.report.ng_label_zh} ▾")
        else:
            self.char_btn.configure(text="未找到存档 ▾")

        pct = int(round((self.report.unlocked_count / max(1, self.report.total_count)) * 100))
        self.overall_label.configure(text=f"Steam 成就  {self.report.unlocked_count} / {self.report.total_count}")
        self.overall_pct.configure(text=f"{pct}%")
        self.overall_bar.set_progress(self.report.unlocked_count, self.report.total_count)

        # Update quick-jump collectible chips
        for ach_id, short_label in COLLECTIBLE_CHIPS:
            chip = self._chip_widgets.get(ach_id)
            st = self._find_status(ach_id)
            if not chip or not st:
                continue
            chip.configure(text=f"{short_label} {st.owned_count}/{st.total_count}")
            done = st.unlocked or (st.total_count > 0 and not st.missing)
            if done:
                chip._base_bg = OK_BG  # type: ignore[attr-defined]
                chip._base_fg = OK  # type: ignore[attr-defined]
                chip.configure(bg=OK_BG, fg=OK, highlightbackground="#294a32")
            else:
                chip._base_bg = BG_CARD  # type: ignore[attr-defined]
                chip._base_fg = GOLD  # type: ignore[attr-defined]
                chip.configure(bg=BG_CARD, fg=GOLD, highlightbackground=BORDER_GOLD)

        self._update_ds3_button_state()
        self._render_list()
        self._render_mini()
        if self.mode == "mini":
            self._position_mini()

        if user_initiated:
            self._toast("已重新同步存档与 Steam 成就进度", color=OK)
        else:
            self._restore_status_line()

    def _filtered_achievements(self) -> List[AchievementStatus]:
        if not self.report:
            return []
        query = self._get_query()
        out: List[AchievementStatus] = []
        for st in self.report.achievements:
            if self.filter_mode == "missing" and st.unlocked and not st.missing:
                continue
            if self.filter_mode == "collectible" and not st.definition.collect_category:
                continue
            if query:
                name_zh = _display_name(st)
                hay = f"{name_zh} {st.definition.name_zh} {st.definition.name_en} {st.definition.desc_zh}".lower()
                if query not in hay:
                    if not any(
                        query in r.item.name_zh.lower() or query in r.item.name_en.lower()
                        for r in (st.missing + st.owned)
                    ):
                        continue
            out.append(st)
        return out

    def _render_list(self) -> None:
        for child in self.list_scroll.inner.winfo_children():
            child.destroy()
        self._list_cards.clear()

        items = self._filtered_achievements()
        if not items:
            tk.Label(
                self.list_scroll.inner,
                text="当前筛选下没有匹配成就\n可清空搜索或切换到「全部 43 项」",
                bg=BG_PANEL,
                fg=TEXT_MUTED,
                font=FONT_BODY,
                justify="center",
                pady=36,
            ).pack(fill="x")
            self._render_empty_detail("当前筛选下没有成就。可切换到「全部 43 项」查看完整清单。")
            return

        ids = [st.definition.ach_id for st in items]
        if self.selected_ach_id not in ids:
            self.selected_ach_id = ids[0]
            self.ng_filter = None

        pinned_id = self._resolved_pinned_id()
        for st in items:
            self._build_achievement_card(st, selected=(st.definition.ach_id == self.selected_ach_id), pinned=(st.definition.ach_id == pinned_id))

        if self.selected_ach_id:
            self._render_detail(self.selected_ach_id)

    def _build_achievement_card(self, st: AchievementStatus, *, selected: bool, pinned: bool) -> None:
        ach_id = st.definition.ach_id
        card_bg = BG_CARD_ACTIVE if selected else BG_CARD
        border_col = BORDER_GOLD if selected else BORDER_SUBTLE

        outer = tk.Frame(
            self.list_scroll.inner,
            bg=card_bg,
            highlightthickness=1,
            highlightbackground=border_col,
            cursor="hand2",
        )
        outer.pack(fill="x", pady=(0, 5), padx=(0, 2))
        self._list_cards[ach_id] = outer

        accent_bar = tk.Frame(outer, bg=GOLD if selected else (OK if st.unlocked else BG_CARD), width=3)
        accent_bar.pack(side="left", fill="y")

        content = tk.Frame(outer, bg=card_bg)
        content.pack(side="left", fill="both", expand=True, padx=(9, 8), pady=7)

        top = tk.Frame(content, bg=card_bg)
        top.pack(fill="x")

        dot_color = OK if st.unlocked else EMBER
        dot_char = "●" if st.unlocked else "◆"
        tk.Label(top, text=dot_char, bg=card_bg, fg=dot_color, font=FONT_SMALL).pack(side="left", padx=(0, 5))

        name_lbl = tk.Label(
            top,
            text=_truncate(_display_name(st), 15),
            bg=card_bg,
            fg=GOLD_BRIGHT if selected else (TEXT if not st.unlocked else TEXT_SUB),
            font=FONT_BODY_BOLD if not st.unlocked or selected else FONT_BODY,
            anchor="w",
        )
        name_lbl.pack(side="left", fill="x", expand=True)

        # Progress or status badge
        if st.total_count:
            badge_text = f"{st.owned_count}/{st.total_count}"
            badge_fg = OK if (st.unlocked and not st.missing) else (GOLD_BRIGHT if selected else GOLD)
            badge_bg = OK_BG if (st.unlocked and not st.missing) else BADGE_NG_BG
        else:
            badge_text = "已解锁" if st.unlocked else "未解锁"
            badge_fg = OK if st.unlocked else MISS
            badge_bg = OK_BG if st.unlocked else MISS_BG

        badge = tk.Label(top, text=badge_text, bg=badge_bg, fg=badge_fg, font=FONT_SMALL_BOLD, padx=6, pady=1)
        badge.pack(side="right")

        if pinned:
            pin_tag = tk.Label(top, text="📌", bg=card_bg, fg=GOLD, font=FONT_SMALL)
            pin_tag.pack(side="right", padx=(0, 3))

        # Mini progress bar for collectible achievements
        if st.total_count:
            bar = ProgressBar(content, height=3, bg=card_bg, track_color="#2a231b", fill_color=EMBER, done_color=OK)
            bar.pack(fill="x", pady=(6, 0))
            bar.set_progress(st.owned_count, st.total_count)

        def _select(_e: object = None) -> None:
            if self.selected_ach_id != ach_id:
                self.selected_ach_id = ach_id
                self.ng_filter = None
                self.show_collected = False
                self._render_list()
                self.detail_scroll.scroll_to_top()

        def _set_hover(hovering: bool) -> None:
            if selected:
                return
            bg = BG_CARD_HOVER if hovering else BG_CARD
            outer.configure(bg=bg)
            content.configure(bg=bg)
            top.configure(bg=bg)
            for child in top.winfo_children():
                if child is not badge:
                    child.configure(bg=bg)

        for widget in (outer, accent_bar, content, top, name_lbl, badge):
            widget.bind("<Button-1>", _select)
            widget.bind("<Button-3>", lambda _e, aid=ach_id: self._toggle_pin(aid))
            widget.bind("<Enter>", lambda _e: _set_hover(True))
            widget.bind("<Leave>", lambda _e: _set_hover(False))

    def _render_empty_detail(self, text: str) -> None:
        for child in self.detail_scroll.inner.winfo_children():
            child.destroy()
        tk.Label(
            self.detail_scroll.inner,
            text=text,
            bg=BG_DEEP,
            fg=TEXT_MUTED,
            font=FONT_BODY,
            pady=48,
        ).pack(fill="x")

    def _render_detail(self, ach_id: str) -> None:
        for child in self.detail_scroll.inner.winfo_children():
            child.destroy()

        st = self._find_status(ach_id)
        if not st:
            return

        wrap = self.detail_scroll.inner
        # Dynamic wrap length for crisp text wrapping
        avail_w = max(320, self.detail_scroll.canvas.winfo_width() - 42)

        # ── Hero Card ───────────────────────────────────────────────────────
        hero = tk.Frame(wrap, bg=BG_CARD, highlightthickness=1, highlightbackground=BORDER_GOLD)
        hero.pack(fill="x", pady=(0, 10), padx=(0, 4))

        h_pad = tk.Frame(hero, bg=BG_CARD)
        h_pad.pack(fill="x", padx=14, pady=12)

        h_top = tk.Frame(h_pad, bg=BG_CARD)
        h_top.pack(fill="x")

        title_col = tk.Frame(h_top, bg=BG_CARD)
        title_col.pack(side="left", fill="x", expand=True)

        tk.Label(title_col, text=_display_name(st), bg=BG_CARD, fg=GOLD_BRIGHT, font=FONT_HERO, anchor="w").pack(fill="x")
        tk.Label(title_col, text=st.definition.name_en, bg=BG_CARD, fg=TEXT_MUTED, font=FONT_SMALL, anchor="w").pack(fill="x", pady=(1, 0))

        # Right side of hero: Steam badge + Pin button
        h_right = tk.Frame(h_top, bg=BG_CARD)
        h_right.pack(side="right", anchor="n")

        status_pill = tk.Label(
            h_right,
            text="✓ Steam 已解锁" if st.unlocked else "◆ 尚未解锁",
            bg=OK_BG if st.unlocked else MISS_BG,
            fg=OK if st.unlocked else MISS,
            font=FONT_SMALL_BOLD,
            padx=8,
            pady=3,
        )
        status_pill.pack(anchor="e")

        is_pinned = self.pinned_ach_id == ach_id
        pin_btn = _make_pill_button(
            h_right,
            "📌 已钉在迷你窗" if is_pinned else "📌 钉到迷你浮窗",
            lambda aid=ach_id: self._toggle_pin(aid),
            bg=BADGE_PIN_BG if is_pinned else BG_PANEL,
            hover_bg="#3a2d1b",
            fg=GOLD_BRIGHT if is_pinned else TEXT_SUB,
            hover_fg=GOLD_BRIGHT,
            border=BORDER_GOLD if is_pinned else BORDER,
            padx=8,
            pady=3,
        )
        pin_btn.pack(anchor="e", pady=(6, 0))

        tk.Label(
            h_pad,
            text=_display_desc(st),
            bg=BG_CARD,
            fg=TEXT_SUB,
            font=FONT_BODY,
            anchor="w",
            justify="left",
            wraplength=avail_w,
        ).pack(fill="x", pady=(8, 0))

        if st.total_count:
            p_row = tk.Frame(h_pad, bg=BG_CARD)
            p_row.pack(fill="x", pady=(10, 0))
            cat_name = CATEGORY_LABELS.get(st.definition.collect_category or "", "收集项")
            pct = int(round((st.owned_count / max(1, st.total_count)) * 100))
            tk.Label(
                p_row,
                text=f"{cat_name}进度：{st.owned_count} / {st.total_count}  ({pct}%)",
                bg=BG_CARD,
                fg=OK if (st.unlocked and not st.missing) else GOLD,
                font=FONT_SMALL_BOLD,
            ).pack(side="left")
            if st.missing:
                tk.Label(
                    p_row,
                    text=f"还差 {len(st.missing)} 项",
                    bg=BG_CARD,
                    fg=MISS,
                    font=FONT_SMALL_BOLD,
                ).pack(side="right")

            p_bar = ProgressBar(h_pad, height=7, bg=BG_CARD, track_color="#2a231b", fill_color=EMBER, done_color=OK)
            p_bar.pack(fill="x", pady=(5, 0))
            p_bar.set_progress(st.owned_count, st.total_count)

        # ── Strategy / Live Sync Callout ────────────────────────────────────
        callout = tk.Frame(wrap, bg=BG_CALLOUT, highlightthickness=1, highlightbackground=BORDER)
        callout.pack(fill="x", pady=(0, 12), padx=(0, 4))
        tk.Frame(callout, bg=GOLD, width=3).pack(side="left", fill="y")

        c_body = tk.Frame(callout, bg=BG_CALLOUT)
        c_body.pack(side="left", fill="x", expand=True, padx=12, pady=9)

        hint = st.hint_zh or st.definition.guide_zh
        tk.Label(
            c_body,
            text=hint,
            bg=BG_CALLOUT,
            fg=TEXT,
            font=FONT_BODY,
            anchor="w",
            justify="left",
            wraplength=avail_w - 16,
        ).pack(fill="x")

        if st.definition.guide_zh and st.definition.guide_zh != hint:
            tk.Label(
                c_body,
                text=f"指引：{st.definition.guide_zh}",
                bg=BG_CALLOUT,
                fg=TEXT_SUB,
                font=FONT_SMALL,
                anchor="w",
                justify="left",
                wraplength=avail_w - 16,
            ).pack(fill="x", pady=(5, 0))

        # ── Missing Collectibles Section ────────────────────────────────────
        if st.missing:
            cat_label = CATEGORY_LABELS.get(st.definition.collect_category or "", "项目")
            sec_head = tk.Frame(wrap, bg=BG_DEEP)
            sec_head.pack(fill="x", pady=(0, 6), padx=(0, 4))
            tk.Label(
                sec_head,
                text=f"未收集的{cat_label} ({len(st.missing)})",
                bg=BG_DEEP,
                fg=GOLD,
                font=FONT_SECTION,
            ).pack(side="left")

            # NG Cycle sub-filter when items span multiple playthroughs (e.g., Rings)
            cycles_present = sorted({row.item.ng_cycle for row in st.missing})
            if len(cycles_present) > 1:
                ng_bar = tk.Frame(wrap, bg=BG_DEEP)
                ng_bar.pack(fill="x", pady=(0, 8), padx=(0, 4))

                def _set_ng(val: Optional[int]) -> None:
                    self.ng_filter = val
                    self._render_detail(ach_id)

                all_active = self.ng_filter is None
                b_all = _make_pill_button(
                    ng_bar,
                    f"全部 ({len(st.missing)})",
                    lambda: _set_ng(None),
                    bg=BADGE_PIN_BG if all_active else BG_CARD,
                    fg=GOLD_BRIGHT if all_active else TEXT_SUB,
                    border=BORDER_GOLD if all_active else BORDER,
                    padx=8,
                    pady=2,
                )
                b_all._active = all_active  # type: ignore[attr-defined]
                b_all.pack(side="left", padx=(0, 4))

                for cyc in cycles_present:
                    cnt = sum(1 for r in st.missing if r.item.ng_cycle == cyc)
                    is_act = self.ng_filter == cyc
                    b_cyc = _make_pill_button(
                        ng_bar,
                        f"{_ng_badge_text(cyc)} ({cnt})",
                        lambda c=cyc: _set_ng(c),
                        bg=BADGE_PIN_BG if is_act else BG_CARD,
                        fg=GOLD_BRIGHT if is_act else TEXT_SUB,
                        border=BORDER_GOLD if is_act else BORDER,
                        padx=8,
                        pady=2,
                    )
                    b_cyc._active = is_act  # type: ignore[attr-defined]
                    b_cyc.pack(side="left", padx=(0, 4))

            rows_to_show = [
                row for row in st.missing if self.ng_filter is None or row.item.ng_cycle == self.ng_filter
            ]
            for row in rows_to_show:
                self._build_item_card(wrap, row, avail_w=avail_w)

        # ── Collapsible Collected Items Section ─────────────────────────────
        if st.owned:
            toggle_row = tk.Frame(wrap, bg=BG_DEEP)
            toggle_row.pack(fill="x", pady=(8, 4), padx=(0, 4))
            arrow = "▾" if self.show_collected else "▸"
            toggle_btn = _make_pill_button(
                toggle_row,
                f"{arrow} 已收集项目 ({len(st.owned)})",
                lambda aid=ach_id: self._toggle_collected(aid),
                bg=BG_PANEL,
                hover_bg=BG_CARD,
                fg=OK,
                hover_fg="#8fe0a5",
                border=BORDER,
                padx=10,
                pady=4,
            )
            toggle_btn.pack(side="left")

            if self.show_collected:
                owned_box = tk.Frame(wrap, bg=BG_PANEL, highlightthickness=1, highlightbackground=BORDER_SUBTLE)
                owned_box.pack(fill="x", pady=(2, 8), padx=(0, 4))
                inner_pad = tk.Frame(owned_box, bg=BG_PANEL)
                inner_pad.pack(fill="x", padx=10, pady=8)
                for row in st.owned:
                    r_line = tk.Frame(inner_pad, bg=BG_PANEL)
                    r_line.pack(fill="x", pady=1)
                    tk.Label(r_line, text="✓", bg=BG_PANEL, fg=OK, font=FONT_SMALL_BOLD).pack(side="left", padx=(0, 6))
                    tk.Label(r_line, text=row.item.name_zh, bg=BG_PANEL, fg=TEXT_SUB, font=FONT_BODY).pack(side="left")
                    tk.Label(r_line, text=row.item.name_en, bg=BG_PANEL, fg=TEXT_MUTED, font=FONT_SMALL).pack(side="left", padx=(8, 0))

    def _toggle_collected(self, ach_id: str) -> None:
        self.show_collected = not self.show_collected
        self._render_detail(ach_id)

    def _build_item_card(self, parent: tk.Misc, row: CollectibleStatus, *, avail_w: int) -> None:
        card = tk.Frame(parent, bg=BG_CARD, highlightthickness=1, highlightbackground=BORDER)
        card.pack(fill="x", pady=(0, 6), padx=(0, 4))

        tk.Frame(card, bg=MISS, width=3).pack(side="left", fill="y")

        pad = tk.Frame(card, bg=BG_CARD)
        pad.pack(side="left", fill="x", expand=True, padx=10, pady=8)

        head = tk.Frame(pad, bg=BG_CARD)
        head.pack(fill="x")

        tk.Label(head, text=row.item.name_zh, bg=BG_CARD, fg=TEXT, font=FONT_BODY_BOLD).pack(side="left")
        tk.Label(head, text=row.item.name_en, bg=BG_CARD, fg=TEXT_MUTED, font=FONT_SMALL).pack(side="left", padx=(8, 0))

        # Cycle badge
        if row.item.ng_cycle > 0:
            tk.Label(
                head,
                text=_ng_badge_text(row.item.ng_cycle),
                bg=BADGE_NG_BG,
                fg=GOLD,
                font=FONT_SMALL_BOLD,
                padx=6,
                pady=1,
            ).pack(side="right")

        tk.Label(
            pad,
            text=row.item.how_zh,
            bg=BG_CARD,
            fg=TEXT_SUB,
            font=FONT_SMALL,
            anchor="w",
            justify="left",
            wraplength=avail_w - 28,
        ).pack(fill="x", pady=(4, 0))

    # ── Mini HUD Rendering ──────────────────────────────────────────────────
    def _render_mini(self) -> None:
        for child in self.mini_body.winfo_children():
            child.destroy()

        if self.mini_click_through:
            self.mini_lock_badge.configure(text="穿透锁定", bg=BG_CARD, fg=GOLD)
            self.mini_ctrl_row.pack_forget()
        else:
            self.mini_lock_badge.configure(text="可拖动 · 已解锁", bg=BADGE_PIN_BG, fg=OK)
            self.mini_ctrl_row.pack(fill="x", padx=10, pady=(0, 6), before=self.mini_bar)

        if not self.report:
            tk.Label(self.mini_body, text="正在读取进度…", bg=BG_DEEP, fg=TEXT_MUTED, font=FONT_SMALL).pack(anchor="w")
            return

        self.mini_total.configure(text=f"{self.report.unlocked_count}/{self.report.total_count}")
        self.mini_bar.set_progress(self.report.unlocked_count, self.report.total_count)

        pinned_id = self._resolved_pinned_id()
        st = self._find_status(pinned_id) if pinned_id else None
        if not st:
            return

        # Pinned achievement title row
        head = tk.Frame(self.mini_body, bg=BG_DEEP)
        head.pack(fill="x", pady=(0, 4))
        self._bind_drag(head, self.mini_win, on_moved=self._record_mini_pos)

        t_lbl = tk.Label(head, text=_display_name(st), bg=BG_DEEP, fg=GOLD_BRIGHT, font=FONT_BODY_BOLD)
        t_lbl.pack(side="left")
        self._bind_drag(t_lbl, self.mini_win, on_moved=self._record_mini_pos)

        prog_text = f"{st.owned_count}/{st.total_count}" if st.total_count else ("已解锁" if st.unlocked else "未解锁")
        p_lbl = tk.Label(
            head,
            text=prog_text,
            bg=OK_BG if (st.unlocked and not st.missing) else BADGE_NG_BG,
            fg=OK if (st.unlocked and not st.missing) else GOLD,
            font=FONT_SMALL_BOLD,
            padx=6,
            pady=1,
        )
        p_lbl.pack(side="right")

        if st.missing:
            # Show up to 5 most actionable missing items (prioritize current NG cycle first!)
            cur_ng = self.report.character.ng_cycle if self.report.character else 0
            ordered = sorted(st.missing, key=lambda r: (0 if r.item.ng_cycle <= cur_ng else 1, r.item.ng_cycle))
            max_items = 5
            for row in ordered[:max_items]:
                item_frame = tk.Frame(self.mini_body, bg=BG_CARD, highlightthickness=1, highlightbackground=BORDER_SUBTLE)
                item_frame.pack(fill="x", pady=(0, 4))
                self._bind_drag(item_frame, self.mini_win, on_moved=self._record_mini_pos)

                top_r = tk.Frame(item_frame, bg=BG_CARD)
                top_r.pack(fill="x", padx=7, pady=(4, 1))
                self._bind_drag(top_r, self.mini_win, on_moved=self._record_mini_pos)

                n_lbl = tk.Label(top_r, text=f"· {row.item.name_zh}", bg=BG_CARD, fg=TEXT, font=FONT_SMALL_BOLD, anchor="w")
                n_lbl.pack(side="left")
                self._bind_drag(n_lbl, self.mini_win, on_moved=self._record_mini_pos)

                if row.item.ng_cycle > 0:
                    ng_l = tk.Label(top_r, text=_ng_badge_text(row.item.ng_cycle), bg=BADGE_NG_BG, fg=GOLD, font=FONT_SMALL, padx=4)
                    ng_l.pack(side="right")

                hint_lbl = tk.Label(
                    item_frame,
                    text=_truncate(row.item.how_zh, 40),
                    bg=BG_CARD,
                    fg=TEXT_MUTED,
                    font=FONT_SMALL,
                    anchor="w",
                    justify="left",
                    wraplength=self._mini_width - self._px(38),
                )
                hint_lbl.pack(fill="x", padx=9, pady=(0, 4))
                self._bind_drag(hint_lbl, self.mini_win, on_moved=self._record_mini_pos)

            if len(ordered) > max_items:
                more = tk.Label(
                    self.mini_body,
                    text=f"+ 还有 {len(ordered) - max_items} 项未收集（按 F8 展开完整清单）",
                    bg=BG_DEEP,
                    fg=GOLD_DIM,
                    font=FONT_SMALL,
                    anchor="w",
                )
                more.pack(fill="x", pady=(1, 0))
        else:
            msg = "✓ 当前项目已集齐" if st.unlocked else _truncate(st.hint_zh or st.definition.guide_zh, 66)
            lbl = tk.Label(
                self.mini_body,
                text=msg,
                bg=BG_CARD,
                fg=OK if st.unlocked else TEXT_SUB,
                font=FONT_SMALL,
                anchor="w",
                justify="left",
                wraplength=self._mini_width - self._px(34),
                padx=8,
                pady=6,
            )
            lbl.pack(fill="x", pady=(0, 2))
            self._bind_drag(lbl, self.mini_win, on_moved=self._record_mini_pos)

    # ── Global Hotkeys & File Watcher Loop ──────────────────────────────────
    def _poll(self) -> None:
        # Global hotkeys (edge-triggered)
        f8 = is_key_down(VK_F8)
        if f8 and not self._f8_down:
            if self.mode == "drawer":
                self.switch_mode("mini")
            else:
                self.switch_mode("drawer")
        self._f8_down = f8

        f9 = is_key_down(VK_F9)
        if f9 and not self._f9_down:
            self._toggle_mini_lock()
        self._f9_down = f9

        f10 = is_key_down(VK_F10)
        if f10 and not self._f10_down:
            self._toggle_hide()
        self._f10_down = f10

        self._poll_tick += 1
        # Every ~1.2s (15 ticks * 80ms), check save/Steam mtime, auto-borderless DS3, and keep mini HUD on top
        if self._poll_tick % 15 == 0:
            changed = False
            if self.report and self.report.save_path and self.report.save_path.is_file():
                try:
                    mtime = self.report.save_path.stat().st_mtime
                    if mtime != self._save_mtime:
                        changed = True
                except OSError:
                    pass
            if self.report and self.report.steam_stats_path and self.report.steam_stats_path.is_file():
                try:
                    smtime = self.report.steam_stats_path.stat().st_mtime
                    if smtime != self._steam_mtime:
                        changed = True
                except OSError:
                    pass
            if changed:
                self.refresh()
                self._toast("检测到存档或 Steam 成就更新，已自动刷新", color=OK)

            # Read-only status indicator update (never modifies DS3 window automatically)
            self._update_ds3_button_state()

            if self.mode == "mini":
                ensure_topmost_noactivate(get_root_hwnd(self.mini_win))

        self.root.after(80, self._poll)

    def _quit(self) -> None:
        try:
            self.mini_win.destroy()
        except Exception:
            pass
        self.root.destroy()

    def run(self) -> None:
        self.root.mainloop()


def run_overlay(*, start_mini: bool = False) -> None:
    GuideOverlay(start_mini=start_mini).run()

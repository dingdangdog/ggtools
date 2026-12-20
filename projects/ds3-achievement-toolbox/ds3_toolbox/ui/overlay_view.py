"""Overlay & Borderless Fullscreen View: live display diagnostics, window settings, and hotkeys."""

from __future__ import annotations

import tkinter as tk
from typing import Callable, List

from ..i18n import t
from .theme import (
    BADGE_NG_BG,
    BADGE_PIN_BG,
    BG_CALLOUT,
    BG_CARD,
    BG_DEEP,
    BG_PANEL,
    BORDER,
    BORDER_GOLD,
    BORDER_SUBTLE,
    FONT_BODY,
    FONT_BODY_BOLD,
    FONT_SECTION,
    FONT_SMALL,
    FONT_SMALL_BOLD,
    GOLD,
    GOLD_BRIGHT,
    MISS,
    MISS_BG,
    OK,
    OK_BG,
    TEXT,
    TEXT_MUTED,
    TEXT_SUB,
)
from .widgets import PillButton, ScrollArea, auto_wrap, make_badge
from .win32_overlay import (
    apply_ds3_borderless,
    configure_ds3_borderless_graphics_xml,
    describe_ds3_overlay_setup,
    restore_ds3_windowed,
)


class OverlayView(tk.Frame):
    """Dedicated workspace for in-game HUD preferences and safe borderless fullscreen setup."""

    def __init__(
        self,
        parent: tk.Misc,
        *,
        px: Callable[[int], int],
        on_toast: Callable[[str, str], None],
        on_status_changed: Callable[[], None],
        on_toggle_topmost: Callable[[], None],
        on_cycle_alpha: Callable[[], None],
        on_toggle_dock: Callable[[], None],
        on_switch_mini: Callable[[], None],
        get_prefs_summary: Callable[[], dict],
    ) -> None:
        super().__init__(parent, bg=BG_DEEP, bd=0, highlightthickness=0)
        self._px = px
        self._on_toast = on_toast
        self._on_status_changed = on_status_changed
        self._on_toggle_topmost = on_toggle_topmost
        self._on_cycle_alpha = on_cycle_alpha
        self._on_toggle_dock = on_toggle_dock
        self._on_switch_mini = on_switch_mini
        self._get_prefs_summary = get_prefs_summary

        self._build_ui()
        self.refresh_status()

    def get_scroll_areas(self) -> List[ScrollArea]:
        return [self.scroll]

    def _build_ui(self) -> None:
        self.scroll = ScrollArea(self, bg=BG_DEEP)
        self.scroll.pack(fill="both", expand=True, padx=(12, 4), pady=8)
        wrap = self.scroll.inner

        # ── 1. Live DS3 Window & GraphicsConfig Card ────────────────────────
        diag_card = tk.Frame(wrap, bg=BG_PANEL, highlightthickness=1, highlightbackground=BORDER_GOLD)
        diag_card.pack(fill="x", pady=(0, 12), padx=(0, 4))

        d_head = tk.Frame(diag_card, bg=BG_PANEL)
        d_head.pack(fill="x", padx=14, pady=(10, 6))
        tk.Label(d_head, text=t("ovl.play_title"), bg=BG_PANEL, fg=GOLD_BRIGHT, font=FONT_SECTION).pack(side="left")
        self.win_badge = make_badge(d_head, t("ovl.detecting"), bg=BG_CARD, fg=TEXT_SUB)
        self.win_badge.pack(side="right")

        tk.Frame(diag_card, bg=BORDER_SUBTLE, height=1).pack(fill="x", padx=12)

        d_body = tk.Frame(diag_card, bg=BG_PANEL)
        d_body.pack(fill="x", padx=14, pady=10)

        lead = tk.Label(
            d_body,
            text=t("ovl.play_body"),
            bg=BG_PANEL,
            fg=TEXT_SUB,
            font=FONT_SMALL,
            anchor="w",
            justify="left",
            wraplength=self._px(800),
        )
        lead.pack(fill="x", pady=(0, 8))
        auto_wrap(lead, pad=24)

        self.status_box = tk.Label(
            d_body,
            text="",
            bg=BG_CARD,
            fg=TEXT,
            font=FONT_SMALL_BOLD,
            anchor="w",
            justify="left",
            wraplength=self._px(800),
            padx=12,
            pady=10,
        )
        self.status_box.pack(fill="x", pady=(0, 8))
        auto_wrap(self.status_box, pad=24)

        self.next_hint_lbl = tk.Label(
            d_body,
            text="",
            bg=BG_PANEL,
            fg=GOLD_BRIGHT,
            font=FONT_SMALL,
            anchor="w",
            justify="left",
            wraplength=self._px(800),
        )
        self.next_hint_lbl.pack(fill="x", pady=(0, 8))
        auto_wrap(self.next_hint_lbl, pad=24)

        self.feedback_lbl = tk.Label(
            d_body,
            text="",
            bg=BG_PANEL,
            fg=OK,
            font=FONT_SMALL_BOLD,
            anchor="w",
            justify="left",
            wraplength=self._px(800),
        )
        self.feedback_lbl.pack(fill="x", pady=(0, 8))

        self.btn_row = tk.Frame(d_body, bg=BG_PANEL)
        self.btn_row.pack(fill="x", pady=(0, 10))
        self.windowed_btn = PillButton(
            self.btn_row,
            t("ovl.set_windowed"),
            self._do_write_xml,
            bg=BADGE_PIN_BG,
            hover_bg="#3d2f1b",
            fg=GOLD_BRIGHT,
            hover_fg="#fff2d0",
            border=BORDER_GOLD,
            font=FONT_SMALL_BOLD,
            padx=12,
            pady=6,
        )
        self.fill_btn = PillButton(
            self.btn_row,
            t("ovl.fill"),
            self._do_fill_now,
            font=FONT_SMALL_BOLD,
            padx=12,
            pady=6,
        )
        self.restore_btn = PillButton(
            self.btn_row,
            t("ovl.restore"),
            self._do_restore_now,
            font=FONT_SMALL_BOLD,
            padx=12,
            pady=6,
        )
        self.refresh_btn = PillButton(
            self.btn_row,
            t("ovl.refresh"),
            self.refresh_status,
            font=FONT_SMALL_BOLD,
            padx=10,
            pady=6,
        )

        why_box = tk.Frame(d_body, bg=BG_CALLOUT, highlightthickness=1, highlightbackground=BORDER)
        why_box.pack(fill="x")
        tk.Frame(why_box, bg=GOLD, width=3).pack(side="left", fill="y")
        why_lbl = tk.Label(
            why_box,
            text=t("ovl.two_steps"),
            bg=BG_CALLOUT,
            fg=TEXT_SUB,
            font=FONT_SMALL,
            anchor="w",
            justify="left",
            wraplength=self._px(760),
            padx=12,
            pady=9,
        )
        why_lbl.pack(side="left", fill="x", expand=True)
        auto_wrap(why_lbl, pad=24)

        # ── 2. Overlay Window Controls + Hotkeys ────────────────────────────
        bottom = tk.Frame(wrap, bg=BG_DEEP)
        bottom.pack(fill="x", padx=(0, 4))
        bottom.columnconfigure(0, weight=1, uniform="ov_bot")
        bottom.columnconfigure(1, weight=1, uniform="ov_bot")

        pref_card = tk.Frame(bottom, bg=BG_PANEL, highlightthickness=1, highlightbackground=BORDER)
        pref_card.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        tk.Label(pref_card, text=t("ovl.appearance"), bg=BG_PANEL, fg=GOLD, font=FONT_SECTION).pack(anchor="w", padx=12, pady=(10, 6))
        tk.Frame(pref_card, bg=BORDER_SUBTLE, height=1).pack(fill="x", padx=10)

        p_body = tk.Frame(pref_card, bg=BG_PANEL)
        p_body.pack(fill="both", expand=True, padx=12, pady=10)

        self.pref_info = tk.Label(p_body, text="", bg=BG_PANEL, fg=TEXT_SUB, font=FONT_SMALL, anchor="w", justify="left")
        self.pref_info.pack(fill="x", pady=(0, 10))

        p_btns1 = tk.Frame(p_body, bg=BG_PANEL)
        p_btns1.pack(fill="x", pady=(0, 6))
        self.topmost_btn = PillButton(p_btns1, t("ovl.toggle_topmost"), self._handle_topmost, font=FONT_SMALL_BOLD, padx=10, pady=5)
        self.topmost_btn.pack(side="left", padx=(0, 6))
        self.alpha_btn = PillButton(p_btns1, t("ovl.toggle_alpha"), self._handle_alpha, font=FONT_SMALL_BOLD, padx=10, pady=5)
        self.alpha_btn.pack(side="left", padx=(0, 6))
        self.dock_btn = PillButton(p_btns1, t("ovl.toggle_dock"), self._handle_dock, font=FONT_SMALL_BOLD, padx=10, pady=5)
        self.dock_btn.pack(side="left")

        p_btns2 = tk.Frame(p_body, bg=BG_PANEL)
        p_btns2.pack(fill="x", pady=(4, 0))
        PillButton(
            p_btns2,
            t("ovl.open_mini"),
            self._on_switch_mini,
            bg=BADGE_PIN_BG,
            hover_bg="#3d2f1b",
            fg=GOLD_BRIGHT,
            border=BORDER_GOLD,
            font=FONT_SMALL_BOLD,
            padx=10,
            pady=5,
        ).pack(side="left")

        hotkey_card = tk.Frame(bottom, bg=BG_PANEL, highlightthickness=1, highlightbackground=BORDER)
        hotkey_card.grid(row=0, column=1, sticky="nsew", padx=(4, 0))
        tk.Label(hotkey_card, text=t("ovl.hotkeys_title"), bg=BG_PANEL, fg=GOLD, font=FONT_SECTION).pack(anchor="w", padx=12, pady=(10, 6))
        tk.Frame(hotkey_card, bg=BORDER_SUBTLE, height=1).pack(fill="x", padx=10)

        hk_body = tk.Frame(hotkey_card, bg=BG_PANEL)
        hk_body.pack(fill="both", expand=True, padx=12, pady=10)

        for key_name, desc in (
            ("F6", t("ovl.hk_f6")),
            ("F7", t("ovl.hk_f7")),
            ("F8", t("ovl.hk_f8")),
            ("F9", t("ovl.hk_f9")),
            ("F10", t("ovl.hk_f10")),
            ("F5", t("ovl.hk_f5")),
            (t("guide.pin_mini"), t("ovl.hk_right")),
        ):
            r = tk.Frame(hk_body, bg=BG_PANEL)
            r.pack(fill="x", pady=(0, 5))
            make_badge(r, key_name, bg=BADGE_NG_BG, fg=GOLD_BRIGHT, padx=7, pady=2).pack(side="left", padx=(0, 8))
            tk.Label(r, text=desc, bg=BG_PANEL, fg=TEXT_SUB, font=FONT_SMALL, anchor="w", justify="left", wraplength=self._px(300)).pack(side="left", fill="x", expand=True)

    def _handle_topmost(self) -> None:
        self._on_toggle_topmost()
        self.refresh_status()

    def _handle_alpha(self) -> None:
        self._on_cycle_alpha()
        self.refresh_status()

    def _handle_dock(self) -> None:
        self._on_toggle_dock()
        self.refresh_status()

    def refresh_status(self) -> None:
        info = describe_ds3_overlay_setup()
        level = str(info.get("status_level") or "")
        if level == "danger":
            st_bg, st_fg = MISS_BG, MISS
        elif level == "ok":
            st_bg, st_fg = OK_BG, OK
        elif level == "warn":
            st_bg, st_fg = BADGE_NG_BG, GOLD_BRIGHT
        else:
            st_bg, st_fg = BG_CARD, TEXT_SUB

        self.win_badge.configure(text=str(info.get("status_short") or t("ovl.detecting")), bg=st_bg, fg=st_fg)
        self.status_box.configure(
            text=f"{info.get('status_text')}\n{info.get('config_line')}",
            fg=st_fg,
        )
        self.next_hint_lbl.configure(text=str(info.get("next_hint") or ""))
        self._sync_action_buttons(info)

        prefs = self._get_prefs_summary()
        topmost_str = t("ovl.topmost_on") if prefs.get("topmost") else t("ovl.topmost_off")
        alpha_str = f"{int(round(float(prefs.get('alpha', 0.96)) * 100))}%"
        dock_str = t("settings.dock_right") if prefs.get("dock_side") == "right" else t("ovl.dock_left")
        mini_str = t("ovl.mini_locked") if prefs.get("mini_click_through") else t("ovl.mini_unlocked")
        self.pref_info.configure(
            text=t("ovl.prefs_line", topmost=topmost_str, alpha=alpha_str, dock=dock_str, mini=mini_str)
        )

    def _sync_action_buttons(self, info: dict) -> None:
        for btn in (self.windowed_btn, self.fill_btn, self.restore_btn, self.refresh_btn):
            btn.pack_forget()
        if info.get("show_windowed_btn"):
            self.windowed_btn.pack(side="left", padx=(0, 8))
        if info.get("show_fill_btn"):
            self.fill_btn.pack(side="left", padx=(0, 8))
        if info.get("show_restore_btn"):
            self.restore_btn.pack(side="left", padx=(0, 8))
        self.refresh_btn.pack(side="left")

    def _do_write_xml(self) -> None:
        ok, msg = configure_ds3_borderless_graphics_xml()
        self.feedback_lbl.configure(text=msg, fg=OK if ok else MISS)
        self._on_toast(msg, OK if ok else MISS)
        self.refresh_status()
        self._on_status_changed()

    def _do_fill_now(self) -> None:
        ok, msg = apply_ds3_borderless()
        self.feedback_lbl.configure(text=msg, fg=OK if ok else GOLD)
        self._on_toast(msg, OK if ok else GOLD)
        self.refresh_status()
        self._on_status_changed()

    def _do_restore_now(self) -> None:
        ok, msg = restore_ds3_windowed()
        self.feedback_lbl.configure(text=msg, fg=OK if ok else GOLD)
        self._on_toast(msg, OK if ok else GOLD)
        self.refresh_status()
        self._on_status_changed()

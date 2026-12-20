"""Overlay & Borderless Fullscreen View: live display diagnostics, window settings, and hotkeys."""

from __future__ import annotations

import tkinter as tk
from typing import Callable, List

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
    configure_ds3_borderless_graphics_xml,
    get_ds3_window_status,
    get_monitor_bounds,
    read_graphics_config,
    toggle_ds3_borderless,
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
        tk.Label(d_head, text="◆ 全屏游玩悬浮适配（纯 Win32 无边框方案）", bg=BG_PANEL, fg=GOLD_BRIGHT, font=FONT_SECTION).pack(side="left")
        self.win_badge = make_badge(d_head, "检测中…", bg=BG_CARD, fg=TEXT_SUB)
        self.win_badge.pack(side="right")

        tk.Frame(diag_card, bg=BORDER_SUBTLE, height=1).pack(fill="x", padx=12)

        d_body = tk.Frame(diag_card, bg=BG_PANEL)
        d_body.pack(fill="x", padx=14, pady=10)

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
        self.status_box.pack(fill="x", pady=(0, 10))
        auto_wrap(self.status_box, pad=24)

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

        btn_row = tk.Frame(d_body, bg=BG_PANEL)
        btn_row.pack(fill="x", pady=(0, 10))
        PillButton(
            btn_row,
            "写入本机分辨率窗口配置（未开游戏时用）",
            self._do_write_xml,
            bg=BADGE_PIN_BG,
            hover_bg="#3d2f1b",
            fg=GOLD_BRIGHT,
            hover_fg="#fff2d0",
            border=BORDER_GOLD,
            font=FONT_SMALL_BOLD,
            padx=12,
            pady=6,
        ).pack(side="left", padx=(0, 8))

        PillButton(
            btn_row,
            "立即切换无边框全屏 / 恢复窗口",
            self._do_toggle_now,
            font=FONT_SMALL_BOLD,
            padx=12,
            pady=6,
        ).pack(side="left", padx=(0, 8))

        PillButton(
            btn_row,
            "刷新检测",
            self.refresh_status,
            font=FONT_SMALL_BOLD,
            padx=10,
            pady=6,
        ).pack(side="left")

        why_box = tk.Frame(d_body, bg=BG_CALLOUT, highlightthickness=1, highlightbackground=BORDER)
        why_box.pack(fill="x")
        tk.Frame(why_box, bg=GOLD, width=3).pack(side="left", fill="y")
        why_lbl = tk.Label(
            why_box,
            text=(
                "为什么游戏「全屏」模式看不到悬浮窗？\n"
                "《黑暗之魂 3》自带的「全屏」是 DX11 独占全屏，系统会跳过桌面合成器并屏蔽所有非注入式外部窗口（注入 DLL 又有联机封号风险）。\n\n"
                "安全步骤（不注入进程、不修改游戏本体，启动阶段不干预窗口，零崩溃、零封号风险）：\n"
                "1. 在未开游戏时点击「写入本机分辨率窗口配置」，或在游戏「系统 → 画面设定」中改为「窗口模式」；\n"
                "2. 启动《黑暗之魂 3》并完全进入标题画面 / 游戏场景；\n"
                "3. 点击「立即切换无边框全屏」，即可去掉标题栏铺满屏幕，悬浮窗与穿透 HUD 稳定置顶。"
            ),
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
        tk.Label(pref_card, text="悬浮窗偏好设置", bg=BG_PANEL, fg=GOLD, font=FONT_SECTION).pack(anchor="w", padx=12, pady=(10, 6))
        tk.Frame(pref_card, bg=BORDER_SUBTLE, height=1).pack(fill="x", padx=10)

        p_body = tk.Frame(pref_card, bg=BG_PANEL)
        p_body.pack(fill="both", expand=True, padx=12, pady=10)

        self.pref_info = tk.Label(p_body, text="", bg=BG_PANEL, fg=TEXT_SUB, font=FONT_SMALL, anchor="w", justify="left")
        self.pref_info.pack(fill="x", pady=(0, 10))

        p_btns1 = tk.Frame(p_body, bg=BG_PANEL)
        p_btns1.pack(fill="x", pady=(0, 6))
        self.topmost_btn = PillButton(p_btns1, "切换窗口置顶", self._handle_topmost, font=FONT_SMALL_BOLD, padx=10, pady=5)
        self.topmost_btn.pack(side="left", padx=(0, 6))
        self.alpha_btn = PillButton(p_btns1, "切换透明度", self._handle_alpha, font=FONT_SMALL_BOLD, padx=10, pady=5)
        self.alpha_btn.pack(side="left", padx=(0, 6))
        self.dock_btn = PillButton(p_btns1, "切换停靠侧", self._handle_dock, font=FONT_SMALL_BOLD, padx=10, pady=5)
        self.dock_btn.pack(side="left")

        p_btns2 = tk.Frame(p_body, bg=BG_PANEL)
        p_btns2.pack(fill="x", pady=(4, 0))
        PillButton(
            p_btns2,
            "立即切到右上角迷你穿透 HUD (F8)",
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
        tk.Label(hotkey_card, text="全局快捷键一览", bg=BG_PANEL, fg=GOLD, font=FONT_SECTION).pack(anchor="w", padx=12, pady=(10, 6))
        tk.Frame(hotkey_card, bg=BORDER_SUBTLE, height=1).pack(fill="x", padx=10)

        hk_body = tk.Frame(hotkey_card, bg=BG_PANEL)
        hk_body.pack(fill="both", expand=True, padx=12, pady=10)

        for key_name, desc in (
            ("F8", "在「完整工具箱」与「右上角迷你穿透 HUD」间一键切换"),
            ("F9", "切换迷你 HUD「鼠标穿透锁定」与「解锁拖动/切项」"),
            ("F10", "一键完全隐藏 / 恢复显示所有悬浮窗口"),
            ("F5", "在工具箱聚焦时手动立即刷新存档与 Steam 成就"),
            ("右键卡片", "在成就指引左侧列表中右键点击成就，快速钉到迷你浮窗"),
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
        st, _ = get_ds3_window_status()
        mon, _ = get_monitor_bounds()
        mw, mh = mon[2] - mon[0], mon[3] - mon[1]
        cfg = read_graphics_config()

        st_map = {
            "not_running": ("《黑暗之魂 3》当前未运行", BG_CARD, TEXT_SUB),
            "exclusive_fullscreen": ("检测到 DX11 独占全屏 —— 系统正在屏蔽外部浮窗！", MISS_BG, MISS),
            "windowed": ("检测到窗口模式 —— 进入游戏标题画面后可手动切换无边框全屏", BADGE_NG_BG, GOLD_BRIGHT),
            "borderless": ("已处于无边框全屏 —— 悬浮窗与穿透 HUD 可稳定置顶", OK_BG, OK),
        }
        st_text, st_bg, st_fg = st_map.get(st, ("未知状态", BG_CARD, TEXT_SUB))
        self.win_badge.configure(text=st_text.split("——")[0].strip(), bg=st_bg, fg=st_fg)

        if cfg:
            cfg_line = f"显示配置文件：{cfg['screen_mode']}（窗口 {cfg['win_w']}×{cfg['win_h']}）  ·  本机显示器：{mw}×{mh}"
        else:
            cfg_line = f"本机显示器：{mw}×{mh}（未找到 GraphicsConfig.xml，请先运行过一次游戏）"
        self.status_box.configure(text=f"窗口状态：{st_text}\n{cfg_line}", fg=st_fg)

        prefs = self._get_prefs_summary()
        topmost_str = "开启（悬浮在游戏上方）" if prefs.get("topmost") else "关闭（普通桌面窗口）"
        alpha_str = f"{int(round(float(prefs.get('alpha', 0.96)) * 100))}%"
        dock_str = "屏幕右侧" if prefs.get("dock_side") == "right" else "屏幕左侧"
        mini_str = "穿透锁定" if prefs.get("mini_click_through") else "已解锁可拖动"
        self.pref_info.configure(
            text=f"窗口置顶：{topmost_str}\n当前透明度：{alpha_str}   ·   停靠位置：{dock_str}\n迷你浮窗状态：{mini_str}"
        )

    def _do_write_xml(self) -> None:
        ok, msg = configure_ds3_borderless_graphics_xml()
        self.feedback_lbl.configure(text=msg, fg=OK if ok else MISS)
        self._on_toast(msg, OK if ok else MISS)
        self.refresh_status()
        self._on_status_changed()

    def _do_toggle_now(self) -> None:
        ok, msg = toggle_ds3_borderless()
        self.feedback_lbl.configure(text=msg, fg=OK if ok else GOLD)
        self._on_toast(msg, OK if ok else GOLD)
        self.refresh_status()
        self._on_status_changed()

"""Unified Dark-Gold Desktop & In-Game Overlay Application for DS3 Achievement Toolbox."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
import tkinter as tk
from typing import Callable, Dict, List, Optional, Tuple

from .. import __version__
from ..drop.locate import launch_local_ds3, resolve_ds3_game_exe
from ..guide.localize import ng_short, report_ng_label
from ..guide.tracker import AchievementStatus, GuideReport, build_report
from ..i18n import current_preference, ensure_initialized, set_preference, t
from ..paths import app_icon_path
from .drop_view import DropView
from .guide_view import GuideView
from .mini_hud import MiniHudWindow
from .overlay_view import OverlayView
from .overview_view import OverviewView
from .theme import (
    BADGE_PIN_BG,
    BG_CARD,
    BG_CARD_ACTIVE,
    BG_CARD_HOVER,
    BG_DEEP,
    BG_PANEL,
    BORDER,
    BORDER_GOLD,
    EMBER,
    FONT_BODY,
    FONT_BODY_BOLD,
    FONT_FAMILY,
    FONT_SMALL,
    FONT_SMALL_BOLD,
    FONT_TITLE,
    GOLD,
    GOLD_BRIGHT,
    GOLD_DIM,
    MISS,
    MISS_BG,
    OK,
    OK_BORDER,
    TEXT,
    TEXT_MUTED,
    TEXT_SUB,
    WINDOW_ALPHAS,
    display_name,
)
from .widgets import PillButton, ScrollArea, bind_window_drag
from .win32_overlay import (
    DWMWCP_ROUND,
    VK_F5,
    VK_F6,
    VK_F7,
    VK_F8,
    VK_F9,
    VK_F10,
    activate_window,
    apply_dwm_modern_style,
    apply_overlay_exstyle,
    enable_dpi_awareness,
    get_ds3_window_status,
    get_monitor_bounds,
    get_root_hwnd,
    is_key_down,
)

NAV_TABS: Tuple[Tuple[str, str, Optional[str]], ...] = (
    ("overview", "tk.nav_overview", None),
    ("guide", "tk.nav_guide", None),
    ("drop", "tk.nav_drop", "tk.offline"),
    ("overlay", "tk.nav_overlay", None),
)
LANG_CYCLE = ("system", "zh-CN", "ja", "en")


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


class ToolboxApp:
    """Unified DS3 Achievement Toolbox: Overview, Guide, Offline Drop Helper, Overlay Config & Mini HUD."""

    def __init__(
        self,
        *,
        start_mini: bool = False,
        initial_tab: str = "overview",
        prefilled_data0: Optional[Path] = None,
    ) -> None:
        enable_dpi_awareness()
        ensure_initialized()
        self.root = tk.Tk()
        self.root.title(t("app.window_title"))
        apply_window_icon(self.root)
        self.root.configure(bg=BORDER_GOLD)
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)

        try:
            self._dpi = max(1.0, float(self.root.tk.call("tk", "scaling")) / 1.3333333)
        except Exception:
            self._dpi = 1.0

        # Core state
        self.report: Optional[GuideReport] = None
        self.slot_index: Optional[int] = None
        self.pinned_ach_id: Optional[str] = None
        self.active_tab: str = initial_tab if initial_tab in {t[0] for t in NAV_TABS} else "overview"

        self.mode: str = "mini" if start_mini else "drawer"  # drawer | mini | hidden
        self._last_visible_mode: str = self.mode
        self.dock_side: str = "right"
        self.alpha_index: int = 0
        self.topmost: bool = True

        self._save_mtime = 0.0
        self._steam_mtime = 0.0
        self._poll_tick = 0
        self._f5_down = False
        self._f6_down = False
        self._f7_down = False
        self._f8_down = False
        self._f9_down = False
        self._f10_down = False
        self._resize_origin = (0, 0, 0, 0)
        self._toast_after_id: Optional[str] = None
        self._prefilled_data0 = prefilled_data0

        self._nav_items: Dict[str, Tuple[tk.Frame, tk.Label, tk.Frame]] = {}
        self._views: Dict[str, tk.Frame] = {}

        # Build Mini HUD + UI shell
        self.mini_hud = MiniHudWindow(
            self.root,
            px=self._px,
            on_expand=lambda: self.switch_mode("drawer"),
            on_cycle_pinned=self._cycle_pinned,
        )
        self._build_shell(prefilled_data0=prefilled_data0)

        # Position windows cleanly
        self._position_drawer()
        self.mini_hud.position()

        # Global wheel & shortcuts
        self.root.bind_all("<MouseWheel>", self._on_mouse_wheel)
        self.root.bind("<Escape>", lambda _e: self.switch_mode("mini"))

        # Initial data load & render
        self.switch_tab(self.active_tab)
        self.refresh()
        self.root.update_idletasks()
        self._apply_window_styles()
        self.switch_mode(self.mode, force=True)

        self.root.after(80, self._poll)

    def _px(self, logical: int) -> int:
        return max(1, int(round(logical * self._dpi)))

    # ── Main Window Shell ───────────────────────────────────────────────────
    def _build_shell(self, *, prefilled_data0: Optional[Path]) -> None:
        self.shell = tk.Frame(self.root, bg=BG_DEEP, bd=0, highlightthickness=0)
        self.shell.pack(fill="both", expand=True, padx=1, pady=1)

        # Top golden hairline
        tk.Frame(self.shell, bg=GOLD_DIM, height=2).pack(fill="x")

        # ── Draggable Header Bar ────────────────────────────────────────────
        header = tk.Frame(self.shell, bg=BG_PANEL, height=self._px(46))
        header.pack(fill="x")
        header.pack_propagate(False)
        bind_window_drag(header, self.root)

        brand = tk.Frame(header, bg=BG_PANEL)
        brand.pack(side="left", padx=(14, 8), fill="y")
        bind_window_drag(brand, self.root)

        dot = tk.Label(brand, text="◆", bg=BG_PANEL, fg=EMBER, font=(FONT_FAMILY, 11, "bold"))
        dot.pack(side="left", padx=(0, 6))
        bind_window_drag(dot, self.root)

        title = tk.Label(brand, text=t("app.title"), bg=BG_PANEL, fg=GOLD_BRIGHT, font=FONT_TITLE)
        title.pack(side="left")
        bind_window_drag(title, self.root)

        ver = tk.Label(brand, text=f"v{__version__}", bg=BG_PANEL, fg=TEXT_MUTED, font=FONT_SMALL)
        ver.pack(side="left", padx=(6, 0), pady=(2, 0))
        bind_window_drag(ver, self.root)

        # Character dropdown button
        self.char_btn = PillButton(
            header,
            t("tk.loading_chars"),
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
        self.char_btn.pack(side="left", padx=(8, 4), pady=9)

        # Right-side controls
        actions = tk.Frame(header, bg=BG_PANEL)
        actions.pack(side="right", padx=(4, 10), pady=9)

        self.ds3_status_btn = PillButton(
            actions,
            t("tk.fullscreen"),
            lambda: self.switch_tab("overlay"),
            padx=8,
            pady=3,
        )
        self.ds3_status_btn.pack(side="left", padx=2)

        self.topmost_btn = PillButton(
            actions,
            t("tk.topmost"),
            self._toggle_topmost,
            bg=BADGE_PIN_BG,
            fg=GOLD_BRIGHT,
            border=BORDER_GOLD,
            padx=7,
            pady=3,
        )
        self.topmost_btn.pack(side="left", padx=2)

        self.alpha_btn = PillButton(
            actions,
            f"{int(WINDOW_ALPHAS[self.alpha_index] * 100)}%",
            self._cycle_alpha,
            padx=7,
            pady=3,
        )
        self.alpha_btn.pack(side="left", padx=2)

        self.dock_btn = PillButton(
            actions,
            t("tk.dock_left"),
            self._toggle_dock_side,
            padx=7,
            pady=3,
        )
        self.dock_btn.pack(side="left", padx=2)

        PillButton(
            actions,
            t("tk.refresh"),
            lambda: self.refresh(user_initiated=True),
            padx=7,
            pady=3,
        ).pack(side="left", padx=2)

        PillButton(
            actions,
            t("tk.mini"),
            lambda: self.switch_mode("mini"),
            bg=BADGE_PIN_BG,
            hover_bg="#3d2f1b",
            fg=GOLD_BRIGHT,
            hover_fg="#fff2d0",
            border=BORDER_GOLD,
            padx=9,
            pady=3,
        ).pack(side="left", padx=(4, 2))

        PillButton(
            actions,
            t("tk.lang"),
            self._cycle_language,
            padx=7,
            pady=3,
        ).pack(side="left", padx=2)

        PillButton(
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

        # ── Primary Navigation Bar ──────────────────────────────────────────
        nav = tk.Frame(self.shell, bg=BG_PANEL, height=self._px(38))
        nav.pack(fill="x")
        nav.pack_propagate(False)

        nav_left = tk.Frame(nav, bg=BG_PANEL)
        nav_left.pack(side="left", fill="y", padx=(14, 0))

        for key, label_key, badge_key in NAV_TABS:
            tab_wrap = tk.Frame(nav_left, bg=BG_PANEL, cursor="hand2")
            tab_wrap.pack(side="left", fill="y", padx=(0, 6))

            inner = tk.Frame(tab_wrap, bg=BG_PANEL)
            inner.pack(fill="both", expand=True, padx=10)

            lbl = tk.Label(inner, text=t(label_key), bg=BG_PANEL, fg=TEXT_SUB, font=FONT_BODY_BOLD)
            lbl.pack(side="left", pady=(7, 5))

            if badge_key:
                b = tk.Label(
                    inner,
                    text=t(badge_key),
                    bg=MISS_BG,
                    fg=MISS,
                    font=(FONT_FAMILY, 7, "bold"),
                    padx=4,
                    pady=0,
                )
                b.pack(side="left", padx=(5, 0), pady=(7, 5))
                b.bind("<Button-1>", lambda _e, k=key: self.switch_tab(k))

            underline = tk.Frame(tab_wrap, bg=BG_PANEL, height=2)
            underline.pack(fill="x", side="bottom")

            for w in (tab_wrap, inner, lbl, underline):
                w.bind("<Button-1>", lambda _e, k=key: self.switch_tab(k))

            self._nav_items[key] = (tab_wrap, lbl, underline)

        # Right side of nav: live achievement pill
        self.nav_summary_lbl = tk.Label(
            nav,
            text=t("tk.steam_progress0"),
            bg=BG_PANEL,
            fg=GOLD,
            font=FONT_SMALL_BOLD,
        )
        self.nav_summary_lbl.pack(side="right", padx=14)

        tk.Frame(self.shell, bg=BORDER, height=1).pack(fill="x")

        # ── View Container ──────────────────────────────────────────────────
        self.view_host = tk.Frame(self.shell, bg=BG_DEEP)
        self.view_host.pack(fill="both", expand=True)

        self.overview_view = OverviewView(
            self.view_host,
            px=self._px,
            on_open_achievement=self._open_achievement_in_guide,
            on_open_guide=lambda: self.switch_tab("guide"),
            on_open_drop=self._open_drop_with_covenants,
            on_open_overlay=lambda: self.switch_tab("overlay"),
            on_switch_mini=lambda: self.switch_mode("mini"),
            on_refresh=lambda: self.refresh(user_initiated=True),
            on_launch_game=self._launch_game,
            game_detected=lambda: resolve_ds3_game_exe() is not None,
        )
        self.guide_view = GuideView(
            self.view_host,
            px=self._px,
            on_toggle_pin=self._toggle_pin,
            get_resolved_pinned_id=self._resolved_pinned_id,
            get_explicit_pinned_id=lambda: self.pinned_ach_id,
            on_jump_to_drop=self._open_drop_with_covenants,
        )
        self.drop_view = DropView(
            self.view_host,
            px=self._px,
            on_toast=self._toast,
            run_modal=self._run_modal,
            prefilled_data0=prefilled_data0,
        )
        self.overlay_view = OverlayView(
            self.view_host,
            px=self._px,
            on_toast=self._toast,
            on_status_changed=self._update_ds3_button_state,
            on_toggle_topmost=self._toggle_topmost,
            on_cycle_alpha=self._cycle_alpha,
            on_toggle_dock=self._toggle_dock_side,
            on_switch_mini=lambda: self.switch_mode("mini"),
            get_prefs_summary=self._get_prefs_summary,
        )

        self._views = {
            "overview": self.overview_view,
            "guide": self.guide_view,
            "drop": self.drop_view,
            "overlay": self.overlay_view,
        }

        # ── Footer Bar + Resize Grip ────────────────────────────────────────
        tk.Frame(self.shell, bg=BORDER, height=1).pack(fill="x")
        footer = tk.Frame(self.shell, bg=BG_PANEL, height=self._px(28))
        footer.pack(fill="x")
        footer.pack_propagate(False)

        self.status_lbl = tk.Label(
            footer,
            text=t("tk.readonly_sync"),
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
            text=t("tk.hotkeys"),
            bg=BG_PANEL,
            fg=TEXT_MUTED,
            font=FONT_SMALL,
        ).pack(side="right", padx=(0, 8))

    # ── Navigation & Cross-View Workflows ───────────────────────────────────
    def switch_tab(self, tab_key: str) -> None:
        if tab_key not in self._views:
            return
        self.active_tab = tab_key
        for k, view in self._views.items():
            if k == tab_key:
                view.pack(fill="both", expand=True)
            else:
                view.pack_forget()

        for k, (_wrap, lbl, underline) in self._nav_items.items():
            active = k == tab_key
            lbl.configure(fg=GOLD_BRIGHT if active else TEXT_SUB)
            underline.configure(bg=EMBER if active else BG_PANEL)

        if tab_key == "overlay":
            self.overlay_view.refresh_status()

    def _open_achievement_in_guide(self, ach_id: str) -> None:
        self.switch_tab("guide")
        self.guide_view.jump_to_achievement(ach_id)

    def _open_drop_with_covenants(self, keys: Optional[List[str]]) -> None:
        self.switch_tab("drop")
        if keys:
            self.drop_view.apply_covenant_selection(keys)

    def _run_modal(self, fn: Callable[[], object]) -> object:
        """Run a native Tk modal dialog without topmost z-order hiding it."""
        was_topmost = self.topmost
        if was_topmost:
            try:
                self.root.attributes("-topmost", False)
            except Exception:
                pass
        try:
            return fn()
        finally:
            if was_topmost:
                try:
                    self.root.attributes("-topmost", True)
                except Exception:
                    pass
            self.root.lift()

    # ── Positioning & Win32 Styling ─────────────────────────────────────────
    def _position_drawer(self) -> None:
        _, work = get_monitor_bounds()
        wl, wt, wr, wb = work
        ww, wh = wr - wl, wb - wt
        self.root.update_idletasks()
        target_w = self._px(960)
        width = min(int(ww * 0.62), max(self._px(840), target_w))
        height = min(int(wh * 0.88), max(self._px(660), int(wh * 0.82)))
        margin = self._px(16)
        x = (wr - width - margin) if self.dock_side == "right" else (wl + margin)
        y = wt + max(margin, (wh - height) // 2)
        self.root.geometry(f"{width}x{height}+{x}+{y}")

    def _apply_window_styles(self) -> None:
        drawer_hwnd = get_root_hwnd(self.root)
        apply_dwm_modern_style(drawer_hwnd, corner=DWMWCP_ROUND, border_hex=BORDER_GOLD)
        apply_overlay_exstyle(
            drawer_hwnd,
            click_through=False,
            no_activate=False,
            tool_window=False,
            topmost=self.topmost,
        )
        self.root.attributes("-topmost", self.topmost)
        self.root.attributes("-alpha", WINDOW_ALPHAS[self.alpha_index])
        self.mini_hud.apply_styles()

    def switch_mode(self, target: str, *, force: bool = False) -> None:
        if target == self.mode and not force:
            return
        if target in ("drawer", "mini"):
            self._last_visible_mode = target
        self.mode = target

        if target == "drawer":
            self.mini_hud.hide()
            self.root.deiconify()
            self.root.attributes("-topmost", self.topmost)
            self.root.update_idletasks()
            self._apply_window_styles()
            self.root.lift()
            self.root.focus_force()
            activate_window(get_root_hwnd(self.root))
        elif target == "mini":
            self.root.withdraw()
            self._render_mini()
            self.mini_hud.show()
        else:
            self.root.withdraw()
            self.mini_hud.hide()

    def _toggle_mini_lock(self) -> None:
        self.mini_hud.click_through = not self.mini_hud.click_through
        self._render_mini()
        if self.mode == "mini":
            self.mini_hud.win.update_idletasks()
            self.mini_hud.position()
            self.mini_hud.apply_styles()
        else:
            state = t("tk.mini_locked") if self.mini_hud.click_through else t("tk.mini_unlocked")
            self._toast(t("tk.mini_switched", state=state), GOLD_BRIGHT)
        if self.active_tab == "overlay":
            self.overlay_view.refresh_status()

    def _toggle_hide(self) -> None:
        if self.mode == "hidden":
            self.switch_mode(self._last_visible_mode or "mini")
        else:
            self.switch_mode("hidden")

    # ── Header Controls ─────────────────────────────────────────────────────
    def _toggle_topmost(self) -> None:
        self.topmost = not self.topmost
        self.root.attributes("-topmost", self.topmost)
        apply_overlay_exstyle(
            get_root_hwnd(self.root),
            click_through=False,
            no_activate=False,
            tool_window=False,
            topmost=self.topmost,
        )
        if self.topmost:
            self.topmost_btn.set_palette(bg=BADGE_PIN_BG, fg=GOLD_BRIGHT, border=BORDER_GOLD)
            self._toast(t("tk.topmost_on"), GOLD_BRIGHT)
        else:
            self.topmost_btn.set_palette(bg=BG_CARD, fg=TEXT_SUB, border=BORDER)
            self._toast(t("tk.topmost_off"), TEXT_SUB)

    def _cycle_alpha(self) -> None:
        self.alpha_index = (self.alpha_index + 1) % len(WINDOW_ALPHAS)
        alpha = WINDOW_ALPHAS[self.alpha_index]
        self.root.attributes("-alpha", alpha)
        self.alpha_btn.configure(text=f"{int(alpha * 100)}%")

    def _toggle_dock_side(self) -> None:
        self.dock_side = "left" if self.dock_side == "right" else "right"
        self.dock_btn.configure(text=t("tk.dock_right") if self.dock_side == "left" else t("tk.dock_left"))
        self._position_drawer()

    def _get_prefs_summary(self) -> dict:
        return {
            "topmost": self.topmost,
            "alpha": WINDOW_ALPHAS[self.alpha_index],
            "dock_side": self.dock_side,
            "mini_click_through": self.mini_hud.click_through,
        }

    def _update_ds3_button_state(self) -> str:
        status, _ = get_ds3_window_status()
        if status == "borderless":
            self.ds3_status_btn.configure(text=t("tk.filled"))
            self.ds3_status_btn.set_palette(fg=OK, border=OK_BORDER)
        elif status == "exclusive_fullscreen":
            self.ds3_status_btn.configure(text=t("tk.fullscreen_block"))
            self.ds3_status_btn.set_palette(fg=MISS, border=MISS)
        elif status == "windowed":
            self.ds3_status_btn.configure(text=t("tk.windowed"))
            self.ds3_status_btn.set_palette(fg=GOLD_BRIGHT, border=BORDER_GOLD)
        else:
            self.ds3_status_btn.configure(text=t("tk.overlay_setup"))
            self.ds3_status_btn.set_palette(fg=TEXT_SUB, border=BORDER)
        return status

    def _open_character_menu(self) -> None:
        if not self.report or not self.report.characters:
            self._toast(t("tk.no_char"), MISS)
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
            ng = ng_short(c.ng_cycle)
            if c.cleared_current_cycle:
                ng = t("ng.cleared", base=ng)
            mark = "✓ " if self.report.character and c.index == self.report.character.index else "   "
            label = f"{mark}{c.index + 1}. {c.name or t('tk.unnamed')}  Lv{c.level} · {ng}"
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

    # ── Resize & Mouse Wheel ────────────────────────────────────────────────
    def _on_resize_start(self, e: tk.Event) -> None:  # type: ignore[type-arg]
        self._resize_origin = (e.x_root, e.y_root, self.root.winfo_width(), self.root.winfo_height())

    def _on_resize_drag(self, e: tk.Event) -> None:  # type: ignore[type-arg]
        ox, oy, ow, oh = self._resize_origin
        nw = max(self._px(780), ow + (e.x_root - ox))
        nh = max(self._px(540), oh + (e.y_root - oy))
        self.root.geometry(f"{nw}x{nh}")

    def _on_mouse_wheel(self, event: tk.Event) -> None:  # type: ignore[type-arg]
        if self.mode != "drawer":
            return
        x, y = self.root.winfo_pointerxy()
        target = self.root.winfo_containing(x, y)
        # Let native scrollable Text widgets (e.g. drop report console) handle their own wheel
        if isinstance(target, tk.Text):
            return
        delta = -1 if event.delta > 0 else 1
        cur = target
        while cur is not None:
            if isinstance(cur, ScrollArea):
                cur.scroll_units(delta * 2)
                return
            cur = getattr(cur, "master", None)

    # ── Pinning & Mini HUD Sync ─────────────────────────────────────────────
    def _find_status(self, ach_id: str) -> Optional[AchievementStatus]:
        if not self.report:
            return None
        return next((item for item in self.report.achievements if item.definition.ach_id == ach_id), None)

    def _resolved_pinned_id(self) -> Optional[str]:
        if not self.report:
            return None
        if self.pinned_ach_id and self._find_status(self.pinned_ach_id):
            return self.pinned_ach_id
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

    def _toggle_pin(self, ach_id: str) -> None:
        self.pinned_ach_id = None if self.pinned_ach_id == ach_id else ach_id
        self.guide_view.refresh_pin_markers()
        self._render_mini()
        if self.pinned_ach_id:
            st = self._find_status(self.pinned_ach_id)
            if st:
                self._toast(t("tk.pinned", name=display_name(st)), GOLD_BRIGHT)
        else:
            self._toast(t("tk.unpinned"), TEXT_SUB)

    def _cycle_pinned(self, step: int) -> None:
        if not self.report:
            return
        candidates = [
            st.definition.ach_id
            for st in self.report.achievements
            if not st.unlocked
        ]
        if not candidates:
            candidates = [st.definition.ach_id for st in self.report.achievements]
        cur = self._resolved_pinned_id()
        idx = candidates.index(cur) if cur in candidates else 0
        self.pinned_ach_id = candidates[(idx + step) % len(candidates)]
        self.guide_view.refresh_pin_markers()
        self._render_mini()
        if self.mode == "mini":
            self.mini_hud.position()

    def _render_mini(self) -> None:
        pinned_id = self._resolved_pinned_id()
        st = self._find_status(pinned_id) if pinned_id else None
        self.mini_hud.render(self.report, st)

    # ── Status Toast & Data Sync ────────────────────────────────────────────
    def _toast(self, message: str, color: str = TEXT_SUB, duration_ms: int = 4400) -> None:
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
            self.status_lbl.configure(text=t("tk.syncing"), fg=TEXT_MUTED)
            return
        if not self.report.save_path:
            self.status_lbl.configure(text=t("tk.no_save"), fg=MISS)
        elif not self.report.steam_available:
            self.status_lbl.configure(text=t("tk.steam_unavailable", error=self.report.steam_error), fg=GOLD)
        else:
            stamp = datetime.now().strftime("%H:%M:%S")
            self.status_lbl.configure(text=t("tk.sync_ok", stamp=stamp), fg=TEXT_MUTED)

    def refresh(self, *, user_initiated: bool = False) -> None:
        self.report = build_report(slot_index=self.slot_index)
        if self.report.save_path and self.report.save_path.is_file():
            self._save_mtime = self.report.save_path.stat().st_mtime
        if self.report.steam_stats_path and self.report.steam_stats_path.is_file():
            self._steam_mtime = self.report.steam_stats_path.stat().st_mtime

        if self.report.character:
            self.slot_index = self.report.character.index
            c = self.report.character
            self.char_btn.configure(text=t("tk.char_btn", name=c.name or t("tk.unnamed"), level=c.level, ng=report_ng_label(self.report)))
        else:
            self.char_btn.configure(text=t("tk.no_save_short"))

        pct = int(round((self.report.unlocked_count / max(1, self.report.total_count)) * 100))
        self.nav_summary_lbl.configure(text=t("tk.steam_progress", unlocked=self.report.unlocked_count, total=self.report.total_count, pct=pct))

        ds3_status = self._update_ds3_button_state()
        self.overview_view.update_data(self.report, ds3_status)
        self.guide_view.update_data(self.report)
        self.drop_view.update_data(self.report)
        if self.active_tab == "overlay":
            self.overlay_view.refresh_status()

        self._render_mini()
        if self.mode == "mini":
            self.mini_hud.position()

        if user_initiated:
            self._toast(t("tk.rescanned"), OK)
        else:
            self._restore_status_line()

    def _launch_game(self) -> None:
        ok, _exe, reason = launch_local_ds3()
        if not ok:
            message = t("api.game_not_found") if reason == "missing" else t("api.game_launch_fail", error=reason)
            self._toast(message, MISS)
            return
        self._toast(t("api.game_launched"), OK)

    # ── Global Hotkeys & File Watcher ───────────────────────────────────────
    def _poll(self) -> None:
        f5 = is_key_down(VK_F5)
        if f5 and not self._f5_down:
            self.refresh(user_initiated=True)
        self._f5_down = f5

        f6 = is_key_down(VK_F6)
        if f6 and not self._f6_down:
            self._cycle_pinned(-1)
        self._f6_down = f6

        f7 = is_key_down(VK_F7)
        if f7 and not self._f7_down:
            self._cycle_pinned(1)
        self._f7_down = f7

        f8 = is_key_down(VK_F8)
        if f8 and not self._f8_down:
            self.switch_mode("mini" if self.mode == "drawer" else "drawer")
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
                self._toast(t("tk.auto_refresh"), OK)

            self._update_ds3_button_state()
            if self.mode == "mini":
                self.mini_hud.keep_topmost()

        self.root.after(80, self._poll)

    def _cycle_language(self) -> None:
        pref = current_preference()
        idx = LANG_CYCLE.index(pref) if pref in LANG_CYCLE else 0
        set_preference(LANG_CYCLE[(idx + 1) % len(LANG_CYCLE)])
        tab = self.active_tab
        self.shell.destroy()
        self._nav_items.clear()
        self.root.title(t("app.window_title"))
        self._build_shell(prefilled_data0=self._prefilled_data0)
        self.switch_tab(tab)
        self.refresh()
        self._toast(t("tk.lang_switched"), GOLD_BRIGHT)

    def _quit(self) -> None:
        self.mini_hud.destroy()
        self.root.destroy()

    def run(self) -> None:
        self.root.mainloop()


def run_toolbox(
    *,
    start_mini: bool = False,
    initial_tab: str = "overview",
    prefilled_data0: Optional[Path] = None,
    legacy_tk: bool = False,
) -> None:
    if not legacy_tk:
        try:
            import webview  # noqa: F401
            from .webview_app import WebViewToolboxApp

            WebViewToolboxApp(
                start_mini=start_mini,
                initial_tab=initial_tab,
                prefilled_data0=prefilled_data0,
            ).run()
            return
        except Exception:
            # Fallback to the built-in Tkinter UI only if WebView2 / pywebview is unavailable.
            pass

    ToolboxApp(
        start_mini=start_mini,
        initial_tab=initial_tab,
        prefilled_data0=prefilled_data0,
    ).run()

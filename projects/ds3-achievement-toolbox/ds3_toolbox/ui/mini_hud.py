"""Click-through Mini HUD window synced with the DS3 Achievement Toolbox."""

from __future__ import annotations

import tkinter as tk
from typing import Callable, Optional, Tuple

from ..guide.localize import collectible_how, collectible_name, status_hint
from ..guide.tracker import AchievementStatus, GuideReport
from ..i18n import t
from .theme import (
    BADGE_NG_BG,
    BADGE_PIN_BG,
    BG_CARD,
    BG_DEEP,
    BG_PANEL,
    BORDER_GOLD,
    BORDER_SUBTLE,
    EMBER,
    FONT_BODY_BOLD,
    FONT_SMALL,
    FONT_SMALL_BOLD,
    GOLD,
    GOLD_BRIGHT,
    GOLD_DIM,
    MINI_LOGICAL_WIDTH,
    OK,
    OK_BG,
    TEXT,
    TEXT_MUTED,
    TEXT_SUB,
    display_name,
    ng_badge_text,
    truncate,
)
from .widgets import PillButton, ProgressBar, bind_window_drag, clear_children
from .win32_overlay import (
    DWMWCP_ROUNDSMALL,
    apply_dwm_modern_style,
    apply_overlay_exstyle,
    ensure_topmost_noactivate,
    get_monitor_bounds,
    get_root_hwnd,
)


class MiniHudWindow:
    """Compact click-through top-right HUD for tracking the active achievement in-game."""

    def __init__(
        self,
        root: tk.Tk,
        *,
        px: Callable[[int], int],
        on_expand: Callable[[], None],
        on_cycle_pinned: Callable[[int], None],
    ) -> None:
        self._px = px
        self._on_expand = on_expand
        self._on_cycle_pinned = on_cycle_pinned
        self.click_through: bool = True
        self._pos: Optional[Tuple[int, int]] = None
        self._width = px(MINI_LOGICAL_WIDTH)

        self.win = tk.Toplevel(root)
        self.win.title(t("hud.window"))
        self.win.configure(bg=BORDER_GOLD)
        self.win.overrideredirect(True)
        self.win.attributes("-topmost", True)

        self.shell = tk.Frame(self.win, bg=BG_DEEP, bd=0, highlightthickness=0)
        self.shell.pack(fill="both", expand=True, padx=1, pady=1)

        tk.Frame(self.shell, bg=GOLD_DIM, height=2).pack(fill="x")

        m_head = tk.Frame(self.shell, bg=BG_PANEL)
        m_head.pack(fill="x", padx=10, pady=(7, 5))
        self._bind_drag(m_head)

        dot = tk.Label(m_head, text="◆", bg=BG_PANEL, fg=EMBER, font=FONT_SMALL_BOLD)
        dot.pack(side="left")
        self._bind_drag(dot)

        self.title_lbl = tk.Label(m_head, text=t("hud.title"), bg=BG_PANEL, fg=GOLD_BRIGHT, font=FONT_SMALL_BOLD)
        self.title_lbl.pack(side="left", padx=(5, 6))
        self._bind_drag(self.title_lbl)

        self.total_lbl = tk.Label(m_head, text="0/43", bg=BG_PANEL, fg=TEXT, font=FONT_SMALL_BOLD)
        self.total_lbl.pack(side="left")
        self._bind_drag(self.total_lbl)

        self.lock_badge = tk.Label(
            m_head,
            text=t("hud.locked"),
            bg=BG_CARD,
            fg=GOLD,
            font=FONT_SMALL,
            padx=6,
            pady=1,
        )
        self.lock_badge.pack(side="right")

        # Interactive bar shown only when unlocked (F9)
        self.ctrl_row = tk.Frame(self.shell, bg=BG_PANEL)
        self.prev_btn = PillButton(self.ctrl_row, t("hud.prev"), lambda: self._on_cycle_pinned(-1), padx=6, pady=2)
        self.prev_btn.pack(side="left", padx=(0, 3))
        self.next_btn = PillButton(self.ctrl_row, t("hud.next"), lambda: self._on_cycle_pinned(1), padx=6, pady=2)
        self.next_btn.pack(side="left", padx=3)
        self.expand_btn = PillButton(
            self.ctrl_row,
            t("hud.expand"),
            self._on_expand,
            bg=BADGE_PIN_BG,
            fg=GOLD_BRIGHT,
            border=BORDER_GOLD,
            padx=7,
            pady=2,
        )
        self.expand_btn.pack(side="right")

        self.bar = ProgressBar(self.shell, height=4, bg=BG_DEEP, fill_color=EMBER, done_color=OK)
        self.bar.pack(fill="x", padx=10, pady=(0, 6))

        self.body = tk.Frame(self.shell, bg=BG_DEEP)
        self.body.pack(fill="both", expand=True, padx=10, pady=(0, 6))
        self._bind_drag(self.body)

        tk.Frame(self.shell, bg=BORDER_SUBTLE, height=1).pack(fill="x", padx=10)
        self.foot = tk.Label(
            self.shell,
            text=t("hud.hotkeys"),
            bg=BG_DEEP,
            fg=TEXT_MUTED,
            font=FONT_SMALL,
            anchor="w",
            justify="left",
            wraplength=self._width - self._px(24),
        )
        self.foot.pack(fill="x", padx=10, pady=(4, 6))
        self._bind_drag(self.foot)

    def _bind_drag(self, widget: tk.Misc) -> None:
        bind_window_drag(
            widget,
            self.win,
            can_drag=lambda: not self.click_through,
            on_moved=self._record_pos,
        )

    def _record_pos(self) -> None:
        self._pos = (self.win.winfo_x(), self.win.winfo_y())

    def position(self, dock_side: str = "right") -> None:
        self.win.update_idletasks()
        mw = max(self._width, self.shell.winfo_reqwidth() + 4)
        req_h = max(self._px(136), self.win.winfo_reqheight())
        if self._pos is not None:
            x, y = self._pos
        else:
            _, work = get_monitor_bounds()
            wl, wt, wr, _ = work
            margin = self._px(16)
            if dock_side == "left":
                x = wl + margin
            else:
                x = max(wl + margin, wr - mw - margin)
            y = wt + margin
        self.win.geometry(f"{mw}x{req_h}+{x}+{y}")
        # Tk geometry is applied lazily; flush before Win32 style changes so the
        # overlay is not left at the default top-left origin.
        self.win.update_idletasks()

    def apply_styles(self) -> None:
        self.win.update_idletasks()
        placed = (self.win.winfo_x(), self.win.winfo_y())
        hwnd = get_root_hwnd(self.win)
        apply_dwm_modern_style(hwnd, corner=DWMWCP_ROUNDSMALL, border_hex=BORDER_GOLD)
        apply_overlay_exstyle(
            hwnd,
            click_through=self.click_through,
            no_activate=self.click_through,
            tool_window=True,
        )
        self.win.attributes("-alpha", 0.80 if self.click_through else 0.93)
        if self.win.winfo_viewable() and (self.win.winfo_x(), self.win.winfo_y()) != placed:
            self.win.geometry(f"+{placed[0]}+{placed[1]}")
            self.win.update_idletasks()

    def keep_topmost(self) -> None:
        ensure_topmost_noactivate(get_root_hwnd(self.win))

    def show(self) -> None:
        self.win.deiconify()
        self.win.attributes("-topmost", True)
        self.win.update_idletasks()
        self.position()
        self.apply_styles()

    def hide(self) -> None:
        self.win.withdraw()

    def destroy(self) -> None:
        try:
            self.win.destroy()
        except Exception:
            pass

    def render(self, report: Optional[GuideReport], status: Optional[AchievementStatus]) -> None:
        clear_children(self.body)
        self.win.title(t("hud.window"))
        self.title_lbl.configure(text=t("hud.title"))
        self.foot.configure(text=t("hud.hotkeys"))
        self.prev_btn.configure(text=t("hud.prev"))
        self.next_btn.configure(text=t("hud.next"))
        self.expand_btn.configure(text=t("hud.expand"))

        if self.click_through:
            self.lock_badge.configure(text=t("hud.locked"), bg=BG_CARD, fg=GOLD)
            self.ctrl_row.pack_forget()
        else:
            self.lock_badge.configure(text=t("hud.unlocked"), bg=BADGE_PIN_BG, fg=OK)
            self.ctrl_row.pack(fill="x", padx=10, pady=(0, 6), before=self.bar)

        if not report:
            tk.Label(self.body, text=t("hud.loading"), bg=BG_DEEP, fg=TEXT_MUTED, font=FONT_SMALL).pack(anchor="w")
            return

        self.total_lbl.configure(text=f"{report.unlocked_count}/{report.total_count}")
        self.bar.set_progress(report.unlocked_count, report.total_count)

        if not status:
            return

        head = tk.Frame(self.body, bg=BG_DEEP)
        head.pack(fill="x", pady=(0, 4))
        self._bind_drag(head)

        t_lbl = tk.Label(head, text=display_name(status), bg=BG_DEEP, fg=GOLD_BRIGHT, font=FONT_BODY_BOLD)
        t_lbl.pack(side="left")
        self._bind_drag(t_lbl)

        prog_text = f"{status.owned_count}/{status.total_count}" if status.total_count else (t("status.unlocked") if status.unlocked else t("status.locked"))
        p_lbl = tk.Label(
            head,
            text=prog_text,
            bg=OK_BG if (status.unlocked and not status.missing) else BADGE_NG_BG,
            fg=OK if (status.unlocked and not status.missing) else GOLD,
            font=FONT_SMALL_BOLD,
            padx=6,
            pady=1,
        )
        p_lbl.pack(side="right")

        if status.missing:
            cur_ng = report.character.ng_cycle if report.character else 0
            ordered = sorted(status.missing, key=lambda r: (0 if r.item.ng_cycle <= cur_ng else 1, r.item.ng_cycle))
            max_items = 5
            for row in ordered[:max_items]:
                item_frame = tk.Frame(self.body, bg=BG_CARD, highlightthickness=1, highlightbackground=BORDER_SUBTLE)
                item_frame.pack(fill="x", pady=(0, 4))
                self._bind_drag(item_frame)

                top_r = tk.Frame(item_frame, bg=BG_CARD)
                top_r.pack(fill="x", padx=7, pady=(4, 1))
                self._bind_drag(top_r)

                n_lbl = tk.Label(top_r, text=f"· {collectible_name(row.item)}", bg=BG_CARD, fg=TEXT, font=FONT_SMALL_BOLD, anchor="w")
                n_lbl.pack(side="left")
                self._bind_drag(n_lbl)

                if row.item.ng_cycle > 0:
                    tk.Label(top_r, text=ng_badge_text(row.item.ng_cycle), bg=BADGE_NG_BG, fg=GOLD, font=FONT_SMALL, padx=4).pack(side="right")

                hint_lbl = tk.Label(
                    item_frame,
                    text=truncate(collectible_how(row.item), 40),
                    bg=BG_CARD,
                    fg=TEXT_MUTED,
                    font=FONT_SMALL,
                    anchor="w",
                    justify="left",
                    wraplength=self._width - self._px(38),
                )
                hint_lbl.pack(fill="x", padx=9, pady=(0, 4))
                self._bind_drag(hint_lbl)

            if len(ordered) > max_items:
                tk.Label(
                    self.body,
                    text=t("hud.more", n=len(ordered) - max_items),
                    bg=BG_DEEP,
                    fg=GOLD_DIM,
                    font=FONT_SMALL,
                    anchor="w",
                ).pack(fill="x", pady=(1, 0))
        else:
            msg = t("hud.collected") if status.unlocked else truncate(status_hint(status), 66)
            lbl = tk.Label(
                self.body,
                text=msg,
                bg=BG_CARD,
                fg=OK if status.unlocked else TEXT_SUB,
                font=FONT_SMALL,
                anchor="w",
                justify="left",
                wraplength=self._width - self._px(34),
                padx=8,
                pady=6,
            )
            lbl.pack(fill="x", pady=(0, 2))
            self._bind_drag(lbl)

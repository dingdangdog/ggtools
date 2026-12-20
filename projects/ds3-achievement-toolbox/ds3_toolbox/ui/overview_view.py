"""Overview Dashboard View: achievement progress, collectible strip, and smart next steps."""

from __future__ import annotations

import tkinter as tk
from typing import Callable, List, Optional, Tuple

from ..covenant_link import analyze_covenant_needs, recommended_covenant_keys
from ..drop.item_lot import COVENANT_ITEMS
from ..guide.tracker import AchievementStatus, CollectibleStatus, GuideReport
from .theme import (
    BADGE_NG_BG,
    BADGE_PIN_BG,
    BG_CARD,
    BG_CARD_HOVER,
    BG_DEEP,
    BG_PANEL,
    BORDER,
    BORDER_GOLD,
    BORDER_SUBTLE,
    COLLECTIBLE_CHIPS,
    EMBER,
    EMBER_BG,
    FONT_BODY,
    FONT_BODY_BOLD,
    FONT_DISPLAY,
    FONT_HERO,
    FONT_SECTION,
    FONT_SMALL,
    FONT_SMALL_BOLD,
    GOLD,
    GOLD_BRIGHT,
    GOLD_DIM,
    MISS,
    MISS_BG,
    MISS_BORDER,
    OK,
    OK_BG,
    OK_BORDER,
    TEXT,
    TEXT_MUTED,
    TEXT_SUB,
    display_name,
    ng_badge_text,
    truncate,
)
from .widgets import PillButton, ProgressBar, ScrollArea, bind_subtree_click, clear_children, make_badge


class OverviewView(tk.Frame):
    """Home dashboard centered around achievement detection, priorities, and helper shortcuts."""

    def __init__(
        self,
        parent: tk.Misc,
        *,
        px: Callable[[int], int],
        on_open_achievement: Callable[[str], None],
        on_open_guide: Callable[[], None],
        on_open_drop: Callable[[Optional[List[str]]], None],
        on_open_overlay: Callable[[], None],
        on_switch_mini: Callable[[], None],
        on_refresh: Callable[[], None],
    ) -> None:
        super().__init__(parent, bg=BG_DEEP, bd=0, highlightthickness=0)
        self._px = px
        self._on_open_achievement = on_open_achievement
        self._on_open_guide = on_open_guide
        self._on_open_drop = on_open_drop
        self._on_open_overlay = on_open_overlay
        self._on_switch_mini = on_switch_mini
        self._on_refresh = on_refresh

        self._report: Optional[GuideReport] = None
        self._ds3_status: str = "not_running"

        self.scroll = ScrollArea(self, bg=BG_DEEP)
        self.scroll.pack(fill="both", expand=True, padx=(12, 4), pady=8)

    def get_scroll_areas(self) -> List[ScrollArea]:
        return [self.scroll]

    def update_data(self, report: Optional[GuideReport], ds3_status: str) -> None:
        self._report = report
        self._ds3_status = ds3_status
        self._render()

    def _find_status(self, ach_id: str) -> Optional[AchievementStatus]:
        if not self._report:
            return None
        return next((a for a in self._report.achievements if a.definition.ach_id == ach_id), None)

    def _render(self) -> None:
        clear_children(self.scroll.inner)
        wrap = self.scroll.inner

        if not self._report:
            tk.Label(wrap, text="正在扫描存档与 Steam 成就缓存…", bg=BG_DEEP, fg=TEXT_MUTED, font=FONT_BODY, pady=48).pack()
            return

        report = self._report
        pct = int(round((report.unlocked_count / max(1, report.total_count)) * 100))
        remaining_ach = max(0, report.total_count - report.unlocked_count)

        # ── 1. Hero Summary Card ────────────────────────────────────────────
        hero = tk.Frame(wrap, bg=BG_CARD, highlightthickness=1, highlightbackground=BORDER_GOLD)
        hero.pack(fill="x", pady=(0, 12), padx=(0, 4))
        tk.Frame(hero, bg=EMBER if remaining_ach > 0 else OK, width=4).pack(side="left", fill="y")

        hero_body = tk.Frame(hero, bg=BG_CARD)
        hero_body.pack(side="left", fill="both", expand=True, padx=16, pady=14)

        top_row = tk.Frame(hero_body, bg=BG_CARD)
        top_row.pack(fill="x")

        left_stat = tk.Frame(top_row, bg=BG_CARD)
        left_stat.pack(side="left", fill="x", expand=True)

        num_row = tk.Frame(left_stat, bg=BG_CARD)
        num_row.pack(anchor="w")
        tk.Label(num_row, text=f"{report.unlocked_count}", bg=BG_CARD, fg=GOLD_BRIGHT, font=FONT_DISPLAY).pack(side="left")
        tk.Label(num_row, text=f" / {report.total_count} 项成就", bg=BG_CARD, fg=TEXT_SUB, font=FONT_HERO).pack(side="left", pady=(6, 0))
        make_badge(
            num_row,
            f"{pct}%",
            bg=OK_BG if remaining_ach == 0 else BADGE_PIN_BG,
            fg=OK if remaining_ach == 0 else GOLD_BRIGHT,
            border=OK_BORDER if remaining_ach == 0 else BORDER_GOLD,
        ).pack(side="left", padx=(10, 0), pady=(4, 0))

        if report.character:
            c = report.character
            meta_txt = f"当前角色：{c.name or '未命名'}  ·  Lv.{c.level}  ·  {report.ng_label_zh}"
            if remaining_ach > 0:
                meta_txt += f"  ·  距离「黑暗灵魂」还差 {remaining_ach} 项"
            else:
                meta_txt += "  ·  全成就已达成！"
        else:
            meta_txt = "未检测到本地存档 DS30000.sl2，当前仅展示 Steam 成就或目录。"
        tk.Label(left_stat, text=meta_txt, bg=BG_CARD, fg=TEXT_SUB, font=FONT_BODY, anchor="w").pack(fill="x", pady=(4, 0))

        btn_col = tk.Frame(top_row, bg=BG_CARD)
        btn_col.pack(side="right", anchor="ne")
        PillButton(
            btn_col,
            "进入成就指引 →",
            self._on_open_guide,
            bg=BADGE_PIN_BG,
            hover_bg="#3d2f1b",
            fg=GOLD_BRIGHT,
            hover_fg="#fff2d0",
            border=BORDER_GOLD,
            font=FONT_SMALL_BOLD,
            padx=12,
            pady=6,
        ).pack(side="left", padx=(0, 6))
        PillButton(
            btn_col,
            "迷你浮窗 F8",
            self._on_switch_mini,
            font=FONT_SMALL_BOLD,
            padx=10,
            pady=6,
        ).pack(side="left", padx=(0, 6))
        PillButton(
            btn_col,
            "刷新",
            self._on_refresh,
            font=FONT_SMALL_BOLD,
            padx=10,
            pady=6,
        ).pack(side="left")

        pbar = ProgressBar(hero_body, height=self._px(8), bg=BG_CARD, track_color="#2a231b", fill_color=EMBER, done_color=OK)
        pbar.pack(fill="x", pady=(12, 8))
        pbar.set_progress(report.unlocked_count, report.total_count)

        # Live sync pills
        sync_row = tk.Frame(hero_body, bg=BG_CARD)
        sync_row.pack(fill="x")
        save_ok = report.save_path is not None
        make_badge(
            sync_row,
            "✓ 只读存档已连接" if save_ok else "✕ 未找到存档",
            bg=OK_BG if save_ok else MISS_BG,
            fg=OK if save_ok else MISS,
            border=OK_BORDER if save_ok else MISS_BORDER,
        ).pack(side="left", padx=(0, 6))
        make_badge(
            sync_row,
            "✓ Steam 成就已同步" if report.steam_available else "⚠ Steam 缓存未读取",
            bg=OK_BG if report.steam_available else BADGE_NG_BG,
            fg=OK if report.steam_available else GOLD,
            border=OK_BORDER if report.steam_available else BORDER_GOLD,
        ).pack(side="left", padx=(0, 6))
        tk.Label(
            sync_row,
            text="只读解析，绝不改动存档 · 在营火休息后自动刷新进度",
            bg=BG_CARD,
            fg=TEXT_MUTED,
            font=FONT_SMALL,
        ).pack(side="right")

        # ── 2. Five Major Collectible Cards ─────────────────────────────────
        sec1 = tk.Frame(wrap, bg=BG_DEEP)
        sec1.pack(fill="x", pady=(0, 6), padx=(0, 4))
        tk.Label(sec1, text="五大收集成就总览", bg=BG_DEEP, fg=GOLD, font=FONT_SECTION).pack(side="left")
        tk.Label(sec1, text="点击任一卡片直达缺失清单", bg=BG_DEEP, fg=TEXT_MUTED, font=FONT_SMALL).pack(side="right")

        grid = tk.Frame(wrap, bg=BG_DEEP)
        grid.pack(fill="x", pady=(0, 14), padx=(0, 4))
        for idx, (ach_id, short_name) in enumerate(COLLECTIBLE_CHIPS):
            grid.columnconfigure(idx, weight=1, uniform="col_chips")
            st = self._find_status(ach_id)
            self._build_collectible_tile(grid, idx, ach_id, short_name, st)

        # ── 3. Two-Column Action Radar ──────────────────────────────────────
        cols = tk.Frame(wrap, bg=BG_DEEP)
        cols.pack(fill="x", pady=(0, 8), padx=(0, 4))
        cols.columnconfigure(0, weight=11, uniform="radar")
        cols.columnconfigure(1, weight=10, uniform="radar")

        left_col = tk.Frame(cols, bg=BG_DEEP)
        left_col.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        right_col = tk.Frame(cols, bg=BG_DEEP)
        right_col.grid(row=0, column=1, sticky="nsew", padx=(6, 0))

        self._build_priority_panel(left_col, report)
        self._build_helper_radar(right_col, report)

    def _build_collectible_tile(
        self,
        parent: tk.Misc,
        col: int,
        ach_id: str,
        short_name: str,
        st: Optional[AchievementStatus],
    ) -> None:
        owned = st.owned_count if st else 0
        total = st.total_count if st else 0
        missing_cnt = len(st.missing) if st else 0
        done = bool(st and (st.unlocked or (total > 0 and missing_cnt == 0)))

        card = tk.Frame(
            parent,
            bg=BG_CARD,
            highlightthickness=1,
            highlightbackground=OK_BORDER if done else BORDER_GOLD,
            cursor="hand2",
        )
        padx = (0, 6) if col < 4 else (0, 0)
        card.grid(row=0, column=col, sticky="nsew", padx=padx)

        pad = tk.Frame(card, bg=BG_CARD)
        pad.pack(fill="both", expand=True, padx=10, pady=10)

        head = tk.Frame(pad, bg=BG_CARD)
        head.pack(fill="x")
        tk.Label(head, text=short_name, bg=BG_CARD, fg=GOLD_BRIGHT if not done else OK, font=FONT_BODY_BOLD).pack(side="left")
        tk.Label(head, text="✓" if done else f"差 {missing_cnt}", bg=BG_CARD, fg=OK if done else MISS, font=FONT_SMALL_BOLD).pack(side="right")

        tk.Label(pad, text=f"{owned} / {total}", bg=BG_CARD, fg=TEXT, font=FONT_HERO, anchor="w").pack(fill="x", pady=(4, 4))

        bar = ProgressBar(pad, height=4, bg=BG_CARD, track_color="#2a231b", fill_color=EMBER, done_color=OK)
        bar.pack(fill="x")
        bar.set_progress(owned, total)

        def _click(_e: object) -> None:
            self._on_open_achievement(ach_id)

        def _hover(on: bool) -> None:
            bg = BG_CARD_HOVER if on else BG_CARD
            card.configure(bg=bg)
            pad.configure(bg=bg)
            head.configure(bg=bg)
            for child in list(pad.winfo_children()) + list(head.winfo_children()):
                if isinstance(child, tk.Label):
                    child.configure(bg=bg)

        bind_subtree_click(card, _click)
        card.bind("<Enter>", lambda _e: _hover(True))
        card.bind("<Leave>", lambda _e: _hover(False))

    def _build_priority_panel(self, parent: tk.Misc, report: GuideReport) -> None:
        card = tk.Frame(parent, bg=BG_PANEL, highlightthickness=1, highlightbackground=BORDER)
        card.pack(fill="both", expand=True)

        head = tk.Frame(card, bg=BG_PANEL)
        head.pack(fill="x", padx=12, pady=(10, 6))
        tk.Label(head, text="◆ 本周目优先推进清单", bg=BG_PANEL, fg=GOLD_BRIGHT, font=FONT_SECTION).pack(side="left")
        cur_ng = report.character.ng_cycle if report.character else 0
        make_badge(head, ng_badge_text(cur_ng), bg=BADGE_NG_BG, fg=GOLD).pack(side="right")

        tk.Frame(card, bg=BORDER_SUBTLE, height=1).pack(fill="x", padx=10)

        body = tk.Frame(card, bg=BG_PANEL)
        body.pack(fill="both", expand=True, padx=10, pady=8)

        # Gather actionable missing collectibles available in current NG cycle first
        action_items: List[Tuple[str, str, str, str]] = []  # (ach_id, title, subtitle, tag)
        collectible_unfinished = [
            st for st in report.achievements
            if st.definition.collect_category and (not st.unlocked) and st.missing
        ]
        collectible_unfinished.sort(key=lambda s: len(s.missing))

        for st in collectible_unfinished:
            cur_cycle_rows: List[CollectibleStatus] = [r for r in st.missing if r.item.ng_cycle <= cur_ng]
            for row in cur_cycle_rows[:2]:
                action_items.append((
                    st.definition.ach_id,
                    row.item.name_zh,
                    truncate(row.item.how_zh, 46),
                    display_name(st),
                ))
                if len(action_items) >= 5:
                    break
            if len(action_items) >= 5:
                break

        # Add remaining unfinished non-collectible achievements (excluding platinum ACH00)
        if len(action_items) < 6:
            for st in report.achievements:
                if st.unlocked or st.definition.ach_id == "ACH00" or st.definition.collect_category:
                    continue
                action_items.append((
                    st.definition.ach_id,
                    display_name(st),
                    truncate(st.definition.guide_zh, 46),
                    "未解锁成就",
                ))
                if len(action_items) >= 6:
                    break

        if not action_items:
            tk.Label(
                body,
                text="✓ 当前周目可获取的收集缺口已全部清空！\n如还有多周目戒指或结局成就，可前往「成就指引」查看。",
                bg=BG_PANEL,
                fg=OK,
                font=FONT_BODY,
                justify="left",
                anchor="w",
                wraplength=self._px(380),
                pady=16,
            ).pack(fill="x", padx=4)
            return

        for ach_id, title, subtitle, tag in action_items:
            row = tk.Frame(body, bg=BG_CARD, highlightthickness=1, highlightbackground=BORDER_SUBTLE, cursor="hand2")
            row.pack(fill="x", pady=(0, 6))
            tk.Frame(row, bg=EMBER, width=3).pack(side="left", fill="y")

            inner = tk.Frame(row, bg=BG_CARD)
            inner.pack(side="left", fill="x", expand=True, padx=10, pady=7)

            r_top = tk.Frame(inner, bg=BG_CARD)
            r_top.pack(fill="x")
            tk.Label(r_top, text=title, bg=BG_CARD, fg=TEXT, font=FONT_BODY_BOLD, anchor="w").pack(side="left")
            tk.Label(r_top, text=tag, bg=BADGE_NG_BG, fg=GOLD, font=FONT_SMALL, padx=5, pady=1).pack(side="right")

            tk.Label(
                inner,
                text=subtitle,
                bg=BG_CARD,
                fg=TEXT_MUTED,
                font=FONT_SMALL,
                anchor="w",
                justify="left",
                wraplength=self._px(360),
            ).pack(fill="x", pady=(3, 0))

            bind_subtree_click(row, lambda _e, aid=ach_id: self._on_open_achievement(aid))

    def _build_helper_radar(self, parent: tk.Misc, report: GuideReport) -> None:
        # ── Card A: Covenant Farming Radar -> Drop Helper ───────────────────
        cov_card = tk.Frame(parent, bg=BG_PANEL, highlightthickness=1, highlightbackground=BORDER_GOLD)
        cov_card.pack(fill="x", pady=(0, 10))

        head = tk.Frame(cov_card, bg=BG_PANEL)
        head.pack(fill="x", padx=12, pady=(10, 6))
        tk.Label(head, text="⚙ 誓约成就缺口 · 掉落助手联动", bg=BG_PANEL, fg=GOLD_BRIGHT, font=FONT_SECTION).pack(side="left")
        make_badge(head, "离线辅助", bg=MISS_BG, fg=MISS, border=MISS_BORDER).pack(side="right")

        tk.Frame(cov_card, bg=BORDER_SUBTLE, height=1).pack(fill="x", padx=10)

        body = tk.Frame(cov_card, bg=BG_PANEL)
        body.pack(fill="x", padx=12, pady=10)

        needs = analyze_covenant_needs(report)
        needed_keys = recommended_covenant_keys(report)

        if needed_keys:
            tk.Label(
                body,
                text=f"检测到当前存档仍有 {len(needed_keys)} 类誓约奖励尚未集齐，可使用离线掉落助手加速刷取：",
                bg=BG_PANEL,
                fg=TEXT_SUB,
                font=FONT_SMALL,
                anchor="w",
                justify="left",
                wraplength=self._px(360),
            ).pack(fill="x", pady=(0, 8))

            for key in needed_keys:
                need = needs[key]
                item_box = tk.Frame(body, bg=BG_CARD, highlightthickness=1, highlightbackground=BORDER)
                item_box.pack(fill="x", pady=(0, 5))
                pad = tk.Frame(item_box, bg=BG_CARD)
                pad.pack(fill="x", padx=9, pady=6)

                top = tk.Frame(pad, bg=BG_CARD)
                top.pack(fill="x")
                tk.Label(top, text=f"◆ {need.item.name_zh}", bg=BG_CARD, fg=GOLD_BRIGHT, font=FONT_BODY_BOLD).pack(side="left")
                rewards = "、".join(r.reward_name_zh for r in need.missing_rewards)
                make_badge(top, f"缺：{rewards}", bg=EMBER_BG, fg=EMBER).pack(side="right")
                tk.Label(
                    pad,
                    text=f"约需 {need.required_count} 个 · {need.item.enemy_hint_zh}",
                    bg=BG_CARD,
                    fg=TEXT_MUTED,
                    font=FONT_SMALL,
                    anchor="w",
                ).pack(fill="x", pady=(2, 0))

            PillButton(
                body,
                "前往掉落助手（自动勾选上述缺口誓约） →",
                lambda keys=list(needed_keys): self._on_open_drop(keys),
                bg=BADGE_PIN_BG,
                hover_bg="#3d2f1b",
                fg=GOLD_BRIGHT,
                hover_fg="#fff2d0",
                border=BORDER_GOLD,
                font=FONT_SMALL_BOLD,
                padx=12,
                pady=6,
            ).pack(anchor="w", pady=(6, 0))
        else:
            tk.Label(
                body,
                text="✓ 本体全成就涉及的誓约奖励已全部集齐，无需为了全成就修改掉率。",
                bg=OK_BG,
                fg=OK,
                font=FONT_SMALL_BOLD,
                anchor="w",
                justify="left",
                wraplength=self._px(350),
                padx=10,
                pady=8,
            ).pack(fill="x", pady=(0, 8))
            tk.Label(
                body,
                text=f"如需刷取武器、防具或 DLC2 誓约道具（共内置 {len(COVENANT_ITEMS)} 种誓约配置），仍可随时打开离线掉落助手。",
                bg=BG_PANEL,
                fg=TEXT_MUTED,
                font=FONT_SMALL,
                anchor="w",
                justify="left",
                wraplength=self._px(360),
            ).pack(fill="x", pady=(0, 8))
            PillButton(
                body,
                "打开掉落率助手（离线工具） →",
                lambda: self._on_open_drop(None),
                font=FONT_SMALL_BOLD,
                padx=10,
                pady=5,
            ).pack(anchor="w")

        # ── Card B: In-Game Overlay & Borderless Status ─────────────────────
        ov_card = tk.Frame(parent, bg=BG_PANEL, highlightthickness=1, highlightbackground=BORDER)
        ov_card.pack(fill="x")

        ov_head = tk.Frame(ov_card, bg=BG_PANEL)
        ov_head.pack(fill="x", padx=12, pady=(10, 6))
        tk.Label(ov_head, text="◈ 游戏内悬浮 & 全屏状态", bg=BG_PANEL, fg=GOLD, font=FONT_SECTION).pack(side="left")

        st_map = {
            "not_running": ("游戏未运行", BG_CARD, TEXT_MUTED),
            "exclusive_fullscreen": ("独占全屏（会遮挡浮窗）", MISS_BG, MISS),
            "windowed": ("窗口模式（可切无边框）", BADGE_NG_BG, GOLD_BRIGHT),
            "borderless": ("无边框全屏 · 适配正常", OK_BG, OK),
        }
        st_text, st_bg, st_fg = st_map.get(self._ds3_status, ("状态未知", BG_CARD, TEXT_MUTED))
        make_badge(ov_head, st_text, bg=st_bg, fg=st_fg).pack(side="right")

        ov_body = tk.Frame(ov_card, bg=BG_PANEL)
        ov_body.pack(fill="x", padx=12, pady=(2, 10))
        tk.Label(
            ov_body,
            text="游戏中按 F8 展开/收起迷你穿透浮窗，F9 解锁拖动，F10 隐藏。若全屏游戏看不到浮窗，请进入悬浮适配。",
            bg=BG_PANEL,
            fg=TEXT_MUTED,
            font=FONT_SMALL,
            anchor="w",
            justify="left",
            wraplength=self._px(360),
        ).pack(fill="x", pady=(0, 8))
        PillButton(
            ov_body,
            "打开悬浮与全屏适配 →",
            self._on_open_overlay,
            font=FONT_SMALL_BOLD,
            padx=10,
            pady=5,
        ).pack(anchor="w")

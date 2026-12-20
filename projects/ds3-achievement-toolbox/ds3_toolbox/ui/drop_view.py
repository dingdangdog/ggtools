"""Offline Drop-Rate Helper View integrated with DS3 achievement covenant gaps."""

from __future__ import annotations

import os
from pathlib import Path
import threading
import tkinter as tk
from tkinter import filedialog, messagebox
from typing import Callable, Dict, List, Optional

from ..covenant_link import CovenantNeed, analyze_covenant_needs, recommended_covenant_keys
from ..drop.item_lot import COVENANT_ITEMS
from ..drop.locate import find_ds3_data0_candidates
from ..drop.service import (
    DropModError,
    generate_mod,
    get_backup_status,
    inspect_data0,
    install_generated_mod,
    parse_extra_goods,
    resolve_input_path,
    restore_original_data0,
)
from ..guide.tracker import GuideReport
from ..paths import output_dir
from .theme import (
    BADGE_NG_BG,
    BADGE_PIN_BG,
    BG_CARD,
    BG_CARD_ACTIVE,
    BG_CARD_HOVER,
    BG_DEEP,
    BG_INPUT,
    BG_PANEL,
    BORDER,
    BORDER_GOLD,
    BORDER_SUBTLE,
    EMBER,
    EMBER_BG,
    FONT_BODY,
    FONT_BODY_BOLD,
    FONT_MONO,
    FONT_SECTION,
    FONT_SMALL,
    FONT_SMALL_BOLD,
    GOLD,
    GOLD_BRIGHT,
    MISS,
    MISS_BG,
    MISS_BORDER,
    OK,
    OK_BG,
    OK_BORDER,
    TEXT,
    TEXT_MUTED,
    TEXT_SUB,
    WARN_BG,
    WARN_BORDER,
    WARN_FG,
)
from .widgets import PillButton, ScrollArea, auto_wrap, clear_children, make_badge

MODE_OPTIONS = (
    ("covenant", "仅誓约道具必掉（推荐）", "只修改选中的誓约道具掉落组，其余掉落保持原版"),
    ("all", "全物品必掉 · 誓约优先", "小怪必掉物品，含誓约道具的掉落组 100% 出誓约"),
    ("all-fair", "全物品必掉 · 保留权重", "去掉空掉落，按原版比例随机掉落（适合刷武器/防具）"),
)


class DropView(tk.Frame):
    """Auxiliary offline drop-rate tool designed around finishing covenant achievements."""

    def __init__(
        self,
        parent: tk.Misc,
        *,
        px: Callable[[int], int],
        on_toast: Callable[[str, str], None],
        run_modal: Callable[[Callable[[], object]], object],
        prefilled_data0: Optional[Path] = None,
    ) -> None:
        super().__init__(parent, bg=BG_DEEP, bd=0, highlightthickness=0)
        self._px = px
        self._on_toast = on_toast
        self._run_modal = run_modal

        self._report: Optional[GuideReport] = None
        self._covenant_needs: Dict[str, CovenantNeed] = {}
        self._busy = False

        self.input_var = tk.StringVar()
        self.mode_var = tk.StringVar(value="covenant")
        self.quantity_var = tk.StringVar(value="1")
        self.extra_var = tk.StringVar()
        self.selected_covenants: Dict[str, bool] = {item.key: True for item in COVENANT_ITEMS}

        self._mode_cards: Dict[str, tuple[tk.Frame, tk.Label, tk.Label, tk.Label]] = {}
        self._action_buttons: List[PillButton] = []

        self._build_ui()

        if prefilled_data0 and prefilled_data0.is_file():
            self.input_var.set(str(prefilled_data0))
            self._refresh_backup_badge()
        else:
            self._scan_game(silent=True)

    def get_scroll_areas(self) -> List[ScrollArea]:
        return [self.scroll]

    def _build_ui(self) -> None:
        self.scroll = ScrollArea(self, bg=BG_DEEP)
        self.scroll.pack(fill="both", expand=True, padx=(12, 4), pady=8)
        wrap = self.scroll.inner

        # ── 1. Offline Safety Banner ────────────────────────────────────────
        warn = tk.Frame(wrap, bg=WARN_BG, highlightthickness=1, highlightbackground=WARN_BORDER)
        warn.pack(fill="x", pady=(0, 10), padx=(0, 4))
        tk.Frame(warn, bg=MISS, width=4).pack(side="left", fill="y")
        w_body = tk.Frame(warn, bg=WARN_BG)
        w_body.pack(side="left", fill="x", expand=True, padx=12, pady=8)
        w_top = tk.Frame(w_body, bg=WARN_BG)
        w_top.pack(fill="x")
        tk.Label(w_top, text="⚠ 离线辅助工具 · 仅在刷取誓约/掉落时使用", bg=WARN_BG, fg=WARN_FG, font=FONT_BODY_BOLD).pack(side="left")
        make_badge(w_top, "必须离线", bg="#3d1d18", fg=MISS, border=MISS_BORDER).pack(side="right")
        warn_desc = tk.Label(
            w_body,
            text="成就指引为只读分析；本工具会修改 Data0.bdt 副本的掉落权重。挂着 Mod 时切勿连接官方服务器，否则可能软封号。默认仅生成 Mod Engine 外挂包（含 blockNetworkAccess=1），不改动游戏原文件；刷完后请点击「还原原版」再恢复联机。",
            bg=WARN_BG,
            fg="#e8c3b8",
            font=FONT_SMALL,
            anchor="w",
            justify="left",
            wraplength=self._px(780),
        )
        warn_desc.pack(fill="x", pady=(3, 0))
        auto_wrap(warn_desc, pad=8)

        # ── 2. Achievement Linkage Bar ──────────────────────────────────────
        self.link_card = tk.Frame(wrap, bg=BG_CARD, highlightthickness=1, highlightbackground=BORDER_GOLD)
        self.link_card.pack(fill="x", pady=(0, 10), padx=(0, 4))
        l_pad = tk.Frame(self.link_card, bg=BG_CARD)
        l_pad.pack(fill="x", padx=12, pady=9)

        self.link_label = tk.Label(
            l_pad,
            text="正在读取当前存档的誓约成就缺口…",
            bg=BG_CARD,
            fg=GOLD_BRIGHT,
            font=FONT_SMALL_BOLD,
            anchor="w",
            justify="left",
        )
        self.link_label.pack(side="left", fill="x", expand=True)

        link_btns = tk.Frame(l_pad, bg=BG_CARD)
        link_btns.pack(side="right")
        self.auto_select_btn = PillButton(
            link_btns,
            "按成就缺口自动勾选",
            self.select_from_achievement_gaps,
            bg=BADGE_PIN_BG,
            hover_bg="#3d2f1b",
            fg=GOLD_BRIGHT,
            hover_fg="#fff2d0",
            border=BORDER_GOLD,
            font=FONT_SMALL_BOLD,
            padx=9,
            pady=3,
        )
        self.auto_select_btn.pack(side="left", padx=(0, 4))
        PillButton(link_btns, "全选", lambda: self._set_all_covenants(True), padx=8, pady=3).pack(side="left", padx=(0, 4))
        PillButton(link_btns, "清空", lambda: self._set_all_covenants(False), padx=8, pady=3).pack(side="left")

        # ── 3. Data0.bdt Path Card ──────────────────────────────────────────
        path_card = tk.Frame(wrap, bg=BG_PANEL, highlightthickness=1, highlightbackground=BORDER)
        path_card.pack(fill="x", pady=(0, 10), padx=(0, 4))
        p_head = tk.Frame(path_card, bg=BG_PANEL)
        p_head.pack(fill="x", padx=12, pady=(9, 4))
        tk.Label(p_head, text="游戏参数文件（Data0.bdt）", bg=BG_PANEL, fg=GOLD, font=FONT_SECTION).pack(side="left")
        self.backup_badge = make_badge(p_head, "检测备份状态中…", bg=BG_CARD, fg=TEXT_MUTED)
        self.backup_badge.pack(side="right")

        p_row = tk.Frame(path_card, bg=BG_PANEL)
        p_row.pack(fill="x", padx=12, pady=(2, 10))
        PillButton(p_row, "重新扫描", lambda: self._scan_game(silent=False), font=FONT_SMALL_BOLD, padx=10, pady=5).pack(side="right")
        PillButton(p_row, "浏览…", self._browse, font=FONT_SMALL_BOLD, padx=10, pady=5).pack(side="right", padx=(0, 6))

        entry_wrap = tk.Frame(p_row, bg=BG_INPUT, highlightthickness=1, highlightbackground=BORDER)
        entry_wrap.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.path_entry = tk.Entry(
            entry_wrap,
            textvariable=self.input_var,
            bg=BG_INPUT,
            fg=TEXT,
            insertbackground=GOLD,
            relief="flat",
            bd=0,
            font=FONT_BODY,
        )
        self.path_entry.pack(fill="x", padx=8, pady=5)

        # ── 4. Two-Column Config: Modes + Parameters | Covenant Cards ───────
        mid = tk.Frame(wrap, bg=BG_DEEP)
        mid.pack(fill="x", pady=(0, 10), padx=(0, 4))
        mid.columnconfigure(0, weight=10, uniform="drop_cfg")
        mid.columnconfigure(1, weight=12, uniform="drop_cfg")

        # Left: Drop modes + quantity/extra goods
        mode_card = tk.Frame(mid, bg=BG_PANEL, highlightthickness=1, highlightbackground=BORDER)
        mode_card.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        tk.Label(mode_card, text="掉落模式", bg=BG_PANEL, fg=GOLD, font=FONT_SECTION).pack(anchor="w", padx=12, pady=(10, 6))

        for key, title, desc in MODE_OPTIONS:
            opt_frame = tk.Frame(mode_card, bg=BG_CARD, highlightthickness=1, highlightbackground=BORDER_SUBTLE, cursor="hand2")
            opt_frame.pack(fill="x", padx=12, pady=(0, 6))
            o_pad = tk.Frame(opt_frame, bg=BG_CARD)
            o_pad.pack(fill="x", padx=10, pady=7)
            o_top = tk.Frame(o_pad, bg=BG_CARD)
            o_top.pack(fill="x")
            dot = tk.Label(o_top, text="◉", bg=BG_CARD, fg=GOLD_BRIGHT, font=FONT_SMALL_BOLD)
            dot.pack(side="left", padx=(0, 6))
            t_lbl = tk.Label(o_top, text=title, bg=BG_CARD, fg=TEXT, font=FONT_BODY_BOLD, anchor="w")
            t_lbl.pack(side="left")
            d_lbl = tk.Label(
                o_pad,
                text=desc,
                bg=BG_CARD,
                fg=TEXT_MUTED,
                font=FONT_SMALL,
                anchor="w",
                justify="left",
                wraplength=self._px(330),
            )
            d_lbl.pack(fill="x", pady=(3, 0))
            auto_wrap(d_lbl, pad=8)
            self._mode_cards[key] = (opt_frame, dot, t_lbl, d_lbl)
            for w in (opt_frame, o_pad, o_top, dot, t_lbl, d_lbl):
                w.bind("<Button-1>", lambda _e, k=key: self._set_mode(k))

        self._refresh_mode_cards()

        tk.Frame(mode_card, bg=BORDER_SUBTLE, height=1).pack(fill="x", padx=12, pady=(4, 8))
        tk.Label(mode_card, text="进阶参数（可选）", bg=BG_PANEL, fg=TEXT_SUB, font=FONT_SMALL_BOLD).pack(anchor="w", padx=12, pady=(0, 6))

        param_row1 = tk.Frame(mode_card, bg=BG_PANEL)
        param_row1.pack(fill="x", padx=12, pady=(0, 6))
        tk.Label(param_row1, text="单次掉落数量（1-99）", bg=BG_PANEL, fg=TEXT_SUB, font=FONT_SMALL).pack(side="left")
        q_box = tk.Frame(param_row1, bg=BG_INPUT, highlightthickness=1, highlightbackground=BORDER)
        q_box.pack(side="right")
        tk.Entry(q_box, textvariable=self.quantity_var, width=8, bg=BG_INPUT, fg=TEXT, insertbackground=GOLD, relief="flat", bd=0, font=FONT_BODY).pack(padx=6, pady=3)

        param_row2 = tk.Frame(mode_card, bg=BG_PANEL)
        param_row2.pack(fill="x", padx=12, pady=(0, 12))
        tk.Label(param_row2, text="额外 Goods ID（逗号分隔）", bg=BG_PANEL, fg=TEXT_SUB, font=FONT_SMALL).pack(side="left")
        e_box = tk.Frame(param_row2, bg=BG_INPUT, highlightthickness=1, highlightbackground=BORDER)
        e_box.pack(side="right")
        tk.Entry(e_box, textvariable=self.extra_var, width=18, bg=BG_INPUT, fg=TEXT, insertbackground=GOLD, relief="flat", bd=0, font=FONT_BODY).pack(padx=6, pady=3)

        # Right: Covenant selector cards
        cov_card = tk.Frame(mid, bg=BG_PANEL, highlightthickness=1, highlightbackground=BORDER)
        cov_card.grid(row=0, column=1, sticky="nsew", padx=(4, 0))
        c_head = tk.Frame(cov_card, bg=BG_PANEL)
        c_head.pack(fill="x", padx=12, pady=(10, 6))
        tk.Label(c_head, text="誓约道具范围（点击卡片勾选）", bg=BG_PANEL, fg=GOLD, font=FONT_SECTION).pack(side="left")
        self.cov_count_lbl = tk.Label(c_head, text="已选 7/7", bg=BG_PANEL, fg=TEXT_MUTED, font=FONT_SMALL)
        self.cov_count_lbl.pack(side="right")

        self.cov_list_box = tk.Frame(cov_card, bg=BG_PANEL)
        self.cov_list_box.pack(fill="both", expand=True, padx=10, pady=(0, 8))
        self._render_covenant_cards()

        # ── 5. Action Bar ───────────────────────────────────────────────────
        actions = tk.Frame(wrap, bg=BG_DEEP)
        actions.pack(fill="x", pady=(0, 10), padx=(0, 4))

        self.inspect_btn = PillButton(actions, "只读检查掉率", self._inspect, font=FONT_SMALL_BOLD, padx=11, pady=6)
        self.inspect_btn.pack(side="left", padx=(0, 6))

        self.generate_btn = PillButton(
            actions,
            "生成 Mod 包（推荐）",
            self._generate,
            bg=BADGE_PIN_BG,
            hover_bg="#3d2f1b",
            fg=GOLD_BRIGHT,
            hover_fg="#fff2d0",
            border=BORDER_GOLD,
            font=FONT_SMALL_BOLD,
            padx=13,
            pady=6,
        )
        self.generate_btn.pack(side="left", padx=(0, 6))

        self.install_btn = PillButton(actions, "备份并安装到游戏", self._install, font=FONT_SMALL_BOLD, padx=11, pady=6)
        self.install_btn.pack(side="left", padx=(0, 6))

        self.restore_btn = PillButton(
            actions,
            "还原原版",
            self._restore,
            bg=OK_BG,
            hover_bg="#1f3827",
            fg=OK,
            hover_fg="#9ce6b1",
            border=OK_BORDER,
            font=FONT_SMALL_BOLD,
            padx=11,
            pady=6,
        )
        self.restore_btn.pack(side="left", padx=(0, 6))

        PillButton(actions, "打开输出目录", self._open_output, font=FONT_SMALL_BOLD, padx=10, pady=6).pack(side="right")
        self._action_buttons = [self.inspect_btn, self.generate_btn, self.install_btn, self.restore_btn]

        # ── 6. Report Output Card ───────────────────────────────────────────
        report_card = tk.Frame(wrap, bg=BG_PANEL, highlightthickness=1, highlightbackground=BORDER)
        report_card.pack(fill="x", pady=(0, 8), padx=(0, 4))
        r_head = tk.Frame(report_card, bg=BG_PANEL)
        r_head.pack(fill="x", padx=12, pady=(9, 4))
        tk.Label(r_head, text="检查结果与修改报告", bg=BG_PANEL, fg=GOLD, font=FONT_SECTION).pack(side="left")
        tk.Label(r_head, text="不修改宝箱 / 尸体 / 剧情 / Boss 一次性奖励", bg=BG_PANEL, fg=TEXT_MUTED, font=FONT_SMALL).pack(side="right")

        text_wrap = tk.Frame(report_card, bg=BG_INPUT, highlightthickness=1, highlightbackground=BORDER_SUBTLE)
        text_wrap.pack(fill="both", expand=True, padx=12, pady=(2, 12))
        self.report_text = tk.Text(
            text_wrap,
            bg=BG_INPUT,
            fg=TEXT,
            insertbackground=GOLD,
            relief="flat",
            bd=0,
            font=FONT_MONO,
            wrap="word",
            height=11,
            padx=10,
            pady=8,
        )
        self.report_text.pack(fill="both", expand=True)
        self._set_report(
            "使用步骤：\n"
            "1. 若上方检测到当前角色仍有誓约成就缺口，可直接点「按成就缺口自动勾选」。\n"
            "2. 确认本机 Data0.bdt 路径正确，可先点「只读检查掉率」查看当前概率。\n"
            "3. 点「生成 Mod 包（推荐）」，将 output\\mod、modengine.ini 与 Mod Engine 的 dinput8.dll 放入 Game 目录。\n"
            "4. 必须保持 Steam 离线游玩。刷够誓约道具后点击「还原原版」，再恢复联机。"
        )

    def update_data(self, report: Optional[GuideReport]) -> None:
        self._report = report
        self._covenant_needs = analyze_covenant_needs(report)
        needed = recommended_covenant_keys(report)
        if needed:
            names = "、".join(self._covenant_needs[k].item.name_zh for k in needed)
            self.link_label.configure(
                text=f"◆ 当前存档有 {len(needed)} 类誓约成就缺口：{names}",
                fg=GOLD_BRIGHT,
            )
            self.auto_select_btn.set_enabled(True)
        elif report is not None:
            self.link_label.configure(
                text="✓ 当前存档本体誓约成就奖励已全部集齐（仍可手动勾选刷取）",
                fg=OK,
            )
            self.auto_select_btn.set_enabled(False)
        else:
            self.link_label.configure(text="未读取到存档，可手动勾选需要刷取的誓约道具", fg=TEXT_SUB)
            self.auto_select_btn.set_enabled(False)

        self._render_covenant_cards()
        self._refresh_backup_badge()

    def apply_covenant_selection(self, keys: Optional[List[str]]) -> None:
        if keys:
            key_set = set(keys)
            for item in COVENANT_ITEMS:
                self.selected_covenants[item.key] = item.key in key_set
            if self.mode_var.get() == "all-fair":
                self._set_mode("covenant")
            self._render_covenant_cards()
            names = "、".join(item.name_zh for item in COVENANT_ITEMS if item.key in key_set)
            self._on_toast(f"已按成就缺口自动勾选：{names}", GOLD_BRIGHT)

    def select_from_achievement_gaps(self) -> None:
        keys = recommended_covenant_keys(self._report)
        if not keys:
            self._on_toast("当前角色没有未完成的本体誓约成就缺口。", OK)
            return
        self.apply_covenant_selection(keys)

    def _set_all_covenants(self, value: bool) -> None:
        for item in COVENANT_ITEMS:
            self.selected_covenants[item.key] = value
        self._render_covenant_cards()

    def _toggle_covenant(self, key: str) -> None:
        self.selected_covenants[key] = not self.selected_covenants.get(key, False)
        self._render_covenant_cards()

    def _render_covenant_cards(self) -> None:
        clear_children(self.cov_list_box)
        selected_cnt = sum(1 for v in self.selected_covenants.values() if v)
        self.cov_count_lbl.configure(text=f"已选 {selected_cnt}/{len(COVENANT_ITEMS)}")

        for item in COVENANT_ITEMS:
            checked = self.selected_covenants.get(item.key, False)
            need = self._covenant_needs.get(item.key)
            needed_for_ach = bool(need and need.needed_for_achievement)

            card_bg = BG_CARD_ACTIVE if checked else BG_CARD
            border = BORDER_GOLD if checked else BORDER_SUBTLE

            card = tk.Frame(
                self.cov_list_box,
                bg=card_bg,
                highlightthickness=1,
                highlightbackground=border,
                cursor="hand2",
            )
            card.pack(fill="x", pady=(0, 5))

            stripe_col = EMBER if needed_for_ach else (GOLD if checked else BG_CARD)
            tk.Frame(card, bg=stripe_col, width=3).pack(side="left", fill="y")

            pad = tk.Frame(card, bg=card_bg)
            pad.pack(side="left", fill="x", expand=True, padx=8, pady=5)

            top = tk.Frame(pad, bg=card_bg)
            top.pack(fill="x")

            chk_lbl = tk.Label(
                top,
                text="☑" if checked else "☐",
                bg=card_bg,
                fg=GOLD_BRIGHT if checked else TEXT_MUTED,
                font=FONT_BODY_BOLD,
            )
            chk_lbl.pack(side="left", padx=(0, 5))

            name_lbl = tk.Label(
                top,
                text=item.name_zh,
                bg=card_bg,
                fg=GOLD_BRIGHT if checked else TEXT,
                font=FONT_BODY_BOLD,
            )
            name_lbl.pack(side="left")

            if need:
                if need.needed_for_achievement:
                    b_bg, b_fg = EMBER_BG, EMBER
                elif need.is_dlc_only:
                    b_bg, b_fg = BG_PANEL, TEXT_MUTED
                else:
                    b_bg, b_fg = OK_BG, OK
                badge = make_badge(top, need.badge_text, bg=b_bg, fg=b_fg, padx=5, pady=1)
                badge.pack(side="right")

            hint_lbl = tk.Label(
                pad,
                text=item.enemy_hint_zh,
                bg=card_bg,
                fg=TEXT_MUTED,
                font=FONT_SMALL,
                anchor="w",
                justify="left",
                wraplength=self._px(380),
            )
            hint_lbl.pack(fill="x", pady=(2, 0))
            auto_wrap(hint_lbl, pad=8)

            def _bind_toggle(w: tk.Misc, k: str = item.key) -> None:
                w.bind("<Button-1>", lambda _e: self._toggle_covenant(k))
                for ch in w.winfo_children():
                    _bind_toggle(ch, k)

            _bind_toggle(card)

    def _set_mode(self, mode: str) -> None:
        self.mode_var.set(mode)
        self._refresh_mode_cards()

    def _refresh_mode_cards(self) -> None:
        current = self.mode_var.get()
        for key, (frame, dot, t_lbl, d_lbl) in self._mode_cards.items():
            active = key == current
            bg = BG_CARD_ACTIVE if active else BG_CARD
            border = BORDER_GOLD if active else BORDER_SUBTLE
            frame.configure(bg=bg, highlightbackground=border)
            for child in frame.winfo_children():
                child.configure(bg=bg)
                for sub in child.winfo_children():
                    if isinstance(sub, (tk.Frame, tk.Label)):
                        sub.configure(bg=bg)
            dot.configure(text="◉" if active else "○", fg=GOLD_BRIGHT if active else TEXT_MUTED)
            t_lbl.configure(fg=GOLD_BRIGHT if active else TEXT)
            d_lbl.configure(fg=TEXT_SUB if active else TEXT_MUTED)

    def _refresh_backup_badge(self) -> None:
        target = resolve_input_path(self.input_var.get())
        status = get_backup_status(target_path=target if target and target.is_file() else None)
        if status.has_backup:
            note = "✓ 已存在原版备份（旧版兼容）" if status.is_legacy else "✓ 已存在原版备份"
            self.backup_badge.configure(text=note, bg=OK_BG, fg=OK, highlightbackground=OK_BORDER)
        else:
            self.backup_badge.configure(text="尚无原版备份 · 安装时自动创建", bg=BG_CARD, fg=TEXT_MUTED, highlightbackground=BORDER)

    def _set_report(self, text: str) -> None:
        self.report_text.configure(state="normal")
        self.report_text.delete("1.0", "end")
        self.report_text.insert("1.0", text)
        self.report_text.configure(state="disabled")

    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        for btn in self._action_buttons:
            btn.set_enabled(not busy)

    def _current_input(self) -> Path:
        path = resolve_input_path(self.input_var.get())
        if path is None or not path.is_file():
            raise DropModError("请先选择有效的 Data0.bdt。")
        return path

    def _selected_covenant_keys(self) -> List[str]:
        keys = [k for k, v in self.selected_covenants.items() if v]
        if self.mode_var.get() != "all-fair" and not keys:
            raise DropModError("请至少勾选一种誓约道具。")
        return keys

    def _quantity(self) -> Optional[int]:
        raw = self.quantity_var.get().strip()
        if not raw or raw == "1":
            return None if raw != "1" else 1
        try:
            value = int(raw)
        except ValueError as exc:
            raise DropModError("掉落数量必须是 1 到 99 的整数。") from exc
        if not (1 <= value <= 99):
            raise DropModError("掉落数量必须是 1 到 99 的整数。")
        return value

    def _scan_game(self, *, silent: bool) -> None:
        found = find_ds3_data0_candidates()
        if found:
            self.input_var.set(str(found[0]))
            self._refresh_backup_badge()
            extra = f"（另找到 {len(found) - 1} 处）" if len(found) > 1 else ""
            if not silent:
                self._on_toast(f"已自动扫描到 Data0.bdt{extra}", OK)
                self._set_report("已扫描到以下路径：\n" + "\n".join(str(p) for p in found))
        else:
            self._refresh_backup_badge()
            if not silent:
                self._on_toast("未自动扫描到 Data0.bdt，请手动浏览选择。", MISS)
                self._set_report("未扫描到黑魂 3 的 Data0.bdt。请点击「浏览…」选择 Game\\Data0.bdt。")

    def _browse(self) -> None:
        chosen = self._run_modal(
            lambda: filedialog.askopenfilename(
                parent=self.winfo_toplevel(),
                title="选择黑暗之魂 3 的 Data0.bdt",
                filetypes=[("Data0.bdt", "Data0.bdt"), ("所有文件", "*.*")],
            )
        )
        if isinstance(chosen, str) and chosen:
            self.input_var.set(chosen)
            self._refresh_backup_badge()
            self._on_toast(f"已选择：{Path(chosen).name}", GOLD_BRIGHT)

    def _run_bg(self, work: Callable[[], str], ok_status: str) -> None:
        if self._busy:
            return
        self._set_busy(True)
        self._on_toast("正在处理 Data0.bdt，请稍候…", GOLD_BRIGHT)

        def runner() -> None:
            try:
                text = work()
                self.after(0, lambda: self._finish_ok(text, ok_status))
            except Exception as exc:
                self.after(0, lambda e=exc: self._finish_err(e))

        threading.Thread(target=runner, daemon=True).start()

    def _finish_ok(self, text: str, status: str) -> None:
        self._set_busy(False)
        self._set_report(text)
        self._refresh_backup_badge()
        self._on_toast(status, OK)

    def _finish_err(self, exc: Exception) -> None:
        self._set_busy(False)
        self._on_toast(str(exc), MISS)
        self._run_modal(lambda: messagebox.showerror("操作失败", str(exc), parent=self.winfo_toplevel()))

    def _inspect(self) -> None:
        def work() -> str:
            return inspect_data0(self._current_input()).text

        self._run_bg(work, "只读检查完成，未改动任何文件。")

    def _generate(self) -> None:
        def work() -> str:
            result = generate_mod(
                self._current_input(),
                output=output_dir(),
                mode=self.mode_var.get(),
                covenant_keys=self._selected_covenant_keys(),
                extra_goods_ids=parse_extra_goods(self.extra_var.get()),
                quantity=self._quantity(),
            )
            note = "已基于原版备份重新生成。\n" if result.used_backup else ""
            return (
                f"{note}Mod 包已生成到：{result.output_dir}\n"
                f"参数文件：{result.patched_bdt}\n"
                f"Mod Engine 配置：{result.modengine_ini}\n"
                "请保持离线。推荐使用 Mod Engine 加载，不要直接覆盖游戏原文件。\n\n"
                f"{result.report_text}"
            )

        self._run_bg(work, "Mod 包已生成。请离线使用，不要分发 Data0.bdt。")

    def _install(self) -> None:
        confirmed = self._run_modal(
            lambda: messagebox.askyesno(
                "确认离线安装",
                "将自动备份原版 Data0.bdt 并直接写入游戏目录。\n\n"
                "安装后必须在 Steam 离线模式下游玩，否则可能软封号。\n"
                "刷完后请点击「还原原版」恢复原版文件。是否继续？",
                parent=self.winfo_toplevel(),
            )
        )
        if not confirmed:
            return

        def work() -> str:
            source = self._current_input()
            generated = generate_mod(
                source,
                output=output_dir(),
                mode=self.mode_var.get(),
                covenant_keys=self._selected_covenant_keys(),
                extra_goods_ids=parse_extra_goods(self.extra_var.get()),
                quantity=self._quantity(),
            )
            installed = install_generated_mod(source, generated)
            return installed.message + "\n\n" + generated.report_text

        self._run_bg(work, "已备份并安装到游戏目录。请先切到 Steam 离线模式再启动游戏。")

    def _restore(self) -> None:
        confirmed = self._run_modal(
            lambda: messagebox.askyesno(
                "还原原版 Data0.bdt",
                "将从备份还原游戏目录中的原版 Data0.bdt 并校验 SHA-256。\n"
                "请先完全退出《黑暗之魂 3》。是否继续？",
                parent=self.winfo_toplevel(),
            )
        )
        if not confirmed:
            return

        def work() -> str:
            target = resolve_input_path(self.input_var.get())
            result = restore_original_data0(
                target_path=target if target and target.is_file() else None,
                detected_candidates=find_ds3_data0_candidates(),
            )
            text = "\n".join(result.logs + [result.message])
            if result.sha256:
                text += f"\nSHA-256：{result.sha256}"
            if not result.ok:
                raise DropModError(result.message)
            return text

        self._run_bg(work, "原版 Data0.bdt 已还原并校验通过，可以切回 Steam 在线模式。")

    def _open_output(self) -> None:
        path = output_dir()
        path.mkdir(parents=True, exist_ok=True)
        os.startfile(path)  # type: ignore[attr-defined]

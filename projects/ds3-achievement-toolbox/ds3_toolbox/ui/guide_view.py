"""Achievement Guide View: master-detail achievement browser, search, NG filter, and covenant jump."""

from __future__ import annotations

import tkinter as tk
from typing import Callable, Dict, List, Optional

from ..covenant_link import covenant_offering_name, is_covenant_related_achievement, link_for_item
from ..guide.localize import category_label, collectible_how, collectible_name, status_guide, status_hint
from ..guide.tracker import AchievementStatus, CollectibleStatus, GuideReport
from ..i18n import t
from .theme import (
    BADGE_NG_BG,
    BADGE_PIN_BG,
    BG_CALLOUT,
    BG_CARD,
    BG_CARD_ACTIVE,
    BG_CARD_HOVER,
    BG_DEEP,
    BG_INPUT,
    BG_PANEL,
    BORDER,
    BORDER_GOLD,
    BORDER_SUBTLE,
    collectible_chips,
    EMBER,
    EMBER_BG,
    FONT_BODY,
    FONT_BODY_BOLD,
    FONT_FAMILY,
    FONT_HERO,
    FONT_SECTION,
    FONT_SMALL,
    FONT_SMALL_BOLD,
    GOLD,
    GOLD_BRIGHT,
    MISS,
    MISS_BG,
    OK,
    OK_BG,
    OK_BORDER,
    TEXT,
    TEXT_MUTED,
    TEXT_SUB,
    display_desc,
    display_name,
    ng_badge_text,
    truncate,
)
from .widgets import PillButton, ProgressBar, ScrollArea, clear_children


class GuideView(tk.Frame):
    """Full 43-achievement & collectible guide with search, NG filtering, and covenant shortcut."""

    def __init__(
        self,
        parent: tk.Misc,
        *,
        px: Callable[[int], int],
        on_toggle_pin: Callable[[str], None],
        get_resolved_pinned_id: Callable[[], Optional[str]],
        get_explicit_pinned_id: Callable[[], Optional[str]],
        on_jump_to_drop: Callable[[List[str]], None],
    ) -> None:
        super().__init__(parent, bg=BG_DEEP, bd=0, highlightthickness=0)
        self._px = px
        self._on_toggle_pin = on_toggle_pin
        self._get_resolved_pinned_id = get_resolved_pinned_id
        self._get_explicit_pinned_id = get_explicit_pinned_id
        self._on_jump_to_drop = on_jump_to_drop

        self._report: Optional[GuideReport] = None
        self.filter_mode: str = "missing"  # missing | collectible | covenant | all
        self.ng_filter: Optional[int] = None
        self.selected_ach_id: Optional[str] = None
        self.show_collected: bool = False

        self.search_var = tk.StringVar()
        self._search_placeholder_active = False
        self._filter_buttons: Dict[str, PillButton] = {}
        self._chip_widgets: Dict[str, PillButton] = {}

        self._build_ui()

    def get_scroll_areas(self) -> List[ScrollArea]:
        return [self.list_scroll, self.detail_scroll]

    def _build_ui(self) -> None:
        # ── Quick-Jump Collectible Strip + Filter/Search Toolbar ────────────
        top_bar = tk.Frame(self, bg=BG_DEEP)
        top_bar.pack(fill="x", padx=14, pady=(10, 6))

        tabs = tk.Frame(top_bar, bg=BG_DEEP)
        tabs.pack(side="left")
        for key, label in (
            ("missing", t("guide.filter_missing")),
            ("collectible", t("guide.filter_collectible")),
            ("covenant", t("guide.filter_covenant")),
            ("all", t("guide.filter_all")),
        ):
            btn = PillButton(
                tabs,
                label,
                lambda k=key: self._set_filter(k),
                padx=10,
                pady=4,
                font=FONT_SMALL_BOLD,
            )
            btn.pack(side="left", padx=(0, 4))
            self._filter_buttons[key] = btn

        # Search input
        search_box = tk.Frame(top_bar, bg=BG_INPUT, highlightthickness=1, highlightbackground=BORDER)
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

        # Quick-jump collectible chips row
        chip_row = tk.Frame(self, bg=BG_DEEP)
        chip_row.pack(fill="x", padx=14, pady=(0, 8))
        tk.Label(chip_row, text=t("guide.jump"), bg=BG_DEEP, fg=TEXT_MUTED, font=FONT_SMALL).pack(side="left", padx=(0, 4))
        for ach_id, short_label in collectible_chips():
            chip = PillButton(
                chip_row,
                f"{short_label} --",
                lambda aid=ach_id: self.jump_to_achievement(aid),
                bg=BG_CARD,
                hover_bg=BG_CARD_HOVER,
                fg=TEXT_SUB,
                hover_fg=GOLD_BRIGHT,
                font=FONT_SMALL_BOLD,
                padx=8,
                pady=2,
            )
            chip.pack(side="left", padx=(0, 4))
            self._chip_widgets[ach_id] = chip

        tk.Frame(self, bg=BORDER, height=1).pack(fill="x")

        # ── Split Content Area (Left Cards | Right Detail) ──────────────────
        body = tk.Frame(self, bg=BG_DEEP)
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

        self._update_filter_styles()

    def update_data(self, report: Optional[GuideReport]) -> None:
        self._report = report
        if report:
            for ach_id, short_label in collectible_chips():
                chip = self._chip_widgets.get(ach_id)
                st = self._find_status(ach_id)
                if not chip or not st:
                    continue
                chip.configure(text=f"{short_label} {st.owned_count}/{st.total_count}")
                done = st.unlocked or (st.total_count > 0 and not st.missing)
                if done:
                    chip.set_palette(bg=OK_BG, fg=OK, border=OK_BORDER)
                else:
                    chip.set_palette(bg=BG_CARD, fg=GOLD, border=BORDER_GOLD)
        self.render_list()

    def refresh_pin_markers(self) -> None:
        self.render_list()

    def jump_to_achievement(self, ach_id: str) -> None:
        if not self._report:
            return
        st = self._find_status(ach_id)
        if not st:
            return
        if self.filter_mode == "missing" and st.unlocked and not st.missing:
            self.filter_mode = "collectible" if st.definition.collect_category else "all"
            self._update_filter_styles()
        elif self.filter_mode == "collectible" and not st.definition.collect_category:
            self.filter_mode = "all"
            self._update_filter_styles()
        elif self.filter_mode == "covenant" and not is_covenant_related_achievement(ach_id):
            self.filter_mode = "all"
            self._update_filter_styles()
        self.selected_ach_id = ach_id
        self.ng_filter = None
        self.show_collected = False
        self.render_list()
        self.detail_scroll.scroll_to_top()

    def _find_status(self, ach_id: str) -> Optional[AchievementStatus]:
        if not self._report:
            return None
        return next((item for item in self._report.achievements if item.definition.ach_id == ach_id), None)

    def _set_filter(self, mode: str) -> None:
        self.filter_mode = mode
        self._update_filter_styles()
        self.render_list()

    def _update_filter_styles(self) -> None:
        for key, btn in self._filter_buttons.items():
            btn.set_active(key == self.filter_mode)

    def _set_search_placeholder(self) -> None:
        self._search_placeholder_active = True
        self.search_var.set(t("guide.search_tk"))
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
        self.render_list()

    def _on_search_change(self) -> None:
        if self._search_placeholder_active:
            return
        self.render_list()

    def _get_query(self) -> str:
        if self._search_placeholder_active:
            return ""
        return self.search_var.get().strip().lower()

    def _filtered_achievements(self) -> List[AchievementStatus]:
        if not self._report:
            return []
        query = self._get_query()
        out: List[AchievementStatus] = []
        for st in self._report.achievements:
            if self.filter_mode == "missing" and st.unlocked and not st.missing:
                continue
            if self.filter_mode == "collectible" and not st.definition.collect_category:
                continue
            if self.filter_mode == "covenant" and not is_covenant_related_achievement(st.definition.ach_id):
                continue
            if query:
                hay = f"{display_name(st)} {display_desc(st)} {st.definition.name_zh} {st.definition.name_en} {st.definition.desc_zh}".lower()
                if query not in hay:
                    if not any(
                        query in collectible_name(r.item).lower()
                        or query in r.item.name_zh.lower()
                        or query in r.item.name_en.lower()
                        for r in (st.missing + st.owned)
                    ):
                        continue
            out.append(st)
        return out

    def render_list(self) -> None:
        clear_children(self.list_scroll.inner)
        items = self._filtered_achievements()
        if not items:
            tk.Label(
                self.list_scroll.inner,
                text=t("guide.empty_filter"),
                bg=BG_PANEL,
                fg=TEXT_MUTED,
                font=FONT_BODY,
                justify="center",
                pady=36,
            ).pack(fill="x")
            self._render_empty_detail(t("guide.empty_all"))
            return

        ids = [st.definition.ach_id for st in items]
        if self.selected_ach_id not in ids:
            self.selected_ach_id = ids[0]
            self.ng_filter = None

        pinned_id = self._get_resolved_pinned_id()
        for st in items:
            self._build_achievement_card(
                st,
                selected=(st.definition.ach_id == self.selected_ach_id),
                pinned=(st.definition.ach_id == pinned_id),
            )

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
            text=truncate(display_name(st), 15),
            bg=card_bg,
            fg=GOLD_BRIGHT if selected else (TEXT if not st.unlocked else TEXT_SUB),
            font=FONT_BODY_BOLD if not st.unlocked or selected else FONT_BODY,
            anchor="w",
        )
        name_lbl.pack(side="left", fill="x", expand=True)

        if st.total_count:
            badge_text = f"{st.owned_count}/{st.total_count}"
            badge_fg = OK if (st.unlocked and not st.missing) else (GOLD_BRIGHT if selected else GOLD)
            badge_bg = OK_BG if (st.unlocked and not st.missing) else BADGE_NG_BG
        else:
            badge_text = t("status.unlocked") if st.unlocked else t("status.locked")
            badge_fg = OK if st.unlocked else MISS
            badge_bg = OK_BG if st.unlocked else MISS_BG

        badge = tk.Label(top, text=badge_text, bg=badge_bg, fg=badge_fg, font=FONT_SMALL_BOLD, padx=6, pady=1)
        badge.pack(side="right")

        if pinned:
            tk.Label(top, text="📌", bg=card_bg, fg=GOLD, font=FONT_SMALL).pack(side="right", padx=(0, 3))

        if st.total_count:
            bar = ProgressBar(content, height=3, bg=card_bg, track_color="#2a231b", fill_color=EMBER, done_color=OK)
            bar.pack(fill="x", pady=(6, 0))
            bar.set_progress(st.owned_count, st.total_count)

        def _select(_e: object = None) -> None:
            if self.selected_ach_id != ach_id:
                self.selected_ach_id = ach_id
                self.ng_filter = None
                self.show_collected = False
                self.render_list()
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
            widget.bind("<Button-3>", lambda _e, aid=ach_id: self._on_toggle_pin(aid))
            widget.bind("<Enter>", lambda _e: _set_hover(True))
            widget.bind("<Leave>", lambda _e: _set_hover(False))

    def _render_empty_detail(self, text: str) -> None:
        clear_children(self.detail_scroll.inner)
        tk.Label(
            self.detail_scroll.inner,
            text=text,
            bg=BG_DEEP,
            fg=TEXT_MUTED,
            font=FONT_BODY,
            pady=48,
        ).pack(fill="x")

    def _render_detail(self, ach_id: str) -> None:
        clear_children(self.detail_scroll.inner)
        st = self._find_status(ach_id)
        if not st:
            return

        wrap = self.detail_scroll.inner
        avail_w = max(340, self.detail_scroll.canvas.winfo_width() - 42)

        # ── Hero Card ───────────────────────────────────────────────────────
        hero = tk.Frame(wrap, bg=BG_CARD, highlightthickness=1, highlightbackground=BORDER_GOLD)
        hero.pack(fill="x", pady=(0, 10), padx=(0, 4))

        h_pad = tk.Frame(hero, bg=BG_CARD)
        h_pad.pack(fill="x", padx=14, pady=12)

        h_top = tk.Frame(h_pad, bg=BG_CARD)
        h_top.pack(fill="x")

        title_col = tk.Frame(h_top, bg=BG_CARD)
        title_col.pack(side="left", fill="x", expand=True)

        tk.Label(title_col, text=display_name(st), bg=BG_CARD, fg=GOLD_BRIGHT, font=FONT_HERO, anchor="w").pack(fill="x")
        tk.Label(title_col, text=st.definition.name_en, bg=BG_CARD, fg=TEXT_MUTED, font=FONT_SMALL, anchor="w").pack(fill="x", pady=(1, 0))

        h_right = tk.Frame(h_top, bg=BG_CARD)
        h_right.pack(side="right", anchor="n")

        tk.Label(
            h_right,
            text=t("guide.unlocked_steam") if st.unlocked else t("guide.locked_yet"),
            bg=OK_BG if st.unlocked else MISS_BG,
            fg=OK if st.unlocked else MISS,
            font=FONT_SMALL_BOLD,
            padx=8,
            pady=3,
        ).pack(anchor="e")

        is_pinned = self._get_explicit_pinned_id() == ach_id
        PillButton(
            h_right,
            t("guide.pinned_mini") if is_pinned else t("guide.pin_mini"),
            lambda aid=ach_id: self._on_toggle_pin(aid),
            bg=BADGE_PIN_BG if is_pinned else BG_PANEL,
            hover_bg="#3a2d1b",
            fg=GOLD_BRIGHT if is_pinned else TEXT_SUB,
            hover_fg=GOLD_BRIGHT,
            border=BORDER_GOLD if is_pinned else BORDER,
            padx=8,
            pady=3,
        ).pack(anchor="e", pady=(6, 0))

        tk.Label(
            h_pad,
            text=display_desc(st),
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
            cat_name = category_label(st.definition.collect_category)
            pct = int(round((st.owned_count / max(1, st.total_count)) * 100))
            tk.Label(
                p_row,
                text=t("guide.progress", cat=cat_name, owned=st.owned_count, total=st.total_count, pct=pct),
                bg=BG_CARD,
                fg=OK if (st.unlocked and not st.missing) else GOLD,
                font=FONT_SMALL_BOLD,
            ).pack(side="left")
            if st.missing:
                tk.Label(
                    p_row,
                    text=t("guide.missing_n", n=len(st.missing)),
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

        hint = status_hint(st)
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

        guide_text = status_guide(st)
        if guide_text and guide_text != hint:
            tk.Label(
                c_body,
                text=t("guide.guide_line", text=guide_text),
                bg=BG_CALLOUT,
                fg=TEXT_SUB,
                font=FONT_SMALL,
                anchor="w",
                justify="left",
                wraplength=avail_w - 16,
            ).pack(fill="x", pady=(5, 0))

        # ── Missing Collectibles Section ────────────────────────────────────
        if st.missing:
            cat_label = category_label(st.definition.collect_category) if st.definition.collect_category else t("cat.item")
            sec_head = tk.Frame(wrap, bg=BG_DEEP)
            sec_head.pack(fill="x", pady=(0, 6), padx=(0, 4))
            tk.Label(
                sec_head,
                text=t("guide.uncollected", cat=cat_label, n=len(st.missing)),
                bg=BG_DEEP,
                fg=GOLD,
                font=FONT_SECTION,
            ).pack(side="left")

            cycles_present = sorted({row.item.ng_cycle for row in st.missing})
            if len(cycles_present) > 1:
                ng_bar = tk.Frame(wrap, bg=BG_DEEP)
                ng_bar.pack(fill="x", pady=(0, 8), padx=(0, 4))

                def _set_ng(val: Optional[int]) -> None:
                    self.ng_filter = val
                    self._render_detail(ach_id)

                all_active = self.ng_filter is None
                b_all = PillButton(
                    ng_bar,
                    t("guide.all_n", n=len(st.missing)),
                    lambda: _set_ng(None),
                    padx=8,
                    pady=2,
                )
                b_all.set_active(all_active)
                b_all.pack(side="left", padx=(0, 4))

                for cyc in cycles_present:
                    cnt = sum(1 for r in st.missing if r.item.ng_cycle == cyc)
                    is_act = self.ng_filter == cyc
                    b_cyc = PillButton(
                        ng_bar,
                        f"{ng_badge_text(cyc)} ({cnt})",
                        lambda c=cyc: _set_ng(c),
                        padx=8,
                        pady=2,
                    )
                    b_cyc.set_active(is_act)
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
            PillButton(
                toggle_row,
                f"{arrow} {t('guide.collected_n', n=len(st.owned))}",
                lambda aid=ach_id: self._toggle_collected(aid),
                bg=BG_PANEL,
                hover_bg=BG_CARD,
                fg=OK,
                hover_fg="#8fe0a5",
                border=BORDER,
                padx=10,
                pady=4,
            ).pack(side="left")

            if self.show_collected:
                owned_box = tk.Frame(wrap, bg=BG_PANEL, highlightthickness=1, highlightbackground=BORDER_SUBTLE)
                owned_box.pack(fill="x", pady=(2, 8), padx=(0, 4))
                inner_pad = tk.Frame(owned_box, bg=BG_PANEL)
                inner_pad.pack(fill="x", padx=10, pady=8)
                for row in st.owned:
                    r_line = tk.Frame(inner_pad, bg=BG_PANEL)
                    r_line.pack(fill="x", pady=1)
                    tk.Label(r_line, text="✓", bg=BG_PANEL, fg=OK, font=FONT_SMALL_BOLD).pack(side="left", padx=(0, 6))
                    tk.Label(r_line, text=collectible_name(row.item), bg=BG_PANEL, fg=TEXT_SUB, font=FONT_BODY).pack(side="left")
                    tk.Label(r_line, text=row.item.name_en, bg=BG_PANEL, fg=TEXT_MUTED, font=FONT_SMALL).pack(side="left", padx=(8, 0))

    def _toggle_collected(self, ach_id: str) -> None:
        self.show_collected = not self.show_collected
        self._render_detail(ach_id)

    def _build_item_card(self, parent: tk.Misc, row: CollectibleStatus, *, avail_w: int) -> None:
        cov_link = link_for_item(row.item.item_id)
        card = tk.Frame(
            parent,
            bg=BG_CARD,
            highlightthickness=1,
            highlightbackground=BORDER_GOLD if cov_link else BORDER,
        )
        card.pack(fill="x", pady=(0, 6), padx=(0, 4))

        tk.Frame(card, bg=EMBER if cov_link else MISS, width=3).pack(side="left", fill="y")

        pad = tk.Frame(card, bg=BG_CARD)
        pad.pack(side="left", fill="x", expand=True, padx=10, pady=8)

        head = tk.Frame(pad, bg=BG_CARD)
        head.pack(fill="x")

        tk.Label(head, text=collectible_name(row.item), bg=BG_CARD, fg=TEXT, font=FONT_BODY_BOLD).pack(side="left")
        tk.Label(head, text=row.item.name_en, bg=BG_CARD, fg=TEXT_MUTED, font=FONT_SMALL).pack(side="left", padx=(8, 0))

        if row.item.ng_cycle > 0:
            tk.Label(
                head,
                text=ng_badge_text(row.item.ng_cycle),
                bg=BADGE_NG_BG,
                fg=GOLD,
                font=FONT_SMALL_BOLD,
                padx=6,
                pady=1,
            ).pack(side="right")

        tk.Label(
            pad,
            text=collectible_how(row.item),
            bg=BG_CARD,
            fg=TEXT_SUB,
            font=FONT_SMALL,
            anchor="w",
            justify="left",
            wraplength=avail_w - 28,
        ).pack(fill="x", pady=(4, 0))

        # Smart covenant jump button right on the missing collectible card!
        if cov_link:
            offering_name = covenant_offering_name(cov_link.covenant_key)
            act_row = tk.Frame(pad, bg=BG_CARD)
            act_row.pack(fill="x", pady=(7, 0))
            PillButton(
                act_row,
                t("guide.farm_jump", name=offering_name, n=cov_link.required_count),
                lambda key=cov_link.covenant_key: self._on_jump_to_drop([key]),
                bg=EMBER_BG,
                hover_bg="#3d2618",
                fg=GOLD_BRIGHT,
                hover_fg="#fff2d0",
                border=BORDER_GOLD,
                font=FONT_SMALL_BOLD,
                padx=9,
                pady=3,
            ).pack(side="left")

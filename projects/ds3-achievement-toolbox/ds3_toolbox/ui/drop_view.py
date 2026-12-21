"""Offline drop-rate configuration view."""

from __future__ import annotations

import os
from pathlib import Path
import threading
import tkinter as tk
from tkinter import filedialog, messagebox
from typing import Callable, Dict, List, Optional

from ..drop.game_icons import game_dir_from_data0, load_covenant_icon_files
from ..drop.item_lot import COVENANT_ITEMS
from ..drop.locate import find_ds3_data0_candidates
from ..drop.service import (
    DropModError,
    apply_drop_mod,
    classify_data0,
    detect_modified_drop_quantity,
    resolve_input_path,
    restore_original_data0,
)
from ..guide.localize import covenant_item_name
from ..guide.tracker import GuideReport
from ..i18n import t
from ..paths import output_dir
from .theme import (
    BADGE_PIN_BG,
    BG_CARD,
    BG_CARD_ACTIVE,
    BG_DEEP,
    BG_INPUT,
    BG_PANEL,
    BORDER,
    BORDER_GOLD,
    BORDER_SUBTLE,
    FONT_BODY,
    FONT_BODY_BOLD,
    FONT_MONO,
    FONT_SECTION,
    FONT_SMALL,
    FONT_SMALL_BOLD,
    GOLD,
    GOLD_BRIGHT,
    MISS,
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
    ("covenant", "drop.mode_covenant_tk", "drop.mode_covenant_tk_tip"),
    ("all", "drop.mode_all_tk", "drop.mode_all_tk_tip"),
    ("all-fair", "drop.mode_fair_tk", "drop.mode_fair_tk_tip"),
)


class DropView(tk.Frame):
    """Offline drop-rate tool: select items, set quantity and mode, then generate a Mod pack."""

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
        self._busy = False
        self._icon_images: Dict[str, tk.PhotoImage] = {}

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
        tk.Label(w_top, text=t("drop.offline_banner"), bg=WARN_BG, fg=WARN_FG, font=FONT_BODY_BOLD).pack(side="left")
        make_badge(w_top, t("drop.must_offline"), bg="#3d1d18", fg=MISS, border=MISS_BORDER).pack(side="right")
        warn_desc = tk.Label(
            w_body,
            text=t("drop.warn_body"),
            bg=WARN_BG,
            fg="#e8c3b8",
            font=FONT_SMALL,
            anchor="w",
            justify="left",
            wraplength=self._px(780),
        )
        warn_desc.pack(fill="x", pady=(3, 0))
        auto_wrap(warn_desc, pad=8)

        # ── 2. Item selection actions ───────────────────────────────────────
        select_bar = tk.Frame(wrap, bg=BG_DEEP)
        select_bar.pack(fill="x", pady=(0, 10), padx=(0, 4))
        tk.Label(select_bar, text=t("drop.select_hint"), bg=BG_DEEP, fg=TEXT_SUB, font=FONT_SMALL).pack(side="left")
        PillButton(select_bar, t("drop.select_none"), lambda: self._set_all_covenants(False), padx=8, pady=3).pack(side="right")
        PillButton(select_bar, t("drop.select_all"), lambda: self._set_all_covenants(True), padx=8, pady=3).pack(side="right", padx=(0, 4))

        # ── 3. Data0.bdt Path Card ──────────────────────────────────────────
        path_card = tk.Frame(wrap, bg=BG_PANEL, highlightthickness=1, highlightbackground=BORDER)
        path_card.pack(fill="x", pady=(0, 10), padx=(0, 4))
        p_head = tk.Frame(path_card, bg=BG_PANEL)
        p_head.pack(fill="x", padx=12, pady=(9, 4))
        tk.Label(p_head, text=t("drop.file_label"), bg=BG_PANEL, fg=GOLD, font=FONT_SECTION).pack(side="left")
        self.backup_badge = make_badge(p_head, t("drop.status_vanilla"), bg=BG_CARD, fg=TEXT_MUTED)
        self.backup_badge.pack(side="right")

        p_row = tk.Frame(path_card, bg=BG_PANEL)
        p_row.pack(fill="x", padx=12, pady=(2, 10))
        PillButton(p_row, t("settings.rescan"), lambda: self._scan_game(silent=False), font=FONT_SMALL_BOLD, padx=10, pady=5).pack(side="right")
        PillButton(p_row, t("drop.browse_ellipsis"), self._browse, font=FONT_SMALL_BOLD, padx=10, pady=5).pack(side="right", padx=(0, 6))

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

        # ── 4. Quantity + covenant cards ────────────────────────────────────
        mid = tk.Frame(wrap, bg=BG_DEEP)
        mid.pack(fill="x", pady=(0, 10), padx=(0, 4))
        mid.columnconfigure(0, weight=10, uniform="drop_cfg")
        mid.columnconfigure(1, weight=12, uniform="drop_cfg")

        qty_card = tk.Frame(mid, bg=BG_PANEL, highlightthickness=1, highlightbackground=BORDER)
        qty_card.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        tk.Label(qty_card, text=t("drop.qty_label"), bg=BG_PANEL, fg=GOLD, font=FONT_SECTION).pack(anchor="w", padx=12, pady=(10, 6))
        tk.Label(qty_card, text=t("drop.qty_unified"), bg=BG_PANEL, fg=TEXT_SUB, font=FONT_SMALL).pack(anchor="w", padx=12, pady=(0, 8))
        param_row1 = tk.Frame(qty_card, bg=BG_PANEL)
        param_row1.pack(fill="x", padx=12, pady=(0, 12))
        tk.Label(param_row1, text=t("drop.qty_range"), bg=BG_PANEL, fg=TEXT_SUB, font=FONT_SMALL).pack(side="left")
        q_box = tk.Frame(param_row1, bg=BG_INPUT, highlightthickness=1, highlightbackground=BORDER)
        q_box.pack(side="right")
        tk.Entry(q_box, textvariable=self.quantity_var, width=8, bg=BG_INPUT, fg=TEXT, insertbackground=GOLD, relief="flat", bd=0, font=FONT_BODY).pack(padx=6, pady=3)

        cov_card = tk.Frame(mid, bg=BG_PANEL, highlightthickness=1, highlightbackground=BORDER)
        cov_card.grid(row=0, column=1, sticky="nsew", padx=(4, 0))
        c_head = tk.Frame(cov_card, bg=BG_PANEL)
        c_head.pack(fill="x", padx=12, pady=(10, 6))
        tk.Label(c_head, text=t("drop.cov_scope"), bg=BG_PANEL, fg=GOLD, font=FONT_SECTION).pack(side="left")
        self.cov_count_lbl = tk.Label(c_head, text=t("drop.selected_n", n=7, total=7), bg=BG_PANEL, fg=TEXT_MUTED, font=FONT_SMALL)
        self.cov_count_lbl.pack(side="right")

        self.cov_list_box = tk.Frame(cov_card, bg=BG_PANEL)
        self.cov_list_box.pack(fill="both", expand=True, padx=10, pady=(0, 8))
        self._render_covenant_cards()

        actions = tk.Frame(wrap, bg=BG_DEEP)
        actions.pack(fill="x", pady=(0, 10), padx=(0, 4))

        self.apply_btn = PillButton(
            actions,
            t("drop.apply"),
            self._apply,
            bg=BADGE_PIN_BG,
            hover_bg="#3d2f1b",
            fg=GOLD_BRIGHT,
            hover_fg="#fff2d0",
            border=BORDER_GOLD,
            font=FONT_SMALL_BOLD,
            padx=13,
            pady=6,
        )
        self.apply_btn.pack(side="left", padx=(0, 6))

        self.restore_btn = PillButton(
            actions,
            t("drop.restore_simple"),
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
        self._action_buttons = [self.apply_btn, self.restore_btn]

        self.report_text = tk.Text(wrap, height=1)
        self.report_text.pack_forget()

    def update_data(self, report: Optional[GuideReport]) -> None:
        self._report = report
        self._render_covenant_cards()
        self._refresh_backup_badge()

    def apply_covenant_selection(self, keys: Optional[List[str]]) -> None:
        if keys:
            key_set = set(keys)
            for item in COVENANT_ITEMS:
                self.selected_covenants[item.key] = item.key in key_set
            self._render_covenant_cards()
            names = "、".join(covenant_item_name(item) for item in COVENANT_ITEMS if item.key in key_set)
            self._on_toast(t("drop.selected", names=names), GOLD_BRIGHT)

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
        self.cov_count_lbl.configure(text=t("drop.selected_n", n=selected_cnt, total=len(COVENANT_ITEMS)))

        icon_files = load_covenant_icon_files(game_dir_from_data0(self.input_var.get().strip()))
        for item in COVENANT_ITEMS:
            checked = self.selected_covenants.get(item.key, False)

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

            stripe_col = GOLD if checked else BG_CARD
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

            icon_path = icon_files.get(item.key)
            if icon_path and icon_path.is_file():
                try:
                    photo = tk.PhotoImage(file=str(icon_path))
                    if photo.width() > 36:
                        factor = max(1, photo.width() // 36)
                        photo = photo.subsample(factor, factor)
                    self._icon_images[item.key] = photo
                    tk.Label(top, image=photo, bg=card_bg).pack(side="left", padx=(0, 6))
                except tk.TclError:
                    pass

            name_lbl = tk.Label(
                top,
                text=covenant_item_name(item),
                bg=card_bg,
                fg=GOLD_BRIGHT if checked else TEXT,
                font=FONT_BODY_BOLD,
            )
            name_lbl.pack(side="left")

            if item.key == "ornament":
                badge = make_badge(top, "DLC2", bg=BG_PANEL, fg=TEXT_MUTED, padx=5, pady=1)
                badge.pack(side="right")

            def _bind_toggle(w: tk.Misc, k: str = item.key) -> None:
                w.bind("<Button-1>", lambda _e: self._toggle_covenant(k))
                for ch in w.winfo_children():
                    _bind_toggle(ch, k)

            _bind_toggle(card)

    def _set_mode(self, mode: str) -> None:
        self.mode_var.set(mode)
        self._refresh_mode_cards()

    def _refresh_mode_cards(self) -> None:
        return

    def _refresh_backup_badge(self) -> None:
        path = resolve_input_path(self.input_var.get())
        state = classify_data0(path if path and path.is_file() else None)
        if state.kind in {"modified", "modified_no_backup"}:
            qty = detect_modified_drop_quantity(path)
            text = t("drop.status_modified_qty", qty=qty) if qty else t("drop.status_modified")
            fg = WARN_FG
        elif state.kind == "vanilla":
            text = t("drop.status_vanilla")
            fg = OK
        elif state.kind == "unknown":
            text = t("drop.status_unknown")
            fg = WARN_FG
        else:
            text = t("drop.file_missing")
            fg = TEXT_MUTED
        try:
            self.backup_badge.configure(text=text, fg=fg)
        except tk.TclError:
            pass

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
            raise DropModError(t("drop.need_file"))
        return path

    def _selected_covenant_keys(self) -> List[str]:
        keys = [k for k, v in self.selected_covenants.items() if v]
        if not keys:
            raise DropModError(t("drop.need_items"))
        return keys

    def _quantity(self) -> Optional[int]:
        raw = self.quantity_var.get().strip()
        if not raw or raw == "1":
            return None if raw != "1" else 1
        try:
            value = int(raw)
        except ValueError as exc:
            raise DropModError(t("drop.qty_invalid")) from exc
        if not (1 <= value <= 99):
            raise DropModError(t("drop.qty_invalid"))
        return value

    def _scan_game(self, *, silent: bool) -> None:
        found = find_ds3_data0_candidates()
        if found:
            self.input_var.set(str(found[0]))
            self._refresh_backup_badge()
            extra = t("drop.scan_extra", n=len(found) - 1) if len(found) > 1 else ""
            if not silent:
                self._on_toast(t("drop.scan_found", extra=extra), OK)
                self._set_report(t("drop.scan_paths", paths="\n".join(str(p) for p in found)))
        else:
            self._refresh_backup_badge()
            if not silent:
                self._on_toast(t("drop.scan_missing"), MISS)
                self._set_report(t("drop.scan_none_report"))

    def _browse(self) -> None:
        chosen = self._run_modal(
            lambda: filedialog.askopenfilename(
                parent=self.winfo_toplevel(),
                title=t("drop.browse_title"),
                filetypes=[("Data0.bdt", "Data0.bdt"), (t("file.all_short"), "*.*")],
            )
        )
        if isinstance(chosen, str) and chosen:
            self.input_var.set(chosen)
            self._refresh_backup_badge()
            self._on_toast(t("drop.chosen", name=Path(chosen).name), GOLD_BRIGHT)

    def _run_bg(self, work: Callable[[], str], ok_status: str) -> None:
        if self._busy:
            return
        self._set_busy(True)
        self._on_toast(t("drop.busy_toast"), GOLD_BRIGHT)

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
        self._run_modal(lambda: messagebox.showerror(t("drop.fail_title"), str(exc), parent=self.winfo_toplevel()))

    def _apply(self) -> None:
        def work() -> str:
            installed = apply_drop_mod(
                self._current_input(),
                mode="covenant",
                covenant_keys=self._selected_covenant_keys(),
                quantity=self._quantity(),
            )
            return installed.message

        self._run_bg(work, t("drop.apply_ok"))

    def _restore(self) -> None:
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

        self._run_bg(work, t("drop.restore_done"))

    def _open_output(self) -> None:
        path = output_dir()
        path.mkdir(parents=True, exist_ok=True)
        os.startfile(path)  # type: ignore[attr-defined]

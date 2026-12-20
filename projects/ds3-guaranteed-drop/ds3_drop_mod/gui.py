"""Dark-gold desktop window for the DS3 guaranteed drop tool."""

from __future__ import annotations

import ctypes
import os
from pathlib import Path
import threading
import tkinter as tk
from tkinter import filedialog, messagebox
from typing import Callable, Optional

from . import __version__
from .item_lot import COVENANT_ITEMS
from .locate import find_ds3_data0_candidates
from .paths import app_icon_path, output_dir
from .service import (
    DropModError,
    generate_mod,
    inspect_data0,
    install_generated_mod,
    parse_extra_goods,
    resolve_input_path,
    restore_original_data0,
)

BG_DEEP = "#0c0b0a"
BG_PANEL = "#13110f"
BG_CARD = "#1a1714"
BG_CARD_HOVER = "#231e19"
BG_INPUT = "#181512"
BORDER = "#2b241c"
BORDER_GOLD = "#5c4727"
GOLD = "#d8b46c"
GOLD_BRIGHT = "#f2d699"
GOLD_DIM = "#8f7545"
EMBER = "#e07a3a"
TEXT = "#efe6d5"
TEXT_SUB = "#b8a991"
TEXT_MUTED = "#7e715e"
OK = "#6bc082"
MISS = "#e07466"
WARN_BG = "#2b1715"

FONT_FAMILY = "Microsoft YaHei UI"
FONT_TITLE = (FONT_FAMILY, 13, "bold")
FONT_BODY = (FONT_FAMILY, 9)
FONT_BODY_BOLD = (FONT_FAMILY, 9, "bold")
FONT_SMALL = (FONT_FAMILY, 8)
FONT_SMALL_BOLD = (FONT_FAMILY, 8, "bold")

MODE_OPTIONS = (
    ("covenant", "仅誓约道具必掉", "只改 7 种誓约道具"),
    ("all", "全物品必掉 · 誓约优先", "小怪必掉东西，誓约组 100% 出誓约"),
    ("all-fair", "全物品必掉 · 保留权重", "去掉空掉落，保留原版物品比例"),
)


def _enable_dpi_awareness() -> None:
    if os.name != "nt":
        return
    try:
        ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
        return
    except Exception:
        pass
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def _make_button(
    parent: tk.Misc,
    text: str,
    command: Callable[[], None],
    *,
    bg: str = BG_CARD,
    fg: str = TEXT_SUB,
    hover_bg: str = BG_CARD_HOVER,
    hover_fg: str = GOLD_BRIGHT,
    border: str = BORDER,
    padx: int = 12,
    pady: int = 6,
    font: tuple = FONT_SMALL_BOLD,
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
    btn._enabled = True  # type: ignore[attr-defined]

    def _enter(_e: object) -> None:
        if getattr(btn, "_enabled", True):
            btn.configure(bg=btn._hover_bg, fg=btn._hover_fg)  # type: ignore[attr-defined]

    def _leave(_e: object) -> None:
        if getattr(btn, "_enabled", True):
            btn.configure(bg=btn._base_bg, fg=btn._base_fg)  # type: ignore[attr-defined]

    def _click(_e: object) -> None:
        if getattr(btn, "_enabled", True):
            command()

    btn.bind("<Enter>", _enter)
    btn.bind("<Leave>", _leave)
    btn.bind("<Button-1>", _click)
    return btn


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


class DropModApp:
    def __init__(self, prefilled_input: Optional[Path] = None) -> None:
        _enable_dpi_awareness()
        self.root = tk.Tk()
        self.root.title("黑暗之魂 3 誓约物掉落工具")
        apply_window_icon(self.root)
        self.root.configure(bg=BG_DEEP)
        self.root.minsize(1000, 740)
        self.root.geometry("1120x820")

        self.input_var = tk.StringVar()
        self.mode_var = tk.StringVar(value="covenant")
        self.quantity_var = tk.StringVar(value="1")
        self.extra_var = tk.StringVar()
        self.status_var = tk.StringVar(value="准备就绪。本工具会改掉落表，必须离线使用。")
        self.covenant_vars = {item.key: tk.BooleanVar(value=True) for item in COVENANT_ITEMS}
        self._busy = False
        self._mode_buttons: dict[str, tk.Label] = {}

        self._build()
        if prefilled_input and prefilled_input.is_file():
            self.input_var.set(str(prefilled_input))
            self._set_status(f"已载入指定文件：{prefilled_input}", GOLD)
        else:
            self._scan_game(silent=True)

    def _build(self) -> None:
        tk.Frame(self.root, bg=GOLD_DIM, height=2).pack(fill="x")

        header = tk.Frame(self.root, bg=BG_PANEL)
        header.pack(fill="x")
        tk.Label(header, text="◆", bg=BG_PANEL, fg=EMBER, font=(FONT_FAMILY, 12, "bold")).pack(side="left", padx=(16, 8), pady=12)
        tk.Label(header, text="黑暗之魂 3 · 誓约物掉落工具", bg=BG_PANEL, fg=GOLD_BRIGHT, font=FONT_TITLE).pack(side="left")
        tk.Label(header, text=f"v{__version__}", bg=BG_PANEL, fg=TEXT_MUTED, font=FONT_SMALL).pack(side="left", padx=(8, 0))
        tk.Label(
            header,
            text="必须离线",
            bg=WARN_BG,
            fg=MISS,
            font=FONT_SMALL_BOLD,
            padx=8,
            pady=3,
        ).pack(side="right", padx=16)

        warn = tk.Frame(self.root, bg=WARN_BG)
        warn.pack(fill="x")
        tk.Label(
            warn,
            text="本工具会修改掉落表。挂着 Mod 时切勿连接官方服务器，否则可能软封号。默认只生成 Mod 包，不改游戏原文件。",
            bg=WARN_BG,
            fg="#ffd4ce",
            font=FONT_SMALL,
            anchor="w",
            padx=16,
            pady=7,
        ).pack(fill="x")

        body = tk.Frame(self.root, bg=BG_DEEP)
        body.pack(fill="both", expand=True, padx=16, pady=12)

        path_card = tk.Frame(body, bg=BG_CARD, highlightthickness=1, highlightbackground=BORDER)
        path_card.pack(fill="x")
        tk.Label(path_card, text="游戏 Data0.bdt", bg=BG_CARD, fg=GOLD, font=FONT_BODY_BOLD).pack(anchor="w", padx=12, pady=(10, 4))
        path_row = tk.Frame(path_card, bg=BG_CARD)
        path_row.pack(fill="x", padx=12, pady=(0, 12))
        _make_button(path_row, "重新扫描", lambda: self._scan_game(silent=False)).pack(side="right")
        _make_button(path_row, "浏览", self._browse).pack(side="right", padx=(0, 6))
        self.path_entry = tk.Entry(
            path_row,
            textvariable=self.input_var,
            bg=BG_INPUT,
            fg=TEXT,
            insertbackground=GOLD,
            relief="flat",
            font=FONT_BODY,
        )
        self.path_entry.pack(side="left", fill="x", expand=True, ipady=5, padx=(0, 8))

        mid = tk.Frame(body, bg=BG_DEEP)
        mid.pack(fill="x", pady=(12, 0))

        mode_card = tk.Frame(mid, bg=BG_CARD, highlightthickness=1, highlightbackground=BORDER)
        mode_card.pack(side="left", fill="both", expand=True, padx=(0, 8))
        tk.Label(mode_card, text="掉落模式", bg=BG_CARD, fg=GOLD, font=FONT_BODY_BOLD).pack(anchor="w", padx=12, pady=(10, 6))
        for key, title, desc in MODE_OPTIONS:
            row = tk.Frame(mode_card, bg=BG_CARD)
            row.pack(fill="x", padx=12, pady=3)
            btn = _make_button(row, title, lambda k=key: self._set_mode(k), padx=10, pady=5)
            btn.pack(side="left")
            tk.Label(row, text=desc, bg=BG_CARD, fg=TEXT_MUTED, font=FONT_SMALL).pack(side="left", padx=8)
            self._mode_buttons[key] = btn
        self._refresh_mode_buttons()

        opt = tk.Frame(mode_card, bg=BG_CARD)
        opt.pack(fill="x", padx=12, pady=(8, 12))
        tk.Label(opt, text="单次掉落数量", bg=BG_CARD, fg=TEXT_SUB, font=FONT_SMALL).pack(side="left")
        tk.Entry(opt, textvariable=self.quantity_var, width=6, bg=BG_INPUT, fg=TEXT, insertbackground=GOLD, relief="flat", font=FONT_BODY).pack(side="left", padx=(8, 16), ipady=3)
        tk.Label(opt, text="额外 Goods ID", bg=BG_CARD, fg=TEXT_SUB, font=FONT_SMALL).pack(side="left")
        tk.Entry(opt, textvariable=self.extra_var, width=18, bg=BG_INPUT, fg=TEXT, insertbackground=GOLD, relief="flat", font=FONT_BODY).pack(side="left", padx=(8, 0), ipady=3)

        cov_card = tk.Frame(mid, bg=BG_CARD, highlightthickness=1, highlightbackground=BORDER, width=400)
        cov_card.pack(side="left", fill="both")
        cov_card.pack_propagate(False)
        tk.Label(cov_card, text="誓约道具", bg=BG_CARD, fg=GOLD, font=FONT_BODY_BOLD).pack(anchor="w", padx=12, pady=(10, 6))
        cov_canvas = tk.Canvas(cov_card, bg=BG_CARD, highlightthickness=0, bd=0)
        cov_scroll = tk.Scrollbar(cov_card, command=cov_canvas.yview)
        cov_inner = tk.Frame(cov_canvas, bg=BG_CARD)
        cov_inner.bind("<Configure>", lambda _e: cov_canvas.configure(scrollregion=cov_canvas.bbox("all")))
        cov_canvas.create_window((0, 0), window=cov_inner, anchor="nw")
        cov_canvas.configure(yscrollcommand=cov_scroll.set)
        cov_scroll.pack(side="right", fill="y", pady=(0, 8))
        cov_canvas.pack(side="left", fill="both", expand=True, padx=(8, 0), pady=(0, 8))
        for item in COVENANT_ITEMS:
            row = tk.Frame(cov_inner, bg=BG_CARD)
            row.pack(fill="x", padx=8, pady=3)
            cb = tk.Checkbutton(
                row,
                text=item.name_zh,
                variable=self.covenant_vars[item.key],
                bg=BG_CARD,
                fg=TEXT,
                selectcolor=BG_INPUT,
                activebackground=BG_CARD,
                activeforeground=GOLD_BRIGHT,
                font=FONT_BODY,
                anchor="w",
            )
            cb.pack(anchor="w")
            tk.Label(row, text=item.enemy_hint_zh, bg=BG_CARD, fg=TEXT_MUTED, font=FONT_SMALL, wraplength=350, justify="left").pack(anchor="w", padx=(22, 0))

        actions = tk.Frame(body, bg=BG_DEEP)
        actions.pack(fill="x", pady=(12, 8))
        self.inspect_btn = _make_button(actions, "只读检查掉率", self._inspect)
        self.inspect_btn.pack(side="left", padx=(0, 6))
        self.generate_btn = _make_button(
            actions,
            "生成 Mod 包",
            self._generate,
            bg="#2e2415",
            fg=GOLD_BRIGHT,
            border=BORDER_GOLD,
        )
        self.generate_btn.pack(side="left", padx=(0, 6))
        self.install_btn = _make_button(actions, "备份并安装到游戏", self._install)
        self.install_btn.pack(side="left", padx=(0, 6))
        self.restore_btn = _make_button(actions, "还原原版", self._restore)
        self.restore_btn.pack(side="left", padx=(0, 6))
        _make_button(actions, "打开输出目录", self._open_output).pack(side="right")

        report_card = tk.Frame(body, bg=BG_CARD, highlightthickness=1, highlightbackground=BORDER)
        report_card.pack(fill="both", expand=True)
        tk.Label(report_card, text="结果与报告", bg=BG_CARD, fg=GOLD, font=FONT_BODY_BOLD).pack(anchor="w", padx=12, pady=(10, 4))
        text_wrap = tk.Frame(report_card, bg=BG_CARD)
        text_wrap.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        self.report = tk.Text(
            text_wrap,
            bg=BG_INPUT,
            fg=TEXT,
            insertbackground=GOLD,
            relief="flat",
            font=FONT_SMALL,
            wrap="word",
            padx=10,
            pady=8,
        )
        scroll = tk.Scrollbar(text_wrap, command=self.report.yview)
        self.report.configure(yscrollcommand=scroll.set)
        self.report.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        self._set_report(
            "使用步骤：\n"
            "1. 确认已自动找到本机 Data0.bdt，或手动浏览选择。\n"
            "2. 选择掉落模式和誓约道具，先点「只读检查掉率」。\n"
            "3. 点「生成 Mod 包」。推荐把 output\\mod、modengine.ini 与 Mod Engine 的 dinput8.dll 放到 Game 目录。\n"
            "4. 必须离线游玩。刷完后点「还原原版」，再恢复联机。\n"
        )
        self.root.update_idletasks()
        self._place_window()
        self.root.after(80, self._place_window)

        footer = tk.Frame(self.root, bg=BG_PANEL, height=28)
        footer.pack(fill="x")
        footer.pack_propagate(False)
        self.status_lbl = tk.Label(footer, textvariable=self.status_var, bg=BG_PANEL, fg=TEXT_MUTED, font=FONT_SMALL, anchor="w")
        self.status_lbl.pack(side="left", padx=16, fill="y")

    def _place_window(self) -> None:
        self.root.update_idletasks()
        width = max(1120, self.root.winfo_reqwidth() + 24)
        height = max(820, self.root.winfo_reqheight() + 24)
        screen_w = self.root.winfo_screenwidth()
        screen_h = self.root.winfo_screenheight()
        width = min(width, max(1000, screen_w - 80))
        height = min(height, max(740, screen_h - 80))
        x = max(20, (screen_w - width) // 2)
        y = max(20, (screen_h - height) // 2)
        self.root.geometry(f"{width}x{height}+{x}+{y}")

    def _set_mode(self, mode: str) -> None:
        self.mode_var.set(mode)
        self._refresh_mode_buttons()

    def _refresh_mode_buttons(self) -> None:
        current = self.mode_var.get()
        for key, btn in self._mode_buttons.items():
            active = key == current
            btn._base_bg = "#2e2415" if active else BG_CARD  # type: ignore[attr-defined]
            btn._base_fg = GOLD_BRIGHT if active else TEXT_SUB  # type: ignore[attr-defined]
            btn.configure(
                bg=btn._base_bg,  # type: ignore[attr-defined]
                fg=btn._base_fg,  # type: ignore[attr-defined]
                highlightbackground=BORDER_GOLD if active else BORDER,
            )

    def _set_status(self, text: str, color: str = TEXT_MUTED) -> None:
        self.status_var.set(text)
        self.status_lbl.configure(fg=color)

    def _set_report(self, text: str) -> None:
        self.report.configure(state="normal")
        self.report.delete("1.0", "end")
        self.report.insert("1.0", text)
        self.report.configure(state="disabled")

    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        for btn in (self.inspect_btn, self.generate_btn, self.install_btn, self.restore_btn):
            btn._enabled = not busy  # type: ignore[attr-defined]
            btn.configure(fg=TEXT_MUTED if busy else btn._base_fg)  # type: ignore[attr-defined]

    def _current_input(self) -> Path:
        path = resolve_input_path(self.input_var.get())
        if path is None or not path.is_file():
            raise DropModError("请先选择有效的 Data0.bdt。")
        return path

    def _selected_covenants(self) -> list[str]:
        keys = [key for key, var in self.covenant_vars.items() if var.get()]
        if self.mode_var.get() != "all-fair" and not keys:
            raise DropModError("请至少选择一种誓约道具。")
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
            extra = f" 另找到 {len(found) - 1} 处" if len(found) > 1 else ""
            self._set_status(f"已自动找到 Data0.bdt{extra}", OK)
            if not silent:
                self._set_report("已扫描到以下路径：\n" + "\n".join(str(p) for p in found))
        else:
            self._set_status("未自动找到 Data0.bdt，请手动浏览选择。", MISS)
            if not silent:
                self._set_report("未扫描到黑魂 3 的 Data0.bdt。请点击「浏览」选择 Game\\Data0.bdt。")

    def _browse(self) -> None:
        chosen = filedialog.askopenfilename(
            title="选择黑暗之魂 3 的 Data0.bdt",
            filetypes=[("Data0.bdt", "Data0.bdt"), ("所有文件", "*.*")],
        )
        if chosen:
            self.input_var.set(chosen)
            self._set_status(f"已选择：{chosen}", GOLD)

    def _run_bg(self, work: Callable[[], str], ok_status: str) -> None:
        if self._busy:
            return
        self._set_busy(True)
        self._set_status("正在处理，请稍候…", GOLD)

        def runner() -> None:
            try:
                text = work()
                self.root.after(0, lambda: self._finish_ok(text, ok_status))
            except Exception as exc:
                self.root.after(0, lambda: self._finish_err(exc))

        threading.Thread(target=runner, daemon=True).start()

    def _finish_ok(self, text: str, status: str) -> None:
        self._set_busy(False)
        self._set_report(text)
        self._set_status(status, OK)

    def _finish_err(self, exc: Exception) -> None:
        self._set_busy(False)
        self._set_status(str(exc), MISS)
        messagebox.showerror("操作失败", str(exc))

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
                covenant_keys=self._selected_covenants(),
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
        if not messagebox.askyesno(
            "确认离线安装",
            "将备份原版 Data0.bdt 并直接写入游戏目录。\n\n"
            "安装后必须在 Steam 离线模式下游玩，否则可能软封号。\n"
            "是否继续？",
        ):
            return

        def work() -> str:
            source = self._current_input()
            generated = generate_mod(
                source,
                output=output_dir(),
                mode=self.mode_var.get(),
                covenant_keys=self._selected_covenants(),
                extra_goods_ids=parse_extra_goods(self.extra_var.get()),
                quantity=self._quantity(),
            )
            installed = install_generated_mod(source, generated)
            return installed.message + "\n\n" + generated.report_text

        self._run_bg(work, "已安装。请先切到 Steam 离线模式再启动游戏。")

    def _restore(self) -> None:
        if not messagebox.askyesno("还原原版", "将从备份还原游戏目录中的 Data0.bdt。请先完全退出游戏。是否继续？"):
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

        self._run_bg(work, "原版已还原。可以切回 Steam 在线模式。")

    def _open_output(self) -> None:
        path = output_dir()
        path.mkdir(parents=True, exist_ok=True)
        os.startfile(path)  # type: ignore[attr-defined]

    def run(self) -> None:
        self.root.after(0, self._place_window)
        self.root.after(250, self._place_window)
        self.root.mainloop()


def run_gui(*, prefilled_input: Optional[Path] = None) -> None:
    DropModApp(prefilled_input=prefilled_input).run()

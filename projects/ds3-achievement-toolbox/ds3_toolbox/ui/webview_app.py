"""WebView2 Desktop Shell with Synchronized Win32 Click-Through Mini HUD & Global Hotkeys."""

from __future__ import annotations

import ctypes
from ctypes import wintypes
import json
import os
from pathlib import Path
import queue
import threading
import time
import tkinter as tk
from typing import Optional

from ..guide.tracker import AchievementStatus, GuideReport
from ..i18n import ensure_initialized, t
from ..paths import app_icon_path, web_ui_dir
from .mini_hud import MiniHudWindow
from .web_bridge import ToolboxController, WEB_ALPHAS
from .win32_overlay import (
    DWMWCP_ROUND,
    GWL_EXSTYLE,
    IS_WINDOWS,
    VK_F5,
    VK_F6,
    VK_F7,
    VK_F8,
    VK_F9,
    VK_F10,
    WS_EX_LAYERED,
    activate_window,
    apply_dwm_modern_style,
    enable_dpi_awareness,
    is_key_down,
)

WM_SETICON = 0x0080
ICON_SMALL = 0
ICON_BIG = 1
IMAGE_ICON = 1
LR_LOADFROMFILE = 0x0010
LR_DEFAULTSIZE = 0x0040
LWA_ALPHA = 0x0002


def _set_win32_icon(hwnd: int, ico_path: Optional[Path]) -> None:
    if not IS_WINDOWS or not hwnd or not ico_path or not ico_path.is_file():
        return
    try:
        user32 = ctypes.windll.user32
        user32.LoadImageW.argtypes = [
            wintypes.HINSTANCE,
            wintypes.LPCWSTR,
            wintypes.UINT,
            ctypes.c_int,
            ctypes.c_int,
            wintypes.UINT,
        ]
        user32.LoadImageW.restype = wintypes.HANDLE
        h_big = user32.LoadImageW(None, str(ico_path), IMAGE_ICON, 48, 48, LR_LOADFROMFILE)
        h_small = user32.LoadImageW(None, str(ico_path), IMAGE_ICON, 16, 16, LR_LOADFROMFILE)
        if h_big:
            user32.SendMessageW(wintypes.HWND(hwnd), WM_SETICON, ICON_BIG, h_big)
        if h_small:
            user32.SendMessageW(wintypes.HWND(hwnd), WM_SETICON, ICON_SMALL, h_small)
    except Exception:
        pass


def _set_win32_alpha(hwnd: int, alpha: float) -> None:
    if not IS_WINDOWS or not hwnd:
        return
    try:
        user32 = ctypes.windll.user32
        get_fn = getattr(user32, "GetWindowLongPtrW", None) or user32.GetWindowLongW
        set_fn = getattr(user32, "SetWindowLongPtrW", None) or user32.SetWindowLongW
        get_fn.argtypes = [wintypes.HWND, ctypes.c_int]
        get_fn.restype = ctypes.c_ssize_t
        set_fn.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_ssize_t]
        set_fn.restype = ctypes.c_ssize_t

        ex = int(get_fn(hwnd, GWL_EXSTYLE))
        alpha_byte = max(64, min(255, int(round(alpha * 255))))
        if alpha_byte >= 255:
            if ex & WS_EX_LAYERED:
                user32.SetLayeredWindowAttributes(wintypes.HWND(hwnd), 0, 255, LWA_ALPHA)
                set_fn(hwnd, GWL_EXSTYLE, ex & ~WS_EX_LAYERED)
        else:
            if not (ex & WS_EX_LAYERED):
                set_fn(hwnd, GWL_EXSTYLE, ex | WS_EX_LAYERED)
            user32.SetLayeredWindowAttributes(wintypes.HWND(hwnd), 0, alpha_byte, LWA_ALPHA)
    except Exception:
        pass


def _get_webview_hwnd(window: object, fallback_title: str) -> int:
    if not IS_WINDOWS:
        return 0
    try:
        native = getattr(window, "native", None)
        if native is not None and hasattr(native, "Handle"):
            handle = native.Handle
            if hasattr(handle, "ToInt64"):
                return int(handle.ToInt64())
            return int(handle)
    except Exception:
        pass
    try:
        hwnd = ctypes.windll.user32.FindWindowW(None, fallback_title)
        if hwnd:
            return int(hwnd)
    except Exception:
        pass
    return 0


class _MiniHudThread:
    """Dedicated Tk thread hosting the lightweight Win32 click-through Mini HUD."""

    def __init__(
        self,
        *,
        on_expand: callable,
        on_cycle_pinned: callable,
    ) -> None:
        self._on_expand = on_expand
        self._on_cycle_pinned = on_cycle_pinned
        self._queue: "queue.Queue[tuple]" = queue.Queue()
        self._thread: Optional[threading.Thread] = None
        self._ready = threading.Event()
        self._stopped = threading.Event()
        self._visible = False
        self._dock_side = "right"

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._thread = threading.Thread(target=self._run, name="DS3MiniHudThread", daemon=True)
        self._thread.start()
        self._ready.wait(timeout=4.0)

    def post(self, cmd: str, *args: object) -> None:
        if not self._stopped.is_set():
            self._queue.put((cmd, args))

    def stop(self) -> None:
        self.post("quit")
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=1.5)

    def _run(self) -> None:
        try:
            root = tk.Tk()
            root.withdraw()
            try:
                dpi = max(1.0, float(root.tk.call("tk", "scaling")) / 1.3333333)
            except Exception:
                dpi = 1.0
            px = lambda logical: max(1, int(round(logical * dpi)))

            hud = MiniHudWindow(
                root,
                px=px,
                on_expand=self._on_expand,
                on_cycle_pinned=self._on_cycle_pinned,
            )
            hud.hide()
            self._ready.set()

            tick = 0

            def pump() -> None:
                nonlocal tick
                while True:
                    try:
                        cmd, args = self._queue.get_nowait()
                    except queue.Empty:
                        break
                    if cmd == "quit":
                        self._stopped.set()
                        hud.destroy()
                        root.quit()
                        return
                    elif cmd == "render":
                        report, status, dock_side = args
                        self._dock_side = dock_side
                        hud.render(report, status)
                        if self._visible:
                            hud.position(dock_side=self._dock_side)
                            hud.apply_styles()
                    elif cmd == "show":
                        dock_side = args[0] if args else self._dock_side
                        self._dock_side = dock_side
                        self._visible = True
                        hud.win.deiconify()
                        hud.win.attributes("-topmost", True)
                        hud.win.update_idletasks()
                        hud.position(dock_side=self._dock_side)
                        hud.apply_styles()
                    elif cmd == "hide":
                        self._visible = False
                        hud.hide()
                    elif cmd == "set_click_through":
                        hud.click_through = bool(args[0])
                        report, status = args[1], args[2]
                        hud.render(report, status)
                        if self._visible:
                            hud.position(dock_side=self._dock_side)
                            hud.apply_styles()
                    elif cmd == "reset_pos":
                        hud._pos = None
                        self._dock_side = str(args[0])
                        if self._visible:
                            hud.position(dock_side=self._dock_side)

                tick += 1
                if self._visible and tick % 10 == 0:
                    hud.keep_topmost()
                root.after(60, pump)

            root.after(60, pump)
            root.mainloop()
            try:
                root.destroy()
            except Exception:
                pass
            del hud
            del root
        except Exception:
            self._ready.set()
            self._stopped.set()


class WebViewToolboxApp:
    """Modern WebView2 desktop shell coordinated with the Win32 click-through Mini HUD."""

    @property
    def WINDOW_TITLE(self) -> str:
        return t("app.window_title")

    def __init__(
        self,
        *,
        start_mini: bool = False,
        initial_tab: str = "overview",
        prefilled_data0: Optional[Path] = None,
    ) -> None:
        enable_dpi_awareness()
        self._start_mini = start_mini
        self._mode = "mini" if start_mini else "drawer"
        self._last_visible_mode = self._mode
        self._maximized = False
        self._closing = threading.Event()
        self._window = None
        self._hwnd = 0

        self._save_mtime = 0.0
        self._steam_mtime = 0.0

        self._hud = _MiniHudThread(
            on_expand=lambda: self.switch_mode("drawer"),
            on_cycle_pinned=self._on_hud_cycle_pinned,
        )

        self.controller = ToolboxController(
            initial_tab=initial_tab,
            prefilled_data0=prefilled_data0,
            on_report_updated=self._sync_hud_from_report,
            on_prefs_changed=self._apply_window_prefs,
            on_switch_mini=lambda: self.switch_mode("mini"),
            on_toggle_passthrough=self._toggle_mini_click_through,
            on_reset_mini_pos=self._reset_mini_pos,
            on_window_action=self._handle_window_action,
            on_browse_data0=self._browse_data0_dialog,
            on_browse_save=self._browse_save_dialog,
            on_browse_backup_dir=self._browse_backup_dir_dialog,
        )
        self._capture_mtimes()

    def _find_pinned_status(self, report: Optional[GuideReport], pinned_id: Optional[str]) -> Optional[AchievementStatus]:
        if not report or not pinned_id:
            return None
        return next((a for a in report.achievements if a.definition.ach_id == pinned_id), None)

    def _sync_hud_from_report(self, report: Optional[GuideReport], pinned_id: Optional[str]) -> None:
        status = self._find_pinned_status(report, pinned_id)
        self._hud.post("render", report, status, self.controller.dock_side)

    def _on_hud_cycle_pinned(self, step: int) -> None:
        self._cycle_hud_achievement(step)

    def _cycle_hud_achievement(self, step: int) -> None:
        if self._closing.is_set():
            return
        self.controller.cycle_pinned(step)
        self._push_state_to_web()

    def _push_state_to_web(self) -> None:
        if not self._window or self._closing.is_set():
            return
        try:
            payload = json.dumps(self.controller.build_state_payload(), ensure_ascii=False)
            self._window.evaluate_js(f"window.__DS3_ON_STATE__ && window.__DS3_ON_STATE__({payload});")
        except Exception:
            pass

    def _push_toast_to_web(self, message: str, kind: str = "info") -> None:
        if not self._window or self._closing.is_set():
            return
        try:
            msg_js = json.dumps(message, ensure_ascii=False)
            kind_js = json.dumps(kind)
            self._window.evaluate_js(f"window.__DS3_ON_TOAST__ && window.__DS3_ON_TOAST__({msg_js}, {kind_js});")
        except Exception:
            pass

    def _apply_window_prefs(self) -> None:
        if self._window:
            try:
                self._window.on_top = bool(self.controller.topmost)
            except Exception:
                pass
            try:
                self._window.set_title(t("app.window_title"))
            except Exception:
                pass
        if not self._hwnd and self._window:
            self._hwnd = _get_webview_hwnd(self._window, self.WINDOW_TITLE)
        if self._hwnd:
            _set_win32_alpha(self._hwnd, WEB_ALPHAS[self.controller.alpha_index])
        self._hud.post("reset_pos", self.controller.dock_side)

    def _reset_mini_pos(self) -> None:
        self.controller.dock_side = "right"
        self._hud.post("reset_pos", "right")
        self._push_state_to_web()

    def _handle_window_action(self, action: str) -> None:
        if not self._window:
            return
        try:
            if action == "minimize":
                self._window.minimize()
            elif action == "maximize":
                if self._maximized:
                    self._window.restore()
                    self._maximized = False
                else:
                    self._window.maximize()
                    self._maximized = True
            elif action == "close":
                self._closing.set()
                self._hud.stop()
                self._window.destroy()
        except Exception:
            pass

    def _browse_data0_dialog(self) -> Optional[str]:
        if not self._window:
            return None
        try:
            import webview

            dialog_type = getattr(getattr(webview, "FileDialog", None), "OPEN", getattr(webview, "OPEN_DIALOG", 10))
            result = self._window.create_file_dialog(
                dialog_type,
                allow_multiple=False,
                file_types=(t("file.bdt"), t("file.all")),
            )
            if result and len(result) > 0:
                return str(result[0])
        except Exception:
            pass
        return None

    def _browse_save_dialog(self) -> Optional[str]:
        if not self._window:
            return None
        try:
            import webview

            dialog_type = getattr(getattr(webview, "FileDialog", None), "OPEN", getattr(webview, "OPEN_DIALOG", 10))
            result = self._window.create_file_dialog(
                dialog_type,
                allow_multiple=False,
                file_types=(t("file.sl2"), t("file.all")),
            )
            if result and len(result) > 0:
                return str(result[0])
        except Exception:
            pass
        return None

    def _browse_backup_dir_dialog(self) -> Optional[str]:
        if not self._window:
            return None
        try:
            import webview

            dialog_type = getattr(getattr(webview, "FileDialog", None), "FOLDER", getattr(webview, "FOLDER_DIALOG", 20))
            result = self._window.create_file_dialog(dialog_type)
            if result and len(result) > 0:
                return str(result[0])
        except Exception:
            pass
        return None

    def switch_mode(self, mode: str) -> None:
        if mode not in ("drawer", "mini", "hidden"):
            return
        if mode != "hidden":
            self._last_visible_mode = mode
        self._mode = mode

        if mode == "drawer":
            self._hud.post("hide")
            if self._window:
                try:
                    self._window.show()
                except Exception:
                    pass
            self._focus_main_window()
            self._push_state_to_web()
        elif mode == "mini":
            if self._window:
                try:
                    self._window.hide()
                except Exception:
                    pass
            report = self.controller.report
            pinned = self._find_pinned_status(report, self.controller.resolve_pinned_id())
            self._hud.post("render", report, pinned, self.controller.dock_side)
            self._hud.post("show", self.controller.dock_side)
        elif mode == "hidden":
            self._hud.post("hide")
            if self._window:
                try:
                    self._window.hide()
                except Exception:
                    pass

    def _focus_main_window(self) -> None:
        if not self._window or self._closing.is_set():
            return
        hwnd = self._hwnd or _get_webview_hwnd(self._window, self.WINDOW_TITLE)
        if not hwnd:
            for _ in range(10):
                time.sleep(0.03)
                hwnd = _get_webview_hwnd(self._window, self.WINDOW_TITLE)
                if hwnd:
                    break
        if hwnd:
            self._hwnd = hwnd
            activate_window(hwnd)

    def _toggle_mini_click_through(self) -> None:
        self.controller.mini_click_through = not self.controller.mini_click_through
        report = self.controller.report
        pinned = self._find_pinned_status(report, self.controller.resolve_pinned_id())
        self._hud.post("set_click_through", self.controller.mini_click_through, report, pinned)
        self._push_state_to_web()

    def _capture_mtimes(self) -> None:
        rep = self.controller.report
        if not rep:
            return
        try:
            if rep.save_path and rep.save_path.is_file():
                self._save_mtime = rep.save_path.stat().st_mtime
        except OSError:
            pass
        try:
            if rep.steam_stats_path and rep.steam_stats_path.is_file():
                self._steam_mtime = rep.steam_stats_path.stat().st_mtime
        except OSError:
            pass

    def _check_file_updates(self) -> bool:
        rep = self.controller.report
        if not rep:
            return False
        changed = False
        try:
            if rep.save_path and rep.save_path.is_file():
                mt = rep.save_path.stat().st_mtime
                if mt != self._save_mtime:
                    self._save_mtime = mt
                    changed = True
        except OSError:
            pass
        try:
            if rep.steam_stats_path and rep.steam_stats_path.is_file():
                mt = rep.steam_stats_path.stat().st_mtime
                if mt != self._steam_mtime:
                    self._steam_mtime = mt
                    changed = True
        except OSError:
            pass
        return changed

    def _background_loop(self) -> None:
        # Apply native window styling once WebView2 HWND is ready
        for _ in range(40):
            if self._closing.is_set():
                return
            hwnd = _get_webview_hwnd(self._window, self.WINDOW_TITLE)
            if hwnd:
                self._hwnd = hwnd
                _set_win32_icon(hwnd, app_icon_path())
                apply_dwm_modern_style(hwnd, corner=DWMWCP_ROUND, border_hex="#473a26")
                _set_win32_alpha(hwnd, WEB_ALPHAS[self.controller.alpha_index])
                break
            time.sleep(0.08)

        if self._start_mini:
            self.switch_mode("mini")

        f5_prev = False
        f6_prev = False
        f7_prev = False
        f8_prev = False
        f9_prev = False
        f10_prev = False
        tick = 0

        while not self._closing.is_set():
            f5_now = is_key_down(VK_F5)
            if f5_now and not f5_prev:
                self.controller.refresh(user_initiated=True)
                self._capture_mtimes()
                self._push_state_to_web()
                self._push_toast_to_web(t("toast.guide_refreshed"), "ok")
            f5_prev = f5_now

            f6_now = is_key_down(VK_F6)
            if f6_now and not f6_prev:
                self._cycle_hud_achievement(-1)
            f6_prev = f6_now

            f7_now = is_key_down(VK_F7)
            if f7_now and not f7_prev:
                self._cycle_hud_achievement(1)
            f7_prev = f7_now

            f8_now = is_key_down(VK_F8)
            if f8_now and not f8_prev:
                self.switch_mode("drawer" if self._mode != "drawer" else "mini")
            f8_prev = f8_now

            f9_now = is_key_down(VK_F9)
            if f9_now and not f9_prev:
                self._toggle_mini_click_through()
            f9_prev = f9_now

            f10_now = is_key_down(VK_F10)
            if f10_now and not f10_prev:
                if self._mode == "hidden":
                    self.switch_mode(self._last_visible_mode)
                else:
                    self.switch_mode("hidden")
            f10_prev = f10_now

            tick += 1
            if tick % 25 == 0 and self._check_file_updates():
                self.controller.refresh(user_initiated=False)
                self._capture_mtimes()
                self._push_state_to_web()
                self._push_toast_to_web(t("toast.auto_refresh"), "ok")

            time.sleep(0.08)

    def run(self) -> int:
        import webview

        ensure_initialized()
        web_dir = web_ui_dir()
        index_html = web_dir / "index.html"
        if not index_html.is_file():
            raise FileNotFoundError(t("ui.missing_index", path=index_html))
        cache_stamp = 0
        for name in ("index.html", "app.js", "styles.css"):
            asset = web_dir / name
            if asset.is_file():
                cache_stamp = max(cache_stamp, int(asset.stat().st_mtime))

        self._hud.start()
        self._sync_hud_from_report(self.controller.report, self.controller.resolve_pinned_id())

        self._window = webview.create_window(
            title=t("app.window_title"),
            url=f"{index_html}?v={cache_stamp}",
            js_api=self.controller,
            width=1280,
            height=850,
            min_size=(1020, 680),
            resizable=True,
            frameless=True,
            easy_drag=False,
            shadow=True,
            hidden=self._start_mini,
            on_top=self.controller.topmost,
            background_color="#11100f",
        )

        def on_closed() -> None:
            self._closing.set()
            self._hud.stop()

        self._window.events.closed += on_closed

        ico = app_icon_path()
        webview.start(
            func=self._background_loop,
            gui="edgechromium" if IS_WINDOWS else None,
            http_server=True,
            private_mode=True,
            storage_path=None,
            icon=str(ico) if ico else None,
            debug=False,
        )
        self._closing.set()
        self._hud.stop()
        return 0

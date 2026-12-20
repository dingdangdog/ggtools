"""Windows DWM, HiDPI, click-through, and borderless fullscreen helpers for the overlay."""

from __future__ import annotations

import ctypes
from ctypes import wintypes
import os
from pathlib import Path
import re
from typing import Dict, Optional, Set, Tuple


IS_WINDOWS = os.name == "nt"

# Virtual keys
VK_F8 = 0x77
VK_F9 = 0x78
VK_F10 = 0x79

# Window styles
GWL_STYLE = -16
GWL_EXSTYLE = -20

WS_CAPTION = 0x00C00000
WS_THICKFRAME = 0x00040000
WS_MINIMIZEBOX = 0x00020000
WS_MAXIMIZEBOX = 0x00010000
WS_SYSMENU = 0x00080000
WS_BORDER = 0x00800000
WS_DLGFRAME = 0x00400000
WS_POPUP = 0x80000000

WS_EX_TOPMOST = 0x00000008
WS_EX_TRANSPARENT = 0x00000020
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_APPWINDOW = 0x00040000
WS_EX_LAYERED = 0x00080000
WS_EX_NOACTIVATE = 0x08000000

# SetWindowPos flags
HWND_TOPMOST = -1
HWND_NOTOPMOST = -2
SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_NOZORDER = 0x0004
SWP_NOACTIVATE = 0x0010
SWP_FRAMECHANGED = 0x0020
SWP_SHOWWINDOW = 0x0040

# GetAncestor / Monitor flags
GA_ROOT = 2
MONITOR_DEFAULTTONEAREST = 2

# DWM attributes (Windows 10/11)
DWMWA_USE_IMMERSIVE_DARK_MODE = 20
DWMWA_WINDOW_CORNER_ROUNDING = 33
DWMWA_BORDER_COLOR = 34
DWMWCP_DEFAULT = 0
DWMWCP_DONOTROUND = 1
DWMWCP_ROUND = 2
DWMWCP_ROUNDSMALL = 3


class _RECT(ctypes.Structure):
    _fields_ = [
        ("left", wintypes.LONG),
        ("top", wintypes.LONG),
        ("right", wintypes.LONG),
        ("bottom", wintypes.LONG),
    ]


class _MONITORINFO(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("rcMonitor", _RECT),
        ("rcWork", _RECT),
        ("dwFlags", wintypes.DWORD),
    ]


def _get_window_long(hwnd: int, index: int) -> int:
    user32 = ctypes.windll.user32
    fn = getattr(user32, "GetWindowLongPtrW", None) or user32.GetWindowLongW
    fn.argtypes = [wintypes.HWND, ctypes.c_int]
    fn.restype = ctypes.c_ssize_t
    return int(fn(hwnd, index))


def _set_window_long(hwnd: int, index: int, value: int) -> int:
    user32 = ctypes.windll.user32
    fn = getattr(user32, "SetWindowLongPtrW", None) or user32.SetWindowLongW
    fn.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_ssize_t]
    fn.restype = ctypes.c_ssize_t
    return int(fn(hwnd, index, value))


def enable_dpi_awareness() -> None:
    """Enable Per-Monitor V2 DPI awareness so text and Canvas UI stay crisp on scaled displays."""
    if not IS_WINDOWS:
        return
    try:
        # DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2 = -4
        ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
        return
    except Exception:
        pass
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
        return
    except Exception:
        pass
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass


def get_root_hwnd(tk_window: object) -> int:
    """Return the top-level Win32 HWND for a Tk or Toplevel window."""
    if not IS_WINDOWS:
        return 0
    try:
        wid = int(tk_window.winfo_id())  # type: ignore[attr-defined]
        root = int(ctypes.windll.user32.GetAncestor(wid, GA_ROOT))
        return root or wid
    except Exception:
        return 0


def rgb_to_colorref(hex_color: str) -> int:
    """Convert '#RRGGBB' into Win32 COLORREF (0x00BBGGRR)."""
    h = hex_color.lstrip("#")
    r = int(h[0:2], 16)
    g = int(h[2:4], 16)
    b = int(h[4:6], 16)
    return (b << 16) | (g << 8) | r


def apply_dwm_modern_style(
    hwnd: int,
    corner: int = DWMWCP_ROUND,
    border_hex: Optional[str] = None,
) -> None:
    """Apply Windows 11 native rounded corners, dark frame, and subtle border color."""
    if not IS_WINDOWS or not hwnd:
        return
    try:
        dwmapi = ctypes.windll.dwmapi
    except Exception:
        return

    def _set_attr(attr: int, val: int) -> None:
        try:
            cval = ctypes.c_int(val)
            dwmapi.DwmSetWindowAttribute(
                wintypes.HWND(hwnd),
                ctypes.c_uint(attr),
                ctypes.byref(cval),
                ctypes.sizeof(cval),
            )
        except Exception:
            pass

    _set_attr(DWMWA_USE_IMMERSIVE_DARK_MODE, 1)
    _set_attr(DWMWA_WINDOW_CORNER_ROUNDING, corner)
    if border_hex:
        _set_attr(DWMWA_BORDER_COLOR, rgb_to_colorref(border_hex))


def apply_overlay_exstyle(
    hwnd: int,
    *,
    click_through: bool,
    no_activate: bool,
    tool_window: bool = True,
    topmost: bool = True,
) -> None:
    """Configure layered overlay styles with optional topmost, mouse click-through & no-activate."""
    if not IS_WINDOWS or not hwnd:
        return
    try:
        ex = _get_window_long(hwnd, GWL_EXSTYLE)
        ex |= WS_EX_LAYERED
        if topmost:
            ex |= WS_EX_TOPMOST
        else:
            ex &= ~WS_EX_TOPMOST
        if tool_window:
            ex |= WS_EX_TOOLWINDOW
            ex &= ~WS_EX_APPWINDOW
        else:
            ex &= ~WS_EX_TOOLWINDOW
            ex |= WS_EX_APPWINDOW
        if click_through:
            ex |= WS_EX_TRANSPARENT
        else:
            ex &= ~WS_EX_TRANSPARENT
        if no_activate:
            ex |= WS_EX_NOACTIVATE
        else:
            ex &= ~WS_EX_NOACTIVATE
        _set_window_long(hwnd, GWL_EXSTYLE, ex)
        ctypes.windll.user32.SetWindowPos(
            wintypes.HWND(hwnd),
            wintypes.HWND(HWND_TOPMOST if topmost else HWND_NOTOPMOST),
            0,
            0,
            0,
            0,
            SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE | SWP_FRAMECHANGED,
        )
    except Exception:
        pass


def ensure_topmost_noactivate(hwnd: int) -> None:
    """Reassert topmost z-order without stealing keyboard or game focus."""
    if not IS_WINDOWS or not hwnd:
        return
    try:
        ctypes.windll.user32.SetWindowPos(
            wintypes.HWND(hwnd),
            wintypes.HWND(HWND_TOPMOST),
            0,
            0,
            0,
            0,
            SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE,
        )
    except Exception:
        pass


def is_key_down(vk: int) -> bool:
    """Check global key state without hooking or stealing focus."""
    if not IS_WINDOWS:
        return False
    try:
        return bool(ctypes.windll.user32.GetAsyncKeyState(vk) & 0x8000)
    except Exception:
        return False


def get_monitor_bounds(hwnd: Optional[int] = None) -> Tuple[Tuple[int, int, int, int], Tuple[int, int, int, int]]:
    """Return ((mon_l, mon_t, mon_r, mon_b), (work_l, work_t, work_r, work_b))."""
    if IS_WINDOWS:
        try:
            user32 = ctypes.windll.user32
            target = hwnd or user32.GetForegroundWindow()
            hmon = user32.MonitorFromWindow(wintypes.HWND(target), MONITOR_DEFAULTTONEAREST)
            if hmon:
                info = _MONITORINFO()
                info.cbSize = ctypes.sizeof(_MONITORINFO)
                if user32.GetMonitorInfoW(hmon, ctypes.byref(info)):
                    rm = info.rcMonitor
                    rw = info.rcWork
                    return (
                        (rm.left, rm.top, rm.right, rm.bottom),
                        (rw.left, rw.top, rw.right, rw.bottom),
                    )
        except Exception:
            pass
    return (0, 0, 1920, 1080), (0, 0, 1920, 1040)


# SHQueryUserNotificationState values
QUNS_RUNNING_D3D_FULL_SCREEN = 3
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
MIN_DS3_UPTIME_SECONDS = 15.0

# Track HWNDs that we converted from Windowed -> Borderless during this session
_CONVERTED_BORDERLESS_HWNDS: Set[int] = set()


class _FILETIME(ctypes.Structure):
    _fields_ = [("dwLowDateTime", wintypes.DWORD), ("dwHighDateTime", wintypes.DWORD)]


def _filetime_to_int(ft: _FILETIME) -> int:
    return (int(ft.dwHighDateTime) << 32) | int(ft.dwLowDateTime)


def get_window_process_uptime_seconds(hwnd: int) -> Optional[float]:
    """Return how many seconds the process owning hwnd has been running, or None."""
    if not IS_WINDOWS or not hwnd:
        return None
    try:
        pid = wintypes.DWORD(0)
        ctypes.windll.user32.GetWindowThreadProcessId(wintypes.HWND(hwnd), ctypes.byref(pid))
        if not pid.value:
            return None
        kernel32 = ctypes.windll.kernel32
        hproc = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid.value)
        if not hproc:
            return None
        try:
            creation, exit_t, kernel_t, user_t = _FILETIME(), _FILETIME(), _FILETIME(), _FILETIME()
            if not kernel32.GetProcessTimes(
                wintypes.HANDLE(hproc),
                ctypes.byref(creation),
                ctypes.byref(exit_t),
                ctypes.byref(kernel_t),
                ctypes.byref(user_t),
            ):
                return None
            now = _FILETIME()
            kernel32.GetSystemTimeAsFileTime(ctypes.byref(now))
            diff_100ns = _filetime_to_int(now) - _filetime_to_int(creation)
            return max(0.0, diff_100ns / 10_000_000.0)
        finally:
            kernel32.CloseHandle(wintypes.HANDLE(hproc))
    except Exception:
        return None


def find_ds3_window() -> Optional[int]:
    """Locate the running Dark Souls III window handle without touching game memory."""
    if not IS_WINDOWS:
        return None
    try:
        hwnd = int(ctypes.windll.user32.FindWindowW(None, "DARK SOULS III"))
        return hwnd if hwnd else None
    except Exception:
        return None


def is_d3d_exclusive_fullscreen() -> bool:
    """Return True if a Direct3D exclusive fullscreen app is currently active."""
    if not IS_WINDOWS:
        return False
    try:
        state = ctypes.c_int(0)
        hr = ctypes.windll.shell32.SHQueryUserNotificationState(ctypes.byref(state))
        return hr == 0 and state.value == QUNS_RUNNING_D3D_FULL_SCREEN
    except Exception:
        return False


def find_graphics_config_path() -> Optional[Path]:
    """Locate %APPDATA%/DarkSoulsIII/GraphicsConfig.xml (display settings only, never save data)."""
    candidates = []
    appdata = os.environ.get("APPDATA")
    if appdata:
        candidates.append(Path(appdata) / "DarkSoulsIII" / "GraphicsConfig.xml")
    home_cfg = Path.home() / "AppData" / "Roaming" / "DarkSoulsIII" / "GraphicsConfig.xml"
    if home_cfg not in candidates:
        candidates.append(home_cfg)
    for path in candidates:
        if path.is_file():
            return path
    return None


def _decode_graphics_xml(raw: bytes) -> Tuple[str, str]:
    """Decode DS3 GraphicsConfig.xml while remembering its exact encoding (utf-16-le vs utf-16)."""
    if raw.startswith(b"\xff\xfe"):
        return raw.decode("utf-16"), "utf-16"
    if b"\x00" in raw[:32]:
        return raw.decode("utf-16-le"), "utf-16-le"
    return raw.decode("utf-8", errors="replace"), "utf-8"


def read_graphics_config() -> Optional[Dict[str, object]]:
    """Read DS3 display settings from GraphicsConfig.xml (read-only)."""
    path = find_graphics_config_path()
    if path is None:
        return None
    try:
        text, enc = _decode_graphics_xml(path.read_bytes())
        mode_m = re.search(r"<ScreenMode>\s*([^<]+?)\s*</ScreenMode>", text)
        ww_m = re.search(r"<Resolution-WindowScreenWidth>\s*(\d+)\s*</Resolution-WindowScreenWidth>", text)
        wh_m = re.search(r"<Resolution-WindowScreenHeight>\s*(\d+)\s*</Resolution-WindowScreenHeight>", text)
        fw_m = re.search(r"<Resolution-FullScreenWidth>\s*(\d+)\s*</Resolution-FullScreenWidth>", text)
        fh_m = re.search(r"<Resolution-FullScreenHeight>\s*(\d+)\s*</Resolution-FullScreenHeight>", text)
        return {
            "path": path,
            "encoding": enc,
            "screen_mode": (mode_m.group(1).strip().upper() if mode_m else "UNKNOWN"),
            "win_w": int(ww_m.group(1)) if ww_m else 0,
            "win_h": int(wh_m.group(1)) if wh_m else 0,
            "full_w": int(fw_m.group(1)) if fw_m else 0,
            "full_h": int(fh_m.group(1)) if fh_m else 0,
        }
    except OSError:
        return None


def configure_ds3_borderless_graphics_xml(target_w: Optional[int] = None, target_h: Optional[int] = None) -> Tuple[bool, str]:
    """Update DS3 GraphicsConfig.xml to WINDOW mode at native monitor resolution.

    Only edits the official display XML (with a .bak backup). Never touches saves or game binaries.
    """
    path = find_graphics_config_path()
    if path is None:
        return False, "还没找到游戏画面设置。请先打开过一次《黑暗之魂 3》。"

    if not target_w or not target_h:
        mon, _ = get_monitor_bounds(find_ds3_window())
        target_w = mon[2] - mon[0]
        target_h = mon[3] - mon[1]

    try:
        raw = path.read_bytes()
        text, enc = _decode_graphics_xml(raw)
        backup = path.with_suffix(".xml.bak")
        if not backup.exists():
            backup.write_bytes(raw)

        new_text = re.sub(
            r"<ScreenMode>\s*[^<]+?\s*</ScreenMode>",
            "<ScreenMode>WINDOW</ScreenMode>",
            text,
        )
        new_text = re.sub(
            r"<Resolution-WindowScreenWidth>\s*\d+\s*</Resolution-WindowScreenWidth>",
            f"<Resolution-WindowScreenWidth>{target_w}</Resolution-WindowScreenWidth>",
            new_text,
        )
        new_text = re.sub(
            r"<Resolution-WindowScreenHeight>\s*\d+\s*</Resolution-WindowScreenHeight>",
            f"<Resolution-WindowScreenHeight>{target_h}</Resolution-WindowScreenHeight>",
            new_text,
        )
        path.write_bytes(new_text.encode(enc))
        running = find_ds3_window() is not None
        if running:
            return True, f"已把游戏设为窗口模式（{target_w}×{target_h}）。请先退出游戏再重新打开，进入标题画面后即可看到浮窗。"
        return True, f"已把游戏设为窗口模式（{target_w}×{target_h}）。现在打开游戏就能看到浮窗；进入标题画面后，如需铺满屏幕可再点「铺满屏幕」。"
    except OSError as exc:
        return False, f"设置窗口模式失败：{exc}"


def get_ds3_window_status() -> Tuple[str, Optional[int]]:
    """Return (status_code, hwnd): not_running | exclusive_fullscreen | windowed | borderless."""
    hwnd = find_ds3_window()
    if not hwnd:
        _CONVERTED_BORDERLESS_HWNDS.clear()
        return "not_running", None
    try:
        style = _get_window_long(hwnd, GWL_STYLE)
        has_chrome = bool(style & (WS_CAPTION | WS_THICKFRAME))
        if has_chrome:
            _CONVERTED_BORDERLESS_HWNDS.discard(hwnd)
            return "windowed", hwnd

        if hwnd in _CONVERTED_BORDERLESS_HWNDS:
            return "borderless", hwnd

        # Distinguish DX11 Exclusive Fullscreen from externally borderless-converted windows
        if is_d3d_exclusive_fullscreen():
            fg = int(ctypes.windll.user32.GetForegroundWindow())
            if fg == hwnd:
                return "exclusive_fullscreen", hwnd

        cfg = read_graphics_config()
        if cfg and cfg.get("screen_mode") == "FULLSCREEN":
            return "exclusive_fullscreen", hwnd

        return "borderless", hwnd
    except Exception:
        return "windowed", hwnd


def apply_ds3_borderless(hwnd: Optional[int] = None) -> Tuple[bool, str]:
    """Convert a fully-loaded windowed Dark Souls III window into borderless fullscreen."""
    target = hwnd or find_ds3_window()
    if not target:
        return False, "还没检测到正在运行的游戏。请先打开《黑暗之魂 3》，进入标题画面后再铺满屏幕。"
    if IS_WINDOWS and not ctypes.windll.user32.IsWindowVisible(wintypes.HWND(target)):
        return False, "游戏窗口还没准备好，请等到进入标题画面后再铺满屏幕。"
    uptime = get_window_process_uptime_seconds(target)
    if uptime is not None and uptime < MIN_DS3_UPTIME_SECONDS:
        wait_s = int(MIN_DS3_UPTIME_SECONDS - uptime) + 1
        return False, f"游戏刚启动，请再等约 {wait_s} 秒，进入标题画面后再铺满屏幕。"
    status, _ = get_ds3_window_status()
    if status == "exclusive_fullscreen":
        return False, "游戏现在是全屏，浮窗会被挡住。请先改成窗口模式，再铺满屏幕。"
    if status == "borderless":
        return True, "游戏已经铺满屏幕，浮窗可以正常显示。"
    try:
        mon, _ = get_monitor_bounds(target)
        ml, mt, mr, mb = mon
        mw, mh = mr - ml, mb - mt
        style = _get_window_long(target, GWL_STYLE)
        chrome_mask = WS_CAPTION | WS_THICKFRAME | WS_MINIMIZEBOX | WS_MAXIMIZEBOX | WS_SYSMENU | WS_BORDER | WS_DLGFRAME
        new_style = (style & ~chrome_mask) | WS_POPUP
        _set_window_long(target, GWL_STYLE, new_style)
        ctypes.windll.user32.SetWindowPos(
            wintypes.HWND(target),
            0,
            ml,
            mt,
            mw,
            mh,
            SWP_NOZORDER | SWP_FRAMECHANGED | SWP_SHOWWINDOW,
        )
        _CONVERTED_BORDERLESS_HWNDS.add(target)
        return True, f"已铺满屏幕（{mw}×{mh}），浮窗可以正常显示。"
    except Exception as exc:
        return False, f"铺满屏幕失败：{exc}"


def restore_ds3_windowed() -> Tuple[bool, str]:
    """Restore a previously borderless Dark Souls III window back to a normal framed window."""
    status, hwnd = get_ds3_window_status()
    if not hwnd:
        return False, "还没检测到正在运行的游戏。"
    if status != "borderless":
        return False, "当前不是铺满屏幕状态，无需恢复。"

    try:
        mon, _ = get_monitor_bounds(hwnd)
        ml, mt, mr, mb = mon
        mw, mh = mr - ml, mb - mt
        rw = int(mw * 0.85)
        rh = int(mh * 0.85)
        rx = ml + (mw - rw) // 2
        ry = mt + (mh - rh) // 2
        style = _get_window_long(hwnd, GWL_STYLE)
        new_style = (style & ~WS_POPUP) | WS_CAPTION | WS_THICKFRAME | WS_MINIMIZEBOX | WS_MAXIMIZEBOX | WS_SYSMENU
        _set_window_long(hwnd, GWL_STYLE, new_style)
        ctypes.windll.user32.SetWindowPos(
            wintypes.HWND(hwnd),
            0,
            rx,
            ry,
            rw,
            rh,
            SWP_NOZORDER | SWP_FRAMECHANGED | SWP_SHOWWINDOW,
        )
        _CONVERTED_BORDERLESS_HWNDS.discard(hwnd)
        return True, "已恢复成普通窗口。"
    except Exception as exc:
        return False, f"恢复窗口失败：{exc}"


def toggle_ds3_borderless() -> Tuple[bool, str]:
    """Switch a windowed Dark Souls III window into clean borderless fullscreen (pure Win32 style).

    Does NOT inject DLLs, touch process memory, or modify game files.
    """
    status, hwnd = get_ds3_window_status()
    if not hwnd:
        return False, "还没检测到正在运行的游戏。请先把游戏设为窗口模式，打开后再铺满屏幕。"
    if status == "exclusive_fullscreen":
        return False, "游戏现在是全屏，浮窗会被挡住。请先改成窗口模式。"
    if status == "windowed":
        return apply_ds3_borderless(hwnd)
    return restore_ds3_windowed()


def _screen_mode_label(mode: object) -> str:
    text = str(mode or "").strip().upper()
    if text == "WINDOW":
        return "窗口模式"
    if text == "FULLSCREEN":
        return "全屏"
    return "未知"


def describe_ds3_overlay_setup() -> Dict[str, object]:
    """Return plain-language overlay setup status and the next action for the UI."""
    status, _ = get_ds3_window_status()
    mon, _ = get_monitor_bounds()
    mw, mh = mon[2] - mon[0], mon[3] - mon[1]
    cfg = read_graphics_config()

    if cfg:
        mode_label = _screen_mode_label(cfg.get("screen_mode"))
        win_w = int(cfg.get("win_w") or 0)
        win_h = int(cfg.get("win_h") or 0)
        if win_w and win_h:
            config_line = f"游戏画面设置：{mode_label} · {win_w}×{win_h}"
        else:
            config_line = f"游戏画面设置：{mode_label}"
        already_windowed_cfg = str(cfg.get("screen_mode") or "").upper() == "WINDOW"
    else:
        config_line = f"还没找到游戏画面设置。请先打开过一次游戏。本机显示器：{mw}×{mh}"
        already_windowed_cfg = False

    if status == "not_running":
        if already_windowed_cfg:
            short_label = "游戏未打开"
            status_text = "游戏还没打开。画面已是窗口模式，打开后就能看到浮窗。"
            next_hint = "直接打开游戏即可。进入标题画面后，如需铺满屏幕，回到本页点「重新检测」，再点「铺满屏幕」。"
            status_level = "ok"
            show_windowed_btn = False
        else:
            short_label = "游戏未打开"
            status_text = "游戏还没打开。若要用浮窗，请先把游戏设为窗口模式。"
            next_hint = "点「把游戏设为窗口模式」，然后再打开游戏。也可以进游戏后，在「系统 → 画面设定」里改成窗口模式。"
            status_level = ""
            show_windowed_btn = True
        show_fill_btn = False
        show_restore_btn = False
    elif status == "exclusive_fullscreen":
        short_label = "全屏中，浮窗被挡住"
        status_text = "游戏现在是全屏，浮窗会被挡住。"
        next_hint = "请在游戏「系统 → 画面设定」里改成窗口模式；或先退出游戏，再点「把游戏设为窗口模式」。"
        status_level = "danger"
        show_windowed_btn = True
        show_fill_btn = False
        show_restore_btn = False
    elif status == "windowed":
        short_label = "窗口模式，浮窗可用"
        status_text = "游戏正在窗口模式运行，浮窗可以显示。"
        next_hint = "进入标题画面后，点「铺满屏幕」。看起来仍是全屏，浮窗会继续显示。"
        status_level = "warn"
        show_windowed_btn = False
        show_fill_btn = True
        show_restore_btn = False
    elif status == "borderless":
        short_label = "已铺满，浮窗可用"
        status_text = "游戏已铺满屏幕，浮窗可以正常显示。"
        next_hint = "按 F8 打开或收起迷你浮窗。若要改回普通窗口，点「恢复成普通窗口」。"
        status_level = "ok"
        show_windowed_btn = False
        show_fill_btn = False
        show_restore_btn = True
    else:
        short_label = "状态未知"
        status_text = "暂时无法判断游戏画面状态。"
        next_hint = "请点「重新检测」。"
        status_level = ""
        show_windowed_btn = True
        show_fill_btn = False
        show_restore_btn = False

    return {
        "status": status,
        "status_short": short_label,
        "status_text": status_text,
        "status_level": status_level,
        "config_line": config_line,
        "next_hint": next_hint,
        "game_running": status != "not_running",
        "show_windowed_btn": show_windowed_btn,
        "show_fill_btn": show_fill_btn,
        "show_restore_btn": show_restore_btn,
        "already_windowed_cfg": already_windowed_cfg,
        "monitor_label": f"{mw}×{mh}",
    }

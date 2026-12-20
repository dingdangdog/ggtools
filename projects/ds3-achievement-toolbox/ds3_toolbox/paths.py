"""Runtime paths for source runs and frozen desktop builds."""

from __future__ import annotations

import os
from pathlib import Path
import sys
from typing import List, Optional


SAVE_BACKUP_FOLDER_NAME = "DS3AchievementGuide"
_FOLDERID_DOCUMENTS = "FDD39AD0-238F-46AF-ADB4-6C85480369C7"


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def app_root() -> Path:
    """Writable directory for output, backup, and user-facing files.

    Frozen onefile builds extract to a temp folder, so generated files must live
    next to the executable instead of beside ``__file__``.
    """
    if is_frozen():
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def resource_root() -> Path:
    """Read-only bundled resources such as ``mod_template/modengine.ini``."""
    if is_frozen() and hasattr(sys, "_MEIPASS"):
        return Path(getattr(sys, "_MEIPASS"))
    return Path(__file__).resolve().parent.parent


def app_icon_path() -> Path | None:
    """Shared workspace logo used by packaged exe and window icons."""
    candidates = [resource_root() / "app.ico"]
    here = Path(__file__).resolve()
    for parent in here.parents:
        candidates.append(parent / "logo" / "app.ico")
    for path in candidates:
        if path.is_file():
            return path
    return None


def output_dir() -> Path:
    return app_root() / "output"


def backup_dir() -> Path:
    return app_root() / "backup"


def user_documents_dir() -> Path:
    """Return the current user's Documents folder, including redirected locations."""
    if os.name == "nt":
        known = _windows_documents_dir()
        if known is not None:
            return known
    xdg = _xdg_documents_dir()
    if xdg is not None:
        return xdg
    return Path.home() / "Documents"


def save_backup_dir() -> Path:
    """Default local save-backup folder under the user's Documents directory."""
    return user_documents_dir() / SAVE_BACKUP_FOLDER_NAME


def legacy_save_backup_dirs() -> List[Path]:
    """Previous default save-backup folders next to the project or executable."""
    candidates: List[Path] = [app_root() / "save_backups"]
    if is_frozen():
        parent = app_root().parent / "save_backups"
        if parent not in candidates:
            candidates.append(parent)
    else:
        dist_legacy = app_root() / "dist" / "save_backups"
        if dist_legacy not in candidates:
            candidates.append(dist_legacy)
    return candidates


def legacy_backup_dirs() -> List[Path]:
    """Optional fallback backup locations (e.g., project-level backup when running from dist/)."""
    candidates: List[Path] = []
    if is_frozen():
        parent_backup = app_root().parent / "backup"
        if parent_backup.is_dir():
            candidates.append(parent_backup)
    return candidates


def manifest_path() -> Path:
    return backup_dir() / "backup_manifest.json"


def modengine_template_path() -> Path:
    return resource_root() / "mod_template" / "modengine.ini"


def web_ui_dir() -> Path:
    """Bundled HTML/CSS/JS/assets directory for the WebView2 desktop UI."""
    return resource_root() / "ds3_toolbox" / "ui" / "web"


def _windows_documents_dir() -> Optional[Path]:
    known = _windows_known_folder_documents()
    if known is not None:
        return known
    return _windows_registry_documents()


def _windows_known_folder_documents() -> Optional[Path]:
    try:
        import ctypes
        from ctypes import wintypes
        import uuid

        class GUID(ctypes.Structure):
            _fields_ = [
                ("Data1", wintypes.DWORD),
                ("Data2", wintypes.WORD),
                ("Data3", wintypes.WORD),
                ("Data4", wintypes.BYTE * 8),
            ]

        folder_uuid = uuid.UUID(_FOLDERID_DOCUMENTS)
        folder_id = GUID(
            folder_uuid.time_low,
            folder_uuid.time_mid,
            folder_uuid.time_hi_version,
            (wintypes.BYTE * 8).from_buffer_copy(folder_uuid.bytes[8:]),
        )
        path_ptr = ctypes.c_wchar_p()
        get_folder = ctypes.windll.shell32.SHGetKnownFolderPath
        get_folder.argtypes = [
            ctypes.POINTER(GUID),
            wintypes.DWORD,
            wintypes.HANDLE,
            ctypes.POINTER(ctypes.c_wchar_p),
        ]
        get_folder.restype = ctypes.HRESULT
        hr = get_folder(ctypes.byref(folder_id), 0, None, ctypes.byref(path_ptr))
        if hr != 0 or not path_ptr.value:
            return None
        try:
            return Path(path_ptr.value)
        finally:
            ctypes.windll.ole32.CoTaskMemFree(path_ptr)
    except Exception:
        return None


def _windows_registry_documents() -> Optional[Path]:
    try:
        import winreg

        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders",
        ) as key:
            raw, _ = winreg.QueryValueEx(key, "Personal")
        expanded = os.path.expandvars(str(raw or "")).strip()
        if expanded:
            return Path(expanded)
    except OSError:
        return None
    return None


def _xdg_documents_dir() -> Optional[Path]:
    config = Path.home() / ".config" / "user-dirs.dirs"
    if not config.is_file():
        return None
    try:
        for line in config.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if not stripped.startswith("XDG_DOCUMENTS_DIR="):
                continue
            raw = stripped.split("=", 1)[1].strip().strip('"')
            expanded = raw.replace("$HOME", str(Path.home()))
            if expanded:
                return Path(expanded)
    except OSError:
        return None
    return None

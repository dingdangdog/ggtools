"""Runtime paths for source runs and frozen desktop builds."""

from __future__ import annotations

from pathlib import Path
import sys
from typing import List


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


def save_backup_dir() -> Path:
    return app_root() / "save_backups"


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

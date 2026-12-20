"""Locate a local Dark Souls III install without hard-coding a single path."""

from __future__ import annotations

import os
from pathlib import Path
import re
import string
import subprocess
import sys
from typing import List, Optional, Tuple


def _get_steam_library_roots() -> List[Path]:
    """Read Steam installation path from Windows Registry and parse libraryfolders.vdf."""
    roots: List[Path] = []
    if sys.platform == "win32":
        try:
            import winreg  # type: ignore

            for hive, subkey, val in (
                (winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam", "SteamPath"),
                (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Valve\Steam", "InstallPath"),
                (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Valve\Steam", "InstallPath"),
            ):
                try:
                    with winreg.OpenKey(hive, subkey) as k:
                        steam_dir, _ = winreg.QueryValueEx(k, val)
                        if steam_dir:
                            p = Path(steam_dir)
                            if p.is_dir() and p not in roots:
                                roots.append(p)
                except OSError:
                    continue
        except Exception:
            pass

    extra_roots: List[Path] = []
    for steam_root in list(roots):
        vdf = steam_root / "steamapps" / "libraryfolders.vdf"
        if not vdf.is_file():
            continue
        try:
            text = vdf.read_text(encoding="utf-8", errors="ignore")
            for match in re.finditer(r'"path"\s+"([^"]+)"', text):
                lib_path = Path(match.group(1).replace("\\\\", "\\"))
                if lib_path.is_dir() and lib_path not in roots and lib_path not in extra_roots:
                    extra_roots.append(lib_path)
        except OSError:
            continue

    return roots + extra_roots


def find_ds3_data0_candidates() -> List[Path]:
    """Search Steam libraryfolders.vdf and common Windows paths for DS3 Data0.bdt."""
    candidates: List[Path] = []
    seen: set[str] = set()

    def _add(p: Path) -> None:
        if p.is_file():
            key = str(p.resolve()).lower()
            if key not in seen:
                seen.add(key)
                candidates.append(p)

    ds3_sub = Path("steamapps") / "common" / "DARK SOULS III" / "Game" / "Data0.bdt"
    for lib_root in _get_steam_library_roots():
        _add(lib_root / ds3_sub)

    rel_paths = [
        Path("Program Files (x86)") / "Steam" / ds3_sub,
        Path("Program Files") / "Steam" / ds3_sub,
        Path("Steam") / ds3_sub,
        Path("SteamLibrary") / ds3_sub,
        Path("Games") / "Steam" / ds3_sub,
        Path("Games") / "SteamLibrary" / ds3_sub,
        Path("Games") / "DARK SOULS III" / "Game" / "Data0.bdt",
        Path("DARK SOULS III") / "Game" / "Data0.bdt",
    ]
    for drive in string.ascii_uppercase:
        root = Path(f"{drive}:\\")
        if not root.exists():
            continue
        for rel in rel_paths:
            _add(root / rel)
    return candidates


DS3_STEAM_APP_ID = "374320"
DS3_EXE_NAME = "DarkSoulsIII.exe"


def _exe_from_data0(data0_path: str | Path | None) -> Optional[Path]:
    if not data0_path:
        return None
    path = Path(data0_path)
    if path.is_file() and path.name.lower() == "data0.bdt":
        exe = path.parent / DS3_EXE_NAME
        return exe if exe.is_file() else None
    if path.is_file() and path.name.lower() == DS3_EXE_NAME.lower():
        return path
    if path.is_dir():
        for candidate in (path / DS3_EXE_NAME, path / "Game" / DS3_EXE_NAME):
            if candidate.is_file():
                return candidate
    return None


def find_ds3_exe_candidates() -> List[Path]:
    """Search Steam libraries and common folders for DarkSoulsIII.exe."""
    candidates: List[Path] = []
    seen: set[str] = set()

    def _add(p: Path) -> None:
        if p.is_file():
            key = str(p.resolve()).lower()
            if key not in seen:
                seen.add(key)
                candidates.append(p)

    for data0 in find_ds3_data0_candidates():
        _add(data0.parent / DS3_EXE_NAME)

    ds3_exe = Path("steamapps") / "common" / "DARK SOULS III" / "Game" / DS3_EXE_NAME
    for lib_root in _get_steam_library_roots():
        _add(lib_root / ds3_exe)

    rel_paths = [
        Path("Program Files (x86)") / "Steam" / ds3_exe,
        Path("Program Files") / "Steam" / ds3_exe,
        Path("Steam") / ds3_exe,
        Path("SteamLibrary") / ds3_exe,
        Path("Games") / "Steam" / ds3_exe,
        Path("Games") / "SteamLibrary" / ds3_exe,
        Path("Games") / "DARK SOULS III" / "Game" / DS3_EXE_NAME,
        Path("DARK SOULS III") / "Game" / DS3_EXE_NAME,
    ]
    for drive in string.ascii_uppercase:
        root = Path(f"{drive}:\\")
        if not root.exists():
            continue
        for rel in rel_paths:
            _add(root / rel)
    return candidates


def resolve_ds3_game_exe(preferred_path: str | Path | None = None) -> Optional[Path]:
    """Return a local DarkSoulsIII.exe if the game is installed."""
    preferred = _exe_from_data0(preferred_path)
    if preferred is not None:
        return preferred
    found = find_ds3_exe_candidates()
    return found[0] if found else None


def launch_local_ds3(preferred_path: str | Path | None = None) -> Tuple[bool, Optional[Path], str]:
    """Launch the local Dark Souls III install. Returns (ok, exe, reason)."""
    exe = resolve_ds3_game_exe(preferred_path)
    if exe is None:
        return False, None, "missing"

    if os.name == "nt":
        try:
            os.startfile(f"steam://rungameid/{DS3_STEAM_APP_ID}")  # type: ignore[attr-defined]
            return True, exe, "steam"
        except OSError:
            pass

    try:
        kwargs: dict = {"cwd": str(exe.parent)}
        if os.name == "nt":
            kwargs["close_fds"] = True
        subprocess.Popen([str(exe)], **kwargs)
        return True, exe, "exe"
    except OSError as exc:
        return False, exe, str(exc)

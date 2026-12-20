"""Locate a local Dark Souls III Data0.bdt without hard-coding a single path."""

from __future__ import annotations

from pathlib import Path
import re
import string
import sys
from typing import List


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

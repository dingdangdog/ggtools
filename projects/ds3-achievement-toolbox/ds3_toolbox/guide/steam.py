"""Read Steam achievement cache for Dark Souls III (app 374320)."""

from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path
import struct
from typing import Dict, List, Optional, Tuple


APP_ID = 374320


class SteamError(RuntimeError):
    """Raised when Steam achievement files cannot be read."""


@dataclass(frozen=True)
class SteamAchievement:
    ach_id: str
    bit_index: int
    group: str
    name_zh: str
    name_en: str
    name_ja: str
    desc_zh: str
    desc_en: str
    desc_ja: str
    unlocked: bool
    unlock_time: Optional[int]
    icon: str = ""
    icon_gray: str = ""


def find_steam_root() -> Optional[Path]:
    candidates: List[Path] = []
    if os.name == "nt":
        try:
            import winreg

            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as key:
                steam_path, _ = winreg.QueryValueEx(key, "SteamPath")
                if steam_path:
                    candidates.append(Path(steam_path))
        except OSError:
            pass
    env = os.environ.get("STEAM_PATH")
    if env:
        candidates.append(Path(env))
    candidates.extend(
        [
            Path(r"C:\Program Files (x86)\Steam"),
            Path(r"C:\Program Files\Steam"),
            Path(r"D:\steam"),
            Path(r"D:\Steam"),
        ]
    )
    for path in candidates:
        if (path / "appcache" / "stats").is_dir():
            return path
    return None


def _parse_binary_kv(data: bytes) -> dict:
    i = 0

    def read_cstr() -> str:
        nonlocal i
        start = i
        while i < len(data) and data[i] != 0:
            i += 1
        text = data[start:i].decode("utf-8", errors="replace")
        i += 1
        return text

    def parse_dict() -> dict:
        nonlocal i
        out: dict = {}
        while i < len(data):
            kind = data[i]
            i += 1
            if kind == 8:
                break
            key = read_cstr()
            if kind == 0:
                out[key] = parse_dict()
            elif kind == 1:
                out[key] = read_cstr()
            elif kind == 2:
                out[key] = int.from_bytes(data[i : i + 4], "little", signed=True)
                i += 4
            elif kind == 3:
                out[key] = struct.unpack_from("<f", data, i)[0]
                i += 4
            elif kind == 7:
                out[key] = int.from_bytes(data[i : i + 8], "little")
                i += 8
            else:
                from ..i18n import t

                raise SteamError(t("steam.bad_kv", kind=kind))
        return out

    return parse_dict()


def _schema_achievements(schema: dict) -> List[Tuple[str, int, str, dict]]:
    root = schema.get(str(APP_ID), schema)
    stats = root.get("stats", {})
    rows: List[Tuple[str, int, str, dict]] = []
    for group, group_val in stats.items():
        if not isinstance(group_val, dict):
            continue
        bits = group_val.get("bits", {})
        for bit_key, bit_val in bits.items():
            if not isinstance(bit_val, dict):
                continue
            rows.append((str(group), int(bit_key), str(bit_val.get("name") or ""), bit_val))
    rows.sort(key=lambda row: (int(row[0]) if row[0].isdigit() else 99, row[1]))
    return rows


def _unlock_map(user: dict) -> Dict[Tuple[str, int], Tuple[bool, Optional[int]]]:
    cache = user.get("cache", user)
    result: Dict[Tuple[str, int], Tuple[bool, Optional[int]]] = {}
    for group, group_val in cache.items():
        if not isinstance(group_val, dict) or "data" not in group_val:
            continue
        mask = int(group_val.get("data") or 0) & 0xFFFFFFFF
        times = group_val.get("AchievementTimes") or {}
        for bit in range(32):
            unlocked = bool(mask & (1 << bit))
            stamp = times.get(str(bit))
            result[(str(group), bit)] = (unlocked, int(stamp) if stamp else None)
    return result


def find_steam_user_stats_path(steam_root: Optional[Path] = None) -> Optional[Path]:
    """Return the most recently modified UserGameStats_*_374320.bin file, if present."""
    root = steam_root or find_steam_root()
    if root is None:
        return None
    stats_dir = root / "appcache" / "stats"
    if not stats_dir.is_dir():
        return None
    user_files = sorted(stats_dir.glob(f"UserGameStats_*_{APP_ID}.bin"))
    if not user_files:
        return None
    return max(user_files, key=lambda p: p.stat().st_mtime)


def load_steam_achievements(steam_root: Optional[Path] = None) -> List[SteamAchievement]:
    root = steam_root or find_steam_root()
    if root is None:
        from ..i18n import t

        raise SteamError(t("steam.no_root"))
    stats_dir = root / "appcache" / "stats"
    schema_path = stats_dir / f"UserGameStatsSchema_{APP_ID}.bin"
    if not schema_path.is_file():
        from ..i18n import t

        raise SteamError(t("steam.no_schema", path=schema_path))

    user_path = find_steam_user_stats_path(root)
    if user_path is None:
        from ..i18n import t

        raise SteamError(t("steam.no_user"))

    schema = _parse_binary_kv(schema_path.read_bytes())
    user = _parse_binary_kv(user_path.read_bytes())
    unlocks = _unlock_map(user)

    achievements: List[SteamAchievement] = []
    for group, bit, ach_id, meta in _schema_achievements(schema):
        display = meta.get("display") or {}
        names = display.get("name") or {}
        descs = display.get("desc") or {}
        unlocked, stamp = unlocks.get((group, bit), (False, None))
        achievements.append(
            SteamAchievement(
                ach_id=ach_id,
                bit_index=bit,
                group=group,
                name_zh=str(names.get("schinese") or names.get("english") or ach_id),
                name_en=str(names.get("english") or ach_id),
                name_ja=str(names.get("japanese") or names.get("english") or ach_id),
                desc_zh=str(descs.get("schinese") or descs.get("english") or ""),
                desc_en=str(descs.get("english") or ""),
                desc_ja=str(descs.get("japanese") or descs.get("english") or ""),
                unlocked=unlocked,
                unlock_time=stamp,
                icon=str(display.get("icon") or ""),
                icon_gray=str(display.get("icon_gray") or ""),
            )
        )
    return achievements

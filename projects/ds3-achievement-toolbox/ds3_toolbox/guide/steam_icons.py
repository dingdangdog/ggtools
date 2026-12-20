"""Load official Steam achievement icons for Dark Souls III.

Runtime reads icons bundled with the app. Pack-time collection may copy them
from the local Steam cache or Steam's public image CDN.
"""

from __future__ import annotations

import base64
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
import shutil
from typing import Dict, Iterable, Optional, Tuple
import urllib.error
import urllib.request

from ..paths import output_dir, web_ui_dir
from .catalog import ACHIEVEMENTS
from .steam import APP_ID, SteamError, _parse_binary_kv, _schema_achievements, find_steam_root

FALLBACK_ICON = "assets/icon_trophy.png"
LOCKED_ICON_NAME = "locked.jpg"
CDN_PREFIXES = (
    f"https://cdn.cloudflare.steamstatic.com/steamcommunity/public/images/apps/{APP_ID}/",
    f"https://cdn.akamai.steamstatic.com/steamcommunity/public/images/apps/{APP_ID}/",
)

_MEMORY_CACHE: Dict[str, str] = {}


def bundled_achievement_icon_dir() -> Path:
    return web_ui_dir() / "assets" / "achievements"


def bundled_achievement_icons_ready() -> bool:
    folder = bundled_achievement_icon_dir()
    if not (folder / LOCKED_ICON_NAME).is_file():
        return False
    return all((folder / f"{item.ach_id}.jpg").is_file() for item in ACHIEVEMENTS)


def load_achievement_icon_sources(
    unlocked_by_id: Optional[Dict[str, bool]] = None,
    steam_root: Optional[Path] = None,
) -> Dict[str, str]:
    """Return ach_id -> bundled asset path, data URL, or fallback asset path."""
    del steam_root
    unlocked_by_id = unlocked_by_id or {}
    bundled = _load_bundled_sources(unlocked_by_id)
    if bundled:
        return bundled
    return _load_runtime_steam_sources(unlocked_by_id)


def collect_bundled_achievement_icons(steam_root: Optional[Path] = None) -> Path:
    """Copy Steam achievement icons into the bundled web assets folder."""
    hashes = _load_icon_hashes(steam_root)
    missing_ids = [item.ach_id for item in ACHIEVEMENTS if item.ach_id not in hashes]
    if missing_ids:
        raise RuntimeError(
            "打包机需要本机 Steam 中的黑暗之魂 3 成就定义，才能收集官方成就图标。"
            f" 缺少：{', '.join(missing_ids)}"
        )

    dest_dir = bundled_achievement_icon_dir()
    dest_dir.mkdir(parents=True, exist_ok=True)
    needed = []
    for icon_name, gray_name in hashes.values():
        if icon_name:
            needed.append(icon_name)
        if gray_name:
            needed.append(gray_name)
    files = _ensure_icon_files(needed, steam_root)

    locked_src = None
    for item in ACHIEVEMENTS:
        icon_name, gray_name = hashes[item.ach_id]
        color_src = files.get(icon_name)
        if color_src is None:
            raise RuntimeError(f"未能收集成就图标：{item.ach_id}")
        shutil.copy2(color_src, dest_dir / f"{item.ach_id}.jpg")
        if gray_name and locked_src is None:
            locked_src = files.get(gray_name)
    if locked_src is None:
        raise RuntimeError("未能收集未解锁成就的灰色图标。")
    shutil.copy2(locked_src, dest_dir / LOCKED_ICON_NAME)
    if not bundled_achievement_icons_ready():
        raise RuntimeError("成就图标收集完成，但内置资源仍不完整。")
    return dest_dir


def _load_bundled_sources(unlocked_by_id: Dict[str, bool]) -> Dict[str, str]:
    if not bundled_achievement_icons_ready():
        return {}
    sources: Dict[str, str] = {}
    for item in ACHIEVEMENTS:
        unlocked = bool(unlocked_by_id.get(item.ach_id))
        filename = f"{item.ach_id}.jpg" if unlocked else LOCKED_ICON_NAME
        sources[item.ach_id] = f"assets/achievements/{filename}"
    return sources


def _load_runtime_steam_sources(unlocked_by_id: Dict[str, bool]) -> Dict[str, str]:
    hashes = _load_icon_hashes()
    if not hashes:
        return {}
    needed: Dict[str, str] = {}
    for ach_id, (icon_name, gray_name) in hashes.items():
        unlocked = bool(unlocked_by_id.get(ach_id))
        filename = icon_name if unlocked or not gray_name else gray_name
        if filename:
            needed[ach_id] = filename

    files = _ensure_icon_files(needed.values(), None)
    sources: Dict[str, str] = {}
    for ach_id, filename in needed.items():
        path = files.get(filename)
        if path is None:
            sources[ach_id] = FALLBACK_ICON
            continue
        cached = _MEMORY_CACHE.get(str(path))
        if cached:
            sources[ach_id] = cached
            continue
        try:
            payload = path.read_bytes()
        except OSError:
            sources[ach_id] = FALLBACK_ICON
            continue
        mime = "image/png" if payload.startswith(b"\x89PNG") else "image/jpeg"
        source = f"data:{mime};base64," + base64.b64encode(payload).decode("ascii")
        _MEMORY_CACHE[str(path)] = source
        sources[ach_id] = source
    return sources


def _load_icon_hashes(steam_root: Optional[Path] = None) -> Dict[str, Tuple[str, str]]:
    root = steam_root or find_steam_root()
    if root is None:
        return {}
    schema_path = root / "appcache" / "stats" / f"UserGameStatsSchema_{APP_ID}.bin"
    if not schema_path.is_file():
        return {}
    try:
        schema = _parse_binary_kv(schema_path.read_bytes())
    except (OSError, SteamError, ValueError):
        return {}
    hashes: Dict[str, Tuple[str, str]] = {}
    for _group, _bit, ach_id, meta in _schema_achievements(schema):
        display = meta.get("display") or {}
        hashes[ach_id] = (
            _normalize_icon_name(str(display.get("icon") or "")),
            _normalize_icon_name(str(display.get("icon_gray") or "")),
        )
    return hashes


def _normalize_icon_name(name: str) -> str:
    text = name.strip().replace("\\", "/").split("/")[-1]
    if not text:
        return ""
    if "." not in text:
        text += ".jpg"
    return text


def _cache_dir() -> Path:
    path = output_dir() / "icon_cache" / "steam_achievements"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _local_steam_candidates(steam_root: Optional[Path], filename: str) -> Iterable[Path]:
    root = steam_root or find_steam_root()
    if root is None:
        return []
    lib = root / "appcache" / "librarycache"
    return (
        lib / filename,
        lib / str(APP_ID) / filename,
        root / "appcache" / "stats" / filename,
    )


def _ensure_icon_files(filenames: Iterable[str], steam_root: Optional[Path]) -> Dict[str, Path]:
    wanted = sorted({name for name in filenames if name})
    found: Dict[str, Path] = {}
    missing = []
    cache_dir = _cache_dir()
    for filename in wanted:
        cached = cache_dir / filename
        if cached.is_file() and cached.stat().st_size > 32:
            found[filename] = cached
            continue
        local = next((path for path in _local_steam_candidates(steam_root, filename) if path.is_file()), None)
        if local is not None:
            found[filename] = local
            continue
        missing.append(filename)
    if missing:
        found.update(_download_icons(missing, cache_dir))
    return found


def _download_icons(filenames: Iterable[str], cache_dir: Path) -> Dict[str, Path]:
    downloaded: Dict[str, Path] = {}
    names = list(filenames)
    if not names:
        return downloaded
    workers = min(8, len(names))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(_download_one_icon, name, cache_dir): name for name in names}
        for future in as_completed(futures):
            name = futures[future]
            try:
                path = future.result()
            except Exception:
                path = None
            if path is not None:
                downloaded[name] = path
    return downloaded


def _download_one_icon(filename: str, cache_dir: Path) -> Optional[Path]:
    dest = cache_dir / filename
    for prefix in CDN_PREFIXES:
        url = prefix + filename
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "DS3AchievementToolbox/1.0"})
            with urllib.request.urlopen(req, timeout=12) as resp:
                data = resp.read()
        except (urllib.error.URLError, TimeoutError, OSError):
            continue
        if len(data) < 32 or not (data.startswith(b"\xff\xd8") or data.startswith(b"\x89PNG")):
            continue
        dest.write_bytes(data)
        return dest
    return None

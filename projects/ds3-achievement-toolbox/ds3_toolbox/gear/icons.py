"""Extract and load bundled DS3 equipment menu icons."""

from __future__ import annotations

from pathlib import Path
import struct
from typing import Dict, Iterable, Optional

from ..drop.bnd4 import BND4Archive
from ..drop.crypto import DS3_REGULATION_KEY, decrypt_ds3_regulation
from ..drop.dcx import decompress_dcx, is_dcx
from ..drop.game_icons import _ArchiveSet, _tpf_to_png
from ..drop.param import ParamFile
from ..icon_optimize import normalize_item_icon_png, optimize_item_icon_file
from ..paths import web_ui_dir
from .catalog import GearItem, all_gear_items

KNOWLEDGE_PATH = "/menu/knowledge/menu_knowledge_{:05d}.tpf.dcx"
FALLBACK_ICON = "assets/icon_covenant.webp"
WEAPON_ICON_OFFSET = 0xBA
ARMOR_ICON_M_OFFSET = 0xA2
ARMOR_ICON_F_OFFSET = 0xA4
RING_ICON_OFFSET = 0x22


def bundled_gear_icon_dir() -> Path:
    return web_ui_dir() / "assets" / "gear"


def gear_icon_filename(item: GearItem) -> str:
    return f"{item.category}_{item.item_id}.png"


def bundled_gear_icons_ready(items: Optional[Iterable[GearItem]] = None) -> bool:
    folder = bundled_gear_icon_dir()
    catalog = list(items) if items is not None else list(all_gear_items())
    if not catalog:
        return False
    return all((folder / gear_icon_filename(item)).is_file() for item in catalog)


def gear_icon_src(item: GearItem) -> str:
    path = bundled_gear_icon_dir() / gear_icon_filename(item)
    if path.is_file() and path.stat().st_size > 32:
        return f"assets/gear/{gear_icon_filename(item)}"
    return FALLBACK_ICON


def _load_regulation(game_dir: Path) -> BND4Archive:
    raw = (game_dir / "Data0.bdt").read_bytes()
    _, decrypted = decrypt_ds3_regulation(raw, DS3_REGULATION_KEY)
    return BND4Archive(decompress_dcx(decrypted).payload)


def _param(archive: BND4Archive, suffix: str) -> ParamFile:
    entry = archive.find_entry_by_suffix(suffix)
    if entry is None:
        raise RuntimeError(f"未找到参数表 {suffix}")
    return ParamFile(archive.get_entry_data(entry))


def read_icon_ids(game_dir: Path) -> Dict[tuple[str, int], int]:
    archive = _load_regulation(game_dir)
    weapons = _param(archive, "equipparamweapon.param")
    armor = _param(archive, "equipparamprotector.param")
    rings = _param(archive, "equipparamaccessory.param")
    found: Dict[tuple[str, int], int] = {}
    for row in weapons.rows:
        data = weapons.get_row_bytes(row)
        icon = struct.unpack_from("<H", data, WEAPON_ICON_OFFSET)[0]
        if icon and icon != 0xFFFF:
            found[("weapon", row.row_id)] = icon
    for row in armor.rows:
        data = armor.get_row_bytes(row)
        icon = struct.unpack_from("<H", data, ARMOR_ICON_M_OFFSET)[0]
        if not icon or icon == 0xFFFF:
            icon = struct.unpack_from("<H", data, ARMOR_ICON_F_OFFSET)[0]
        if icon and icon != 0xFFFF:
            found[("armor", row.row_id)] = icon
    for row in rings.rows:
        data = rings.get_row_bytes(row)
        icon = struct.unpack_from("<H", data, RING_ICON_OFFSET)[0]
        if icon and icon != 0xFFFF:
            found[("ring", row.row_id)] = icon
    return found


def collect_bundled_gear_icons(game_dir: Optional[Path], items: Iterable[GearItem]) -> Path:
    if game_dir is None or not game_dir.is_dir():
        raise RuntimeError("打包机需要本机黑暗之魂 3 游戏目录，才能收集装备图标。")
    dest_dir = bundled_gear_icon_dir()
    dest_dir.mkdir(parents=True, exist_ok=True)
    icon_ids = read_icon_ids(game_dir)
    readers = _ArchiveSet(game_dir)
    missing = []
    for item in items:
        dest = dest_dir / gear_icon_filename(item)
        if dest.is_file() and dest.stat().st_size > 32:
            optimize_item_icon_file(dest)
            continue
        kind = "weapon" if item.category in {"weapon", "shield", "catalyst"} else (
            "armor" if item.category.startswith("armor_") else "ring"
        )
        icon_id = icon_ids.get((kind, item.item_id))
        blob = readers.read_file(KNOWLEDGE_PATH.format(icon_id)) if icon_id else None
        if not blob:
            fallback = dest_dir / "armor_head_84500000.png"
            if not fallback.is_file():
                fallback = web_ui_dir() / "assets" / "covenant" / "sunlight.png"
            if fallback.is_file():
                dest.write_bytes(normalize_item_icon_png(fallback.read_bytes()))
                continue
            missing.append(f"{item.name_zh}({item.item_id})")
            continue
        try:
            payload = decompress_dcx(blob).payload if is_dcx(blob) else blob
            dest.write_bytes(_tpf_to_png(payload))
        except Exception:
            missing.append(f"{item.name_zh}({item.item_id})")
    if missing:
        raise RuntimeError("未能收集装备图标：" + "、".join(missing[:12]))
    return dest_dir

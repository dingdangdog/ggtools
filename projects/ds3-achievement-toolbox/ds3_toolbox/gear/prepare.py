"""Build the bundled story-equipment catalog from a local DS3 install."""

from __future__ import annotations

import json
import struct
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from ..drop.bnd4 import BND4Archive
from ..drop.crypto import DS3_REGULATION_KEY, decrypt_ds3_regulation
from ..drop.dcx import decompress_dcx
from ..drop.game_icons import _ArchiveSet, game_dir_from_data0
from ..drop.locate import find_ds3_data0_candidates
from ..drop.param import ParamFile
from ..paths import resource_root
from .fmg import load_item_names
from .icons import (
    ARMOR_ICON_F_OFFSET,
    ARMOR_ICON_M_OFFSET,
    RING_ICON_OFFSET,
    WEAPON_ICON_OFFSET,
    collect_bundled_gear_icons,
)
from .catalog import GearItem, load_gear_catalog
from .guides_rings import RING_HOW
from .tags import required_ng_cycle

WEAPON_ORIGIN_OFFSET = 0x5C
WEAPON_MOTION_OFFSET = 0xE3
ARMOR_CATEGORY_OFFSET = 0xD2
AMMO_MOTIONS = {81, 83, 85}
FIST_ID = 110000
DUMMY_ARMOR = {900000, 901000, 902000, 903000}
SHIELD_MOTIONS = {50, 51, 52}
CATALYST_MOTIONS = {39, 40, 41, 42}
ARMOR_SLOTS = {
    0: "armor_head",
    1: "armor_body",
    2: "armor_arms",
    3: "armor_legs",
}


def catalog_json_path() -> Path:
    return resource_root() / "ds3_toolbox" / "data" / "gear_catalog.json"


def _load_regulation(game_dir: Path) -> BND4Archive:
    raw = (game_dir / "Data0.bdt").read_bytes()
    _, decrypted = decrypt_ds3_regulation(raw, DS3_REGULATION_KEY)
    return BND4Archive(decompress_dcx(decrypted).payload)


def _param(archive: BND4Archive, suffix: str) -> ParamFile:
    entry = archive.find_entry_by_suffix(suffix)
    if entry is None:
        raise RuntimeError(f"未找到参数表 {suffix}")
    return ParamFile(archive.get_entry_data(entry))


def _weapon_category(item_id: int, motion: int) -> Optional[str]:
    if item_id == FIST_ID or motion in AMMO_MOTIONS:
        return None
    if 20_000_000 <= item_id < 23_000_000:
        return "shield"
    if 13_050_000 <= item_id <= 13_440_000 and item_id != 13_120_000:
        return "catalyst"
    return "weapon"


DLC1_WEAPONS = {
    2240000, 4120000, 7170000, 7180000, 8310000, 9230000, 10180000,
    11050000, 12070000, 13410000, 14180000, 16140000, 16150000,
    20300000, 21300000, 23010000,
}
DLC2_WEAPONS = {
    1140000, 1150000, 2250000, 2260000, 4130000, 5060000, 6380000,
    8320000, 9240000, 9250000, 9260000, 10170000, 13420000, 13430000,
    13440000, 14120000, 14190000, 16120000, 16160000, 20310000, 21310000,
}
DLC1_ARMOR_SETS = {200, 555, 565, 585, 605}
DLC2_ARMOR_SETS = {285, 295, 320, 635, 645, 675, 685, 805, 815, 825, 835, 845}


def _dlc_tag(item_id: int, category: str) -> str:
    if category in {"weapon", "shield", "catalyst"}:
        if item_id in DLC1_WEAPONS:
            return "dlc1"
        if item_id in DLC2_WEAPONS:
            return "dlc2"
        return ""
    if category.startswith("armor_"):
        set_id = item_id // 100000
        if set_id in DLC1_ARMOR_SETS:
            return "dlc1"
        if set_id in DLC2_ARMOR_SETS:
            return "dlc2"
        return ""
    if category == "ring" and item_id == 21000:
        return "dlc1"
    return ""


def build_catalog_rows(game_dir: Path) -> List[dict]:
    archive = _load_regulation(game_dir)
    weapons = _param(archive, "equipparamweapon.param")
    armor = _param(archive, "equipparamprotector.param")
    rings = _param(archive, "equipparamaccessory.param")
    readers = _ArchiveSet(game_dir)
    names = {
        "zh": {
            "w": load_item_names(readers, "zh-CN", "武器名"),
            "a": load_item_names(readers, "zh-CN", "防具名"),
            "r": load_item_names(readers, "zh-CN", "アクセサリ名"),
        },
        "en": {
            "w": load_item_names(readers, "en", "武器名"),
            "a": load_item_names(readers, "en", "防具名"),
            "r": load_item_names(readers, "en", "アクセサリ名"),
        },
        "ja": {
            "w": load_item_names(readers, "ja", "武器名"),
            "a": load_item_names(readers, "ja", "防具名"),
            "r": load_item_names(readers, "ja", "アクセサリ名"),
        },
    }

    rows: List[dict] = []
    for row in weapons.rows:
        data = weapons.get_row_bytes(row)
        origin = struct.unpack_from("<i", data, WEAPON_ORIGIN_OFFSET)[0]
        if origin != row.row_id:
            continue
        name_zh = names["zh"]["w"].get(row.row_id, "")
        name_en = names["en"]["w"].get(row.row_id, "")
        if not name_zh and not name_en:
            continue
        motion = data[WEAPON_MOTION_OFFSET]
        category = _weapon_category(row.row_id, motion)
        if not category:
            continue
        icon = struct.unpack_from("<H", data, WEAPON_ICON_OFFSET)[0]
        rows.append(
            {
                "item_id": row.row_id,
                "category": category,
                "name_zh": name_zh or name_en,
                "name_en": name_en or name_zh,
                "name_ja": names["ja"]["w"].get(row.row_id, name_en or name_zh),
                "icon_id": icon,
                "dlc": _dlc_tag(row.row_id, category),
                "ng_cycle": 0,
                "set_key": "",
            }
        )

    for row in armor.rows:
        if row.row_id in DUMMY_ARMOR or row.row_id < 19_000_000:
            continue
        name_zh = names["zh"]["a"].get(row.row_id, "")
        name_en = names["en"]["a"].get(row.row_id, "")
        if not name_zh and not name_en:
            continue
        data = armor.get_row_bytes(row)
        slot = (row.row_id % 10000) // 1000
        category = ARMOR_SLOTS.get(slot)
        if not category:
            continue
        icon = struct.unpack_from("<H", data, ARMOR_ICON_M_OFFSET)[0]
        if not icon or icon == 0xFFFF:
            icon = struct.unpack_from("<H", data, ARMOR_ICON_F_OFFSET)[0]
        rows.append(
            {
                "item_id": row.row_id,
                "category": category,
                "name_zh": name_zh or name_en,
                "name_en": name_en or name_zh,
                "name_ja": names["ja"]["a"].get(row.row_id, name_en or name_zh),
                "icon_id": icon,
                "dlc": _dlc_tag(row.row_id, category),
                "ng_cycle": 0,
                "set_key": str(row.row_id // 100000),
            }
        )

    for row in rings.rows:
        if row.row_id < 20000:
            continue
        name_zh = names["zh"]["r"].get(row.row_id, "")
        name_en = names["en"]["r"].get(row.row_id, "")
        if not name_zh and not name_en:
            continue
        data = rings.get_row_bytes(row)
        icon = struct.unpack_from("<H", data, RING_ICON_OFFSET)[0]
        how = RING_HOW.get(row.row_id)
        cycle = required_ng_cycle(*how) if how else 0
        rows.append(
            {
                "item_id": row.row_id,
                "category": "ring",
                "name_zh": name_zh or name_en,
                "name_en": name_en or name_zh,
                "name_ja": names["ja"]["r"].get(row.row_id, name_en or name_zh),
                "icon_id": icon,
                "dlc": _dlc_tag(row.row_id, "ring"),
                "ng_cycle": cycle,
                "set_key": "",
            }
        )
    return rows


def write_catalog(rows: List[dict], dest: Optional[Path] = None) -> Path:
    path = dest or catalog_json_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {"items": rows}
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    load_gear_catalog.cache_clear()
    return path


def resolve_game_dir() -> Optional[Path]:
    candidates = find_ds3_data0_candidates()
    if not candidates:
        return None
    return game_dir_from_data0(candidates[0])


def prepare_bundled_gear(*, force: bool = False) -> Tuple[Path, Path]:
    game_dir = resolve_game_dir()
    catalog_path = catalog_json_path()
    if force or not catalog_path.is_file():
        if game_dir is None:
            raise RuntimeError("生成本地装备目录需要本机黑暗之魂 3 游戏文件。")
        rows = build_catalog_rows(game_dir)
        write_catalog(rows)
    items = list(load_gear_catalog())
    if not items:
        raise RuntimeError("装备目录为空。")
    icon_dir = collect_bundled_gear_icons(game_dir, items)
    return catalog_path, icon_dir


def dump_catalog_lists(game_dir: Path, dest: Path) -> None:
    rows = build_catalog_rows(game_dir)
    dest.parent.mkdir(parents=True, exist_ok=True)
    lines = []
    for row in rows:
        lines.append(
            f"{row['category']}\t{row['item_id']}\t{row['name_zh']}\t{row['name_en']}\t{row['name_ja']}\t{row['icon_id']}\t{row['set_key']}"
        )
    dest.write_text("\n".join(lines), encoding="utf-8")

"""Build the bundled important-item catalog from a local DS3 install."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

from ..drop.bnd4 import BND4Archive
from ..drop.crypto import DS3_REGULATION_KEY, decrypt_ds3_regulation
from ..drop.dcx import decompress_dcx
from ..drop.game_icons import _ArchiveSet, game_dir_from_data0
from ..drop.item_lot import CAT_GOODS, ItemLotRowData, find_item_lot_entry
from ..drop.locate import find_ds3_data0_candidates
from ..drop.param import ParamFile
from ..gear.fmg import load_item_names
from ..paths import resource_root
from .catalog import load_key_catalog
from .defs import EXTRA_FLAGS, KEYITEM_ROWS, SHOP_STOCK_FLAGS, guide_for
from .icons import collect_bundled_key_icons, read_goods_icon_ids


def catalog_json_path() -> Path:
    return resource_root() / "ds3_toolbox" / "data" / "key_catalog.json"


def _load_regulation(game_dir: Path) -> BND4Archive:
    raw = (game_dir / "Data0.bdt").read_bytes()
    _, decrypted = decrypt_ds3_regulation(raw, DS3_REGULATION_KEY)
    return BND4Archive(decompress_dcx(decrypted).payload)


def _lot_flags(archive: BND4Archive, wanted: Sequence[int]) -> Dict[int, List[int]]:
    lots = ParamFile(archive.get_entry_data(find_item_lot_entry(archive)))
    wanted_set = set(wanted)
    found: Dict[int, List[int]] = {item_id: [] for item_id in wanted}
    for row in lots.rows:
        decoded = ItemLotRowData.decode(row.row_id, lots.get_row_bytes(row), lots.endian)
        flag = decoded.get_item_flag_id
        if flag <= 0:
            continue
        # Covenant rank flags are not item pickups.
        if flag < 10000:
            continue
        for idx, item_id in enumerate(decoded.item_ids):
            if decoded.categories[idx] != CAT_GOODS or item_id not in wanted_set:
                continue
            if flag not in found[item_id]:
                found[item_id].append(flag)
    return found


def _expand_shop_flags(stock_flag: int) -> List[int]:
    return [stock_flag + offset for offset in range(8)]


def build_catalog_rows(game_dir: Path) -> List[dict]:
    archive = _load_regulation(game_dir)
    readers = _ArchiveSet(game_dir)
    names = {
        "zh": load_item_names(readers, "zh-CN", "アイテム名"),
        "en": load_item_names(readers, "en", "アイテム名"),
        "ja": load_item_names(readers, "ja", "アイテム名"),
    }
    icon_ids = read_goods_icon_ids(game_dir)
    wanted: List[int] = []
    for row in KEYITEM_ROWS:
        wanted.append(int(row["item_id"]))
        wanted.extend(int(x) for x in row.get("extra_ids") or ())
    lot_flags = _lot_flags(archive, wanted)

    rows: List[dict] = []
    for spec in KEYITEM_ROWS:
        item_id = int(spec["item_id"])
        extra_ids = tuple(int(x) for x in spec.get("extra_ids") or ())
        flags: List[int] = []
        for goods_id in (item_id,) + extra_ids:
            for flag in lot_flags.get(goods_id, []):
                if flag not in flags:
                    flags.append(flag)
        for flag in EXTRA_FLAGS.get(item_id, ()):
            if flag not in flags:
                flags.append(int(flag))
        stock = SHOP_STOCK_FLAGS.get(item_id)
        if stock:
            for flag in _expand_shop_flags(int(stock)):
                if flag not in flags:
                    flags.append(flag)
        how_zh, how_en, how_ja = guide_for(item_id)
        name_zh = str(spec.get("name_zh") or names["zh"].get(item_id) or names["en"].get(item_id) or "")
        name_en = str(spec.get("name_en") or names["en"].get(item_id) or name_zh)
        name_ja = str(spec.get("name_ja") or names["ja"].get(item_id) or name_en or name_zh)
        rows.append(
            {
                "item_id": item_id,
                "category": spec["category"],
                "name_zh": name_zh,
                "name_en": name_en,
                "name_ja": name_ja,
                "icon_id": int(icon_ids.get(item_id) or 0),
                "extra_ids": list(extra_ids),
                "flags": flags,
                "total": int(spec.get("total") or 1),
                "dlc": str(spec.get("dlc") or ""),
                "how_zh": how_zh,
                "how_en": how_en,
                "how_ja": how_ja,
            }
        )
    return rows


def write_catalog(rows: List[dict], dest: Optional[Path] = None) -> Path:
    path = dest or catalog_json_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"items": rows}, ensure_ascii=False, indent=2), encoding="utf-8")
    load_key_catalog.cache_clear()
    return path


def resolve_game_dir() -> Optional[Path]:
    candidates = find_ds3_data0_candidates()
    if not candidates:
        return None
    return game_dir_from_data0(candidates[0])


def prepare_bundled_keys(*, force: bool = False) -> Tuple[Path, Path]:
    game_dir = resolve_game_dir()
    catalog_path = catalog_json_path()
    if force or not catalog_path.is_file():
        if game_dir is None:
            raise RuntimeError("生成本地重要道具目录需要本机黑暗之魂 3 游戏文件。")
        write_catalog(build_catalog_rows(game_dir))
    items = list(load_key_catalog())
    if not items:
        raise RuntimeError("重要道具目录为空。")
    icon_dir = collect_bundled_key_icons(game_dir, items)
    return catalog_path, icon_dir

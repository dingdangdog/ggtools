"""Extract and load bundled DS3 important-item menu icons."""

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
from .catalog import KeyItem, all_key_items

KNOWLEDGE_PATH = "/menu/knowledge/menu_knowledge_{:05d}.tpf.dcx"
FALLBACK_ICON = "assets/icon_covenant.webp"
GOODS_ICON_OFFSET = 0x2C


def bundled_key_icon_dir() -> Path:
    return web_ui_dir() / "assets" / "keys"


def key_icon_filename(item: KeyItem) -> str:
    return f"{item.category}_{item.item_id}.png"


def bundled_key_icons_ready(items: Optional[Iterable[KeyItem]] = None) -> bool:
    folder = bundled_key_icon_dir()
    catalog = list(items) if items is not None else list(all_key_items())
    if not catalog:
        return False
    return all((folder / key_icon_filename(item)).is_file() for item in catalog)


def key_icon_src(item: KeyItem) -> str:
    path = bundled_key_icon_dir() / key_icon_filename(item)
    if path.is_file() and path.stat().st_size > 32:
        return f"assets/keys/{key_icon_filename(item)}"
    return FALLBACK_ICON


def _load_regulation(game_dir: Path) -> BND4Archive:
    raw = (game_dir / "Data0.bdt").read_bytes()
    _, decrypted = decrypt_ds3_regulation(raw, DS3_REGULATION_KEY)
    return BND4Archive(decompress_dcx(decrypted).payload)


def read_goods_icon_ids(game_dir: Path) -> Dict[int, int]:
    archive = _load_regulation(game_dir)
    entry = archive.find_entry_by_suffix("equipparamgoods.param")
    if entry is None:
        raise RuntimeError("未找到参数表 equipparamgoods.param")
    goods = ParamFile(archive.get_entry_data(entry))
    found: Dict[int, int] = {}
    for row in goods.rows:
        data = goods.get_row_bytes(row)
        if len(data) <= GOODS_ICON_OFFSET + 1:
            continue
        icon = struct.unpack_from("<H", data, GOODS_ICON_OFFSET)[0]
        if icon and icon != 0xFFFF:
            found[row.row_id] = icon
    return found


def collect_bundled_key_icons(game_dir: Optional[Path], items: Iterable[KeyItem]) -> Path:
    if game_dir is None or not game_dir.is_dir():
        raise RuntimeError("打包机需要本机黑暗之魂 3 游戏目录，才能收集重要道具图标。")
    dest_dir = bundled_key_icon_dir()
    dest_dir.mkdir(parents=True, exist_ok=True)
    icon_ids = read_goods_icon_ids(game_dir)
    readers = _ArchiveSet(game_dir)
    missing = []
    for item in items:
        dest = dest_dir / key_icon_filename(item)
        if dest.is_file() and dest.stat().st_size > 32:
            optimize_item_icon_file(dest)
            continue
        icon_id = item.icon_id or icon_ids.get(item.item_id)
        blob = readers.read_file(KNOWLEDGE_PATH.format(icon_id)) if icon_id else None
        if not blob:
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
        raise RuntimeError("未能收集重要道具图标：" + "、".join(missing[:12]))
    return dest_dir

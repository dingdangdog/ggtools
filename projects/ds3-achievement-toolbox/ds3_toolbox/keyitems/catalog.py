"""Bundled important-item catalog loaded from generated JSON."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
import json
from typing import Dict, Optional, Tuple

from ..i18n import current_locale
from ..paths import resource_root
from .defs import CATEGORY_ORDER, KEYITEM_ROWS, guide_for


@dataclass(frozen=True)
class KeyItem:
    item_id: int
    category: str
    name_zh: str
    name_en: str
    name_ja: str
    how_zh: str
    how_en: str
    how_ja: str
    icon_id: int
    extra_ids: Tuple[int, ...] = ()
    flags: Tuple[int, ...] = ()
    total: int = 1
    dlc: str = ""

    @property
    def all_ids(self) -> Tuple[int, ...]:
        return (self.item_id,) + self.extra_ids

    def name(self, locale_code: Optional[str] = None) -> str:
        loc = locale_code or current_locale()
        if loc == "zh-CN":
            return self.name_zh
        if loc == "ja":
            return self.name_ja or self.name_en or self.name_zh
        return self.name_en or self.name_zh

    def how(self, locale_code: Optional[str] = None) -> str:
        loc = locale_code or current_locale()
        if loc == "zh-CN":
            return self.how_zh
        if loc == "ja":
            return self.how_ja or self.how_en or self.how_zh
        return self.how_en or self.how_zh


def catalog_path():
    return resource_root() / "ds3_toolbox" / "data" / "key_catalog.json"


def _item_from_row(row: dict) -> KeyItem:
    item_id = int(row["item_id"])
    how_zh, how_en, how_ja = guide_for(item_id)
    return KeyItem(
        item_id=item_id,
        category=str(row.get("category") or "quest"),
        name_zh=str(row.get("name_zh") or ""),
        name_en=str(row.get("name_en") or ""),
        name_ja=str(row.get("name_ja") or ""),
        how_zh=str(row.get("how_zh") or how_zh),
        how_en=str(row.get("how_en") or how_en),
        how_ja=str(row.get("how_ja") or how_ja),
        icon_id=int(row.get("icon_id") or 0),
        extra_ids=tuple(int(x) for x in row.get("extra_ids") or ()),
        flags=tuple(int(x) for x in row.get("flags") or ()),
        total=int(row.get("total") or 1),
        dlc=str(row.get("dlc") or ""),
    )


@lru_cache(maxsize=1)
def load_key_catalog() -> Tuple[KeyItem, ...]:
    path = catalog_path()
    if path.is_file():
        raw = json.loads(path.read_text(encoding="utf-8"))
        return tuple(_item_from_row(row) for row in raw.get("items", []))
    items = []
    for row in KEYITEM_ROWS:
        item_id = int(row["item_id"])
        how_zh, how_en, how_ja = guide_for(item_id)
        items.append(
            _item_from_row(
                {
                    **row,
                    "name_zh": row.get("name_zh") or f"道具 {item_id}",
                    "name_en": row.get("name_en") or f"Item {item_id}",
                    "name_ja": row.get("name_ja") or f"アイテム {item_id}",
                    "how_zh": how_zh,
                    "how_en": how_en,
                    "how_ja": how_ja,
                }
            )
        )
    return tuple(items)


def all_key_items() -> Tuple[KeyItem, ...]:
    return load_key_catalog()


def catalog_counts() -> Dict[str, int]:
    counts = {key: 0 for key in CATEGORY_ORDER}
    for item in all_key_items():
        counts[item.category] = counts.get(item.category, 0) + 1
    counts["total"] = len(all_key_items())
    return counts

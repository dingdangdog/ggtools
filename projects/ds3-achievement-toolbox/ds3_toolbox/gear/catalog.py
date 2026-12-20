"""Bundled story-equipment catalog loaded from generated JSON."""

from __future__ import annotations

from dataclasses import dataclass
import json
from functools import lru_cache
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

from ..i18n import current_locale
from ..paths import resource_root
from .guides import armor_set_key, gear_how
from .tags import gear_tags, required_ng_cycle


CATEGORY_ORDER = (
    "weapon",
    "shield",
    "catalyst",
    "armor_head",
    "armor_body",
    "armor_arms",
    "armor_legs",
    "ring",
)


@dataclass(frozen=True)
class GearItem:
    item_id: int
    category: str
    name_zh: str
    name_en: str
    name_ja: str
    how_zh: str
    how_en: str
    how_ja: str
    icon: str
    dlc: str = ""
    ng_cycle: int = 0
    set_key: str = ""
    tags: Tuple[str, ...] = ()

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


def catalog_path() -> Path:
    return resource_root() / "ds3_toolbox" / "data" / "gear_catalog.json"


@lru_cache(maxsize=1)
def load_gear_catalog() -> Tuple[GearItem, ...]:
    path = catalog_path()
    if not path.is_file():
        return ()
    raw = json.loads(path.read_text(encoding="utf-8"))
    items: List[GearItem] = []
    for row in raw.get("items", []):
        item_id = int(row["item_id"])
        category = str(row["category"])
        how_zh, how_en, how_ja = gear_how(item_id, category, str(row.get("name_en") or ""))
        ng_cycle = required_ng_cycle(how_zh, how_en, how_ja)
        items.append(
            GearItem(
                item_id=item_id,
                category=category,
                name_zh=str(row.get("name_zh") or ""),
                name_en=str(row.get("name_en") or ""),
                name_ja=str(row.get("name_ja") or ""),
                how_zh=how_zh,
                how_en=how_en,
                how_ja=how_ja,
                icon=str(row.get("icon") or ""),
                dlc=str(row.get("dlc") or ""),
                ng_cycle=ng_cycle,
                set_key=str(row.get("set_key") or armor_set_key(item_id, category)),
                tags=gear_tags(item_id, category, how_zh, how_en, how_ja, ng_cycle),
            )
        )
    return tuple(items)


def all_gear_items() -> Tuple[GearItem, ...]:
    return load_gear_catalog()


def catalog_counts() -> Dict[str, int]:
    counts = {key: 0 for key in CATEGORY_ORDER}
    for item in all_gear_items():
        counts[item.category] = counts.get(item.category, 0) + 1
    counts["total"] = len(all_gear_items())
    return counts


def items_by_category(category: str) -> Iterable[GearItem]:
    return (item for item in all_gear_items() if item.category == category)

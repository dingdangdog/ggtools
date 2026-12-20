from __future__ import annotations

import json
import sys
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from ..guide.i18n import current_lang
from .defs import CATEGORY_ORDER, KEYITEM_ROWS, guide_for


@dataclass(frozen=True)
class KeyItem:
    item_id: int
    category: str
    name_zh: str
    name_en: str
    name_ja: str
    icon_id: int
    extra_ids: Tuple[int, ...] = ()
    flags: Tuple[int, ...] = ()
    total: int = 1
    dlc: str = ""
    how_zh: str = ""
    how_en: str = ""
    how_ja: str = ""

    @property
    def key(self) -> str:
        return f"key:{self.item_id}"

    @property
    def all_ids(self) -> Tuple[int, ...]:
        return (self.item_id,) + self.extra_ids

    def display_name(self, lang: Optional[str] = None) -> str:
        code = lang or current_lang()
        if code == "ja":
            return self.name_ja or self.name_zh or self.name_en
        if code == "en":
            return self.name_en or self.name_zh
        return self.name_zh or self.name_en

    def display_how(self, lang: Optional[str] = None) -> str:
        code = lang or current_lang()
        if code == "ja":
            return self.how_ja or self.how_zh or self.how_en
        if code == "en":
            return self.how_en or self.how_zh
        return self.how_zh or self.how_en


def _catalog_candidates() -> List[Path]:
    here = Path(__file__).resolve().parent
    paths = [here / "data" / "key_catalog.json"]
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        paths.append(Path(meipass) / "ds3_toolbox" / "keyitems" / "data" / "key_catalog.json")
        paths.append(Path(meipass) / "keyitems" / "data" / "key_catalog.json")
    return paths


def _item_from_row(row: dict) -> KeyItem:
    item_id = int(row["item_id"])
    how_zh, how_en, how_ja = guide_for(item_id)
    return KeyItem(
        item_id=item_id,
        category=str(row.get("category") or "quest"),
        name_zh=str(row.get("name_zh") or ""),
        name_en=str(row.get("name_en") or ""),
        name_ja=str(row.get("name_ja") or ""),
        icon_id=int(row.get("icon_id") or 0),
        extra_ids=tuple(int(x) for x in row.get("extra_ids") or ()),
        flags=tuple(int(x) for x in row.get("flags") or ()),
        total=int(row.get("total") or 1),
        dlc=str(row.get("dlc") or ""),
        how_zh=str(row.get("how_zh") or how_zh),
        how_en=str(row.get("how_en") or how_en),
        how_ja=str(row.get("how_ja") or how_ja),
    )


@lru_cache(maxsize=1)
def load_key_catalog() -> Tuple[KeyItem, ...]:
    for path in _catalog_candidates():
        if path.is_file():
            payload = json.loads(path.read_text(encoding="utf-8"))
            return tuple(_item_from_row(row) for row in payload)
    # Fallback names from defs if the bundled catalog is missing.
    items = []
    for row in KEYITEM_ROWS:
        item_id = int(row["item_id"])
        how_zh, how_en, how_ja = guide_for(item_id)
        items.append(
            KeyItem(
                item_id=item_id,
                category=str(row["category"]),
                name_zh=str(row.get("name_zh") or f"道具 {item_id}"),
                name_en=str(row.get("name_en") or f"Item {item_id}"),
                name_ja=str(row.get("name_ja") or f"アイテム {item_id}"),
                icon_id=0,
                extra_ids=tuple(int(x) for x in row.get("extra_ids") or ()),
                total=int(row.get("total") or 1),
                dlc=str(row.get("dlc") or ""),
                how_zh=how_zh,
                how_en=how_en,
                how_ja=how_ja,
            )
        )
    return tuple(items)


def all_key_items() -> List[KeyItem]:
    return list(load_key_catalog())


def catalog_counts() -> Dict[str, int]:
    counts = {key: 0 for key in CATEGORY_ORDER}
    counts["all"] = 0
    for item in load_key_catalog():
        counts["all"] += 1
        counts[item.category] = counts.get(item.category, 0) + 1
    return counts

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional

from ..guide.flags import find_flag_blob, read_event_flag
from ..guide.i18n import t
from ..guide.inventory import read_character_slot
from ..guide.save import find_inventory_offset, list_occupied_slots
from .catalog import KeyItem, all_key_items
from .inventory import flask_upgrade_level, scan_owned_goods


@dataclass
class KeyItemStatus:
    item: KeyItem
    owned: bool
    quantity: int = 0
    collected: int = 0
    total: int = 1
    source: str = ""


@dataclass
class KeyItemReport:
    ok: bool
    message: str
    character: str = ""
    level: int = 0
    playthrough: int = 1
    owned_count: int = 0
    total_count: int = 0
    statuses: List[KeyItemStatus] = field(default_factory=list)
    by_category: Dict[str, Dict[str, int]] = field(default_factory=dict)


def _flag_hits(plain: bytes, flags: tuple, blob: Optional[int]) -> int:
    hits = 0
    for flag_id in flags:
        value = read_event_flag(plain, flag_id, blob)
        if value:
            hits += 1
    return hits


def _status_for(item: KeyItem, owned_goods: Dict[int, int], plain: bytes, blob: Optional[int]) -> KeyItemStatus:
    held = 0
    for goods_id in item.all_ids:
        held = max(held, owned_goods.get(goods_id, 0))
    flag_count = _flag_hits(plain, item.flags, blob) if item.flags else 0
    total = max(item.total, 1)
    if total > 1:
        collected = max(held, flag_count)
        if item.item_id == 2141:
            collected = max(collected, flask_upgrade_level(owned_goods))
        collected = min(collected, total)
        owned = collected >= total or held > 0 and flag_count == 0 and collected > 0 and collected >= total
        owned = collected >= total
        source = "flags" if flag_count else ("inventory" if held else "flask")
        return KeyItemStatus(item=item, owned=owned, quantity=held, collected=collected, total=total, source=source)
    owned = held > 0 or flag_count > 0
    source = "inventory" if held > 0 else ("flags" if flag_count else "")
    return KeyItemStatus(item=item, owned=owned, quantity=held, collected=1 if owned else 0, total=1, source=source)


def build_key_report(save_path, slot: Optional[int] = None) -> KeyItemReport:
    from pathlib import Path

    path = Path(save_path)
    slots = list_occupied_slots(path)
    if not slots:
        return KeyItemReport(ok=False, message=t("error.no_slot"))
    chosen = slot if slot in slots else slots[0]
    try:
        info = read_character_slot(path, chosen)
        plain = info.plain
    except Exception as exc:
        return KeyItemReport(ok=False, message=str(exc))
    if find_inventory_offset(plain) is None:
        return KeyItemReport(ok=False, message=t("gear.inventory_missing"), character=info.name, level=info.level, playthrough=info.playthrough)
    owned_goods = scan_owned_goods(plain)
    blob = find_flag_blob(plain)
    statuses = [_status_for(item, owned_goods, plain, blob) for item in all_key_items()]
    by_category: Dict[str, Dict[str, int]] = {}
    owned_count = 0
    for status in statuses:
        bucket = by_category.setdefault(status.item.category, {"owned": 0, "total": 0})
        bucket["total"] += 1
        if status.owned:
            bucket["owned"] += 1
            owned_count += 1
    return KeyItemReport(
        ok=True,
        message="",
        character=info.name,
        level=info.level,
        playthrough=info.playthrough,
        owned_count=owned_count,
        total_count=len(statuses),
        statuses=statuses,
        by_category=by_category,
    )

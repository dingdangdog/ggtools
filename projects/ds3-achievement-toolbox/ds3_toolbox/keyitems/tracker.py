"""Build a read-only important-item collection report from the current save."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

from ..guide.flags import find_flag_blob, read_event_flag
from ..guide.save import CharacterSlot, SaveFile, find_save_files, load_save
from ..i18n import t
from .catalog import CATEGORY_ORDER, KeyItem, all_key_items, catalog_counts
from .icons import key_icon_src
from .inventory import collect_owned_key_goods


@dataclass
class KeyItemStatus:
    item: KeyItem
    owned: Optional[bool]
    icon: str
    collected: int = 0
    total: int = 1
    quantity: int = 0


@dataclass
class KeyItemReport:
    save_path: Optional[Path]
    character: Optional[CharacterSlot]
    characters: List[CharacterSlot]
    items: List[KeyItemStatus] = field(default_factory=list)
    owned_count: int = 0
    total_count: int = 0
    category_owned: Dict[str, int] = field(default_factory=dict)
    category_total: Dict[str, int] = field(default_factory=dict)
    scan_ok: bool = False


def _flag_hits(plain: bytes, flags: tuple, blob: Optional[int]) -> int:
    hits = 0
    for flag_id in flags:
        if read_event_flag(plain, flag_id, blob):
            hits += 1
    return hits


def _status_for(item: KeyItem, owned_goods: Dict[int, int], plain: bytes, blob: Optional[int], flask_level: int) -> KeyItemStatus:
    held = 0
    for goods_id in item.all_ids:
        held = max(held, owned_goods.get(goods_id, 0))
    flag_count = _flag_hits(plain, item.flags, blob) if item.flags else 0
    total = max(item.total, 1)
    if total > 1:
        collected = max(held, flag_count)
        if item.item_id == 2141:
            collected = max(collected, flask_level)
        collected = min(collected, total)
        return KeyItemStatus(
            item=item,
            owned=collected >= total,
            icon=key_icon_src(item),
            collected=collected,
            total=total,
            quantity=held,
        )
    owned = held > 0 or flag_count > 0
    return KeyItemStatus(
        item=item,
        owned=owned,
        icon=key_icon_src(item),
        collected=1 if owned else 0,
        total=1,
        quantity=held,
    )


def build_key_report(
    save_path: Optional[Path] = None,
    slot_index: Optional[int] = None,
) -> KeyItemReport:
    catalog = all_key_items()
    counts = catalog_counts()
    path = save_path
    if path is None:
        found = find_save_files()
        path = found[0] if found else None

    save: Optional[SaveFile] = None
    if path and path.is_file():
        try:
            save = load_save(path)
        except Exception:
            save = None

    characters = save.occupied_slots if save else []
    character = None
    if characters:
        if slot_index is not None:
            character = next((c for c in characters if c.index == slot_index), characters[0])
        else:
            character = characters[0]

    scanned = collect_owned_key_goods(character.raw) if character and character.raw else None
    scan_ok = scanned is not None
    owned_goods, flask_level = scanned if scanned else ({}, 0)
    blob = find_flag_blob(character.raw) if scan_ok and character and character.raw else None

    statuses: List[KeyItemStatus] = []
    owned_count = 0
    category_owned = {key: 0 for key in CATEGORY_ORDER}
    category_total = {key: int(counts.get(key, 0)) for key in CATEGORY_ORDER}
    for item in catalog:
        if not scan_ok:
            status = KeyItemStatus(item=item, owned=None, icon=key_icon_src(item), total=max(item.total, 1))
        else:
            status = _status_for(item, owned_goods, character.raw, blob, flask_level)
        if status.owned:
            owned_count += 1
            category_owned[item.category] = category_owned.get(item.category, 0) + 1
        statuses.append(status)

    return KeyItemReport(
        save_path=path,
        character=character,
        characters=characters,
        items=statuses,
        owned_count=owned_count,
        total_count=len(catalog),
        category_owned=category_owned,
        category_total=category_total,
        scan_ok=scan_ok,
    )


def format_key_report_text(report: KeyItemReport, *, only_missing: bool = True) -> str:
    lines = [t("keys.cli_title"), ""]
    if report.character:
        lines.append(
            t(
                "keys.cli_char",
                name=report.character.name,
                level=report.character.level,
                owned=report.owned_count,
                total=report.total_count,
            )
        )
    else:
        lines.append(t("cli.no_char"))
    lines.append("")
    for status in report.items:
        if only_missing and status.owned:
            continue
        mark = t("keys.owned") if status.owned else t("keys.missing")
        progress = ""
        if status.total > 1:
            progress = f" {status.collected}/{status.total}"
        lines.append(f"[{mark}] {status.item.name()}{progress} — {status.item.how()}")
    return "\n".join(lines) + "\n"

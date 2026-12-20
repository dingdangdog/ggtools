"""Acquisition notes for DS3 story equipment, in Simplified Chinese, English, and Japanese."""

from __future__ import annotations

from typing import Tuple

from .guides_armor import ARMOR_SET_HOW
from .guides_rings import RING_HOW
from .guides_weapons import WEAPON_HOW

HowText = Tuple[str, str, str]


def armor_set_key(item_id: int, category: str) -> str:
    if not str(category).startswith("armor_"):
        return ""
    return str(item_id // 100000)


def _fallback(name_en: str) -> HowText:
    label = name_en or "this item"
    return (
        f"按剧情推进拾取、购买、敌人掉落或用 Boss 灵魂炼成「{label}」。",
        f"Obtain {label} through story pickups, merchants, enemy drops, or boss soul transposition.",
        f"{label}は探索、購入、ドロップ、またはソウル錬成で入手する。",
    )


def gear_how(item_id: int, category: str, name_en: str = "") -> HowText:
    if category in {"weapon", "shield", "catalyst"}:
        return WEAPON_HOW.get(item_id) or _fallback(name_en)
    if str(category).startswith("armor_"):
        return ARMOR_SET_HOW.get(item_id // 100000) or _fallback(name_en)
    if category == "ring":
        return RING_HOW.get(item_id) or _fallback(name_en)
    return _fallback(name_en)

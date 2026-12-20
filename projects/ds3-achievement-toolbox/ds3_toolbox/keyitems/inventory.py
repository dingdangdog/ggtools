"""Scan held goods and the key-item list in a decrypted DS3 character slot."""

from __future__ import annotations

import struct
from typing import Dict, Optional, Tuple

from ..gear.inventory import inventory_scan_range

GOODS_CATEGORY = 0x40000000
KEY_HANDLE_GOODS = 0xB0000000
INVENTORY_SLOTS = 1920
MAX_KEY_ITEMS = 256


def goods_id_from_item(item_id: int) -> Optional[int]:
    if (item_id & 0xF0000000) == GOODS_CATEGORY:
        return item_id & 0x0FFFFFFF
    return None


def scan_held_goods(plain: bytes) -> Optional[Dict[int, int]]:
    span = inventory_scan_range(plain)
    if span is None:
        return None
    start, end = span
    owned: Dict[int, int] = {}
    pos = start
    while pos + 16 <= end:
        handle, item_id, qty, _order = struct.unpack_from("<IIiI", plain, pos)
        pos += 16
        if handle == 0 and item_id == 0:
            continue
        goods_id = goods_id_from_item(item_id)
        if goods_id is None or qty <= 0:
            continue
        owned[goods_id] = owned.get(goods_id, 0) + qty
    return owned


def find_key_item_list_offset(plain: bytes) -> Optional[int]:
    span = inventory_scan_range(plain)
    if span is None:
        return None
    start, _end = span
    offset = start + INVENTORY_SLOTS * 16
    if offset + 4 > len(plain):
        return None
    count = struct.unpack_from("<I", plain, offset)[0]
    if 0 <= count <= MAX_KEY_ITEMS:
        return offset
    return None


def scan_key_item_list(plain: bytes) -> Dict[int, int]:
    owned: Dict[int, int] = {}
    offset = find_key_item_list_offset(plain)
    if offset is None:
        return owned
    count = struct.unpack_from("<I", plain, offset)[0]
    pos = offset + 4
    for _ in range(min(count, MAX_KEY_ITEMS)):
        if pos + 16 > len(plain):
            break
        handle, item_id, qty, _order = struct.unpack_from("<IIiI", plain, pos)
        pos += 16
        goods_id = goods_id_from_item(item_id)
        if goods_id is None and (handle & 0xF0000000) == KEY_HANDLE_GOODS:
            goods_id = handle & 0x0FFFFFFF
        if goods_id is None:
            continue
        owned[goods_id] = max(owned.get(goods_id, 0), max(qty, 1))
    return owned


def scan_owned_goods(plain: bytes) -> Optional[Dict[int, int]]:
    held = scan_held_goods(plain)
    if held is None:
        return None
    owned = dict(held)
    for goods_id, qty in scan_key_item_list(plain).items():
        owned[goods_id] = max(owned.get(goods_id, 0), qty)
    return owned


def flask_upgrade_level(owned: Dict[int, int]) -> int:
    level = 0
    for item_id in owned:
        if 150 <= item_id <= 171:
            level = max(level, (item_id - 150) // 2)
        elif 190 <= item_id <= 211:
            level = max(level, (item_id - 190) // 2)
    return level


def collect_owned_key_goods(plain: bytes) -> Optional[Tuple[Dict[int, int], int]]:
    owned = scan_owned_goods(plain)
    if owned is None:
        return None
    return owned, flask_upgrade_level(owned)

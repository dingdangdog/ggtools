"""Scan held goods and the key-item list in a decrypted DS3 character slot."""

from __future__ import annotations

import struct
from typing import Dict, Optional

from ..guide.save import find_inventory_offset, parse_inventory_entry

GOODS_CATEGORY = 0x40000000
KEY_HANDLE_MASK = 0xF0000000
KEY_HANDLE_GOODS = 0xB0000000
MAX_INVENTORY = 1920
MAX_KEY_ITEMS = 256


def goods_id_from_item(item_id: int) -> Optional[int]:
    if (item_id & 0xF0000000) == GOODS_CATEGORY:
        return item_id & 0x0FFFFFFF
    return None


def scan_held_goods(plain: bytes) -> Dict[int, int]:
    owned: Dict[int, int] = {}
    offset = find_inventory_offset(plain)
    if offset is None:
        return owned
    for index in range(MAX_INVENTORY):
        pos = offset + index * 16
        if pos + 16 > len(plain):
            break
        handle, item_id, qty, _display = parse_inventory_entry(plain, pos)
        if handle == 0 and item_id == 0:
            continue
        goods_id = goods_id_from_item(item_id)
        if goods_id is None:
            continue
        owned[goods_id] = owned.get(goods_id, 0) + max(qty, 1)
    return owned


def find_key_item_list_offset(plain: bytes) -> Optional[int]:
    inv = find_inventory_offset(plain)
    if inv is None:
        return None
    for extra in (4, 0, 8):
        start = inv + MAX_INVENTORY * 16 + extra
        if start + 8 > len(plain):
            continue
        count = struct.unpack_from("<I", plain, start)[0]
        if 0 <= count <= MAX_KEY_ITEMS:
            return start
    # Fallback: search a short window after inventory for a plausible count.
    start = inv + MAX_INVENTORY * 16
    end = min(len(plain) - 8, start + 64)
    for pos in range(start, end, 4):
        count = struct.unpack_from("<I", plain, pos)[0]
        if 0 < count <= MAX_KEY_ITEMS:
            handle = struct.unpack_from("<I", plain, pos + 4)[0]
            if (handle & KEY_HANDLE_MASK) == KEY_HANDLE_GOODS:
                return pos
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
        handle, item_id, qty, _display = parse_inventory_entry(plain, pos)
        pos += 16
        goods_id = goods_id_from_item(item_id)
        if goods_id is None and (handle & KEY_HANDLE_MASK) == KEY_HANDLE_GOODS:
            goods_id = handle & 0x0FFFFFFF
        if goods_id is None:
            continue
        owned[goods_id] = max(owned.get(goods_id, 0), max(qty, 1))
    return owned


def scan_owned_goods(plain: bytes) -> Dict[int, int]:
    owned = scan_held_goods(plain)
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

"""Read owned weapons, armor, and rings from a decrypted DS3 character slot."""

from __future__ import annotations

import struct
from typing import Optional, Set, Tuple

from ..guide.save import (
    GAITEM_EXTRA,
    GAITEM_SLOTS,
    GAITEM_START,
    find_gesture_table_offset,
)


OwnedGear = Tuple[Set[int], Set[int], Set[int]]


def _gaitem_end(plain: bytes) -> Optional[int]:
    try:
        off = GAITEM_START
        for _ in range(GAITEM_SLOTS):
            handle = struct.unpack_from("<I", plain, off)[0]
            off += 8
            if handle != 0 and (handle & 0xF0000000) in (0x80000000, 0x90000000):
                off += GAITEM_EXTRA
        return off
    except struct.error:
        return None


def inventory_scan_range(plain: bytes) -> Optional[Tuple[int, int]]:
    """Return the byte range covering inventory and storage-box item lists."""
    gaitem_end = _gaitem_end(plain)
    gesture = find_gesture_table_offset(plain)
    if gaitem_end is None or gesture is None:
        return None
    inventory_start = gaitem_end + 0x13F + 0x1DD
    if inventory_start < 0 or inventory_start >= gesture:
        return None
    return inventory_start, gesture


def _valid_gear_entry(handle: int, item_id: int, qty: int) -> bool:
    if qty <= 0 or qty > 9999 or item_id <= 0:
        return False
    kind = handle & 0xF0000000
    cat = (item_id >> 28) & 0xF
    if kind == 0x80000000 and cat == 0:
        return True
    if kind == 0x90000000 and cat == 1:
        return True
    if kind == 0xA0000000 and cat == 2:
        return True
    return False


def weapon_base_id(item_id: int) -> int:
    """Strip upgrade / infusion digits from a DS3 weapon param ID."""
    return item_id - (item_id % 10000)


def collect_owned_gear(plain: bytes) -> Optional[OwnedGear]:
    """Return owned base weapon IDs, armor param IDs, and ring param IDs.

    Detection reads the current inventory and storage box. Sold or discarded
    items no longer appear, matching the existing achievement collectible scan.
    """
    span = inventory_scan_range(plain)
    if span is None:
        return None
    start, end = span
    weapons: Set[int] = set()
    armor: Set[int] = set()
    rings: Set[int] = set()
    pos = start
    while pos + 16 <= end:
        handle, item_id, qty, _order = struct.unpack_from("<IIiI", plain, pos)
        pos += 16
        if not _valid_gear_entry(handle, item_id, qty):
            continue
        cat = (item_id >> 28) & 0xF
        param_id = item_id & 0x0FFFFFFF
        if cat == 0:
            weapons.add(weapon_base_id(param_id))
        elif cat == 1:
            armor.add(param_id)
        elif cat == 2:
            rings.add(param_id)
    return weapons, armor, rings

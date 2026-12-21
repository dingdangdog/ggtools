"""Read Dark Souls III event flags from a decrypted character slot."""

from __future__ import annotations

import struct
from typing import Optional

from .save import (
    EVENT_FLAG_BLOB_DELTA,
    EVENT_FLAG_COMMONS_MAX,
    EVENT_FLAG_SECTION_DELTA,
    find_gesture_table_offset,
)

# Map code (AABB) -> block slot. Matches the TGA / save-blob layout.
MAP_SLOT = {
    3000: 0,  # m30_00 High Wall
    3010: 1,  # m30_01 Lothric Castle
    3100: 2,  # m31_00 Undead Settlement
    3200: 4,  # m32_00 Archdragon Peak
    3300: 6,  # m33_00 Road of Sacrifices
    3410: 8,  # m34_01 Grand Archives
    3500: 9,  # m35_00 Cathedral of the Deep
    3700: 12,  # m37_00 Irithyll
    3800: 13,  # m38_00 Catacombs / Smouldering Lake
    3900: 14,  # m39_00 Dungeon / Profaned Capital
    4000: 15,  # m40_00 Cemetery / Firelink
    4100: 16,  # m41_00 Kiln
    4500: 17,  # m45_00 Ariandel
    5000: 20,  # m50_00 Dreg Heap
    5100: 21,  # m51_00 Ringed City
    5110: 22,  # m51_10 Filianore's Rest
}

REGION_ORIGIN = {
    1: 0x00F00,  # world event flags
    5: 0x15900,  # item-lot pickup flags
    6: 0x1FE00,  # object flags
    7: 0x2A300,  # talk flags
}

# Quest / boss item-lot groups are packed 128 bytes apart.
# Group 50002 (boss lots) starts at 0x15000 inside the blob.
LOT_GROUP_BASE = 50002
LOT_GROUP_ORIGIN = 0x15000
LOT_GROUP_STRIDE = 128
BLOCK_BYTES = 0x500
# Shop visibility flags 70000000-70000999 sit in a flat block before talk flags.
SHOP_VISIBILITY_ORIGIN = 0x29900


def find_flag_blob(plain: bytes) -> Optional[int]:
    gesture = find_gesture_table_offset(plain)
    if gesture is None:
        return None
    try:
        gesture_end = gesture + 41 * 4
        table_2_size = struct.unpack_from("<I", plain, gesture_end)[0]
        if table_2_size > 0x10000:
            return None
        clear_count_off = gesture_end + 4 + table_2_size * 4 + 0x92
        blob = clear_count_off + EVENT_FLAG_SECTION_DELTA + EVENT_FLAG_BLOB_DELTA
    except struct.error:
        return None
    if blob < 0 or blob >= len(plain):
        return None
    return blob


def _local_offset(local: int) -> tuple[int, int]:
    return (local // 32) * 4 + 3 - ((local % 32) // 8), 7 - local % 8


def flag_offset(flag_id: int) -> Optional[tuple[int, int]]:
    if 0 <= flag_id < EVENT_FLAG_COMMONS_MAX:
        return _local_offset(flag_id)

    # Boss / quest / NPC item-lot flags: 50000xxx .. 50009xxx
    if 50_000_000 <= flag_id < 50_010_000:
        group = flag_id // 1000
        local = flag_id % 1000
        origin = LOT_GROUP_ORIGIN + (group - LOT_GROUP_BASE) * LOT_GROUP_STRIDE
        byte, bit = _local_offset(local)
        return origin + byte, bit

    # Handmaid / NPC shop visibility, e.g. 70000107 = Hollow's Ashes turned in.
    if 70_000_000 <= flag_id < 70_001_000:
        local = flag_id - 70_000_000
        if 0 <= local < BLOCK_BYTES * 8:
            byte, bit = _local_offset(local)
            return SHOP_VISIBILITY_ORIGIN + byte, bit
        return None

    kind = flag_id // 10_000_000
    origin = REGION_ORIGIN.get(kind)
    if origin is None:
        return None
    rem = flag_id - kind * 10_000_000
    for aabb in (rem // 1000, rem // 10000 * 10):
        slot = MAP_SLOT.get(aabb)
        if slot is None:
            continue
        local = rem - aabb * 1000
        if 0 <= local < BLOCK_BYTES * 8:
            byte, bit = _local_offset(local)
            return origin + slot * BLOCK_BYTES + byte, bit
    return None


def read_event_flag(plain: bytes, flag_id: int, blob_offset: Optional[int] = None) -> Optional[bool]:
    blob = blob_offset if blob_offset is not None else find_flag_blob(plain)
    if blob is None:
        return None
    loc = flag_offset(flag_id)
    if loc is None:
        return None
    byte, bit = loc
    pos = blob + byte
    if pos < 0 or pos >= len(plain):
        return None
    return bool((plain[pos] >> bit) & 1)

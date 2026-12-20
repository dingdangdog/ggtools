"""Read-only Dark Souls III SL2 save parser."""

from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
import os
from pathlib import Path
import struct
from typing import Dict, Iterable, List, Optional, Sequence, Set

from ..i18n import t
from .crypto import DS3_SAVE_KEY, aes128_cbc_decrypt


class SaveError(ValueError):
    """Raised when a DS3 save cannot be parsed."""


SLOT_COUNT = 10
ACCOUNT_INDEX = 10
NAME_OFFSET_IN_PGD = 0x88
LEVEL_OFFSET_IN_PGD = 0x70
SOULS_OFFSET_IN_PGD = 0x74
ACCOUNT_SLOT0_NAME = 0x10A2
ACCOUNT_SLOT0_LEVEL = 0x10C4
ACCOUNT_SLOT0_PLAYTIME = 0x10C8
ACCOUNT_SLOT0_SOULS = 0x10CC

GAITEM_START = 0x70
GAITEM_SLOTS = 6144
GAITEM_EXTRA = 52
GESTURE_ENTRY_COUNT = 41
VALID_GESTURE_COUNT = 33
GESTURE_TABLE_BYTES = GESTURE_ENTRY_COUNT * 4


@dataclass
class CharacterSlot:
    index: int
    occupied: bool
    name: str = ""
    level: int = 0
    souls: int = 0
    play_time_seconds: int = 0
    owned_ids: Set[int] = field(default_factory=set)
    owned_gestures: Set[int] = field(default_factory=set)
    gestures_available: bool = False
    ng_cycle: int = 0
    cleared_current_cycle: bool = False
    raw: bytes = b""


@dataclass
class SaveFile:
    path: Path
    slots: List[CharacterSlot]
    mtime: float

    @property
    def occupied_slots(self) -> List[CharacterSlot]:
        return [slot for slot in self.slots if slot.occupied]


def find_save_files() -> List[Path]:
    roots: List[Path] = []
    appdata = os.environ.get("APPDATA")
    if appdata:
        roots.append(Path(appdata) / "DarkSoulsIII")
    home = Path.home() / "AppData" / "Roaming" / "DarkSoulsIII"
    if home not in roots:
        roots.append(home)

    found: List[Path] = []
    seen: Set[str] = set()
    for root in roots:
        if not root.is_dir():
            continue
        for path in root.rglob("DS30000.sl2"):
            key = str(path.resolve()).lower()
            if key not in seen:
                seen.add(key)
                found.append(path)
    found.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    return found


def _read_utf16z(buf: bytes, offset: int, max_chars: int = 16) -> str:
    chars: List[str] = []
    for i in range(max_chars):
        pos = offset + i * 2
        if pos + 1 >= len(buf):
            break
        code = buf[pos] | (buf[pos + 1] << 8)
        if code == 0:
            break
        chars.append(chr(code))
    return "".join(chars).strip()


def _parse_bnd4_entries(raw: bytes) -> List[tuple[str, bytes]]:
    if len(raw) < 0x40 or raw[:4] != b"BND4":
        raise SaveError(t("save.bad_bnd4"))
    file_count = struct.unpack_from("<i", raw, 0x0C)[0]
    header_size = struct.unpack_from("<q", raw, 0x20)[0]
    unicode_names = raw[0x30] != 0
    if file_count < 12:
        raise SaveError(t("save.bad_count", n=file_count))
    entries: List[tuple[str, bytes]] = []
    pos = 0x40
    for _ in range(file_count):
        size = struct.unpack_from("<q", raw, pos + 8)[0]
        data_off = struct.unpack_from("<I", raw, pos + 16)[0]
        name_off = struct.unpack_from("<I", raw, pos + 20)[0]
        if unicode_names:
            name = _read_utf16z(raw, name_off, 32)
        else:
            end = raw.find(b"\x00", name_off)
            name = raw[name_off:end].decode("ascii", errors="replace")
        blob = raw[data_off : data_off + size]
        entries.append((name, blob))
        pos += header_size
    return entries


def decrypt_entry(blob: bytes) -> bytes:
    if len(blob) < 48:
        raise SaveError(t("save.too_short"))
    md5_expected = blob[:16]
    iv = blob[16:32]
    ciphertext = blob[32:]
    if hashlib.md5(blob[16:]).digest() != md5_expected:
        raise SaveError(t("save.md5"))
    plain = aes128_cbc_decrypt(DS3_SAVE_KEY, iv, ciphertext)
    declared = struct.unpack_from("<I", plain, 0)[0]
    if declared <= 0 or declared > len(plain) - 4:
        raise SaveError(t("save.bad_len"))
    return plain


def _slot_occupied(plain: bytes) -> bool:
    body = plain[4:]
    return any(body[:0x200])


def _find_player_name_offset(plain: bytes, expected_name: str) -> Optional[int]:
    if expected_name:
        needle = expected_name.encode("utf-16-le")
        idx = plain.find(needle)
        if idx >= 0:
            return idx
    return None


def collect_owned_ids(plain: bytes, wanted: Iterable[int]) -> Set[int]:
    """Return catalog IDs present as param IDs or inventory-encoded IDs."""
    owned: Set[int] = set()
    for item_id in wanted:
        variants = {item_id, inventory_encode(item_id)}
        for variant in variants:
            if plain.find(struct.pack("<I", variant)) >= 0:
                owned.add(item_id)
                break
    return owned


def inventory_encode(item_id: int) -> int:
    """Convert a param item ID into the nibble encoding used in inventory lists."""
    category = (item_id >> 28) & 0xF
    mapped = {0x0: 0x8, 0x1: 0x9, 0x2: 0xA, 0x4: 0xB}.get(category)
    if mapped is None:
        return item_id
    return (item_id & 0x0FFFFFFF) | (mapped << 28)


def _is_valid_gesture_table(plain: bytes, offset: int) -> bool:
    """Verify the 41-entry DS3 GestureGameData table at offset.

    Each entry is two little-endian uint16 values (val, idx):
      - idx == 0..40 sequentially
      - (val >> 1) == (idx + 1)
      - (val & 1) == 1 if the gesture is unlocked, 0 if locked
    """
    if offset < 0 or offset + GESTURE_TABLE_BYTES > len(plain):
        return False
    for i in range(GESTURE_ENTRY_COUNT):
        val, idx = struct.unpack_from("<HH", plain, offset + i * 4)
        if idx != i or (val >> 1) != (i + 1):
            return False
    return True


def _walk_gesture_table_offset(plain: bytes) -> Optional[int]:
    """Locate the GestureGameData table by walking DS3's serialized slot layout."""
    try:
        off = GAITEM_START
        for _ in range(GAITEM_SLOTS):
            handle = struct.unpack_from("<I", plain, off)[0]
            off += 8
            if handle != 0 and (handle & 0xF0000000) in (0x80000000, 0x90000000):
                off += GAITEM_EXTRA
        magic_start = off + 0x13F
        inventory_start = magic_start + 0x1DD
        inventory_end = inventory_start + 0x8808
        above_storage_counter = inventory_end + 0x11C
        above_storage_size = struct.unpack_from("<I", plain, above_storage_counter)[0]
        if above_storage_size > 0x10000:
            return None
        table_1_end = above_storage_counter + 4 + above_storage_size * 8
        storage_box_start = table_1_end + 0x18C + 4
        storage_box_end = storage_box_start + 0x8800
        gesture_start = storage_box_end + 0x0C
        if _is_valid_gesture_table(plain, gesture_start):
            return gesture_start
    except struct.error:
        return None
    return None


def find_gesture_table_offset(plain: bytes) -> Optional[int]:
    """Find the 41-entry GestureGameData table via structural walk with signature fallback."""
    walked = _walk_gesture_table_offset(plain)
    if walked is not None:
        return walked

    # Fallback: scan for entry 0 ((0x0003 or 0x0002), 0x0000) and validate all 41 entries.
    for head in (b"\x03\x00\x00\x00", b"\x02\x00\x00\x00"):
        pos = 0
        while True:
            idx = plain.find(head, pos)
            if idx < 0:
                break
            if _is_valid_gesture_table(plain, idx):
                return idx
            pos = idx + 1
    return None


def collect_owned_gestures(plain: bytes) -> Optional[Set[int]]:
    """Return unlocked gesture slot indices (0..32) from DS3 GestureGameData, or None if absent."""
    offset = find_gesture_table_offset(plain)
    if offset is None:
        return None
    owned: Set[int] = set()
    for i in range(VALID_GESTURE_COUNT):
        val, _ = struct.unpack_from("<HH", plain, offset + i * 4)
        if val & 1:
            owned.add(i)
    return owned


EVENT_FLAG_SECTION_DELTA = 0xBCC
EVENT_FLAG_BLOB_DELTA = 0x5D
EVENT_FLAG_COMMONS_MAX = 30720


def read_common_event_flag(plain: bytes, blob_offset: int, flag_id: int) -> Optional[bool]:
    """Read a common DS3 event flag (0..30719) from the world-flag blob."""
    if not (0 <= flag_id < EVENT_FLAG_COMMONS_MAX):
        return None
    byte_off = blob_offset + (flag_id // 32) * 4 + 3 - ((flag_id % 32) // 8)
    if byte_off < 0 or byte_off >= len(plain):
        return None
    bit = 7 - (flag_id % 8)
    return bool((plain[byte_off] >> bit) & 1)


def _read_playthrough_info(plain: bytes, gesture_offset: Optional[int]) -> tuple[int, bool]:
    """Return (current_ng_cycle, cleared_current_cycle).

    In DS3, ClearCount at table_2_end + 0x92 increments as soon as an ending is
    completed even before the player chooses to enter the next Journey. The actual
    active world cycle is stored in common Event Flags 50..57 (50 = Journey 1 / NG,
    51 = Journey 2 / NG+, 52 = Journey 3 / NG++, ...).
    """
    if gesture_offset is None:
        return 0, False
    try:
        gesture_end = gesture_offset + GESTURE_TABLE_BYTES
        table_2_size = struct.unpack_from("<I", plain, gesture_end)[0]
        if table_2_size > 0x10000:
            return 0, False
        clear_count_off = gesture_end + 4 + table_2_size * 4 + 0x92
        clear_count = 0
        if clear_count_off + 2 <= len(plain):
            val = struct.unpack_from("<H", plain, clear_count_off)[0]
            if val <= 99:
                clear_count = val

        blob_off = clear_count_off + EVENT_FLAG_SECTION_DELTA + EVENT_FLAG_BLOB_DELTA
        active_laps = [
            lap for lap in range(8) if read_common_event_flag(plain, blob_off, 50 + lap) is True
        ]
        if active_laps:
            current_cycle = max(active_laps)
            return current_cycle, clear_count > current_cycle
        return clear_count, False
    except struct.error:
        return 0, False


def _read_account_summaries(account_plain: bytes) -> List[dict]:
    summaries = []
    # Slot summaries are packed; stride is discovered from the first two names if needed.
    # Empirically slot 0 starts at 0x10A2. Later slots follow a fixed 0x24A stride in 1.15 saves
    # when present, but empty slots still occupy space. We only *need* names as hints.
    stride = 0x24A
    for i in range(SLOT_COUNT):
        base = ACCOUNT_SLOT0_NAME + i * stride
        name = _read_utf16z(account_plain, base, 16)
        level = souls = play = 0
        level_off = ACCOUNT_SLOT0_LEVEL + i * stride
        if level_off + 12 <= len(account_plain):
            level, play, souls = struct.unpack_from("<III", account_plain, level_off)
        summaries.append({"name": name, "level": level, "play_time_seconds": play, "souls": souls})
    return summaries


def load_save(path: Path, wanted_ids: Optional[Sequence[int]] = None) -> SaveFile:
    raw = path.read_bytes()
    entries = _parse_bnd4_entries(raw)
    if len(entries) < 11:
        raise SaveError(t("save.missing_slots"))

    account_plain = decrypt_entry(entries[ACCOUNT_INDEX][1])
    summaries = _read_account_summaries(account_plain)
    wanted = list(wanted_ids or [])

    slots: List[CharacterSlot] = []
    for i in range(SLOT_COUNT):
        plain = decrypt_entry(entries[i][1])
        occupied = _slot_occupied(plain)
        summary = summaries[i] if i < len(summaries) else {}
        name = summary.get("name") or ""
        level = int(summary.get("level") or 0)
        souls = int(summary.get("souls") or 0)
        play = int(summary.get("play_time_seconds") or 0)

        name_off = _find_player_name_offset(plain, name)
        if name_off is not None:
            pgd = name_off - NAME_OFFSET_IN_PGD
            if pgd >= 0 and pgd + SOULS_OFFSET_IN_PGD + 4 <= len(plain):
                level = struct.unpack_from("<I", plain, pgd + LEVEL_OFFSET_IN_PGD)[0] or level
                souls = struct.unpack_from("<I", plain, pgd + SOULS_OFFSET_IN_PGD)[0]
                if not name:
                    name = _read_utf16z(plain, name_off, 16)
                occupied = True

        owned = collect_owned_ids(plain, wanted) if occupied and wanted else set()
        gesture_off = find_gesture_table_offset(plain) if occupied else None
        owned_gestures = collect_owned_gestures(plain) if gesture_off is not None else None
        ng_cycle, cleared_current = _read_playthrough_info(plain, gesture_off) if gesture_off is not None else (0, False)
        slots.append(
            CharacterSlot(
                index=i,
                occupied=occupied and bool(name or level),
                name=name,
                level=level,
                souls=souls,
                play_time_seconds=play,
                owned_ids=owned,
                owned_gestures=owned_gestures or set(),
                gestures_available=owned_gestures is not None,
                ng_cycle=ng_cycle,
                cleared_current_cycle=cleared_current,
                raw=plain if occupied else b"",
            )
        )
    return SaveFile(path=path, slots=slots, mtime=path.stat().st_mtime)

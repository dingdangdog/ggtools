"""Read Dark Souls III FMG string tables and item MSGBND archives."""

from __future__ import annotations

import struct
from typing import Dict

from ..drop.bnd4 import BND4Archive
from ..drop.dcx import decompress_dcx, is_dcx
from ..drop.game_icons import _ArchiveSet


LANG_DIRS = {
    "zh-CN": "zhocn",
    "en": "engus",
    "ja": "jpnjp",
}


def parse_fmg(data: bytes) -> Dict[int, str]:
    """Parse a DS3 little-endian FMG v2 table into id -> text."""
    if len(data) < 0x28 or data[2] != 2:
        return {}
    group_count = struct.unpack_from("<i", data, 0x0C)[0]
    offsets_off = struct.unpack_from("<q", data, 0x18)[0]
    groups = []
    gpos = 0x28
    for _ in range(max(0, group_count)):
        if gpos + 16 > len(data):
            break
        offset_index, first_id, last_id, _pad = struct.unpack_from("<iiii", data, gpos)
        groups.append((offset_index, first_id, last_id))
        gpos += 16

    out: Dict[int, str] = {}
    for offset_index, first_id, last_id in groups:
        if last_id < first_id or last_id - first_id > 200000:
            continue
        for j, sid in enumerate(range(first_id, last_id + 1)):
            off_pos = offsets_off + (offset_index + j) * 8
            if off_pos + 8 > len(data):
                continue
            str_off = struct.unpack_from("<q", data, off_pos)[0]
            if str_off <= 0 or str_off >= len(data):
                continue
            chars = []
            end = str_off
            while end + 1 < len(data):
                code = struct.unpack_from("<H", data, end)[0]
                if code == 0:
                    break
                chars.append(chr(code))
                end += 2
            text = "".join(chars).strip()
            if text and text not in ("%null%", "[ERROR]"):
                out[sid] = text
    return out


def load_item_names(readers: _ArchiveSet, locale_code: str, needle: str) -> Dict[int, str]:
    """Load merged base + DLC item name FMGs for one language."""
    lang = LANG_DIRS.get(locale_code, "engus")
    blob = readers.read_file(f"/msg/{lang}/item_dlc2.msgbnd.dcx")
    if not blob:
        return {}
    payload = decompress_dcx(blob).payload if is_dcx(blob) else blob
    archive = BND4Archive(payload)
    merged: Dict[int, str] = {}
    for entry in archive.entries:
        name = entry.name.replace("/", "\\").split("\\")[-1]
        if needle not in name:
            continue
        data = archive.get_entry_data(entry)
        if is_dcx(data):
            data = decompress_dcx(data).payload
        merged.update(parse_fmg(data))
    return merged

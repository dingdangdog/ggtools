"""FromSoftware BND4 binder parser with lossless in-place entry replacement.

Modifying ItemLotParam values does not change the byte size of ItemLotParam.param.
By patching the entry bytes in-place inside the BND4 buffer, every BND4 header,
offset, hash table, timestamp, and sibling param file remains bit-for-bit identical
to the official game regulation archive.
"""

from __future__ import annotations

from dataclasses import dataclass
import struct
from typing import List, Optional
import zlib


class BND4Error(ValueError):
    """Raised when a BND4 archive is invalid or cannot be parsed."""


# Canonical Binder.Format flags (after bit-reversal when BitBigEndian is False)
FMT_BIG_ENDIAN = 0x01
FMT_IDS = 0x02
FMT_NAMES1 = 0x04
FMT_NAMES2 = 0x08
FMT_LONG_OFFSETS = 0x10
FMT_COMPRESSION = 0x20


def _reverse_byte_bits(b: int) -> int:
    out = 0
    for i in range(8):
        if b & (1 << i):
            out |= 1 << (7 - i)
    return out


def _expected_entry_header_size(fmt: int) -> int:
    # flags(1) + pad(3) + sentinel(-1, 4) + compressed_size(8) = 16
    size = 16
    if fmt & FMT_COMPRESSION:
        size += 8
    size += 8 if (fmt & FMT_LONG_OFFSETS) else 4
    if fmt & FMT_IDS:
        size += 4
    if fmt & (FMT_NAMES1 | FMT_NAMES2):
        size += 4
    return size


def _read_cstring(buf: bytes, offset: int, unicode_utf16: bool, big_endian: bool) -> str:
    if offset < 0 or offset >= len(buf):
        return ""
    if unicode_utf16:
        end = offset
        while end + 1 < len(buf):
            if buf[end] == 0 and buf[end + 1] == 0:
                break
            end += 2
        encoding = "utf-16-be" if big_endian else "utf-16-le"
        return buf[offset:end].decode(encoding, errors="replace")
    end = buf.find(b"\x00", offset)
    if end < 0:
        end = len(buf)
    return buf[offset:end].decode("cp932", errors="replace")


@dataclass
class BND4Entry:
    index: int
    flags: int
    compressed: bool
    compressed_size: int
    uncompressed_size: int
    data_offset: int
    file_id: int
    name: str
    header_offset: int


class BND4Archive:
    """In-memory BND4 archive supporting inspection and in-place entry updates."""

    def __init__(self, raw: bytes) -> None:
        if len(raw) < 0x40 or raw[:4] != b"BND4":
            raise BND4Error("Buffer does not start with a valid BND4 magic header.")

        self.buffer = bytearray(raw)
        self.flag1 = raw[0x04] != 0
        self.flag2 = raw[0x05] != 0

        endian_word = struct.unpack_from("<I", raw, 0x08)[0]
        if endian_word == 0x00010000:
            self.big_endian = False
            self.bit_big_endian = False
        elif endian_word == 0x00000100:
            self.big_endian = True
            self.bit_big_endian = True
        else:
            # Generic fallback: byte 0x09 indicates BigEndian, byte 0x0A indicates !BitBigEndian
            self.big_endian = raw[0x09] != 0
            self.bit_big_endian = raw[0x0A] == 0

        e = ">" if self.big_endian else "<"
        self.file_count = struct.unpack_from(f"{e}i", raw, 0x0C)[0]
        header_size = struct.unpack_from(f"{e}q", raw, 0x10)[0]
        if header_size != 0x40:
            raise BND4Error(f"Unexpected BND4 header size: 0x{header_size:X} (expected 0x40).")

        self.version = raw[0x18:0x20].rstrip(b"\x00").decode("ascii", errors="replace")
        self.file_header_size = struct.unpack_from(f"{e}q", raw, 0x20)[0]
        self.data_start = struct.unpack_from(f"{e}q", raw, 0x28)[0]
        self.unicode = raw[0x30] != 0
        raw_format = raw[0x31]
        self.extended = raw[0x32]

        # Resolve canonical format bitflags and self-verify against file_header_size
        rev_format = _reverse_byte_bits(raw_format)
        preferred = raw_format if self.bit_big_endian else rev_format
        alternate = rev_format if self.bit_big_endian else raw_format

        if _expected_entry_header_size(preferred) == self.file_header_size:
            self.format = preferred
            self.format_bit_reversed = not self.bit_big_endian
        elif _expected_entry_header_size(alternate) == self.file_header_size:
            self.format = alternate
            self.format_bit_reversed = self.bit_big_endian
        else:
            raise BND4Error(
                f"Cannot match BND4 format 0x{raw_format:02X} (rev 0x{rev_format:02X}) "
                f"to fileHeaderSize 0x{self.file_header_size:X}."
            )

        self.entries: List[BND4Entry] = []
        self._parse_entries(e)

    def _parse_entries(self, e: str) -> None:
        pos = 0x40
        has_compression = bool(self.format & FMT_COMPRESSION)
        has_long_offsets = bool(self.format & FMT_LONG_OFFSETS)
        has_ids = bool(self.format & FMT_IDS)
        has_names = bool(self.format & (FMT_NAMES1 | FMT_NAMES2))

        for i in range(self.file_count):
            entry_start = pos
            if entry_start + self.file_header_size > len(self.buffer):
                raise BND4Error(f"BND4 entry {i} header extends past end of file.")

            raw_flags = self.buffer[pos]
            norm_flags = _reverse_byte_bits(raw_flags) if self.format_bit_reversed else raw_flags
            sentinel = struct.unpack_from(f"{e}i", self.buffer, pos + 4)[0]
            if sentinel != -1:
                raise BND4Error(
                    f"BND4 entry {i} has unexpected sentinel {sentinel} at 0x{pos + 4:X} (expected -1)."
                )
            pos += 8

            compressed_size = struct.unpack_from(f"{e}q", self.buffer, pos)[0]
            pos += 8

            if has_compression:
                uncompressed_size = struct.unpack_from(f"{e}q", self.buffer, pos)[0]
                pos += 8
            else:
                uncompressed_size = compressed_size

            if has_long_offsets:
                data_offset = struct.unpack_from(f"{e}q", self.buffer, pos)[0]
                pos += 8
            else:
                data_offset = struct.unpack_from(f"{e}I", self.buffer, pos)[0]
                pos += 4

            if has_ids:
                file_id = struct.unpack_from(f"{e}i", self.buffer, pos)[0]
                pos += 4
            else:
                file_id = i

            if has_names:
                name_offset = struct.unpack_from(f"{e}I", self.buffer, pos)[0]
                pos += 4
                name = _read_cstring(self.buffer, name_offset, self.unicode, self.big_endian)
            else:
                name = ""

            if pos - entry_start != self.file_header_size:
                raise BND4Error(
                    f"Internal parser error: consumed {pos - entry_start} bytes, "
                    f"expected {self.file_header_size}."
                )

            if data_offset + compressed_size > len(self.buffer):
                raise BND4Error(
                    f"BND4 entry {i} ({name}) data slice [0x{data_offset:X}:+0x{compressed_size:X}] "
                    f"exceeds archive size 0x{len(self.buffer):X}."
                )

            # In SoulsFormats Binder.FileFlags, bit 0 (0x01 after normalization) indicates zlib compression
            is_entry_compressed = bool(norm_flags & 0x01) and (compressed_size != uncompressed_size)

            self.entries.append(
                BND4Entry(
                    index=i,
                    flags=raw_flags,
                    compressed=is_entry_compressed,
                    compressed_size=compressed_size,
                    uncompressed_size=uncompressed_size,
                    data_offset=data_offset,
                    file_id=file_id,
                    name=name,
                    header_offset=entry_start,
                )
            )

    def get_entry_data(self, entry: BND4Entry) -> bytes:
        raw = bytes(self.buffer[entry.data_offset : entry.data_offset + entry.compressed_size])
        if entry.compressed:
            return zlib.decompress(raw)
        return raw

    def replace_entry_data_inplace(self, entry: BND4Entry, new_data: bytes) -> None:
        """Replace an uncompressed entry's data in-place (must be identical byte length)."""
        if entry.compressed:
            raise BND4Error(
                f"Entry {entry.name!r} is individually compressed; in-place replacement requires uncompressed entry."
            )
        if len(new_data) != entry.compressed_size:
            raise BND4Error(
                f"In-place replacement size mismatch for {entry.name!r}: "
                f"expected {entry.compressed_size} bytes, got {len(new_data)} bytes."
            )
        self.buffer[entry.data_offset : entry.data_offset + entry.compressed_size] = new_data

    def find_entry_by_suffix(self, suffix: str) -> Optional[BND4Entry]:
        target = suffix.replace("/", "\\").lower()
        for entry in self.entries:
            norm = entry.name.replace("/", "\\").lower()
            if norm.endswith(target):
                return entry
        return None

    def to_bytes(self) -> bytes:
        return bytes(self.buffer)

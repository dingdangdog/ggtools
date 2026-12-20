"""FromSoftware PARAM binary table parser with lossless in-place row editing.

Supports Dark Souls III's 64-bit LongDataOffset PARAM format (format2D & 0x04)
as well as legacy 32-bit PARAM formats. Because row byte lengths do not change
when editing drop weights, all PARAM headers, row tables, and string pools stay
bit-for-bit intact.
"""

from __future__ import annotations

from dataclasses import dataclass
import struct
from typing import List


class ParamError(ValueError):
    """Raised when a PARAM binary file is invalid or unsupported."""


FMT2D_FLAG01 = 0x01
FMT2D_INT_DATA_OFFSET = 0x02
FMT2D_LONG_DATA_OFFSET = 0x04
FMT2D_OFFSET_PARAM_TYPE = 0x80


@dataclass
class ParamRow:
    row_id: int
    data_offset: int
    name_offset: int


class ParamFile:
    """In-memory FromSoftware PARAM table."""

    def __init__(self, raw: bytes) -> None:
        if len(raw) < 0x40:
            raise ParamError(f"PARAM buffer too small ({len(raw)} bytes).")

        self.buffer = bytearray(raw)
        be_flag = raw[0x2C]
        if be_flag == 0xFF:
            self.big_endian = True
        elif be_flag == 0x00:
            self.big_endian = False
        else:
            raise ParamError(f"Unexpected PARAM endian flag 0x{be_flag:02X} at 0x2C.")

        e = ">" if self.big_endian else "<"
        self.endian = e

        self.strings_offset = struct.unpack_from(f"{e}I", raw, 0x00)[0]
        self.short_data_offset = struct.unpack_from(f"{e}H", raw, 0x04)[0]
        self.unk06 = struct.unpack_from(f"{e}h", raw, 0x06)[0]
        self.paramdef_data_version = struct.unpack_from(f"{e}h", raw, 0x08)[0]
        self.row_count = struct.unpack_from(f"{e}H", raw, 0x0A)[0]

        self.format2d = raw[0x2D]
        self.format2e = raw[0x2E]
        self.paramdef_format_version = raw[0x2F]

        if self.format2d & FMT2D_OFFSET_PARAM_TYPE:
            type_offset = struct.unpack_from(f"{e}q", raw, 0x10)[0]
            end = raw.find(b"\x00", type_offset)
            if end < 0:
                end = len(raw)
            self.param_type = raw[type_offset:end].decode("ascii", errors="replace")
        else:
            self.param_type = raw[0x0C:0x2C].split(b"\x00", 1)[0].decode("ascii", errors="replace")

        if self.format2d & FMT2D_LONG_DATA_OFFSET:
            self.data_offset = struct.unpack_from(f"{e}q", raw, 0x30)[0]
            row_table_start = 0x40
            self.long_rows = True
        elif self.format2d & FMT2D_INT_DATA_OFFSET:
            self.data_offset = struct.unpack_from(f"{e}I", raw, 0x30)[0]
            row_table_start = 0x40
            self.long_rows = False
        else:
            self.data_offset = self.short_data_offset
            row_table_start = 0x30
            self.long_rows = False

        self.rows: List[ParamRow] = []
        pos = row_table_start
        if self.long_rows:
            if pos + self.row_count * 24 > len(raw):
                raise ParamError("PARAM 64-bit row header table extends past EOF.")
            for _ in range(self.row_count):
                row_id = struct.unpack_from(f"{e}i", raw, pos)[0]
                data_off, name_off = struct.unpack_from(f"{e}qq", raw, pos + 8)
                self.rows.append(ParamRow(row_id=row_id, data_offset=data_off, name_offset=name_off))
                pos += 24
        else:
            if pos + self.row_count * 12 > len(raw):
                raise ParamError("PARAM 32-bit row header table extends past EOF.")
            for _ in range(self.row_count):
                row_id, data_off, name_off = struct.unpack_from(f"{e}III", raw, pos)
                self.rows.append(ParamRow(row_id=row_id, data_offset=data_off, name_offset=name_off))
                pos += 12

        self.row_size = self._detect_row_size()

    def _detect_row_size(self) -> int:
        if self.row_count == 0:
            return 0
        offsets = sorted({r.data_offset for r in self.rows})
        if len(offsets) >= 2:
            diffs = [offsets[i + 1] - offsets[i] for i in range(len(offsets) - 1) if offsets[i + 1] > offsets[i]]
            if diffs:
                return min(diffs)
        # Single row fallback: distance to strings_offset or EOF
        end = self.strings_offset if self.strings_offset > offsets[0] else len(self.buffer)
        return max(0, end - offsets[0])

    def get_row_bytes(self, row: ParamRow) -> bytes:
        end = row.data_offset + self.row_size
        if row.data_offset < 0 or end > len(self.buffer):
            raise ParamError(f"Row {row.row_id} slice [0x{row.data_offset:X}:0x{end:X}] out of bounds.")
        return bytes(self.buffer[row.data_offset:end])

    def set_row_bytes(self, row: ParamRow, data: bytes) -> None:
        if len(data) != self.row_size:
            raise ParamError(f"Row {row.row_id} size mismatch: expected {self.row_size}, got {len(data)}.")
        self.buffer[row.data_offset : row.data_offset + self.row_size] = data

    def to_bytes(self) -> bytes:
        return bytes(self.buffer)

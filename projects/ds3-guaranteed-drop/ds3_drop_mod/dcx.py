"""FromSoftware DCX container decompression and lossless-header recompression.

Dark Souls III Data0.bdt decrypts to a DCX (DFLT / zlib) container wrapping
a BND4 archive. Preserving the exact original DCX header while updating only
the uncompressed/compressed lengths guarantees 100% header compatibility across
all DS3 game patches.
"""

from __future__ import annotations

from dataclasses import dataclass
import struct
import zlib


class DCXError(ValueError):
    """Raised when a DCX container cannot be parsed or decompressed."""


@dataclass
class DCXContainer:
    """Parsed DCX container preserving the original header verbatim."""

    header: bytes
    dcs_offset: int
    uncompressed_size: int
    compressed_size: int
    total_dcx_size: int
    method: bytes
    payload: bytes

    def recompress(self, new_payload: bytes, level: int = 9) -> bytes:
        """Recompress `new_payload` using the preserved DCX header."""
        if self.method != b"DFLT":
            raise DCXError(f"Unsupported DCX compression method: {self.method!r}")
        compressed = zlib.compress(new_payload, level)
        hdr = bytearray(self.header)
        struct.pack_into(">II", hdr, self.dcs_offset + 4, len(new_payload), len(compressed))
        return bytes(hdr) + compressed


def is_dcx(data: bytes) -> bool:
    return len(data) >= 4 and data[:4] == b"DCX\x00"


def decompress_dcx(data: bytes) -> DCXContainer:
    """Parse and decompress a FromSoftware DCX (DFLT) buffer."""
    if len(data) < 0x4C or data[:4] != b"DCX\x00":
        raise DCXError("Data does not start with a valid DCX\\0 header.")

    dcs_offset, dcp_offset = struct.unpack_from(">II", data, 0x08)

    if dcs_offset + 12 > len(data) or data[dcs_offset : dcs_offset + 4] != b"DCS\x00":
        raise DCXError(f"Invalid DCS header at offset 0x{dcs_offset:X}.")
    uncompressed_size, compressed_size = struct.unpack_from(">II", data, dcs_offset + 4)

    if dcp_offset + 12 > len(data) or data[dcp_offset : dcp_offset + 4] != b"DCP\x00":
        raise DCXError(f"Invalid DCP header at offset 0x{dcp_offset:X}.")
    method = data[dcp_offset + 4 : dcp_offset + 8]
    dcp_size = struct.unpack_from(">I", data, dcp_offset + 8)[0]

    if method != b"DFLT":
        raise DCXError(f"Unsupported DCX compression method: {method!r} (expected b'DFLT').")

    dca_offset = dcp_offset + dcp_size
    if dca_offset + 8 > len(data) or data[dca_offset : dca_offset + 4] != b"DCA\x00":
        # Fallback search in case dcp_size does not point directly to DCA
        found = data.find(b"DCA\x00", dcp_offset, min(len(data), dcp_offset + 0x80))
        if found < 0:
            raise DCXError("Could not locate DCA\\0 marker in DCX header.")
        dca_offset = found

    dca_size = struct.unpack_from(">I", data, dca_offset + 4)[0]
    data_start = dca_offset + dca_size
    total_dcx_size = data_start + compressed_size

    if total_dcx_size > len(data):
        raise DCXError(
            f"Truncated DCX payload: expected {total_dcx_size} bytes, got {len(data)} bytes."
        )

    compressed_stream = data[data_start:total_dcx_size]
    try:
        payload = zlib.decompress(compressed_stream)
    except zlib.error as exc:
        raise DCXError(f"zlib decompression failed: {exc}") from exc

    if len(payload) != uncompressed_size:
        raise DCXError(
            f"Decompressed size mismatch: header says {uncompressed_size}, got {len(payload)}."
        )

    return DCXContainer(
        header=data[:data_start],
        dcs_offset=dcs_offset,
        uncompressed_size=uncompressed_size,
        compressed_size=compressed_size,
        total_dcx_size=total_dcx_size,
        method=method,
        payload=payload,
    )


def build_ds3_dcx(payload: bytes, level: int = 9) -> bytes:
    """Build a standard DS3 DCX_DFLT_10000_44_9 container from raw payload bytes."""
    compressed = zlib.compress(payload, level)
    header = bytearray(0x4C)
    header[0x00:0x04] = b"DCX\x00"
    struct.pack_into(">IIIII", header, 0x04, 0x00010000, 0x18, 0x24, 0x24, 0x2C)
    header[0x18:0x1C] = b"DCS\x00"
    struct.pack_into(">II", header, 0x1C, len(payload), len(compressed))
    header[0x24:0x28] = b"DCP\x00"
    header[0x28:0x2C] = b"DFLT"
    struct.pack_into(">IIIIII", header, 0x2C, 0x20, 0x09000000, 0x00, 0x00, 0x00, 0x00010100)
    header[0x44:0x48] = b"DCA\x00"
    struct.pack_into(">I", header, 0x48, 0x08)
    return bytes(header) + compressed

"""Downscale bundled item icons to the size the UI actually displays.

Game menu icons are extracted at 512x512, but the toolbox only shows them at
38px in lists and 72px in detail panes. 160px keeps 200% DPI displays sharp
while cutting packaged size sharply.
"""

from __future__ import annotations

from pathlib import Path
import struct
from typing import Iterable, Optional
import zlib

from .paths import web_ui_dir

ITEM_ICON_MAX_SIZE = 160
PNG_SIG = b"\x89PNG\r\n\x1a\n"
_ITEM_ICON_DIRS = ("gear", "keys", "covenant")


def bundled_item_icon_dirs() -> list[Path]:
    assets = web_ui_dir() / "assets"
    return [assets / name for name in _ITEM_ICON_DIRS]


def png_dimensions(data: bytes) -> tuple[int, int]:
    if len(data) < 24 or data[:8] != PNG_SIG:
        raise ValueError("not PNG")
    width, height = struct.unpack(">II", data[16:24])
    return width, height


def item_icon_png_fits(data: bytes, max_size: int = ITEM_ICON_MAX_SIZE) -> bool:
    try:
        width, height = png_dimensions(data)
    except ValueError:
        return False
    return width <= max_size and height <= max_size


def bundled_item_icons_fit(max_size: int = ITEM_ICON_MAX_SIZE) -> bool:
    found = False
    for folder in bundled_item_icon_dirs():
        if not folder.is_dir():
            return False
        for path in folder.glob("*.png"):
            found = True
            if not item_icon_png_fits(path.read_bytes(), max_size):
                return False
    return found


def fit_item_icon_rgba(
    width: int,
    height: int,
    rgba: bytes,
    max_size: int = ITEM_ICON_MAX_SIZE,
) -> tuple[int, int, bytes]:
    if width <= 0 or height <= 0:
        raise ValueError("invalid icon size")
    if len(rgba) != width * height * 4:
        raise ValueError("RGBA buffer size mismatch")
    longest = max(width, height)
    if longest <= max_size:
        return width, height, rgba
    scale = max_size / float(longest)
    new_w = max(1, int(round(width * scale)))
    new_h = max(1, int(round(height * scale)))
    return new_w, new_h, _resize_rgba(width, height, rgba, new_w, new_h)


def normalize_item_icon_png(png: bytes, max_size: int = ITEM_ICON_MAX_SIZE) -> bytes:
    if item_icon_png_fits(png, max_size):
        return png
    width, height, rgba = _png_to_rgba(png)
    width, height, rgba = fit_item_icon_rgba(width, height, rgba, max_size)
    return _rgba_to_png(width, height, rgba)


def optimize_item_icon_file(path: Path, max_size: int = ITEM_ICON_MAX_SIZE) -> bool:
    original = path.read_bytes()
    optimized = normalize_item_icon_png(original, max_size)
    if optimized == original:
        return False
    path.write_bytes(optimized)
    return True


def optimize_bundled_item_icons(max_size: int = ITEM_ICON_MAX_SIZE) -> int:
    changed = 0
    for folder in bundled_item_icon_dirs():
        if not folder.is_dir():
            continue
        for path in sorted(folder.glob("*.png")):
            if optimize_item_icon_file(path, max_size):
                changed += 1
    return changed


def optimize_icon_files(paths: Iterable[Path], max_size: int = ITEM_ICON_MAX_SIZE) -> int:
    changed = 0
    for path in paths:
        if path.is_file() and optimize_item_icon_file(path, max_size):
            changed += 1
    return changed


def _resize_rgba(width: int, height: int, rgba: bytes, new_w: int, new_h: int) -> bytes:
    resized = _resize_rgba_pillow(width, height, rgba, new_w, new_h)
    if resized is not None:
        return resized
    return _resize_rgba_area(width, height, rgba, new_w, new_h)


def _resize_rgba_pillow(
    width: int,
    height: int,
    rgba: bytes,
    new_w: int,
    new_h: int,
) -> Optional[bytes]:
    try:
        from PIL import Image
    except ImportError:
        return None
    image = Image.frombytes("RGBA", (width, height), rgba)
    resampling = getattr(getattr(Image, "Resampling", Image), "LANCZOS", Image.LANCZOS)
    return image.resize((new_w, new_h), resampling).tobytes()


def _resize_rgba_area(width: int, height: int, rgba: bytes, new_w: int, new_h: int) -> bytes:
    """Area-average downscale with premultiplied alpha to keep transparent edges clean."""
    src = memoryview(rgba)
    out = bytearray(new_w * new_h * 4)
    x_ratio = width / float(new_w)
    y_ratio = height / float(new_h)
    for y in range(new_h):
        src_y0 = y * y_ratio
        src_y1 = (y + 1) * y_ratio
        y_start = int(src_y0)
        y_end = min(height, int(src_y1 + 0.999999))
        for x in range(new_w):
            src_x0 = x * x_ratio
            src_x1 = (x + 1) * x_ratio
            x_start = int(src_x0)
            x_end = min(width, int(src_x1 + 0.999999))
            acc_r = acc_g = acc_b = acc_a = 0.0
            weight_sum = 0.0
            for sy in range(y_start, y_end):
                y_overlap = min(src_y1, sy + 1) - max(src_y0, sy)
                if y_overlap <= 0:
                    continue
                row = sy * width * 4
                for sx in range(x_start, x_end):
                    x_overlap = min(src_x1, sx + 1) - max(src_x0, sx)
                    if x_overlap <= 0:
                        continue
                    weight = x_overlap * y_overlap
                    i = row + sx * 4
                    alpha = src[i + 3]
                    acc_r += src[i] * alpha * weight
                    acc_g += src[i + 1] * alpha * weight
                    acc_b += src[i + 2] * alpha * weight
                    acc_a += alpha * weight
                    weight_sum += weight
            dest = (y * new_w + x) * 4
            if weight_sum <= 0 or acc_a <= 0:
                continue
            alpha = acc_a / weight_sum
            out[dest] = min(255, int(round(acc_r / acc_a)))
            out[dest + 1] = min(255, int(round(acc_g / acc_a)))
            out[dest + 2] = min(255, int(round(acc_b / acc_a)))
            out[dest + 3] = min(255, int(round(alpha)))
    return bytes(out)


def _png_to_rgba(data: bytes) -> tuple[int, int, bytes]:
    if data[:8] != PNG_SIG:
        raise ValueError("not PNG")
    offset = 8
    width = height = 0
    bit_depth = color_type = interlace = -1
    idat = bytearray()
    while offset + 8 <= len(data):
        length = struct.unpack(">I", data[offset : offset + 4])[0]
        tag = data[offset + 4 : offset + 8]
        start = offset + 8
        end = start + length
        if end + 4 > len(data):
            raise ValueError("truncated PNG")
        chunk = data[start:end]
        if tag == b"IHDR":
            width, height, bit_depth, color_type, compression, filter_method, interlace = struct.unpack(
                ">IIBBBBB", chunk
            )
            if compression != 0 or filter_method != 0:
                raise ValueError("unsupported PNG compression")
        elif tag == b"IDAT":
            idat.extend(chunk)
        elif tag == b"IEND":
            break
        offset = end + 4
    if width <= 0 or height <= 0:
        raise ValueError("PNG missing IHDR")
    if bit_depth != 8 or interlace != 0 or color_type not in (2, 6):
        raise ValueError("unsupported PNG format")
    channels = 4 if color_type == 6 else 3
    raw = zlib.decompress(bytes(idat))
    stride = width * channels
    expected = (stride + 1) * height
    if len(raw) != expected:
        raise ValueError("PNG pixel data size mismatch")
    recon = bytearray(height * stride)
    prev = bytearray(stride)
    src = 0
    for y in range(height):
        filter_type = raw[src]
        src += 1
        row = bytearray(raw[src : src + stride])
        src += stride
        _undo_png_filter(filter_type, row, prev, channels)
        recon[y * stride : (y + 1) * stride] = row
        prev = row
    if channels == 4:
        return width, height, bytes(recon)
    rgba = bytearray(width * height * 4)
    for i in range(width * height):
        rgba[i * 4 : i * 4 + 3] = recon[i * 3 : i * 3 + 3]
        rgba[i * 4 + 3] = 255
    return width, height, bytes(rgba)


def _undo_png_filter(filter_type: int, row: bytearray, prev: bytearray, bpp: int) -> None:
    if filter_type == 0:
        return
    length = len(row)
    if filter_type == 1:
        for i in range(bpp, length):
            row[i] = (row[i] + row[i - bpp]) & 255
        return
    if filter_type == 2:
        for i in range(length):
            row[i] = (row[i] + prev[i]) & 255
        return
    if filter_type == 3:
        for i in range(length):
            left = row[i - bpp] if i >= bpp else 0
            row[i] = (row[i] + ((left + prev[i]) // 2)) & 255
        return
    if filter_type == 4:
        for i in range(length):
            left = row[i - bpp] if i >= bpp else 0
            up = prev[i]
            up_left = prev[i - bpp] if i >= bpp else 0
            row[i] = (row[i] + _paeth(left, up, up_left)) & 255
        return
    raise ValueError(f"unsupported PNG filter {filter_type}")


def _paeth(left: int, up: int, up_left: int) -> int:
    estimate = left + up - up_left
    dist_left = abs(estimate - left)
    dist_up = abs(estimate - up)
    dist_up_left = abs(estimate - up_left)
    if dist_left <= dist_up and dist_left <= dist_up_left:
        return left
    if dist_up <= dist_up_left:
        return up
    return up_left


def _rgba_to_png(width: int, height: int, rgba: bytes) -> bytes:
    def chunk(tag: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

    raw = bytearray()
    stride = width * 4
    for y in range(height):
        raw.append(0)
        raw.extend(rgba[y * stride : (y + 1) * stride])
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    return PNG_SIG + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b"")

"""Load original DS3 covenant item icons.

Runtime prefers icons bundled with the app. Pack-time collection may extract
them from a local game install and cache the PNG files beside the project.
"""

from __future__ import annotations

import base64
import ctypes
from ctypes import byref, c_ulong, c_void_p, create_string_buffer, create_unicode_buffer
from pathlib import Path
import struct
from typing import Dict, Iterable, Optional
import zlib

from ..icon_optimize import fit_item_icon_rgba, normalize_item_icon_png, optimize_item_icon_file
from ..paths import output_dir, web_ui_dir
from .bnd4 import BND4Archive
from .crypto import DS3_REGULATION_KEY, decrypt_ds3_regulation
from .dcx import decompress_dcx, is_dcx
from .item_lot import COVENANT_ITEMS
from .param import ParamFile

FALLBACK_ICON = "assets/icon_covenant.webp"
ICON_ID_OFFSET = 0x2C
KNOWLEDGE_PATH = "/menu/knowledge/menu_knowledge_{:05d}.tpf.dcx"
ARCHIVE_NAMES = ("Data1", "Data2", "Data3", "Data4", "Data5", "DLC1", "DLC2")

# Public RSA keys used by the local DS3 archives. These unwrap the player's
# own BHD indexes; they are not secret material.
_ARCHIVE_PUBLIC_KEYS = {
    "Data1": """-----BEGIN RSA PUBLIC KEY-----
MIIBCwKCAQEA05hqyboW/qZaJ3GBIABFVt1X1aa0/sKINklvpkTRC+5Ytbxvp18L
M1gN6gjTgSJiPUgdlaMbptVa66MzvilEk60aHyVVEhtFWy+HzUZ3xRQm6r/2qsK3
8wXndgEU5JIT2jrBXZcZfYDCkUkjsGVkYqjBNKfp+c5jlnNwbieUihWTSEO+DA8n
aaCCzZD3e7rKhDQyLCkpdsGmuqBvl02Ou7QeehbPPno78mOYs2XkP6NGqbFFGQwa
swyyyXlQ23N15ZaFGRRR0xYjrX4LSe6OJ8Mx/Zkec0o7L28CgwCTmcD2wO8TEATE
AUbbV+1Su9uq2+wQxgnsAp+xzhn9og9hmwIEC35bSQ==
-----END RSA PUBLIC KEY-----""",
    "Data2": """-----BEGIN RSA PUBLIC KEY-----
MIIBCwKCAQEAvCZAK9UfPdk5JaTlG7n1r0LSVzIan3h0BSLaMXQHOwO7tTGpvtdX
m2ZLY9y8SVmOxWTQqRq14aVGLTKDyH87hPuKd47Y0E5K5erTqBbXW6AD4El1eir2
VJz/pwHt73FVziOlAnao1A5MsAylZ9B5QJyzHJQG+LxzMzmWScyeXlQLOKudfiIG
0qFw/xhRMLNAI+iypkzO5NKblYIySUV5Dx7649XdsZ5UIwJUhxONsKuGS+MbeTFB
mTMehtNj5EwPxGdT4CBPAWdeyPhpoHJHCbgrtnN9akwQmpwdBBxT/sTD16Adn9B+
TxuGDQQALed4S4KvM+fadx27pQz8pP9VLwIEL67iCQ==
-----END RSA PUBLIC KEY-----""",
    "Data3": """-----BEGIN RSA PUBLIC KEY-----
MIIBCwKCAQEAqLytWD20TSXPeAA1RGDwPW18nJwe2rBX+0HPtdzFmQc/KmQlWrP+
94k6KClK5f7m0xUHwT8+yFGLxPdRvUPyOhBEnRA6tkObVDSxij5y0Jh4h4ilAO73
I8VMcmscS71UKkck4444+eR4vVd+SPlzIu8VgqLefvEn/sX/pAevDp7w+gD0NgvO
e9U6iWEXKwTOPB97X+Y2uB03gSSognmV8h2dtUFJ4Ryn5jrpWmsuUbdvGp0CWBKH
CFruNXnfsG0hlf9LqbVmEzbFl/MhjBmbVjjtelorZsoLPK+OiPTHW5EcwwnPh1vH
FFGM7qRMc0yvHqJnniEWDsSz8Bvg+GxpgQIEC8XNVw==
-----END RSA PUBLIC KEY-----""",
    "Data4": """-----BEGIN RSA PUBLIC KEY-----
MIIBCwKCAQEArfUaZWjYAUaZ0q+5znpX55GeyepawCZ5NnsMjIW9CA3vrOgUGRkh
6aAU9frlafQ81LQMRgAznOnQGE7K3ChfySDpq6b47SKm4bWPqd7Ulh2DTxIgi6QP
qm4UUJL2dkLaCnuoya/pGMOOvhT1LD/0CKo/iKwfBcYf/OAnwSnxMRC3SNRugyvF
ylCet9DEdL5L8uBEa4sV4U288ZxZSZLg2tB10xy5SHAsm1VNP4Eqw5iJbqHEDKZW
n2LJP5t5wpEJvV2ACiA4U5fyjQLDzRwtCKzeK7yFkKiZI95JJhU/3DnVvssjIxku
gYZkS9D3k9m+tkNe0VVrd4mBEmqVxg+V9wIEL6Y6tw==
-----END RSA PUBLIC KEY-----""",
    "Data5": """-----BEGIN RSA PUBLIC KEY-----
MIIBCwKCAQEAvKTlU3nka4nQesRnYg1NWovCCTLhEBAnjmXwI69lFYfc4lvZsTrQ
E0Y25PtoP0ZddA3nzflJNz1rBwAkqfBRGTeeTCAyoNp/iel3EAkid/pKOt3JEkHx
rojRuWYSQ0EQawcBbzCfdLEjizmREepRKHIUSDWgu0HTmwSFHHeCFbpBA1h99L2X
izH5XFTOu0UIcUmBLsK6DYsIj5QGrWaxwwXcTJN/X+/syJ/TbQK9W/TCGaGiirGM
1u2wvZXSZ7uVM3CHwgNhAMiqLvqORygcDeNqxgq+dXDTxka43j7iPJWdHs8b25fy
aH3kbUxKlDGaEENNNyZQcQrgz8Q76jIE0QIEFUsz9w==
-----END RSA PUBLIC KEY-----""",
    "DLC1": """-----BEGIN RSA PUBLIC KEY-----
MIIBCwKCAQEAsCGM9dFwzaIOUIin3DXy7xrmI2otKGLZJQyKi5X3znKhSTywpcFc
KoW6hgjeh4fJW24jhzwBosG6eAzDINm+K02pHCG8qZ/D/hIbu+ui0ENDKqrVyFhn
QtX5/QJkVQtj8M4a0FIfdtE3wkxaKtP6IXWIy4DesSdGWONVWLfi2eq62A5ts5MF
qMoSV3XjTYuCgXqZQ6eOE+NIBQRqpZxLNFSzbJwWXpAg2kBMkpy5+ywOByjmWzUw
jnIFl1T17R8DpTU/93ojx+/q1p+b1o5is5KcoP7QwjOqzjHJH8bTytzRbgmRcDMW
3ahxgI070d45TMXK2YwRzI6/JbM1P29anQIEFezyYw==
-----END RSA PUBLIC KEY-----""",
    "DLC2": """-----BEGIN RSA PUBLIC KEY-----
MIIBCwKCAQEAtCXU9a/GBMVoqtpQox9p0/5sWPaIvDp8avLFnIBhN7vkgTwulZHi
u64vZAiUAdVeFX4F+Qtk+5ivK488Mu2CzAMJcz5RvyMQJtOQXuDDqzIv21Tr5zuu
sswoErHxxP8TZNxkHm7Ram7Oqtn7LQnMTYxsBgZZ34yJkRtAmZnGoCu5YaUR5euk
8lF75idi97ssczUNV212tLzIMa1YOV7sxOb7+gc0VTIqs3pa+OXLPI/bMfwUc/KN
jur5aLDDntQHGx5zuNtc78gMGwlmPqDhgTusKPO4VyKvoL0kITYvukoXJATaa1HI
WVUjhLm+/uj8r8PNgolerDeS+8FM5Bpe9QIEHwCZLw==
-----END RSA PUBLIC KEY-----""",
}

_MEMORY_CACHE: Dict[str, Dict[str, str]] = {}
_FILE_CACHE: Dict[str, Dict[str, Path]] = {}


def game_dir_from_data0(data0_path: str | Path | None) -> Optional[Path]:
    if not data0_path:
        return None
    path = Path(data0_path)
    if path.is_file() and path.name.lower() == "data0.bdt":
        return path.parent
    if path.is_dir() and (path / "Data0.bdt").is_file():
        return path
    if path.is_dir() and (path / "Game" / "Data0.bdt").is_file():
        return path / "Game"
    return None


def bundled_covenant_icon_dir() -> Path:
    return web_ui_dir() / "assets" / "covenant"


def bundled_covenant_icons_ready() -> bool:
    folder = bundled_covenant_icon_dir()
    return all((folder / f"{item.key}.png").is_file() for item in COVENANT_ITEMS)


def collect_bundled_covenant_icons(game_dir: Optional[Path]) -> Path:
    """Extract covenant icons from a local game install into bundled web assets."""
    if game_dir is None or not game_dir.is_dir():
        raise RuntimeError("打包机需要本机黑暗之魂 3 游戏目录，才能收集誓约物图标。")
    extracted = _extract_covenant_icon_files(game_dir)
    missing = [item.key for item in COVENANT_ITEMS if item.key not in extracted]
    if missing:
        raise RuntimeError("未能从本机游戏收集誓约物图标：" + ", ".join(missing))
    dest_dir = bundled_covenant_icon_dir()
    dest_dir.mkdir(parents=True, exist_ok=True)
    for item in COVENANT_ITEMS:
        dest = dest_dir / f"{item.key}.png"
        dest.write_bytes(normalize_item_icon_png(extracted[item.key].read_bytes()))
    if not bundled_covenant_icons_ready():
        raise RuntimeError("誓约物图标收集完成，但内置资源仍不完整。")
    return dest_dir


def load_covenant_icon_files(game_dir: Optional[Path] = None) -> Dict[str, Path]:
    """Return bundled PNG paths, or cached extracts from the local game."""
    bundled = _load_bundled_covenant_files()
    if len(bundled) == len(COVENANT_ITEMS):
        return bundled
    if game_dir is None or not game_dir.is_dir():
        return bundled
    cache_key = str(game_dir.resolve()).lower()
    cached = _FILE_CACHE.get(cache_key)
    if cached is not None:
        merged = dict(bundled)
        merged.update(cached)
        return merged
    try:
        files = _extract_covenant_icon_files(game_dir)
    except Exception:
        files = {}
    _FILE_CACHE[cache_key] = files
    merged = dict(bundled)
    merged.update(files)
    return merged


def load_covenant_icon_sources(game_dir: Optional[Path] = None) -> Dict[str, str]:
    """Return bundled asset paths or data-URL icons, falling back to a generic icon."""
    fallback = {item.key: FALLBACK_ICON for item in COVENANT_ITEMS}
    bundled_files = _load_bundled_covenant_files()
    if len(bundled_files) == len(COVENANT_ITEMS):
        return {item.key: f"assets/covenant/{item.key}.png" for item in COVENANT_ITEMS}
    if game_dir is None:
        sources = dict(fallback)
        sources.update(
            {
                key: "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode("ascii")
                for key, path in bundled_files.items()
                if path.is_file()
            }
        )
        return sources
    cache_key = str(game_dir.resolve()).lower()
    cached = _MEMORY_CACHE.get(cache_key)
    if cached is not None:
        return cached
    sources = dict(fallback)
    for key, png_path in load_covenant_icon_files(game_dir).items():
        try:
            payload = png_path.read_bytes()
        except OSError:
            continue
        if payload.startswith(b"\x89PNG"):
            sources[key] = "data:image/png;base64," + base64.b64encode(payload).decode("ascii")
    _MEMORY_CACHE[cache_key] = sources
    return sources


def _load_bundled_covenant_files() -> Dict[str, Path]:
    folder = bundled_covenant_icon_dir()
    found: Dict[str, Path] = {}
    for item in COVENANT_ITEMS:
        path = folder / f"{item.key}.png"
        if path.is_file() and path.stat().st_size > 32:
            found[item.key] = path
    return found


def _extract_covenant_icon_files(game_dir: Path) -> Dict[str, Path]:
    data0 = game_dir / "Data0.bdt"
    if not data0.is_file():
        return {}
    icon_ids = _read_goods_icon_ids(data0, (item.item_id for item in COVENANT_ITEMS))
    cache_dir = output_dir() / "icon_cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    readers = _ArchiveSet(game_dir)
    extracted: Dict[str, Path] = {}
    for item in COVENANT_ITEMS:
        icon_id = icon_ids.get(item.item_id)
        if not icon_id:
            continue
        dest = cache_dir / f"{item.item_id}_{icon_id}.png"
        if dest.is_file() and dest.stat().st_size > 32:
            optimize_item_icon_file(dest)
            extracted[item.key] = dest
            continue
        blob = readers.read_file(KNOWLEDGE_PATH.format(icon_id))
        if not blob:
            continue
        try:
            payload = decompress_dcx(blob).payload if is_dcx(blob) else blob
            png = _tpf_to_png(payload)
        except Exception:
            continue
        dest.write_bytes(png)
        extracted[item.key] = dest
    return extracted


def _read_goods_icon_ids(data0: Path, item_ids: Iterable[int]) -> Dict[int, int]:
    raw = data0.read_bytes()
    _, decrypted = decrypt_ds3_regulation(raw, DS3_REGULATION_KEY)
    archive = BND4Archive(decompress_dcx(decrypted).payload)
    entry = archive.find_entry_by_suffix("equipparamgoods.param")
    if entry is None:
        return {}
    param = ParamFile(archive.get_entry_data(entry))
    wanted = set(item_ids)
    found: Dict[int, int] = {}
    for row in param.rows:
        if row.row_id not in wanted:
            continue
        data = param.get_row_bytes(row)
        if len(data) < ICON_ID_OFFSET + 2:
            continue
        icon_id = struct.unpack_from("<H", data, ICON_ID_OFFSET)[0]
        if icon_id and icon_id != 0xFFFF:
            found[row.row_id] = icon_id
    return found


class _ArchiveSet:
    def __init__(self, game_dir: Path) -> None:
        self.game_dir = game_dir
        self._indexes: Dict[str, Dict[int, dict]] = {}

    def read_file(self, virt_path: str) -> Optional[bytes]:
        name_hash = _path_hash(virt_path)
        for archive in ARCHIVE_NAMES:
            index = self._index_for(archive)
            meta = index.get(name_hash) if index else None
            if not meta:
                continue
            blob = self._read_entry(archive, meta)
            if blob:
                return blob
        return None

    def _index_for(self, archive: str) -> Dict[int, dict]:
        if archive in self._indexes:
            return self._indexes[archive]
        bhd = self.game_dir / f"{archive}.bhd"
        pem = _ARCHIVE_PUBLIC_KEYS.get(archive)
        if not pem or not bhd.is_file():
            self._indexes[archive] = {}
            return self._indexes[archive]
        header = _rsa_unwrap(bhd.read_bytes(), pem)
        self._indexes[archive] = _parse_bhd5(header)
        return self._indexes[archive]

    def _read_entry(self, archive: str, meta: dict) -> Optional[bytes]:
        bdt = self.game_dir / f"{archive}.bdt"
        if not bdt.is_file():
            return None
        with bdt.open("rb") as fh:
            fh.seek(meta["offset"])
            blob = fh.read(meta["padded"])
        blob = _decrypt_entry(blob, meta["aes"])
        if meta["unpadded"] and meta["unpadded"] > 0:
            blob = blob[: meta["unpadded"]]
        return blob


def _path_hash(path: str) -> int:
    h = 0
    text = path.lower().replace("\\", "/")
    if not text.startswith("/"):
        text = "/" + text
    for ch in text:
        h = (h * 37 + ord(ch)) & 0xFFFFFFFF
    return h


def _read_asn1_len(data: bytes, i: int) -> tuple[int, int]:
    first = data[i]
    i += 1
    if first < 0x80:
        return first, i
    n = first & 0x7F
    return int.from_bytes(data[i : i + n], "big"), i + n


def _parse_rsa_public_key(pem: str) -> tuple[int, int]:
    body = "".join(line.strip() for line in pem.splitlines() if not line.startswith("-----"))
    der = base64.b64decode(body)
    if der[0] != 0x30:
        raise ValueError("PEM is not a SEQUENCE")
    _, i = _read_asn1_len(der, 1)
    if der[i] != 0x02:
        raise ValueError("missing modulus")
    nlen, i = _read_asn1_len(der, i + 1)
    modulus = int.from_bytes(der[i : i + nlen], "big")
    i += nlen
    if der[i] != 0x02:
        raise ValueError("missing exponent")
    elen, i = _read_asn1_len(der, i + 1)
    exponent = int.from_bytes(der[i : i + elen], "big")
    return modulus, exponent


def _rsa_unwrap(data: bytes, pem: str) -> bytes:
    modulus, exponent = _parse_rsa_public_key(pem)
    if len(data) % 256:
        raise ValueError(f"RSA input not aligned: {len(data)}")
    out = bytearray()
    for off in range(0, len(data), 256):
        block = data[off : off + 256]
        plain = pow(int.from_bytes(block, "big"), exponent, modulus).to_bytes(256, "big")
        out.extend(plain[-255:])
    return bytes(out)


def _parse_bhd5(data: bytes) -> Dict[int, dict]:
    if data[:4] != b"BHD5":
        raise ValueError(f"not BHD5: {data[:8]!r}")
    bucket_count = struct.unpack_from("<i", data, 0x10)[0]
    buckets_offset = struct.unpack_from("<i", data, 0x14)[0]
    files: Dict[int, dict] = {}
    pos = buckets_offset
    for _ in range(bucket_count):
        count, headers_off = struct.unpack_from("<ii", data, pos)
        pos += 8
        hp = headers_off
        for _j in range(count):
            name_hash, padded, offset, _sha_off, aes_off, unpadded = struct.unpack_from("<IiQqqq", data, hp)
            hp += 40
            aes = None
            if aes_off:
                key = data[aes_off : aes_off + 16]
                range_count = struct.unpack_from("<i", data, aes_off + 16)[0]
                ranges = []
                rp = aes_off + 20
                for _k in range(range_count):
                    start, end = struct.unpack_from("<qq", data, rp)
                    ranges.append((start, end))
                    rp += 16
                aes = (key, ranges)
            files[name_hash] = {
                "padded": padded,
                "offset": offset,
                "unpadded": unpadded,
                "aes": aes,
            }
    return files


def _aes128_ecb_decrypt(key: bytes, data: bytes) -> bytes:
    if len(key) != 16 or len(data) % 16:
        raise ValueError("AES-128-ECB input must be 16-byte aligned")
    bcrypt = ctypes.WinDLL("bcrypt.dll")
    h_alg = c_void_p()
    status = bcrypt.BCryptOpenAlgorithmProvider(byref(h_alg), ctypes.c_wchar_p("AES"), None, c_ulong(0))
    if status:
        raise OSError(status)
    try:
        mode = create_unicode_buffer("ChainingModeECB")
        status = bcrypt.BCryptSetProperty(
            h_alg, ctypes.c_wchar_p("ChainingMode"), mode, c_ulong(ctypes.sizeof(mode)), c_ulong(0)
        )
        if status:
            raise OSError(status)
        obj_len = c_ulong(0)
        cb = c_ulong(0)
        bcrypt.BCryptGetProperty(h_alg, ctypes.c_wchar_p("ObjectLength"), byref(obj_len), c_ulong(4), byref(cb), c_ulong(0))
        key_obj = create_string_buffer(obj_len.value)
        h_key = c_void_p()
        status = bcrypt.BCryptGenerateSymmetricKey(
            h_alg, byref(h_key), key_obj, obj_len, key, len(key), c_ulong(0)
        )
        if status:
            raise OSError(status)
        try:
            out = create_string_buffer(len(data))
            out_len = c_ulong(0)
            status = bcrypt.BCryptDecrypt(
                h_key, data, len(data), None, None, 0, out, len(data), byref(out_len), c_ulong(0)
            )
            if status:
                raise OSError(status)
            return out.raw[: out_len.value]
        finally:
            bcrypt.BCryptDestroyKey(h_key)
    finally:
        bcrypt.BCryptCloseAlgorithmProvider(h_alg, c_ulong(0))


def _decrypt_entry(blob: bytes, aes) -> bytes:
    if not aes:
        return blob
    key, ranges = aes
    buf = bytearray(blob)
    for start, end in ranges:
        if start == -1 or end == -1 or start == end:
            continue
        chunk = bytes(buf[start:end])
        buf[start:end] = _aes128_ecb_decrypt(key, chunk)
    return bytes(buf)


def _tpf_first_dds(tpf: bytes) -> bytes:
    if tpf[:4] != b"TPF\x00":
        raise ValueError("not TPF")
    platform = tpf[12]
    if platform != 0:
        raise ValueError(f"unexpected TPF platform {platform}")
    file_offset, file_size = struct.unpack_from("<ii", tpf, 16)
    return tpf[file_offset : file_offset + file_size]


def _tpf_to_png(tpf: bytes) -> bytes:
    dds = _tpf_first_dds(tpf)
    width, height, rgba = _decode_dds(dds)
    width, height, rgba = fit_item_icon_rgba(width, height, rgba)
    return _rgba_to_png(width, height, rgba)


def _decode_dds(dds: bytes) -> tuple[int, int, bytes]:
    if dds[:4] != b"DDS ":
        raise ValueError("not DDS")
    height, width = struct.unpack_from("<II", dds, 12)
    fourcc = dds[84:88]
    data = dds[128:]
    if fourcc == b"DXT1":
        rgba = _decode_dxt(data, width, height, dxt5=False)
    elif fourcc == b"DXT5":
        rgba = _decode_dxt(data, width, height, dxt5=True)
    elif fourcc == b"DX10":
        dxgi = struct.unpack_from("<I", dds, 128)[0]
        data = dds[148:]
        if dxgi in (71, 72):
            rgba = _decode_dxt(data, width, height, dxt5=False)
        elif dxgi in (77, 78):
            rgba = _decode_dxt(data, width, height, dxt5=True)
        elif dxgi in (97, 98, 99):
            rgba = _decode_bc7(data, width, height)
        else:
            raise ValueError(f"unsupported DXGI {dxgi}")
    else:
        raise ValueError(f"unsupported fourcc {fourcc!r}")
    return width, height, rgba


def _decode_dxt(data: bytes, width: int, height: int, dxt5: bool) -> bytes:
    out = bytearray(width * height * 4)
    bw = (width + 3) // 4
    bh = (height + 3) // 4
    block_size = 16 if dxt5 else 8
    for by in range(bh):
        for bx in range(bw):
            off = (by * bw + bx) * block_size
            pixels = _decode_dxt_block(data[off : off + block_size], dxt5)
            for py in range(4):
                for px in range(4):
                    x = bx * 4 + px
                    y = by * 4 + py
                    if x >= width or y >= height:
                        continue
                    i = (y * width + x) * 4
                    out[i : i + 4] = pixels[py * 4 + px]
    return bytes(out)


def _rgb565(c: int) -> tuple[int, int, int]:
    r = ((c >> 11) & 31) * 255 // 31
    g = ((c >> 5) & 63) * 255 // 63
    b = (c & 31) * 255 // 31
    return r, g, b


def _decode_dxt_block(block: bytes, dxt5: bool) -> list[bytes]:
    alpha = [255] * 16
    color_off = 0
    if dxt5:
        a0, a1 = block[0], block[1]
        bits = int.from_bytes(block[2:8], "little")
        table = [a0, a1]
        if a0 > a1:
            table += [
                ((6 * a0 + 1 * a1) // 7),
                ((5 * a0 + 2 * a1) // 7),
                ((4 * a0 + 3 * a1) // 7),
                ((3 * a0 + 4 * a1) // 7),
                ((2 * a0 + 5 * a1) // 7),
                ((1 * a0 + 6 * a1) // 7),
            ]
        else:
            table += [
                ((4 * a0 + 1 * a1) // 5),
                ((3 * a0 + 2 * a1) // 5),
                ((2 * a0 + 3 * a1) // 5),
                ((1 * a0 + 4 * a1) // 5),
                0,
                255,
            ]
        for i in range(16):
            alpha[i] = table[(bits >> (3 * i)) & 7]
        color_off = 8
    c0, c1 = struct.unpack_from("<HH", block, color_off)
    bits = struct.unpack_from("<I", block, color_off + 4)[0]
    cols = [_rgb565(c0), _rgb565(c1)]
    if c0 > c1 or dxt5:
        cols.append(tuple((2 * cols[0][i] + cols[1][i]) // 3 for i in range(3)))
        cols.append(tuple((cols[0][i] + 2 * cols[1][i]) // 3 for i in range(3)))
        alphas_c = [255, 255, 255, 255]
    else:
        cols.append(tuple((cols[0][i] + cols[1][i]) // 2 for i in range(3)))
        cols.append((0, 0, 0))
        alphas_c = [255, 255, 255, 0]
    pixels = []
    for i in range(16):
        idx = (bits >> (2 * i)) & 3
        r, g, b = cols[idx]
        a = alpha[i] if dxt5 else alphas_c[idx]
        pixels.append(bytes((r, g, b, a)))
    return pixels


# BC7 tables and block decode follow the public CC0 implementation in Pillow BcnDecode.c
# and the Direct3D BC7 format specification.
_BC7_MODES = (
    (3, 4, 0, 0, 4, 0, 1, 0, 3, 0),
    (2, 6, 0, 0, 6, 0, 0, 1, 3, 0),
    (3, 6, 0, 0, 5, 0, 0, 0, 2, 0),
    (2, 6, 0, 0, 7, 0, 1, 0, 2, 0),
    (1, 0, 2, 1, 5, 6, 0, 0, 2, 3),
    (1, 0, 2, 0, 7, 8, 0, 0, 2, 2),
    (1, 0, 0, 0, 7, 7, 1, 0, 4, 0),
    (2, 6, 0, 0, 5, 5, 1, 0, 2, 0),
)
_BC7_SI2 = (
    0xCCCC, 0x8888, 0xEEEE, 0xECC8, 0xC880, 0xFEEC, 0xFEC8, 0xEC80, 0xC800, 0xFFEC,
    0xFE80, 0xE800, 0xFFE8, 0xFF00, 0xFFF0, 0xF000, 0xF710, 0x008E, 0x7100, 0x08CE,
    0x008C, 0x7310, 0x3100, 0x8CCE, 0x088C, 0x3110, 0x6666, 0x366C, 0x17E8, 0x0FF0,
    0x718E, 0x399C, 0xAAAA, 0xF0F0, 0x5A5A, 0x33CC, 0x3C3C, 0x55AA, 0x9696, 0xA55A,
    0x73CE, 0x13C8, 0x324C, 0x3BDC, 0x6996, 0xC33C, 0x9966, 0x0660, 0x0272, 0x04E4,
    0x4E40, 0x2720, 0xC936, 0x936C, 0x39C6, 0x639C, 0x9336, 0x9CC6, 0x817E, 0xE718,
    0xCCF0, 0x0FCC, 0x7744, 0xEE22,
)
_BC7_SI3 = (
    0xAA685050, 0x6A5A5040, 0x5A5A4200, 0x5450A0A8, 0xA5A50000, 0xA0A05050, 0x5555A0A0,
    0x5A5A5050, 0xAA550000, 0xAA555500, 0xAAAA5500, 0x90909090, 0x94949494, 0xA4A4A4A4,
    0xA9A59450, 0x2A0A4250, 0xA5945040, 0x0A425054, 0xA5A5A500, 0x55A0A0A0, 0xA8A85454,
    0x6A6A4040, 0xA4A45000, 0x1A1A0500, 0x0050A4A4, 0xAAA59090, 0x14696914, 0x69691400,
    0xA08585A0, 0xAA821414, 0x50A4A450, 0x6A5A0200, 0xA9A58000, 0x5090A0A8, 0xA8A09050,
    0x24242424, 0x00AA5500, 0x24924924, 0x24499224, 0x50A50A50, 0x500AA550, 0xAAAA4444,
    0x66660000, 0xA5A0A5A0, 0x50A050A0, 0x69286928, 0x44AAAA44, 0x66666600, 0xAA444444,
    0x54A854A8, 0x95809580, 0x96969600, 0xA85454A8, 0x80959580, 0xAA141414, 0x96960000,
    0xAAAA1414, 0xA05050A0, 0xA0A5A5A0, 0x96000000, 0x40804080, 0xA9A8A9A8, 0xAAAAAA44,
    0x2A4A5254,
)
_BC7_AI0 = (
    15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15,
    15, 2, 8, 2, 2, 8, 8, 15, 2, 8, 2, 2, 8, 8, 2, 2,
    15, 15, 6, 8, 2, 8, 15, 15, 2, 8, 2, 2, 2, 15, 15, 6,
    6, 2, 6, 8, 15, 15, 2, 2, 15, 15, 15, 15, 15, 2, 2, 15,
)
_BC7_AI1 = (
    3, 3, 15, 15, 8, 3, 15, 15, 8, 8, 6, 6, 6, 5, 3, 3,
    3, 3, 8, 15, 3, 3, 6, 10, 5, 8, 8, 6, 8, 5, 15, 15,
    8, 15, 3, 5, 6, 10, 8, 15, 15, 3, 15, 5, 15, 15, 15, 15,
    3, 15, 5, 5, 5, 8, 5, 10, 5, 10, 8, 13, 15, 12, 3, 3,
)
_BC7_AI2 = (
    15, 8, 8, 3, 15, 15, 3, 8, 15, 15, 15, 15, 15, 15, 15, 8,
    15, 8, 15, 3, 15, 8, 15, 8, 3, 15, 6, 10, 15, 15, 10, 8,
    15, 3, 15, 10, 10, 8, 9, 10, 6, 15, 8, 15, 3, 6, 6, 8,
    15, 3, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 3, 15, 15, 8,
)
_BC7_WEIGHTS = {
    2: (0, 21, 43, 64),
    3: (0, 9, 18, 27, 37, 46, 55, 64),
    4: (0, 4, 9, 13, 17, 21, 26, 30, 34, 38, 43, 47, 51, 55, 60, 64),
}


def _bc7_get_bits(src: bytes, bit: int, count: int) -> int:
    if not count:
        return 0
    by = bit >> 3
    bit &= 7
    if bit + count <= 8:
        return (src[by] >> bit) & ((1 << count) - 1)
    value = src[by] | (src[by + 1] << 8)
    if bit + count > 16 and by + 2 < len(src):
        value |= src[by + 2] << 16
    return (value >> bit) & ((1 << count) - 1)


def _bc7_expand(value: int, bits: int) -> int:
    value <<= 8 - bits
    return value | (value >> bits)


def _bc7_subset(ns: int, partition: int, index: int) -> int:
    if ns == 2:
        return 1 & (_BC7_SI2[partition] >> index)
    if ns == 3:
        return 3 & (_BC7_SI3[partition] >> (2 * index))
    return 0


def _decode_bc7_block(block: bytes) -> bytes:
    if not block or not block[0]:
        return bytes((0, 0, 0, 255) * 16)
    bit = 0
    mode_bits = block[0]
    while not (mode_bits & (1 << bit)):
        bit += 1
    mode = bit
    bit += 1
    ns, pb, rb, isb, cb, ab, epb, spb, ib, ib2 = _BC7_MODES[mode]
    partition = _bc7_get_bits(block, bit, pb)
    bit += pb
    rotation = _bc7_get_bits(block, bit, rb)
    bit += rb
    index_sel = _bc7_get_bits(block, bit, isb)
    bit += isb
    numep = ns << 1
    endpoints = [[0, 0, 0, 255] for _ in range(numep)]
    for channel in range(3):
        for i in range(numep):
            endpoints[i][channel] = _bc7_get_bits(block, bit, cb)
            bit += cb
    for i in range(numep):
        if ab:
            endpoints[i][3] = _bc7_get_bits(block, bit, ab)
            bit += ab
    if epb:
        cb += 1
        if ab:
            ab += 1
        for i in range(numep):
            pbit = _bc7_get_bits(block, bit, 1)
            bit += 1
            for channel in range(3):
                endpoints[i][channel] = (endpoints[i][channel] << 1) | pbit
            if ab:
                endpoints[i][3] = (endpoints[i][3] << 1) | pbit
    if spb:
        cb += 1
        if ab:
            ab += 1
        for i in range(0, numep, 2):
            pbit = _bc7_get_bits(block, bit, 1)
            bit += 1
            for j in range(2):
                for channel in range(3):
                    endpoints[i + j][channel] = (endpoints[i + j][channel] << 1) | pbit
                if ab:
                    endpoints[i + j][3] = (endpoints[i + j][3] << 1) | pbit
    for i in range(numep):
        for channel in range(3):
            endpoints[i][channel] = _bc7_expand(endpoints[i][channel], cb)
        if ab:
            endpoints[i][3] = _bc7_expand(endpoints[i][3], ab)
    color_weights = _BC7_WEIGHTS[ib]
    alpha_weights = _BC7_WEIGHTS[ib2] if (ab and ib2) else color_weights
    cibit = bit
    aibit = cibit + 16 * ib - ns
    out = bytearray(64)
    for i in range(16):
        subset = _bc7_subset(ns, partition, i) << 1
        color_ib = ib - 1 if i == 0 or (ns == 2 and i == _BC7_AI0[partition]) or (
            ns == 3 and i in (_BC7_AI1[partition], _BC7_AI2[partition])
        ) else ib
        i0 = _bc7_get_bits(block, cibit, color_ib)
        cibit += color_ib
        e0 = endpoints[subset]
        e1 = endpoints[subset + 1]
        if ab and ib2:
            alpha_ib = ib2 - 1 if i == 0 else ib2
            i1 = _bc7_get_bits(block, aibit, alpha_ib)
            aibit += alpha_ib
            if index_sel:
                cw, aw = alpha_weights[i1], color_weights[i0]
            else:
                cw, aw = color_weights[i0], alpha_weights[i1]
        else:
            cw = aw = color_weights[i0]
        pixel = [
            ((64 - cw) * e0[0] + cw * e1[0] + 32) >> 6,
            ((64 - cw) * e0[1] + cw * e1[1] + 32) >> 6,
            ((64 - cw) * e0[2] + cw * e1[2] + 32) >> 6,
            ((64 - aw) * e0[3] + aw * e1[3] + 32) >> 6,
        ]
        if rotation == 1:
            pixel[0], pixel[3] = pixel[3], pixel[0]
        elif rotation == 2:
            pixel[1], pixel[3] = pixel[3], pixel[1]
        elif rotation == 3:
            pixel[2], pixel[3] = pixel[3], pixel[2]
        out[i * 4 : i * 4 + 4] = bytes(pixel)
    return bytes(out)


def _decode_bc7(data: bytes, width: int, height: int) -> bytes:
    out = bytearray(width * height * 4)
    bw = (width + 3) // 4
    bh = (height + 3) // 4
    for by in range(bh):
        for bx in range(bw):
            off = (by * bw + bx) * 16
            pixels = _decode_bc7_block(data[off : off + 16])
            for py in range(4):
                for px in range(4):
                    x = bx * 4 + px
                    y = by * 4 + py
                    if x >= width or y >= height:
                        continue
                    src = (py * 4 + px) * 4
                    dst = (y * width + x) * 4
                    out[dst : dst + 4] = pixels[src : src + 4]
    return bytes(out)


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
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b"")

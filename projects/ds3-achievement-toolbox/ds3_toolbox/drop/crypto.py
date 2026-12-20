"""AES-256-CBC cryptography for Dark Souls III regulation file (Data0.bdt).

Uses Windows native bcrypt.dll (CNG / AES-NI accelerated) when available,
with a complete pure-Python FIPS-197 AES-256-CBC fallback so the tool has
zero third-party package dependencies.
"""

from __future__ import annotations

import ctypes
from ctypes import byref, c_ulong, c_void_p, create_string_buffer
import os
import sys
from typing import Tuple

# Official Dark Souls III Data0.bdt (regulation.bin) AES-256-CBC key (32 bytes)
DS3_REGULATION_KEY: bytes = b"ds3#jn/8_7(rsY9pg55GFN7VFL#+3n/)"
AES_BLOCK_SIZE: int = 16


class CryptoError(RuntimeError):
    """Raised when AES encryption/decryption fails."""


# ---------------------------------------------------------------------------
# Pure-Python FIPS-197 AES-256-CBC fallback (standard library only)
# ---------------------------------------------------------------------------

_SBOX = (
    0x63, 0x7C, 0x77, 0x7B, 0xF2, 0x6B, 0x6F, 0xC5, 0x30, 0x01, 0x67, 0x2B, 0xFE, 0xD7, 0xAB, 0x76,
    0xCA, 0x82, 0xC9, 0x7D, 0xFA, 0x59, 0x47, 0xF0, 0xAD, 0xD4, 0xA2, 0xAF, 0x9C, 0xA4, 0x72, 0xC0,
    0xB7, 0xFD, 0x93, 0x26, 0x36, 0x3F, 0xF7, 0xCC, 0x34, 0xA5, 0xE5, 0xF1, 0x71, 0xD8, 0x31, 0x15,
    0x04, 0xC7, 0x23, 0xC3, 0x18, 0x96, 0x05, 0x9A, 0x07, 0x12, 0x80, 0xE2, 0xEB, 0x27, 0xB2, 0x75,
    0x09, 0x83, 0x2C, 0x1A, 0x1B, 0x6E, 0x5A, 0xA0, 0x52, 0x3B, 0xD6, 0xB3, 0x29, 0xE3, 0x2F, 0x84,
    0x53, 0xD1, 0x00, 0xED, 0x20, 0xFC, 0xB1, 0x5B, 0x6A, 0xCB, 0xBE, 0x39, 0x4A, 0x4C, 0x58, 0xCF,
    0xD0, 0xEF, 0xAA, 0xFB, 0x43, 0x4D, 0x33, 0x85, 0x45, 0xF9, 0x02, 0x7F, 0x50, 0x3C, 0x9F, 0xA8,
    0x51, 0xA3, 0x40, 0x8F, 0x92, 0x9D, 0x38, 0xF5, 0xBC, 0xB6, 0xDA, 0x21, 0x10, 0xFF, 0xF3, 0xD2,
    0xCD, 0x0C, 0x13, 0xEC, 0x5F, 0x97, 0x44, 0x17, 0xC4, 0xA7, 0x7E, 0x3D, 0x64, 0x5D, 0x19, 0x73,
    0x60, 0x81, 0x4F, 0xDC, 0x22, 0x2A, 0x90, 0x88, 0x46, 0xEE, 0xB8, 0x14, 0xDE, 0x5E, 0x0B, 0xDB,
    0xE0, 0x32, 0x3A, 0x0A, 0x49, 0x06, 0x24, 0x5C, 0xC2, 0xD3, 0xAC, 0x62, 0x91, 0x95, 0xE4, 0x79,
    0xE7, 0xC8, 0x37, 0x6D, 0x8D, 0xD5, 0x4E, 0xA9, 0x6C, 0x56, 0xF4, 0xEA, 0x65, 0x7A, 0xAE, 0x08,
    0xBA, 0x78, 0x25, 0x2E, 0x1C, 0xA6, 0xB4, 0xC6, 0xE8, 0xDD, 0x74, 0x1F, 0x4B, 0xBD, 0x8B, 0x8A,
    0x70, 0x3E, 0xB5, 0x66, 0x48, 0x03, 0xF6, 0x0E, 0x61, 0x35, 0x57, 0xB9, 0x86, 0xC1, 0x1D, 0x9E,
    0xE1, 0xF8, 0x98, 0x11, 0x69, 0xD9, 0x8E, 0x94, 0x9B, 0x1E, 0x87, 0xE9, 0xCE, 0x55, 0x28, 0xDF,
    0x8C, 0xA1, 0x89, 0x0D, 0xBF, 0xE6, 0x42, 0x68, 0x41, 0x99, 0x2D, 0x0F, 0xB0, 0x54, 0xBB, 0x16,
)

_INV_SBOX = tuple(_SBOX.index(i) for i in range(256))

_RCON = (0x00, 0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40, 0x80, 0x1B, 0x36)


def _xtime(a: int) -> int:
    return ((a << 1) ^ 0x1B) & 0xFF if (a & 0x80) else (a << 1)


def _gmul(a: int, b: int) -> int:
    p = 0
    for _ in range(8):
        if b & 1:
            p ^= a
        a = _xtime(a)
        b >>= 1
    return p


def _aes256_expand_key(key: bytes) -> list[bytes]:
    if len(key) != 32:
        raise CryptoError(f"AES-256 key must be 32 bytes, got {len(key)}")
    w = [list(key[i : i + 4]) for i in range(0, 32, 4)]
    for i in range(8, 60):
        temp = list(w[i - 1])
        if i % 8 == 0:
            temp = [_SBOX[temp[1]] ^ _RCON[i // 8], _SBOX[temp[2]], _SBOX[temp[3]], _SBOX[temp[0]]]
        elif i % 8 == 4:
            temp = [_SBOX[b] for b in temp]
        prev = w[i - 8]
        w.append([prev[j] ^ temp[j] for j in range(4)])
    round_keys: list[bytes] = []
    for r in range(15):
        rk = bytearray(16)
        for c in range(4):
            rk[c * 4 : (c + 1) * 4] = w[r * 4 + c]
        round_keys.append(bytes(rk))
    return round_keys


def _aes256_encrypt_block(block: bytes, round_keys: list[bytes]) -> bytes:
    s = bytearray(b ^ k for b, k in zip(block, round_keys[0]))
    for r in range(1, 14):
        # SubBytes + ShiftRows
        t0, t1, t2, t3 = _SBOX[s[0]], _SBOX[s[5]], _SBOX[s[10]], _SBOX[s[15]]
        t4, t5, t6, t7 = _SBOX[s[4]], _SBOX[s[9]], _SBOX[s[14]], _SBOX[s[3]]
        t8, t9, t10, t11 = _SBOX[s[8]], _SBOX[s[13]], _SBOX[s[2]], _SBOX[s[7]]
        t12, t13, t14, t15 = _SBOX[s[12]], _SBOX[s[1]], _SBOX[s[6]], _SBOX[s[11]]

        rk = round_keys[r]
        # MixColumns + AddRoundKey
        for col, (a0, a1, a2, a3) in enumerate((
            (t0, t1, t2, t3),
            (t4, t5, t6, t7),
            (t8, t9, t10, t11),
            (t12, t13, t14, t15),
        )):
            t = a0 ^ a1 ^ a2 ^ a3
            base = col * 4
            s[base] = a0 ^ t ^ _xtime(a0 ^ a1) ^ rk[base]
            s[base + 1] = a1 ^ t ^ _xtime(a1 ^ a2) ^ rk[base + 1]
            s[base + 2] = a2 ^ t ^ _xtime(a2 ^ a3) ^ rk[base + 2]
            s[base + 3] = a3 ^ t ^ _xtime(a3 ^ a0) ^ rk[base + 3]

    rk = round_keys[14]
    out = bytearray(16)
    out[0] = _SBOX[s[0]] ^ rk[0]
    out[1] = _SBOX[s[5]] ^ rk[1]
    out[2] = _SBOX[s[10]] ^ rk[2]
    out[3] = _SBOX[s[15]] ^ rk[3]
    out[4] = _SBOX[s[4]] ^ rk[4]
    out[5] = _SBOX[s[9]] ^ rk[5]
    out[6] = _SBOX[s[14]] ^ rk[6]
    out[7] = _SBOX[s[3]] ^ rk[7]
    out[8] = _SBOX[s[8]] ^ rk[8]
    out[9] = _SBOX[s[13]] ^ rk[9]
    out[10] = _SBOX[s[2]] ^ rk[10]
    out[11] = _SBOX[s[7]] ^ rk[11]
    out[12] = _SBOX[s[12]] ^ rk[12]
    out[13] = _SBOX[s[1]] ^ rk[13]
    out[14] = _SBOX[s[6]] ^ rk[14]
    out[15] = _SBOX[s[11]] ^ rk[15]
    return bytes(out)


def _aes256_decrypt_block(block: bytes, round_keys: list[bytes]) -> bytes:
    s = bytearray(b ^ k for b, k in zip(block, round_keys[14]))
    for r in range(13, 0, -1):
        # InvShiftRows + InvSubBytes + AddRoundKey
        rk = round_keys[r]
        t0 = _INV_SBOX[s[0]] ^ rk[0]
        t1 = _INV_SBOX[s[13]] ^ rk[1]
        t2 = _INV_SBOX[s[10]] ^ rk[2]
        t3 = _INV_SBOX[s[7]] ^ rk[3]

        t4 = _INV_SBOX[s[4]] ^ rk[4]
        t5 = _INV_SBOX[s[1]] ^ rk[5]
        t6 = _INV_SBOX[s[14]] ^ rk[6]
        t7 = _INV_SBOX[s[11]] ^ rk[7]

        t8 = _INV_SBOX[s[8]] ^ rk[8]
        t9 = _INV_SBOX[s[5]] ^ rk[9]
        t10 = _INV_SBOX[s[2]] ^ rk[10]
        t11 = _INV_SBOX[s[15]] ^ rk[11]

        t12 = _INV_SBOX[s[12]] ^ rk[12]
        t13 = _INV_SBOX[s[9]] ^ rk[13]
        t14 = _INV_SBOX[s[6]] ^ rk[14]
        t15 = _INV_SBOX[s[3]] ^ rk[15]

        # InvMixColumns
        for col, (a0, a1, a2, a3) in enumerate((
            (t0, t1, t2, t3),
            (t4, t5, t6, t7),
            (t8, t9, t10, t11),
            (t12, t13, t14, t15),
        )):
            base = col * 4
            s[base] = _gmul(a0, 14) ^ _gmul(a1, 11) ^ _gmul(a2, 13) ^ _gmul(a3, 9)
            s[base + 1] = _gmul(a0, 9) ^ _gmul(a1, 14) ^ _gmul(a2, 11) ^ _gmul(a3, 13)
            s[base + 2] = _gmul(a0, 13) ^ _gmul(a1, 9) ^ _gmul(a2, 14) ^ _gmul(a3, 11)
            s[base + 3] = _gmul(a0, 11) ^ _gmul(a1, 13) ^ _gmul(a2, 9) ^ _gmul(a3, 14)

    rk = round_keys[0]
    out = bytearray(16)
    out[0] = _INV_SBOX[s[0]] ^ rk[0]
    out[1] = _INV_SBOX[s[13]] ^ rk[1]
    out[2] = _INV_SBOX[s[10]] ^ rk[2]
    out[3] = _INV_SBOX[s[7]] ^ rk[3]
    out[4] = _INV_SBOX[s[4]] ^ rk[4]
    out[5] = _INV_SBOX[s[1]] ^ rk[5]
    out[6] = _INV_SBOX[s[14]] ^ rk[6]
    out[7] = _INV_SBOX[s[11]] ^ rk[7]
    out[8] = _INV_SBOX[s[8]] ^ rk[8]
    out[9] = _INV_SBOX[s[5]] ^ rk[9]
    out[10] = _INV_SBOX[s[2]] ^ rk[10]
    out[11] = _INV_SBOX[s[15]] ^ rk[11]
    out[12] = _INV_SBOX[s[12]] ^ rk[12]
    out[13] = _INV_SBOX[s[9]] ^ rk[13]
    out[14] = _INV_SBOX[s[6]] ^ rk[14]
    out[15] = _INV_SBOX[s[3]] ^ rk[15]
    return bytes(out)


def aes256_cbc_encrypt_pure(key: bytes, iv: bytes, plaintext: bytes) -> bytes:
    """Encrypt block-aligned plaintext with AES-256-CBC (no padding) in pure Python."""
    if len(iv) != AES_BLOCK_SIZE:
        raise CryptoError("IV must be 16 bytes")
    if len(plaintext) % AES_BLOCK_SIZE != 0:
        raise CryptoError("Plaintext length must be a multiple of 16 bytes")
    rks = _aes256_expand_key(key)
    out = bytearray(len(plaintext))
    prev = iv
    for i in range(0, len(plaintext), AES_BLOCK_SIZE):
        xored = bytes(a ^ b for a, b in zip(plaintext[i : i + AES_BLOCK_SIZE], prev))
        ct = _aes256_encrypt_block(xored, rks)
        out[i : i + AES_BLOCK_SIZE] = ct
        prev = ct
    return bytes(out)


def aes256_cbc_decrypt_pure(key: bytes, iv: bytes, ciphertext: bytes) -> bytes:
    """Decrypt block-aligned ciphertext with AES-256-CBC (no padding) in pure Python."""
    if len(iv) != AES_BLOCK_SIZE:
        raise CryptoError("IV must be 16 bytes")
    if len(ciphertext) % AES_BLOCK_SIZE != 0:
        raise CryptoError("Ciphertext length must be a multiple of 16 bytes")
    rks = _aes256_expand_key(key)
    out = bytearray(len(ciphertext))
    prev = iv
    for i in range(0, len(ciphertext), AES_BLOCK_SIZE):
        ct = ciphertext[i : i + AES_BLOCK_SIZE]
        pt = _aes256_decrypt_block(ct, rks)
        out[i : i + AES_BLOCK_SIZE] = bytes(a ^ b for a, b in zip(pt, prev))
        prev = ct
    return bytes(out)


# ---------------------------------------------------------------------------
# Windows CNG (bcrypt.dll) hardware-accelerated AES-256-CBC backend
# ---------------------------------------------------------------------------

def _windows_bcrypt_aes_cbc(key: bytes, iv: bytes, data: bytes, encrypt: bool) -> bytes:
    """Execute AES-256-CBC (raw, no padding) via Windows bcrypt.dll."""
    if len(key) != 32:
        raise CryptoError("AES-256 key must be 32 bytes")
    if len(iv) != AES_BLOCK_SIZE:
        raise CryptoError("IV must be 16 bytes")
    if len(data) % AES_BLOCK_SIZE != 0:
        raise CryptoError("Input length must be a multiple of 16 bytes")
    if not data:
        return b""

    bcrypt = ctypes.WinDLL("bcrypt.dll")

    h_alg = c_void_p()
    h_key = c_void_p()

    status = bcrypt.BCryptOpenAlgorithmProvider(
        byref(h_alg),
        ctypes.c_wchar_p("AES"),
        None,
        c_ulong(0),
    )
    if status != 0:
        raise CryptoError(f"BCryptOpenAlgorithmProvider failed: 0x{status & 0xFFFFFFFF:08X}")

    try:
        chaining_mode = ctypes.create_unicode_buffer("ChainingModeCBC")
        status = bcrypt.BCryptSetProperty(
            h_alg,
            ctypes.c_wchar_p("ChainingMode"),
            chaining_mode,
            c_ulong(ctypes.sizeof(chaining_mode)),
            c_ulong(0),
        )
        if status != 0:
            raise CryptoError(f"BCryptSetProperty(ChainingModeCBC) failed: 0x{status & 0xFFFFFFFF:08X}")

        obj_len = c_ulong(0)
        cb_result = c_ulong(0)
        status = bcrypt.BCryptGetProperty(
            h_alg,
            ctypes.c_wchar_p("ObjectLength"),
            byref(obj_len),
            c_ulong(ctypes.sizeof(obj_len)),
            byref(cb_result),
            c_ulong(0),
        )
        if status != 0:
            raise CryptoError(f"BCryptGetProperty(ObjectLength) failed: 0x{status & 0xFFFFFFFF:08X}")

        key_obj = create_string_buffer(obj_len.value)
        key_buf = create_string_buffer(key, len(key))
        status = bcrypt.BCryptGenerateSymmetricKey(
            h_alg,
            byref(h_key),
            key_obj,
            obj_len,
            key_buf,
            c_ulong(len(key)),
            c_ulong(0),
        )
        if status != 0:
            raise CryptoError(f"BCryptGenerateSymmetricKey failed: 0x{status & 0xFFFFFFFF:08X}")

        try:
            # BCryptEncrypt/Decrypt mutates the IV buffer in place; pass a copy.
            iv_buf = create_string_buffer(iv, AES_BLOCK_SIZE)
            in_buf = create_string_buffer(data, len(data))
            out_buf = create_string_buffer(len(data))
            out_len = c_ulong(0)

            fn = bcrypt.BCryptEncrypt if encrypt else bcrypt.BCryptDecrypt
            status = fn(
                h_key,
                in_buf,
                c_ulong(len(data)),
                None,
                iv_buf,
                c_ulong(AES_BLOCK_SIZE),
                out_buf,
                c_ulong(len(data)),
                byref(out_len),
                c_ulong(0),  # Raw block mode; caller handles PKCS7 / zero padding
            )
            if status != 0:
                op = "BCryptEncrypt" if encrypt else "BCryptDecrypt"
                raise CryptoError(f"{op} failed: 0x{status & 0xFFFFFFFF:08X}")
            return out_buf.raw[: out_len.value]
        finally:
            bcrypt.BCryptDestroyKey(h_key)
    finally:
        bcrypt.BCryptCloseAlgorithmProvider(h_alg, c_ulong(0))


def aes256_cbc_encrypt_raw(key: bytes, iv: bytes, plaintext: bytes) -> bytes:
    """Encrypt block-aligned data with AES-256-CBC (native bcrypt on Windows, pure Python fallback)."""
    if sys.platform == "win32":
        try:
            return _windows_bcrypt_aes_cbc(key, iv, plaintext, encrypt=True)
        except OSError:
            pass
    return aes256_cbc_encrypt_pure(key, iv, plaintext)


def aes256_cbc_decrypt_raw(key: bytes, iv: bytes, ciphertext: bytes) -> bytes:
    """Decrypt block-aligned data with AES-256-CBC (native bcrypt on Windows, pure Python fallback)."""
    if sys.platform == "win32":
        try:
            return _windows_bcrypt_aes_cbc(key, iv, ciphertext, encrypt=False)
        except OSError:
            pass
    return aes256_cbc_decrypt_pure(key, iv, ciphertext)


# ---------------------------------------------------------------------------
# High-level DS3 Data0.bdt regulation decrypt / encrypt helpers
# ---------------------------------------------------------------------------

def detect_padding_mode(raw_decrypted: bytes, payload_end: int) -> str:
    """Detect whether the trailing bytes after DCX payload use PKCS7 or zero padding."""
    trailer = raw_decrypted[payload_end:]
    if not trailer:
        return "zeros"
    pad_len = len(trailer)
    if 1 <= pad_len <= AES_BLOCK_SIZE and all(b == pad_len for b in trailer):
        return "pkcs7"
    if all(b == 0 for b in trailer):
        return "zeros"
    # Fallback to PKCS7 (SoulsFormats default)
    return "pkcs7"


def apply_padding(data: bytes, mode: str = "pkcs7") -> bytes:
    """Pad data to a 16-byte AES block boundary."""
    rem = len(data) % AES_BLOCK_SIZE
    if mode == "pkcs7":
        pad_len = AES_BLOCK_SIZE - rem
        return data + bytes([pad_len]) * pad_len
    if mode == "zeros":
        if rem == 0:
            return data
        return data + b"\x00" * (AES_BLOCK_SIZE - rem)
    raise ValueError(f"Unsupported padding mode: {mode}")


def decrypt_ds3_regulation(encrypted: bytes, key: bytes = DS3_REGULATION_KEY) -> Tuple[bytes, bytes]:
    """Decrypt a Dark Souls III Data0.bdt file.

    Returns:
        (iv, raw_decrypted_bytes) — note that raw_decrypted_bytes may include
        trailing block padding after the DCX payload; the DCX parser uses the
        exact DCX header length + compressed_size and detects the padding mode.
    """
    if len(encrypted) < AES_BLOCK_SIZE * 2:
        raise CryptoError("Data0.bdt is too small to be a valid encrypted regulation file.")
    iv = encrypted[:AES_BLOCK_SIZE]
    ciphertext = encrypted[AES_BLOCK_SIZE:]
    if len(ciphertext) % AES_BLOCK_SIZE != 0:
        raise CryptoError(
            f"Encrypted Data0.bdt body length ({len(ciphertext)}) is not a multiple of 16 bytes."
        )
    decrypted = aes256_cbc_decrypt_raw(key, iv, ciphertext)
    return iv, decrypted


def encrypt_ds3_regulation(
    plaintext: bytes,
    iv: bytes | None = None,
    padding_mode: str = "pkcs7",
    key: bytes = DS3_REGULATION_KEY,
) -> bytes:
    """Encrypt a DCX-compressed BND4 payload back into DS3 Data0.bdt format."""
    if iv is None:
        iv = os.urandom(AES_BLOCK_SIZE)
    if len(iv) != AES_BLOCK_SIZE:
        raise CryptoError("IV must be 16 bytes")
    padded = apply_padding(plaintext, mode=padding_mode)
    ciphertext = aes256_cbc_encrypt_raw(key, iv, padded)
    return iv + ciphertext
